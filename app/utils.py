"""Small helpers shared by ALL modules. Changes here need team agreement."""
import re
from urllib.parse import urlparse

_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")


def normalize_doi(raw):
    """Return a canonical lowercase DOI like '10.1038/xyz', or None if invalid/empty.

    Accepts 'https://doi.org/10.x/y', 'http://dx.doi.org/10.x/y', 'doi:10.x/y', or bare DOI.
    """
    if not raw:
        return None
    doi = raw.strip()
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", doi, flags=re.I)
    doi = doi.strip().lower()
    return doi if _DOI_RE.match(doi) else None


def is_safe_next(target):
    """Open-redirect guard: only allow relative in-app paths such as '/papers/new'."""
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith("/") and not target.startswith("//")
