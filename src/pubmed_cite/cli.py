"""Command-line interface for pubmed-cite."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional, Sequence

from . import __version__
from .client import PubMedClient, PubMedError
from .formatters import SUPPORTED_FORMATS, format_collection

_FORMAT_EXT = {
    "apa": "txt",
    "harvard": "txt",
    "vancouver": "txt",
    "nature": "txt",
    "bibtex": "bib",
    "ris": "ris",
    "markdown": "md",
    "json": "json",
}

_FORMAT_ALIASES = {
    "bib": "bibtex",
    "md": "markdown",
    "apa7": "apa",
    "van": "vancouver",
    "nat": "nature",
}


def _parse_formats(raw: str) -> list[str]:
    result: list[str] = []
    for token in raw.split(","):
        fmt = token.strip().lower()
        if not fmt:
            continue
        fmt = _FORMAT_ALIASES.get(fmt, fmt)
        if fmt not in SUPPORTED_FORMATS:
            raise argparse.ArgumentTypeError(
                f"Unknown format '{token.strip()}'. Supported: {', '.join(SUPPORTED_FORMATS)}"
            )
        if fmt not in result:
            result.append(fmt)
    if not result:
        raise argparse.ArgumentTypeError("Provide at least one output format.")
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pubmed-cite",
        description=(
            "Search PubMed and export verified citations in APA 7, Harvard, "
            "Vancouver, Nature, BibTeX, RIS, Markdown, or JSON."
        ),
    )
    parser.add_argument("query", nargs="?", help="PubMed search query (e.g. 'CRISPR sickle cell').")
    parser.add_argument("--pmid", help="Comma-separated PMIDs to fetch directly.")
    parser.add_argument("--doi", help="Comma-separated DOIs to resolve via PubMed.")
    parser.add_argument("-n", "--limit", type=int, default=10, help="Maximum number of results (default: 10).")
    parser.add_argument(
        "--sort",
        choices=("relevance", "date", "newest"),
        default="relevance",
        help="Result sort order (default: relevance).",
    )
    parser.add_argument("--since", help="Minimum publication date/year (e.g. 2023 or 2024/01/01).")
    parser.add_argument("--until", help="Maximum publication date/year (e.g. 2026).")
    parser.add_argument("--review", action="store_true", help="Restrict results to Review articles.")
    parser.add_argument("--open-access", action="store_true", help="Restrict results to PMC Open Access articles.")
    parser.add_argument("--no-dedupe", action="store_true", help="Keep duplicate DOIs if returned.")
    parser.add_argument(
        "-f",
        "--format",
        type=_parse_formats,
        default=["apa"],
        help="Comma-separated formats (apa,harvard,vancouver,nature,bibtex,ris,markdown,json). Default: apa",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Output file prefix or path. With multiple formats, writes <prefix>.<ext> for each.",
    )
    parser.add_argument("--email", help="Optional contact email passed to NCBI E-utilities.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _split_csv(raw: Optional[str]) -> list[str]:
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def main(argv: Optional[Sequence[str]] = None, *, client: Optional[PubMedClient] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    pmids = _split_csv(args.pmid)
    dois = _split_csv(args.doi)

    if not args.query and not pmids and not dois:
        parser.error("Provide a search query, --pmid, or --doi.")

    api = client or PubMedClient(email=args.email)
    try:
        if pmids:
            articles = api.fetch_by_pmids(pmids)
        elif dois:
            articles = api.fetch_by_dois(dois)
        else:
            articles = api.search(
                args.query,
                limit=args.limit,
                sort=args.sort,
                since=args.since,
                until=args.until,
                review_only=args.review,
                open_access=args.open_access,
                dedupe_doi=not args.no_dedupe,
            )
    except PubMedError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if not articles:
        print("No matching PubMed articles found.", file=sys.stderr)
        return 2

    formats: list[str] = args.format

    if args.output:
        out_path = Path(args.output)
        if len(formats) == 1:
            target = out_path if out_path.suffix else out_path.with_suffix(f".{_FORMAT_EXT[formats[0]]}")
            target.parent.mkdir(parents=True, exist_ok=True)
            content = format_collection(articles, formats[0]) + "\n"
            target.write_text(content, encoding="utf-8")
            print(f"Wrote {len(articles)} citation(s) to {target}", file=sys.stderr)
        else:
            stem = out_path.with_suffix("") if out_path.suffix else out_path
            stem.parent.mkdir(parents=True, exist_ok=True)
            for fmt in formats:
                target = stem.with_suffix(f".{_FORMAT_EXT[fmt]}")
                content = format_collection(articles, fmt) + "\n"
                target.write_text(content, encoding="utf-8")
                print(f"Wrote {len(articles)} citation(s) to {target}", file=sys.stderr)
        return 0

    for idx, fmt in enumerate(formats):
        if len(formats) > 1:
            if idx > 0:
                print()
            print(f"=== {fmt.upper()} ===")
        print(format_collection(articles, fmt))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
