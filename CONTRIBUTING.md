# Contributing

Contributions are welcome!

## Development Setup

```bash
git clone https://github.com/lucashaolinyu-sketch/pubmed-cite.git
cd pubmed-cite
python -m pip install -e .
```

## Running Tests

No third-party dependencies are required to run the test suite:

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Good First Issues

- Add CSL-JSON / EndNote XML output format
- Add optional `--clipboard` copy support across macOS/Linux/Windows
- Support PMC full-text XML retrieval links
- Expand journal abbreviation and author-name edge-case tests
