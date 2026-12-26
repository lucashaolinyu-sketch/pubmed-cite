"""Publication-accurate citation formatters with zero hallucinated fields.

Supported formats:
- apa       (APA 7th edition)
- harvard   (UK/Ireland Cite Them Right Harvard)
- vancouver (ICMJE / NLM numbered biomedical style)
- nature    (Nature Portfolio journal style)
- bibtex    (LaTeX / Overleaf / Zotero)
- ris       (EndNote / Zotero / Mendeley)
- markdown  (Obsidian / Notion literature note card)
- json      (Structured machine-readable metadata)
"""

from __future__ import annotations

import json
import re
import unicodedata
from typing import Iterable, Optional

from .models import Article, Author

SUPPORTED_FORMATS = ("apa", "harvard", "vancouver", "nature", "bibtex", "ris", "markdown", "json")

_SKIP_WORDS = {"a", "an", "the", "of", "in", "on", "for", "and", "or", "to", "with", "by", "from"}


def _ascii_slug(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-zA-Z0-9]+", "", norm).lower()


def _bibtex_escape(text: str) -> str:
    """Escape special LaTeX/BibTeX characters while keeping readable prose."""
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
    }
    out = []
    for ch in text:
        out.append(replacements.get(ch, ch))
    return "".join(out)


def make_citekey(article: Article, used: Optional[set[str]] = None) -> str:
    """Generate a deterministic, readable BibTeX citekey like `doudna2024crispr`."""
    surname = _ascii_slug(article.first_author_surname) or "ref"
    year = _ascii_slug(article.year) or "nd"
    words = [w for w in re.findall(r"[A-Za-z0-9]+", article.title) if w.lower() not in _SKIP_WORDS]
    keyword = _ascii_slug(words[0]) if words else "paper"
    base = f"{surname}{year}{keyword}"
    if used is None:
        return base
    if base not in used:
        used.add(base)
        return base
    for idx in range(2, 1000):
        cand = f"{base}{idx}"
        if cand not in used:
            used.add(cand)
            return cand
    return f"{base}_{article.pmid}"


def _fmt_apa_author(a: Author) -> str:
    if a.is_collective:
        return a.collective_name
    init = a.apa_initials()
    return f"{a.last_name}, {init}" if init else a.last_name


def format_apa(article: Article) -> str:
    """Format an Article in APA 7th edition style."""
    if not article.authors:
        author_str = "Anonymous."
    elif len(article.authors) == 1:
        author_str = _fmt_apa_author(article.authors[0])
        if not author_str.endswith("."):
            author_str += "."
    elif len(article.authors) <= 20:
        parts = [_fmt_apa_author(a) for a in article.authors]
        author_str = ", ".join(parts[:-1]) + f", & {parts[-1]}"
    else:
        # APA 7th: first 19 authors, ellipsis, final author (no ampersand)
        first_19 = [_fmt_apa_author(a) for a in article.authors[:19]]
        last = _fmt_apa_author(article.authors[-1])
        author_str = ", ".join(first_19) + f", . . . {last}"

    year_str = f"({article.year})." if article.year else "(n.d.)."
    title_str = f"{article.title}." if article.title else ""

    source_parts = []
    journal = article.journal
    if journal:
        vol_issue = ""
        if article.volume and article.issue:
            vol_issue = f"*{journal}*, *{article.volume}*({article.issue})"
        elif article.volume:
            vol_issue = f"*{journal}*, *{article.volume}*"
        else:
            vol_issue = f"*{journal}*"
        if article.page_or_locator:
            vol_issue += f", {article.page_or_locator}"
        source_parts.append(vol_issue + ".")

    identifier = article.doi_url or article.pubmed_url
    pieces = [author_str, year_str, title_str, " ".join(source_parts), identifier]
    return " ".join(p for p in pieces if p).strip()


def format_harvard(article: Article) -> str:
    """Format an Article in standard UK/Ireland Harvard referencing style."""
    if not article.authors:
        author_str = "Anon."
    elif len(article.authors) == 1:
        author_str = _fmt_apa_author(article.authors[0])
    elif len(article.authors) == 2:
        author_str = f"{_fmt_apa_author(article.authors[0])} and {_fmt_apa_author(article.authors[1])}"
    elif len(article.authors) == 3:
        author_str = (
            f"{_fmt_apa_author(article.authors[0])}, "
            f"{_fmt_apa_author(article.authors[1])} and "
            f"{_fmt_apa_author(article.authors[2])}"
        )
    else:
        author_str = f"{_fmt_apa_author(article.authors[0])} et al."

    year_str = f"({article.year})" if article.year else "(n.d.)"
    title_str = f"'{article.title}'," if article.title else ""

    pub_bits = []
    if article.journal:
        pub_bits.append(f"*{article.journal}*")
    if article.volume and article.issue:
        pub_bits.append(f"{article.volume}({article.issue})")
    elif article.volume:
        pub_bits.append(article.volume)
    if article.page_or_locator:
        prefix = "pp. " if "-" in article.page_or_locator else "p. "
        pub_bits.append(f"{prefix}{article.page_or_locator}")

    pub_str = ", ".join(pub_bits)
    if pub_str:
        pub_str += "."

    if article.doi:
        tail = f"doi: {article.doi}."
    else:
        tail = f"Available at: {article.pubmed_url}"

    return " ".join(p for p in [author_str, year_str, title_str, pub_str, tail] if p).strip()


def _fmt_compact_author(a: Author) -> str:
    if a.is_collective:
        return a.collective_name
    init = a.compact_initials()
    return f"{a.last_name} {init}".strip()


def format_vancouver(article: Article, index: Optional[int] = None) -> str:
    """Format an Article in Vancouver (ICMJE/NLM) biomedical style."""
    if not article.authors:
        author_str = "Anonymous"
    elif len(article.authors) <= 6:
        author_str = ", ".join(_fmt_compact_author(a) for a in article.authors)
    else:
        author_str = ", ".join(_fmt_compact_author(a) for a in article.authors[:6]) + ", et al"

    journal = article.journal_iso or article.journal
    loc = ""
    if article.year:
        loc += article.year
    if article.volume:
        loc += f";{article.volume}"
        if article.issue:
            loc += f"({article.issue})"
    if article.page_or_locator:
        loc += f":{article.page_or_locator}"

    parts = [f"{author_str}.", f"{article.title}." if article.title else ""]
    if journal:
        parts.append(f"{journal}. {loc}." if loc else f"{journal}.")
    if article.doi:
        parts.append(f"doi:{article.doi}.")
    parts.append(f"PMID: {article.pmid}.")

    text = " ".join(p for p in parts if p).strip()
    return f"{index}. {text}" if index is not None else text


def format_nature(article: Article, index: Optional[int] = None) -> str:
    """Format an Article in Nature Portfolio citation style."""
    def _nat_author(a: Author) -> str:
        if a.is_collective:
            return a.collective_name
        init = a.apa_initials()
        return f"{a.last_name}, {init}" if init else a.last_name

    if not article.authors:
        author_str = "Anonymous"
    elif len(article.authors) <= 5:
        if len(article.authors) == 1:
            author_str = _nat_author(article.authors[0])
        else:
            parts = [_nat_author(a) for a in article.authors]
            author_str = ", ".join(parts[:-1]) + f" & {parts[-1]}"
    else:
        author_str = f"{_nat_author(article.authors[0])} et al."

    journal = article.journal_iso or article.journal
    tail = f"*{journal}*" if journal else ""
    if article.volume:
        tail += f" **{article.volume}**"
    if article.page_or_locator:
        tail += f", {article.page_or_locator}"
    if article.year:
        tail += f" ({article.year})"
    tail = tail.strip()
    if tail:
        tail += "."

    body = " ".join(p for p in [author_str, f"{article.title}." if article.title else "", tail] if p).strip()
    if article.doi:
        body += f" {article.doi_url}"
    return f"{index}. {body}" if index is not None else body


def format_bibtex(article: Article, citekey: Optional[str] = None) -> str:
    """Format an Article as a clean BibTeX @article entry."""
    key = citekey or make_citekey(article)
    lines = [f"@article{{{key},"]

    if article.title:
        lines.append(f"  title = {{{_bibtex_escape(article.title)}}},")
    if article.authors:
        authors_val = " and ".join(a.bibtex_name() for a in article.authors)
        lines.append(f"  author = {{{authors_val}}},")
    if article.journal:
        lines.append(f"  journal = {{{_bibtex_escape(article.journal)}}},")
    if article.year:
        lines.append(f"  year = {{{article.year}}},")
    if article.volume:
        lines.append(f"  volume = {{{article.volume}}},")
    if article.issue:
        lines.append(f"  number = {{{article.issue}}},")
    if article.page_or_locator:
        pages_val = (
            article.page_or_locator.replace("-", "--")
            if re.fullmatch(r"\d+-\d+", article.page_or_locator)
            else article.page_or_locator
        )
        lines.append(f"  pages = {{{pages_val}}},")
    if article.doi:
        lines.append(f"  doi = {{{article.doi}}},")
    lines.append(f"  pmid = {{{article.pmid}}},")
    lines.append(f"  url = {{{article.pubmed_url}}},")
    lines.append("}")
    return "\n".join(lines)


def format_ris(article: Article) -> str:
    """Format an Article as an EndNote/Zotero-compatible RIS record."""
    lines = ["TY  - JOUR"]
    if article.title:
        lines.append(f"TI  - {article.title}")
    for author in article.authors:
        lines.append(f"AU  - {author.ris_name()}")
    if article.journal:
        lines.append(f"JO  - {article.journal}")
    if article.journal_iso:
        lines.append(f"J2  - {article.journal_iso}")
    if article.year:
        lines.append(f"PY  - {article.year}")
    if article.volume:
        lines.append(f"VL  - {article.volume}")
    if article.issue:
        lines.append(f"IS  - {article.issue}")
    if article.pages:
        if "-" in article.pages:
            sp, ep = article.pages.split("-", 1)
            lines.append(f"SP  - {sp.strip()}")
            lines.append(f"EP  - {ep.strip()}")
        else:
            lines.append(f"SP  - {article.pages}")
    elif article.elocation_id:
        lines.append(f"SP  - {article.elocation_id}")
    if article.doi:
        lines.append(f"DO  - {article.doi}")
    if article.abstract:
        lines.append(f"AB  - {article.abstract}")
    for kw in article.keywords:
        lines.append(f"KW  - {kw}")
    lines.append(f"UR  - {article.pubmed_url}")
    lines.append(f"AN  - {article.pmid}")
    lines.append("ER  - ")
    return "\n".join(lines)


def format_markdown(article: Article) -> str:
    """Format an Article as a structured Obsidian / Notion literature card."""
    links = [f"[PubMed]({article.pubmed_url})"]
    if article.doi:
        links.append(f"[DOI]({article.doi_url})")
    if article.pmc_id:
        links.append(f"[PMC Open Access]({article.pmc_url})")

    lines = [
        f"### {article.title or f'PMID {article.pmid}'}",
        f"- **Citation (APA):** {format_apa(article)}",
        f"- **PMID:** `{article.pmid}` · **Links:** {' | '.join(links)}",
    ]
    if article.publication_types:
        lines.append(f"- **Type:** {', '.join(article.publication_types)}")
    if article.keywords:
        lines.append(f"- **Keywords:** {', '.join(article.keywords[:8])}")
    if article.abstract:
        lines.append(f"\n> {article.abstract}")
    return "\n".join(lines)


def format_article(
    article: Article,
    style: str,
    *,
    index: Optional[int] = None,
    citekey: Optional[str] = None,
) -> str:
    """Format a single Article into one of SUPPORTED_FORMATS."""
    s = style.lower().strip()
    if s == "apa":
        return format_apa(article)
    if s == "harvard":
        return format_harvard(article)
    if s == "vancouver":
        return format_vancouver(article, index=index)
    if s == "nature":
        return format_nature(article, index=index)
    if s == "bibtex":
        return format_bibtex(article, citekey=citekey)
    if s == "ris":
        return format_ris(article)
    if s == "markdown":
        return format_markdown(article)
    if s == "json":
        return json.dumps(article.to_dict(), indent=2, ensure_ascii=False)
    raise ValueError(f"Unsupported format {style!r}. Choose from: {', '.join(SUPPORTED_FORMATS)}")


def format_collection(articles: Iterable[Article], style: str) -> str:
    """Format a list of Articles consistently (deduplicated BibTeX keys, numbered lists)."""
    items = list(articles)
    s = style.lower().strip()
    if s == "json":
        return json.dumps([a.to_dict() for a in items], indent=2, ensure_ascii=False)
    if s == "bibtex":
        used: set[str] = set()
        return "\n\n".join(format_bibtex(a, citekey=make_citekey(a, used)) for a in items)
    if s in ("vancouver", "nature"):
        return "\n\n".join(format_article(a, s, index=i) for i, a in enumerate(items, start=1))
    if s in ("apa", "harvard", "ris"):
        return "\n\n".join(format_article(a, s) for a in items)
    if s == "markdown":
        return "\n\n---\n\n".join(format_markdown(a) for a in items)
    raise ValueError(f"Unsupported format {style!r}. Choose from: {', '.join(SUPPORTED_FORMATS)}")
