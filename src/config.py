from pathlib import Path

# Project root (two levels up from this file: src/ -> project root)
ROOT = Path(__file__).resolve().parent.parent

# Data folders under project root
DATA = ROOT / 'data'
RAW_META = DATA / 'raw_meta'
META_BASE = DATA / 'meta'
RAW_PDFS = DATA / 'raw_pdfs'
ARTICLES = DATA / 'articles'
EMBEDDINGS = DATA / 'embeddings'
FAISS = DATA / 'faiss_index'
GRAPH = DATA / 'graph.json'

# Resources inside src (user-provided CSVs, etc.)
RESOURCES = ROOT / 'src' / 'resources'

DEFAULT_WORKERS = 4

# Default CSV inside resources
DEFAULT_CSV = RESOURCES / 'SB_publication_PMC.csv'
