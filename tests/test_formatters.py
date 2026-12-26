from __future__ import annotations

import json
import unittest
from pathlib import Path

from pubmed_cite.formatters import (
    format_apa,
    format_bibtex,
    format_collection,
    format_harvard,
    format_markdown,
    format_nature,
    format_ris,
    format_vancouver,
    make_citekey,
)
from pubmed_cite.models import Article, Author
from pubmed_cite.parser import parse_pubmed_xml

FIXTURE = Path(__file__).parent / "fixtures" / "sample_pubmed.xml"


class TestFormatters(unittest.TestCase):
    def setUp(self) -> None:
        self.articles = parse_pubmed_xml(FIXTURE.read_text(encoding="utf-8"))
        self.first, self.second = self.articles

    def test_apa_standard_and_21_plus_authors(self) -> None:
        out = format_apa(self.first)
        self.assertIn("Doudna, J. A., Charpentier, E., & Genome Editing Consortium", out)
        self.assertIn("(2024).", out)
        self.assertIn("*Nature*, *625*(7994), 312-320.", out)
        self.assertTrue(out.endswith("https://doi.org/10.1038/s41586-024-00001-x"))

        many_authors = tuple(Author(last_name=f"Auth{i}", initials="A") for i in range(1, 23))
        big = Article(pmid="1", title="Big consortium paper", authors=many_authors, journal="Science", year="2026")
        big_apa = format_apa(big)
        self.assertIn("Auth19, A., . . . Auth22, A.", big_apa)
        self.assertNotIn("Auth20", big_apa)

    def test_harvard_three_and_four_authors(self) -> None:
        out = format_harvard(self.first)
        self.assertIn("Doudna, J. A., Charpentier, E. and Genome Editing Consortium (2024)", out)
        self.assertIn("pp. 312-320.", out)
        self.assertIn("doi: 10.1038/s41586-024-00001-x.", out)

        four = Article(
            pmid="2",
            title="Four authors",
            authors=tuple(Author(last_name=f"L{i}", initials="X") for i in range(4)),
            journal="Cell",
            year="2025",
            volume="180",
            elocation_id="e10",
        )
        h4 = format_harvard(four)
        self.assertTrue(h4.startswith("L0, X. et al. (2025)"))
        self.assertIn("p. e10.", h4)

    def test_vancouver_and_nature(self) -> None:
        van = format_collection(self.articles, "vancouver")
        self.assertIn("1. Doudna JA, Charpentier E, Genome Editing Consortium.", van)
        self.assertIn("2024;625(7994):312-320.", van)
        self.assertIn("PMID: 38123456.", van)
        self.assertIn("2. Smith AB.", van)

        nat = format_nature(self.first, index=1)
        self.assertIn("*Nature* **625**, 312-320 (2024).", nat)

    def test_bibtex_escaping_and_unique_citekeys(self) -> None:
        bib = format_bibtex(self.first, citekey="doudna2024regulation")
        self.assertIn(r"title = {Regulation of CRISPR-Cas9 editing \& repair in human cells},", bib)
        self.assertIn("author = {Doudna, Jennifer A and Charpentier, Emmanuelle and {Genome Editing Consortium}},", bib)
        self.assertIn("pages = {312--320},", bib)
        self.assertIn("pmid = {38123456},", bib)

        used: set[str] = set()
        k1 = make_citekey(self.first, used)
        k2 = make_citekey(self.first, used)
        self.assertEqual(k1, "doudna2024regulation")
        self.assertEqual(k2, "doudna2024regulation2")

    def test_ris_markdown_and_json(self) -> None:
        ris = format_ris(self.first)
        self.assertIn("TY  - JOUR", ris)
        self.assertIn("SP  - 312", ris)
        self.assertIn("EP  - 320", ris)
        self.assertIn("ER  - ", ris)

        md = format_markdown(self.first)
        self.assertIn("### Regulation of CRISPR-Cas9 editing & repair in human cells", md)
        self.assertIn("[PMC Open Access](https://pmc.ncbi.nlm.nih.gov/articles/PMC10800001/)", md)

        raw_json = format_collection(self.articles, "json")
        parsed = json.loads(raw_json)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["pmid"], "38123456")


if __name__ == "__main__":
    unittest.main()
