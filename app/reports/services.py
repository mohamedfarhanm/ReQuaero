"""Find and safely download legally open-access PDFs through Unpaywall."""
import ipaddress
import logging
from urllib.parse import urljoin, urlparse

import requests
from flask import current_app

from app.utils import normalize_doi

log = logging.getLogger(__name__)
UNPAYWALL_URL = "https://api.unpaywall.org/v2/"


class PdfDownloadError(Exception):
    """A candidate PDF could not be safely downloaded."""


def find_open_access_pdf(doi):
    """Return an open-access PDF URL, or None when discovery fails."""
    doi = normalize_doi(doi)
    if not doi:
        return None
    try:
        response = requests.get(
            UNPAYWALL_URL + doi,
            params={"email": current_app.config["UNPAYWALL_EMAIL"]},
            timeout=current_app.config["HTTP_TIMEOUT"],
        )
        if response.status_code != 200:
            return None
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        log.warning("Unpaywall lookup failed for %s: %s", doi, exc)
        return None

    if not isinstance(data, dict) or not data.get("is_oa"):
        return None
    locations = [data.get("best_oa_location"), *(data.get("oa_locations") or [])]
    for location in locations:
        if isinstance(location, dict) and location.get("url_for_pdf"):
            return location["url_for_pdf"]
    return None


def is_allowed_url(url):
    """Allow HTTPS public hosts only; reject local and private IP addresses."""
    try:
        parsed = urlparse(url or "")
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            return False
        host = parsed.hostname.lower().rstrip(".")
        if host == "localhost" or host.endswith((".localhost", ".local")):
            return False
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            return True
        return ip.is_global
    except (TypeError, ValueError):
        return False


def download_pdf_bytes(url):
    """Download a PDF while validating each redirect and enforcing a size limit."""
    max_bytes = current_app.config["MAX_PDF_BYTES"]
    timeout = current_app.config["HTTP_TIMEOUT"]
    current_url = url
    session = requests.Session()
    try:
        # Validate a redirect target before making a request to it.
        for _ in range(6):
            if not is_allowed_url(current_url):
                raise PdfDownloadError("URL not allowed")
            with session.get(
                current_url, stream=True, timeout=timeout,
                headers={"User-Agent": "ReQuaero/1.0"}, allow_redirects=False,
            ) as response:
                if response.is_redirect or response.is_permanent_redirect:
                    target = response.headers.get("Location")
                    if not target:
                        raise PdfDownloadError("Redirect without a location")
                    current_url = urljoin(current_url, target)
                    continue
                if response.status_code != 200:
                    raise PdfDownloadError(f"HTTP {response.status_code}")
                chunks, size = [], 0
                for chunk in response.iter_content(chunk_size=64 * 1024):
                    if not chunk:
                        continue
                    size += len(chunk)
                    if size > max_bytes:
                        raise PdfDownloadError("File too large")
                    chunks.append(chunk)
                data = b"".join(chunks)
                if not data.startswith(b"%PDF"):
                    raise PdfDownloadError("Not a PDF")
                return data
        raise PdfDownloadError("Too many redirects")
    except requests.RequestException as exc:
        raise PdfDownloadError(str(exc)) from exc
    finally:
        session.close()
