from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from pubmed_cite.cli import main
from pubmed_cite.parser import parse_pubmed_xml

FIXTURE = Path(__file__).parent / "fixtures" / "sample_pubmed.xml"


class FakeClient:
    def __init__(self) -> None:
        self.articles = parse_pubmed_xml(FIXTURE.read_text(encoding="utf-8"))

    def search(self, query, **kwargs):
        return self.articles

    def fetch_by_pmids(self, pmids):
        return [a for a in self.articles if a.pmid in pmids]

    def fetch_by_dois(self, dois):
        return [a for a in self.articles if a.doi in dois]


class TestCLI(unittest.TestCase):
    def test_stdout_multiple_formats(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["CRISPR", "-f", "apa,bib"], client=FakeClient())
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("=== APA ===", out)
        self.assertIn("=== BIBTEX ===", out)
        self.assertIn("@article{", out)

    def test_output_prefix_writes_multiple_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            prefix = Path(tmp) / "refs"
            code = main(["CRISPR", "-f", "harvard,bib,ris", "-o", str(prefix)], client=FakeClient())
            self.assertEqual(code, 0)
            self.assertTrue((Path(tmp) / "refs.txt").exists())
            self.assertTrue((Path(tmp) / "refs.bib").exists())
            self.assertTrue((Path(tmp) / "refs.ris").exists())

    def test_fetch_by_pmid(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["--pmid", "39999999", "-f", "vancouver"], client=FakeClient())
        self.assertEqual(code, 0)
        self.assertIn("Smith AB.", buf.getvalue())
        self.assertNotIn("Doudna", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
