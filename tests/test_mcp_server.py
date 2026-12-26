from __future__ import annotations

import unittest
from pathlib import Path

from pubmed_cite.mcp_server import handle_message
from pubmed_cite.parser import parse_pubmed_xml

FIXTURE = Path(__file__).parent / "fixtures" / "sample_pubmed.xml"


class FakeClient:
    def __init__(self) -> None:
        self.articles = parse_pubmed_xml(FIXTURE.read_text(encoding="utf-8"))

    def search(self, query, **kwargs):
        return self.articles[: kwargs.get("limit", 5)]

    def fetch_by_pmids(self, pmids):
        return [a for a in self.articles if a.pmid in pmids]

    def fetch_by_dois(self, dois):
        return [a for a in self.articles if a.doi in dois]


class TestMCPServer(unittest.TestCase):
    def setUp(self) -> None:
        self.client = FakeClient()

    def test_initialize_and_notification(self) -> None:
        resp = handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize"}, self.client)
        self.assertIsNotNone(resp)
        self.assertEqual(resp["result"]["serverInfo"]["name"], "pubmed-cite")
        notif = handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}, self.client)
        self.assertIsNone(notif)

    def test_tools_list_and_call(self) -> None:
        listing = handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, self.client)
        tool_names = [t["name"] for t in listing["result"]["tools"]]
        self.assertIn("search_pubmed", tool_names)
        self.assertIn("fetch_pubmed_citations", tool_names)
        self.assertIn("cite_by_doi", tool_names)

        call = handle_message(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "search_pubmed",
                    "arguments": {"query": "CRISPR", "limit": 2, "format": "bibtex"},
                },
            },
            self.client,
        )
        self.assertFalse(call["result"]["isError"])
        text = call["result"]["content"][0]["text"]
        self.assertIn("@article{doudna2024regulation,", text)


if __name__ == "__main__":
    unittest.main()
