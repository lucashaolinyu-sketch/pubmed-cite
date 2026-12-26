"""Zero-dependency stdio MCP server exposing PubMed search & verified citations.

Implements the Model Context Protocol JSON-RPC 2.0 stdio transport using only
Python's standard library, compatible with Claude Desktop, Cursor, and Antigravity.
"""

from __future__ import annotations

import json
import sys
from typing import Any, Optional

from . import __version__
from .client import PubMedClient, PubMedError
from .formatters import SUPPORTED_FORMATS, format_collection

PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "search_pubmed",
        "description": (
            "Search PubMed via NCBI E-utilities and return verified bibliographic "
            "citations (zero hallucinated metadata) in APA 7, Harvard, Vancouver, "
            "Nature, BibTeX, RIS, Markdown, or JSON."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "PubMed search query."},
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results (1-50).",
                    "default": 5,
                    "minimum": 1,
                    "maximum": 50,
                },
                "sort": {
                    "type": "string",
                    "enum": ["relevance", "date"],
                    "default": "relevance",
                },
                "since": {
                    "type": "string",
                    "description": "Start year/date filter (e.g. '2023').",
                },
                "until": {
                    "type": "string",
                    "description": "End year/date filter (e.g. '2026').",
                },
                "review_only": {
                    "type": "boolean",
                    "description": "Restrict to review articles.",
                    "default": False,
                },
                "open_access": {
                    "type": "boolean",
                    "description": "Restrict to PMC open-access articles.",
                    "default": False,
                },
                "format": {
                    "type": "string",
                    "enum": list(SUPPORTED_FORMATS),
                    "default": "apa",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "fetch_pubmed_citations",
        "description": "Fetch verified citations directly from one or more PubMed IDs (PMIDs).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "pmids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of PMIDs (e.g. ['38123456']).",
                },
                "format": {
                    "type": "string",
                    "enum": list(SUPPORTED_FORMATS),
                    "default": "bibtex",
                },
            },
            "required": ["pmids"],
        },
    },
    {
        "name": "cite_by_doi",
        "description": "Resolve DOIs via PubMed and return verified formatted citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dois": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of DOI strings.",
                },
                "format": {
                    "type": "string",
                    "enum": list(SUPPORTED_FORMATS),
                    "default": "apa",
                },
            },
            "required": ["dois"],
        },
    },
]


def _text_result(text: str, *, is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": text}],
        "isError": is_error,
    }


def _call_tool(name: str, args: dict[str, Any], client: PubMedClient) -> dict[str, Any]:
    fmt = str(args.get("format", "apa")).lower()
    if fmt not in SUPPORTED_FORMATS:
        return _text_result(f"Unsupported format: {fmt}", is_error=True)

    try:
        if name == "search_pubmed":
            query = str(args.get("query", "")).strip()
            if not query:
                return _text_result("Parameter 'query' is required.", is_error=True)
            limit = max(1, min(int(args.get("limit", 5)), 50))
            articles = client.search(
                query,
                limit=limit,
                sort=str(args.get("sort", "relevance")),
                since=args.get("since"),
                until=args.get("until"),
                review_only=bool(args.get("review_only", False)),
                open_access=bool(args.get("open_access", False)),
            )
        elif name == "fetch_pubmed_citations":
            pmids = args.get("pmids") or []
            if not isinstance(pmids, list) or not pmids:
                return _text_result("Parameter 'pmids' must be a non-empty list.", is_error=True)
            articles = client.fetch_by_pmids([str(p) for p in pmids])
        elif name == "cite_by_doi":
            dois = args.get("dois") or []
            if not isinstance(dois, list) or not dois:
                return _text_result("Parameter 'dois' must be a non-empty list.", is_error=True)
            articles = client.fetch_by_dois([str(d) for d in dois])
        else:
            return _text_result(f"Unknown tool: {name}", is_error=True)
    except (PubMedError, ValueError) as exc:
        return _text_result(f"Error: {exc}", is_error=True)

    if not articles:
        return _text_result("No matching PubMed articles found.")
    return _text_result(format_collection(articles, fmt))


def handle_message(msg: dict[str, Any], client: PubMedClient) -> Optional[dict[str, Any]]:
    """Handle one parsed JSON-RPC 2.0 request and return a response dict (or None for notifications)."""
    method = msg.get("method")
    msg_id = msg.get("id")

    # Notifications have no id
    if msg_id is None:
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "pubmed-cite", "version": __version__},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = msg.get("params") or {}
        res = _call_tool(str(params.get("name", "")), params.get("arguments") or {}, client)
        return {"jsonrpc": "2.0", "id": msg_id, "result": res}

    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> int:
    """Run the MCP server loop over stdin/stdout (newline-delimited JSON-RPC)."""
    client = PubMedClient()
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()
            continue

        response = handle_message(msg, client)
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
