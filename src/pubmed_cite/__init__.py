"""Zero-dependency PubMed search and multi-format citation exporter."""

from .client import PubMedClient, PubMedError
from .formatters import SUPPORTED_FORMATS, format_article, format_collection
from .models import Article, Author
from .parser import parse_pubmed_xml

__all__ = [
    "Article",
    "Author",
    "PubMedClient",
    "PubMedError",
    "SUPPORTED_FORMATS",
    "format_article",
    "format_collection",
    "parse_pubmed_xml",
]

__version__ = "0.1.0"
