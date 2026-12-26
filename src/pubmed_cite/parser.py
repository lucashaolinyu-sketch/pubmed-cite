"""Parse raw PubMed efetch XML into validated Article dataclasses."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Optional

from .models import Article, Author

_WHITESPACE_RE = re.compile(r"\s+")
_MONTH_MAP = {
    "jan": "01", "feb": "02", "mar": "03", "apr": "04",
    "may": "05", "jun": "06", "jul": "07", "aug": "08",
    "sep": "09", "oct": "10", "nov": "11", "dec": "12",
}


def _clean_text(node: Optional[ET.Element]) -> str:
    """Flatten nested inline markup (e.g. <i>, <sub>, <sup>) into clean plain text."""
    if node is None:
        return ""
    raw = "".join(node.itertext())
    return _WHITESPACE_RE.sub(" ", raw).strip()


def _extract_year_month(article_el: ET.Element, medline_el: ET.Element) -> tuple[str, str]:
    """Extract publication year & month with sensible fallbacks for Epub articles."""
    pub_date = article_el.find("./Journal/JournalIssue/PubDate")
    year = ""
    month = ""

    if pub_date is not None:
        year = _clean_text(pub_date.find("Year"))
        raw_month = _clean_text(pub_date.find("Month"))
        if raw_month:
            month = _MONTH_MAP.get(raw_month[:3].lower(), raw_month)
        if not year:
            medline_date = _clean_text(pub_date.find("MedlineDate"))
            match = re.search(r"\b(19|20)\d{2}\b", medline_date)
            if match:
                year = match.group(0)

    if not year:
        for date_path in ("./ArticleDate",):
            d_el = article_el.find(date_path)
            if d_el is not None:
                y = _clean_text(d_el.find("Year"))
                if y:
                    year = y
                    month = month or _clean_text(d_el.find("Month"))
                    break

    if not year:
        for d_el in medline_el.findall("./DateCompleted"):
            y = _clean_text(d_el.find("Year"))
            if y:
                year = y
                break

    return year, month


def _extract_authors(article_el: ET.Element) -> tuple[Author, ...]:
    authors: list[Author] = []
    for auth_el in article_el.findall("./AuthorList/Author"):
        collective = _clean_text(auth_el.find("CollectiveName"))
        last = _clean_text(auth_el.find("LastName"))
        fore = _clean_text(auth_el.find("ForeName"))
        initials = _clean_text(auth_el.find("Initials"))
        if not (last or fore or collective):
            continue
        authors.append(
            Author(
                last_name=last,
                fore_name=fore,
                initials=initials,
                collective_name=collective,
            )
        )
    return tuple(authors)


def _extract_abstract(article_el: ET.Element) -> str:
    sections: list[str] = []
    for abs_el in article_el.findall("./Abstract/AbstractText"):
        txt = _clean_text(abs_el)
        if not txt:
            continue
        label = (abs_el.attrib.get("Label") or "").strip()
        if label:
            sections.append(f"{label}: {txt}")
        else:
            sections.append(txt)
    return " ".join(sections)


def _extract_elocation(article_el: ET.Element) -> str:
    # Prefer electronic article identifier (pii/doi fallback excluded unless pii)
    for el in article_el.findall("./ELocationID"):
        if el.attrib.get("ValidYN", "Y") == "Y" and el.attrib.get("EIdType") == "pii":
            val = _clean_text(el)
            if val:
                return val
    return ""


def _extract_identifiers(pubmed_el: ET.Element, article_el: ET.Element) -> tuple[str, str]:
    doi = ""
    pmc_id = ""
    for id_el in pubmed_el.findall("./PubmedData/ArticleIdList/ArticleId"):
        kind = id_el.attrib.get("IdType", "").lower()
        val = _clean_text(id_el)
        if kind == "doi" and val and not doi:
            doi = val
        elif kind == "pmc" and val and not pmc_id:
            pmc_id = val

    if not doi:
        for el in article_el.findall("./ELocationID"):
            if el.attrib.get("EIdType", "").lower() == "doi":
                val = _clean_text(el)
                if val:
                    doi = val
                    break

    return doi, pmc_id


def parse_pubmed_xml(xml_text: str) -> list[Article]:
    """Parse a PubMedArticleSet XML payload into a list of Article objects."""
    if not xml_text or not xml_text.strip():
        return []

    root = ET.fromstring(xml_text)
    articles: list[Article] = []

    for pubmed_el in root.findall(".//PubmedArticle"):
        medline_el = pubmed_el.find("MedlineCitation")
        if medline_el is None:
            continue
        article_el = medline_el.find("Article")
        if article_el is None:
            continue

        pmid = _clean_text(medline_el.find("PMID"))
        if not pmid:
            continue

        raw_title = _clean_text(article_el.find("ArticleTitle"))
        title = raw_title.rstrip(".").strip()
        # Strip bracketed translation title wrappers if any stay intact (keep valid titles)

        journal_el = article_el.find("Journal")
        journal = _clean_text(journal_el.find("Title")) if journal_el is not None else ""
        journal_iso = (
            _clean_text(journal_el.find("ISOAbbreviation"))
            or _clean_text(medline_el.find("./MedlineJournalInfo/MedlineTA"))
        )
        if not journal:
            journal = journal_iso

        issue_el = journal_el.find("JournalIssue") if journal_el is not None else None
        volume = _clean_text(issue_el.find("Volume")) if issue_el is not None else ""
        issue = _clean_text(issue_el.find("Issue")) if issue_el is not None else ""
        pages = _clean_text(article_el.find("./Pagination/MedlinePgn"))
        elocation_id = _extract_elocation(article_el)

        year, month = _extract_year_month(article_el, medline_el)
        authors = _extract_authors(article_el)
        abstract = _extract_abstract(article_el)
        doi, pmc_id = _extract_identifiers(pubmed_el, article_el)

        pub_types = tuple(
            _clean_text(pt)
            for pt in article_el.findall("./PublicationTypeList/PublicationType")
            if _clean_text(pt)
        )
        keywords = tuple(
            _clean_text(kw)
            for kw in medline_el.findall("./KeywordList/Keyword")
            if _clean_text(kw)
        )

        articles.append(
            Article(
                pmid=pmid,
                title=title,
                authors=authors,
                journal=journal,
                journal_iso=journal_iso,
                year=year,
                month=month,
                volume=volume,
                issue=issue,
                pages=pages,
                elocation_id=elocation_id,
                doi=doi,
                pmc_id=pmc_id,
                abstract=abstract,
                publication_types=pub_types,
                keywords=keywords,
            )
        )

    return articles
