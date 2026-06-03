"""Load koi ANT perspective data verbatim from the sibling ant-rdf repo.

The ant-rdf ontology and koi analysis data are treated as immutable givens: this
module only reads and concatenates them; it never edits the source files.
"""
from pathlib import Path

ANT_RDF_ROOT = Path("/Users/z/Documents/GitHub/ant-rdf")
KOI = ANT_RDF_ROOT / "instances" / "cases" / "koi" / "perspectives"
SHARED_PRACTICES = ANT_RDF_ROOT / "instances" / "shared" / "practices.ttl"

# Files that make up one perspective (loaded as-is; never edited).
PERSPECTIVE_FILES = [
    "_perspective.ttl", "actants.ttl", "characterizations.ttl",
    "networks.ttl", "translations.ttl", "moments.ttl",
]


def load_perspective_turtle(slug: str) -> str:
    """Concatenate a perspective's TTL files + shared practices into one Turtle string."""
    parts = []
    pdir = KOI / slug
    for fname in PERSPECTIVE_FILES:
        fp = pdir / fname
        if fp.exists():
            parts.append(fp.read_text())
    if SHARED_PRACTICES.exists():
        parts.append(SHARED_PRACTICES.read_text())
    return "\n".join(parts)
