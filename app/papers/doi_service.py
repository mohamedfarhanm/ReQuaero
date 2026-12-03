"""Crossref metadata lookup. Contract: fetch_doi_metadata(doi) -> dict | None (never raises)."""
import logging
from datetime import date
from urllib.parse import quote

import requests
from flask import current_app, has_app_context

from app.utils import normalize_doi

log = logging.getLogger(__name__)

CROSSREF_URL = "https://api.crossref.org/works/"
TYPE_MAP = {
    "journal-article": "Journal Article",
    "proceedings-article": "Conference Paper",
    "book-chapter": "Book Chapter",
    "book": "Book",
}


def _parse_date(message):
    """Crossref gives {"date-parts": [[2024, 5]]}; month/day may be missing."""
    for key in ("published-print", "published-online", "issued", "created"):
        entry = message.get(key)
        if not isinstance(entry, dict):
            continue
        parts = entry.get("date-parts")
        if not isinstance(parts, list) or not parts or not isinstance(parts[0], list):
            continue
        if not parts[0] or not parts[0][0]:
            continue
        year, month, day = (parts[0] + [None, None])[:3]
        try:
            return date(int(year), int(month or 1), int(day or 1))
        except (TypeError, ValueError, OverflowError):
            continue
    return None


def _first_text(value):
    if isinstance(value, list) and value and isinstance(value[0], str):
        return value[0]
    return ""


def fetch_doi_metadata(doi):
    """Return {"title", "publication_date" (date|None), "venue", "publication_type"} or None."""
    if not isinstance(doi, str) or not has_app_context():
        return None
    doi = normalize_doi(doi)
    if not doi:
        return None
    headers = {"User-Agent": f"ReQuaero/1.0 (mailto:{current_app.config['UNPAYWALL_EMAIL']})"}
    try:
        response = requests.get(CROSSREF_URL + quote(doi, safe="/"), headers=headers,
                                timeout=current_app.config["HTTP_TIMEOUT"])
    except requests.RequestException as exc:
        log.warning("Crossref request failed for %s: %s", doi, exc)
        return None
    if response.status_code != 200:
        return None
    try:
        message = response.json()["message"]
    except (ValueError, KeyError, TypeError):
        return None
    if not isinstance(message, dict):
        return None
    work_type = message.get("type")
    return {
        "title": _first_text(message.get("title")),
        "publication_date": _parse_date(message),
        "venue": _first_text(message.get("container-title")),
        "publication_type": TYPE_MAP.get(work_type, "Other") if isinstance(work_type, str) else "Other",
    }
