<div align="center">

# pubmed-cite

**Zero-dependency PubMed literature search & verified citation exporter — CLI, Python library, and built-in MCP server.**

[中文说明](./README.zh-CN.md) · [Contributing](./CONTRIBUTING.md) · [MIT License](./LICENSE)

[![CI](https://github.com/lucashaolinyu-sketch/pubmed-cite/actions/workflows/ci.yml/badge.svg)](https://github.com/lucashaolinyu-sketch/pubmed-cite/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.9%2B-1d4ed8?style=flat-square)](./pyproject.toml)
[![Dependencies](https://img.shields.io/badge/runtime%20deps-0-15803d?style=flat-square)](./pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-475569?style=flat-square)](./LICENSE)

</div>

---

> Built with AI coding tools, based on my own study needs.
>
> 由 AI 编程工具构建，源于我自己的学习需求。

Stop fixing hallucinated references. **pubmed-cite** queries official NCBI PubMed E-utilities XML directly and exports **strictly verified** citations in **8 standard formats**:

`APA 7` · `Harvard` · `Vancouver` · `Nature` · `BibTeX` · `RIS` · `Markdown` · `JSON`

- **Zero runtime dependencies** — uses only the Python standard library (works offline-tested, installs in <1s).
- **Zero hallucinated metadata** — every author, year, volume, page/eLocator, DOI, and PMID comes verbatim from PubMed XML.
- **Built-in stdio MCP server** — connect straight to Claude Desktop, Cursor, or any MCP client without installing extra SDKs.
- **Built for real coursework & research** — review-only filtering, PMC open-access filtering, date ranges, DOI deduplication, and multi-format export in one command.

## Install

```bash
pip install -e .
```

Optional environment variables for higher NCBI rate limits (10 req/s instead of 3 req/s):

```bash
export NCBI_API_KEY="your-free-ncbi-key"
export NCBI_EMAIL="you@example.com"
```

## CLI Quick Start

```bash
# Search recent review articles and export APA 7 + BibTeX
pubmed-cite "CRISPR sickle cell" --review --since 2024 -n 5 -f apa,bib -o refs

# Fetch UK/Ireland Harvard citations directly from PMIDs
pubmed-cite --pmid 38123456,37654321 -f harvard

# Resolve DOIs into an Obsidian/Notion literature card
pubmed-cite --doi 10.1038/s41586-024-00001-x -f markdown

# Search open-access (PMC) papers sorted by newest date
pubmed-cite "glycolysis regulation" --open-access --sort newest -n 10 -f vancouver
```

### Example Output

**APA 7**
```text
Doudna, J. A., Charpentier, E., & Genome Editing Consortium. (2024). Regulation of CRISPR-Cas9 editing & repair in human cells. *Nature*, *625*(7994), 312-320. https://doi.org/10.1038/s41586-024-00001-x
```

**BibTeX**
```bibtex
@article{doudna2024regulation,
  title = {Regulation of CRISPR-Cas9 editing \& repair in human cells},
  author = {Doudna, Jennifer A and Charpentier, Emmanuelle and {Genome Editing Consortium}},
  journal = {Nature},
  year = {2024},
  volume = {625},
  number = {7994},
  pages = {312--320},
  doi = {10.1038/s41586-024-00001-x},
  pmid = {38123456},
  url = {https://pubmed.ncbi.nlm.nih.gov/38123456/},
}
```

## Python API

```python
from pubmed_cite import PubMedClient, format_collection

client = PubMedClient()
articles = client.search("Hodgkin-Huxley action potential", review_only=True, since="2020", limit=5)

print(format_collection(articles, "harvard"))
print(format_collection(articles, "bibtex"))
```

## MCP Server Integration

Expose verified PubMed tools (`search_pubmed`, `fetch_pubmed_citations`, `cite_by_doi`) to Claude Desktop, Cursor, or any MCP-compatible assistant:

```json
{
  "mcpServers": {
    "pubmed-cite": {
      "command": "pubmed-cite-mcp"
    }
  }
}
```

## Testing

All tests run offline against realistic PubMed XML fixtures (inline HTML stripping, collective authors, `ELocationID` fallback, APA 7th 21+ author ellipsis, BibTeX escaping & unique citekeys, CLI export, and JSON-RPC MCP tool calls):

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## License

[MIT](./LICENSE)
