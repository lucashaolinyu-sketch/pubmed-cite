"""Zero-dependency HTTP client for NCBI PubMed E-utilities."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Iterable, Optional

from .models import Article
from .parser import parse_pubmed_xml

ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"


class PubMedError(RuntimeError):
    """Raised when an NCBI E-utilities request fails or returns invalid data."""


class PubMedClient:
    """Polite, rate-limited client for PubMed esearch and efetch endpoints.

    Uses only the Python standard library. Set ``NCBI_API_KEY`` in the
    environment to raise NCBI's limit from 3 req/s to 10 req/s.
    """

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        email: Optional[str] = None,
        tool: str = "pubmed-cite",
        timeout: float = 20.0,
        max_retries: int = 3,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("NCBI_API_KEY")
        self.email = email if email is not None else os.getenv("NCBI_EMAIL")
        self.tool = tool
        self.timeout = timeout
        self.max_retries = max_retries
        self._min_interval = 0.12 if self.api_key else 0.36
        self._last_request_ts = 0.0

    def _base_params(self) -> dict[str, str]:
        params = {"tool": self.tool}
        if self.email:
            params["email"] = self.email
        if self.api_key:
            params["api_key"] = self.api_key
        return params

    def _throttle(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_request_ts
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)
        self._last_request_ts = time.monotonic()

    def _get(self, url: str, params: dict[str, str]) -> str:
        full_url = f"{url}?{urllib.parse.urlencode(params)}"
        headers = {"User-Agent": f"{self.tool}/0.1.0 (+https://github.com/lucashaolinyu-sketch/pubmed-cite)"}
        req = urllib.request.Request(full_url, headers=headers)

        last_err: Optional[Exception] = None
        for attempt in range(self.max_retries):
            self._throttle()
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return resp.read().decode("utf-8", errors="replace")
            except urllib.error.HTTPError as exc:
                last_err = exc
                if exc.code in (429, 500, 502, 503, 504) and attempt < self.max_retries - 1:
                    time.sleep(0.8 * (2**attempt))
                    continue
                raise PubMedError(f"NCBI HTTP {exc.code}: {exc.reason}") from exc
            except urllib.error.URLError as exc:
                last_err = exc
                if attempt < self.max_retries - 1:
                    time.sleep(0.6 * (2**attempt))
                    continue
                raise PubMedError(f"Network error contacting NCBI: {exc.reason}") from exc

        raise PubMedError(f"Failed to query NCBI after {self.max_retries} attempts: {last_err}")

    def build_query(
        self,
        query: str,
        *,
        since: Optional[str] = None,
        until: Optional[str] = None,
        review_only: bool = False,
        open_access: bool = False,
    ) -> str:
        """Assemble a PubMed query string with optional publication filters."""
        clauses = [f"({query.strip()})"]
        if review_only:
            clauses.append('"review"[Publication Type]')
        if open_access:
            clauses.append('"pubmed pmc"[Filter]')
        if since or until:
            start = (since or "1800").replace("-", "/")
            end = (until or "3000").replace("-", "/")
            clauses.append(f'("{start}"[Date - Publication] : "{end}"[Date - Publication])')
        return " AND ".join(clauses)

    def search_pmids(
        self,
        query: str,
        *,
        limit: int = 10,
        sort: str = "relevance",
        since: Optional[str] = None,
        until: Optional[str] = None,
        review_only: bool = False,
        open_access: bool = False,
    ) -> list[str]:
        """Search PubMed and return a list of PMIDs."""
        if not query or not query.strip():
            return []
        sort_map = {
            "relevance": "relevance",
            "date": "pub_date",
            "pub_date": "pub_date",
            "newest": "pub_date",
        }
        term = self.build_query(
            query,
            since=since,
            until=until,
            review_only=review_only,
            open_access=open_access,
        )
        params = {
            **self._base_params(),
            "db": "pubmed",
            "term": term,
            "retmode": "json",
            "retmax": str(max(1, min(limit, 500))),
            "sort": sort_map.get(sort.lower(), "relevance"),
        }
        payload = self._get(ESEARCH_URL, params)
        try:
            data = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise PubMedError("Invalid JSON response from NCBI esearch.") from exc

        idlist = data.get("esearchresult", {}).get("idlist", [])
        return [str(pmid).strip() for pmid in idlist if str(pmid).strip()]

    def fetch_by_pmids(self, pmids: Iterable[str], *, batch_size: int = 100) -> list[Article]:
        """Fetch full verified Article metadata for one or more PMIDs."""
        cleaned = [str(p).strip() for p in pmids if str(p).strip()]
        # Preserve order while deduplicating PMIDs
        unique_pmids = list(dict.fromkeys(cleaned))
        if not unique_pmids:
            return []

        articles: list[Article] = []
        for i in range(0, len(unique_pmids), batch_size):
            chunk = unique_pmids[i : i + batch_size]
            params = {
                **self._base_params(),
                "db": "pubmed",
                "id": ",".join(chunk),
                "retmode": "xml",
            }
            xml_text = self._get(EFETCH_URL, params)
            articles.extend(parse_pubmed_xml(xml_text))

        # Reorder to match input PMID order when possible
        by_id = {a.pmid: a for a in articles}
        ordered = [by_id[p] for p in unique_pmids if p in by_id]
        return ordered

    def fetch_by_dois(self, dois: Iterable[str]) -> list[Article]:
        """Resolve one or more DOIs to PubMed Articles."""
        pmids: list[str] = []
        for raw in dois:
            doi = raw.strip().removeprefix("https://doi.org/").removeprefix("http://doi.org/").removeprefix("doi:").strip()
            if not doi:
                continue
            found = self.search_pmids(f'"{doi}"[DOI]', limit=1)
            pmids.extend(found)
        return self.fetch_by_pmids(pmids)

    def search(
        self,
        query: str,
        *,
        limit: int = 10,
        sort: str = "relevance",
        since: Optional[str] = None,
        until: Optional[str] = None,
        review_only: bool = False,
        open_access: bool = False,
        dedupe_doi: bool = True,
    ) -> list[Article]:
        """Search PubMed and return fully populated, optionally DOI-deduplicated Articles."""
        pmids = self.search_pmids(
            query,
            limit=limit,
            sort=sort,
            since=since,
            until=until,
            review_only=review_only,
            open_access=open_access,
        )
        articles = self.fetch_by_pmids(pmids)
        if not dedupe_doi:
            return articles

        seen_dois: set[str] = set()
        deduped: list[Article] = []
        for art in articles:
            key = art.doi.lower().strip()
            if key:
                if key in seen_dois:
                    continue
                seen_dois.add(key)
            deduped.append(art)
        return deduped
