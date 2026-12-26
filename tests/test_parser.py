from __future__ import annotations

import unittest
from pathlib import Path

from pubmed_cite.parser import parse_pubmed_xml

FIXTURE = Path(__file__).parent / "fixtures" / "sample_pubmed.xml"


class TestParser(unittest.TestCase):
    def setUp(self) -> None:
        self.articles = parse_pubmed_xml(FIXTURE.read_text(encoding="utf-8"))

    def test_parses_both_articles(self) -> None:
        self.assertEqual(len(self.articles), 2)
        self.assertEqual(self.articles[0].pmid, "38123456")
        self.assertEqual(self.articles[1].pmid, "39999999")

    def test_cleans_inline_html_and_entities(self) -> None:
        a = self.articles[0]
        self.assertEqual(a.title, "Regulation of CRISPR-Cas9 editing & repair in human cells")
        self.assertIn("BACKGROUND: CRISPR-Cas9", a.abstract)
        self.assertIn("RESULTS: We show improved fidelity", a.abstract)

    def test_parses_authors_including_collective(self) -> None:
        a = self.articles[0]
        self.assertEqual(len(a.authors), 3)
        self.assertEqual(a.authors[0].last_name, "Doudna")
        self.assertTrue(a.authors[2].is_collective)
        self.assertEqual(a.authors[2].collective_name, "Genome Editing Consortium")

    def test_extracts_identifiers_and_types(self) -> None:
        a = self.articles[0]
        self.assertEqual(a.doi, "10.1038/s41586-024-00001-x")
        self.assertEqual(a.pmc_id, "PMC10800001")
        self.assertEqual(a.publication_types, ("Journal Article", "Review"))
        self.assertEqual(a.keywords, ("CRISPR", "DNA repair"))

    def test_handles_medline_date_elocation_and_doi_fallback(self) -> None:
        b = self.articles[1]
        self.assertEqual(b.year, "2025")
        self.assertEqual(b.pages, "")
        self.assertEqual(b.elocation_id, "e12345")
        self.assertEqual(b.page_or_locator, "e12345")
        self.assertEqual(b.doi, "10.1038/s41467-025-12345-z")

    def test_empty_xml_returns_empty_list(self) -> None:
        self.assertEqual(parse_pubmed_xml(""), [])
        self.assertEqual(parse_pubmed_xml("   "), [])


if __name__ == "__main__":
    unittest.main()
