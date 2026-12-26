"""Data models representing verified PubMed bibliographic records."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Author:
    """A single personal or collective author from PubMed XML."""

    last_name: str = ""
    fore_name: str = ""
    initials: str = ""
    collective_name: str = ""

    @property
    def is_collective(self) -> bool:
        return bool(self.collective_name and not self.last_name)

    def apa_initials(self) -> str:
        """Convert initials like 'JR' -> 'J. R.' for APA 7th."""
        raw = self.initials.strip()
        if not raw and self.fore_name:
            parts = [p for p in self.fore_name.replace("-", " ").split() if p]
            raw = "".join(p[0].upper() for p in parts)
        if not raw:
            return ""
        return " ".join(f"{ch}." for ch in raw if ch.isalpha())

    def compact_initials(self) -> str:
        """Convert initials like 'J R' -> 'JR' for Vancouver / Nature."""
        raw = self.initials.strip()
        if not raw and self.fore_name:
            parts = [p for p in self.fore_name.replace("-", " ").split() if p]
            raw = "".join(p[0].upper() for p in parts)
        return "".join(ch for ch in raw if ch.isalpha())

    def bibtex_name(self) -> str:
        if self.is_collective:
            return f"{{{self.collective_name}}}"
        given = self.fore_name or self.initials
        if given and self.last_name:
            return f"{self.last_name}, {given}"
        return self.last_name or given

    def ris_name(self) -> str:
        if self.is_collective:
            return self.collective_name
        given = self.fore_name or self.initials
        if given and self.last_name:
            return f"{self.last_name}, {given}"
        return self.last_name or given


@dataclass(frozen=True)
class Article:
    """Normalized PubMed article record with strictly verified fields."""

    pmid: str
    title: str
    authors: tuple[Author, ...] = ()
    journal: str = ""
    journal_iso: str = ""
    year: str = ""
    month: str = ""
    volume: str = ""
    issue: str = ""
    pages: str = ""
    elocation_id: str = ""
    doi: str = ""
    pmc_id: str = ""
    abstract: str = ""
    publication_types: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def pubmed_url(self) -> str:
        return f"https://pubmed.ncbi.nlm.nih.gov/{self.pmid}/"

    @property
    def doi_url(self) -> str:
        return f"https://doi.org/{self.doi}" if self.doi else ""

    @property
    def pmc_url(self) -> str:
        return f"https://pmc.ncbi.nlm.nih.gov/articles/{self.pmc_id}/" if self.pmc_id else ""

    @property
    def page_or_locator(self) -> str:
        return self.pages or self.elocation_id

    @property
    def first_author_surname(self) -> str:
        if not self.authors:
            return "unknown"
        a = self.authors[0]
        return a.last_name or a.collective_name or "unknown"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["pubmed_url"] = self.pubmed_url
        data["doi_url"] = self.doi_url
        data["pmc_url"] = self.pmc_url
        return data
