# 07. Member 3: Filters, CSV Export and PDF Download

**Your branch:** `feature/discovery`.

**Files you own (edit only these):**

```
app/filters/services.py  app/filters/routes.py
app/reports/services.py  app/reports/routes.py
app/templates/filter.html
tests/test_filters.py    tests/test_reports.py    tests/test_integration.py
(at the end of app/static/css/style.css:  /* filter */ block)
```

**Do not touch:** models, `utils.py`, `base.html`, `config.py`, `app/__init__.py`, other members' folders.

## 0. Before you start

```bash
git switch main && git pull
git switch -c feature/discovery
pytest -v
```

You do not need the other modules to be finished. Create test data with `make_author()` and `make_paper()` from `tests/factories.py`. The template links such as `url_for('papers.view_paper', ...)` already resolve because the foundation contains a stub for every endpoint.

## 1. What you are building

| Piece | Behaviour |
|---|---|
| `/filter` | Stat cards, filter form, results table, Export CSV button |
| `query_papers()` | One function used by both the page and the CSV so they always agree |
| `/reports/export` | CSV of exactly the filtered papers |
| `/papers/<id>/download` | Finds a free PDF through Unpaywall and sends it. Otherwise a friendly message |

## 2. Step 1: filter logic (`filters/services.py`)

Rules implemented:

- Every filter is optional; all given filters are combined with AND.
- **Faculty** = the author's department. `Paper.authors.any(Author.department == x)` is an `EXISTS` test, so a paper with two authors from the same department appears **once** (a plain join would show it twice).
- Dates are inclusive. An invalid date string is ignored instead of crashing.
- Search matches title, DOI, or any author name, case-insensitively.
- Newest first (`publication_date` descending, then `paper_id` descending).
- `get_departments()` feeds the dropdown; `get_stats()` feeds the three cards.

**`app/filters/services.py`**

```python
"""Paper search/filter logic. Used by BOTH /filter and /reports/export so the two always match."""
from datetime import date

from app.extensions import db
from app.models import Author, Paper


def parse_date(value):
    """'2025-01-31' -> date; anything invalid or empty -> None (ignored, never a crash)."""
    try:
        return date.fromisoformat((value or "").strip())
    except ValueError:
        return None


def filters_from_args(args):
    """Turn request.args into the keyword arguments of query_papers()."""
    return {
        "search": (args.get("q") or "").strip() or None,
        "department": (args.get("department") or "").strip() or None,
        "date_from": parse_date(args.get("date_from")),
        "date_to": parse_date(args.get("date_to")),
        "publication_type": (args.get("type") or "").strip() or None,
    }


def query_papers(search=None, department=None, date_from=None, date_to=None, publication_type=None):
    """All filters are optional and combined with AND. Newest papers first."""
    query = Paper.query
    if department:
        # .any() = EXISTS subquery: a paper with two authors from one department appears once
        query = query.filter(Paper.authors.any(Author.department == department))
    if date_from:
        query = query.filter(Paper.publication_date >= date_from)
    if date_to:
        query = query.filter(Paper.publication_date <= date_to)
    if publication_type:
        query = query.filter(Paper.publication_type == publication_type)
    if search:
        like = f"%{search}%"
        query = query.filter(db.or_(Paper.title.ilike(like), Paper.doi.ilike(like),
                                    Paper.authors.any(Author.name.ilike(like))))
    return query.order_by(Paper.publication_date.desc(), Paper.paper_id.desc()).all()


def get_departments():
    rows = db.session.query(Author.department).distinct().order_by(Author.department).all()
    return [r[0] for r in rows]


def get_stats():
    return {
        "papers": Paper.query.count(),
        "authors": Author.query.count(),
        "departments": len(get_departments()),
    }
```

## 3. Step 2: the filter page

**`app/filters/routes.py`**

```python
"""OWNER: Member 3 (Discovery). Route: /filter (homepage)"""
from flask import render_template, request

from app.models import PUBLICATION_TYPES

from . import bp
from .services import filters_from_args, get_departments, get_stats, query_papers


@bp.get("/filter")
def filter_page():
    papers = query_papers(**filters_from_args(request.args))
    return render_template(
        "filter.html", papers=papers, stats=get_stats(), departments=get_departments(),
        publication_types=PUBLICATION_TYPES, selected=request.args,
    )
```

**`app/templates/filter.html`**

```html
{% extends "base.html" %}
{% block title %}Publications{% endblock %}
{% block content %}
<h1>Publications</h1>

<div class="stats">
  <div class="stat"><span>{{ stats.papers }}</span>Total publications</div>
  <div class="stat"><span>{{ stats.authors }}</span>Total authors</div>
  <div class="stat"><span>{{ stats.departments }}</span>Departments</div>
</div>

<form method="get" action="{{ url_for('filters.filter_page') }}" class="card filters">
  <div><label for="q">Search</label>
    <input id="q" name="q" type="text" placeholder="Title, DOI or author" value="{{ selected.get('q', '') }}"></div>
  <div><label for="department">Faculty / Department</label>
    <select id="department" name="department">
      <option value="">All</option>
      {% for d in departments %}<option value="{{ d }}" {% if selected.get('department') == d %}selected{% endif %}>{{ d }}</option>{% endfor %}
    </select></div>
  <div><label for="date_from">From date</label>
    <input id="date_from" name="date_from" type="date" value="{{ selected.get('date_from', '') }}"></div>
  <div><label for="date_to">To date</label>
    <input id="date_to" name="date_to" type="date" value="{{ selected.get('date_to', '') }}"></div>
  <div><label for="type">Publication type</label>
    <select id="type" name="type">
      <option value="">All</option>
      {% for t in publication_types %}<option value="{{ t }}" {% if selected.get('type') == t %}selected{% endif %}>{{ t }}</option>{% endfor %}
    </select></div>
  <div class="filter-actions">
    <button class="btn" type="submit">Apply Filters</button>
    <a class="btn secondary" href="{{ url_for('filters.filter_page') }}">Reset</a>
    <a class="btn secondary" href="{{ url_for('reports.export_csv', **selected.to_dict()) }}">Export CSV</a>
  </div>
</form>

<div class="card">
  <table>
    <thead><tr><th>Title</th><th>Authors</th><th>Department(s)</th><th>Date</th><th>Venue</th><th>Type</th><th>DOI</th><th></th></tr></thead>
    <tbody>
    {% for p in papers %}
      <tr>
        <td><a href="{{ url_for('papers.view_paper', paper_id=p.paper_id) }}">{{ p.title }}</a></td>
        <td>{% for a in p.authors %}<a href="{{ url_for('authors.view_author', author_id=a.author_id) }}">{{ a.name }}</a>{% if not loop.last %}, {% endif %}{% endfor %}</td>
        <td>{{ p.authors | map(attribute='department') | unique | join(', ') }}</td>
        <td>{{ p.publication_date }}</td>
        <td>{{ p.venue }}</td>
        <td>{{ p.publication_type }}</td>
        <td>{% if p.doi %}<a href="https://doi.org/{{ p.doi }}" target="_blank" rel="noopener">{{ p.doi }}</a>{% endif %}</td>
        <td>{% if p.doi %}<a href="{{ url_for('reports.download_pdf', paper_id=p.paper_id) }}">PDF</a>{% endif %}</td>
      </tr>
    {% else %}
      <tr><td colspan="8" class="muted">No publications match your filters.</td></tr>
    {% endfor %}
    </tbody>
  </table>
</div>
{% endblock %}
```

Notes on the template:
- `selected` is `request.args`, so the form keeps its values after Apply.
- The Export button passes the same parameters: `url_for('reports.export_csv', **selected.to_dict())`.
- Department(s) column: `p.authors | map(attribute='department') | unique | join(', ')`.

Append to the **end** of `app/static/css/style.css`:

```css
/* filter */
.stats { display: flex; gap: 16px; margin-bottom: 20px; flex-wrap: wrap; }
.stat { flex: 1; min-width: 160px; background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 16px; color: var(--muted); }
.stat span { display: block; font-size: 1.8rem; font-weight: 700; color: var(--ink); }
.filters { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 0 16px; align-items: end; }
.filter-actions { display: flex; gap: 8px; padding-top: 14px; flex-wrap: wrap; }
```

## 4. Step 3: Unpaywall and safe download (`reports/services.py`)

How Unpaywall works: `GET https://api.unpaywall.org/v2/<doi>?email=<your email>` returns JSON with `is_oa` (true/false) and `best_oa_location.url_for_pdf` (a direct PDF link, may be `null`), plus a list `oa_locations`.

A DOI landing page is not a PDF, so the workflow is:

```
Download clicked -> paper has DOI? -> Unpaywall says open access? -> PDF URL present?
   -> URL allowed (https, not private network)? -> download with timeout and size limit
   -> bytes start with %PDF? -> send file
Any "no" -> flash "No freely accessible PDF found..." and go back to the paper page.
```

Safety rules in the code: https only; no `localhost` or private IP addresses (basic SSRF protection); every redirect hop is checked; a 25 MB size limit; a 10 s timeout; the content must really start with `%PDF`. The code never tries to get past a paywall or a login.

**`app/reports/services.py`**

```python
"""Open-access PDF discovery (Unpaywall) and safe download. Only free, legal PDFs. No paywall bypass."""
import ipaddress
import logging
from urllib.parse import urlparse

import requests
from flask import current_app

from app.utils import normalize_doi

log = logging.getLogger(__name__)

UNPAYWALL_URL = "https://api.unpaywall.org/v2/"


class PdfDownloadError(Exception):
    """Raised when a candidate PDF URL cannot be safely downloaded."""


def find_open_access_pdf(doi):
    """Return a direct PDF URL from Unpaywall, or None (never raises)."""
    doi = normalize_doi(doi)
    if not doi:
        return None
    try:
        response = requests.get(UNPAYWALL_URL + doi,
                                params={"email": current_app.config["UNPAYWALL_EMAIL"]},
                                timeout=current_app.config["HTTP_TIMEOUT"])
    except requests.RequestException as exc:
        log.warning("Unpaywall request failed for %s: %s", doi, exc)
        return None
    if response.status_code != 200:
        return None
    try:
        data = response.json()
    except ValueError:
        return None
    if not data.get("is_oa"):
        return None
    locations = [data.get("best_oa_location")] + list(data.get("oa_locations") or [])
    for location in locations:
        url = (location or {}).get("url_for_pdf")
        if url:
            return url
    return None


def is_allowed_url(url):
    """https only, and never localhost / private-network IP literals (basic SSRF guard)."""
    parsed = urlparse(url or "")
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    if host == "localhost" or host.endswith(".local"):
        return False
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return True          # a normal domain name
    return not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved)


def download_pdf_bytes(url):
    """Download and return PDF bytes, or raise PdfDownloadError."""
    max_bytes = current_app.config["MAX_PDF_BYTES"]
    if not is_allowed_url(url):
        raise PdfDownloadError("URL not allowed")
    try:
        with requests.get(url, stream=True, timeout=current_app.config["HTTP_TIMEOUT"],
                          headers={"User-Agent": "ReQuaero/1.0"}) as response:
            if response.status_code != 200:
                raise PdfDownloadError(f"HTTP {response.status_code}")
            for hop in [*response.history, response]:       # every redirect must also be allowed
                if not is_allowed_url(hop.url):
                    raise PdfDownloadError("Redirected to a disallowed URL")
            chunks, size = [], 0
            for chunk in response.iter_content(chunk_size=64 * 1024):
                size += len(chunk)
                if size > max_bytes:
                    raise PdfDownloadError("File too large")
                chunks.append(chunk)
    except requests.RequestException as exc:
        raise PdfDownloadError(str(exc))
    data = b"".join(chunks)
    if not data.startswith(b"%PDF"):
        raise PdfDownloadError("Not a PDF")
    return data
```

## 5. Step 4: CSV export and the download route

CSV columns, in this order: `Paper ID, Title, DOI, Publication Date, Venue, Publication Type, Authors, Departments`. Authors and departments are joined with `; `. A cell starting with `=`, `+`, `-` or `@` gets a leading apostrophe so Excel cannot run it as a formula (CSV injection).

**`app/reports/routes.py`**

```python
"""OWNER: Member 3. Routes: /reports/export (filtered CSV), /papers/<id>/download (OA PDF)"""
import csv
import io
import re

from flask import Response, flash, redirect, request, url_for

from app.extensions import db
from app.filters.services import filters_from_args, query_papers
from app.models import Paper

from . import bp
from .services import PdfDownloadError, download_pdf_bytes, find_open_access_pdf

CSV_HEADERS = ["Paper ID", "Title", "DOI", "Publication Date", "Venue",
               "Publication Type", "Authors", "Departments"]


def _safe_cell(value):
    """Stop spreadsheet formula injection: a cell starting with = + - @ gets a leading apostrophe."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


@bp.get("/reports/export")
def export_csv():
    papers = query_papers(**filters_from_args(request.args))   # same filters as /filter
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_HEADERS)
    for p in papers:
        writer.writerow([_safe_cell(v) for v in (
            p.paper_id, p.title, p.doi or "", p.publication_date.isoformat(), p.venue,
            p.publication_type, "; ".join(a.name for a in p.authors),
            "; ".join(sorted({a.department for a in p.authors})),
        )])
    return Response(buffer.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=requaero_papers.csv"})


@bp.get("/papers/<int:paper_id>/download")
def download_pdf(paper_id):
    paper = db.get_or_404(Paper, paper_id)
    back = redirect(url_for("papers.view_paper", paper_id=paper.paper_id))
    if not paper.doi:
        flash("This paper has no DOI, so no PDF can be looked up.", "error")
        return back
    url = find_open_access_pdf(paper.doi)
    if not url:
        flash("No freely accessible PDF found. Use the DOI link to view the publication.", "error")
        return back
    try:
        data = download_pdf_bytes(url)
    except PdfDownloadError:
        flash("No freely accessible PDF found. Use the DOI link to view the publication.", "error")
        return back
    filename = re.sub(r"[^A-Za-z0-9._-]+", "_", paper.doi) + ".pdf"
    return Response(data, mimetype="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
```

## 6. Step 5: tests

Create test data with the factories, and fake Unpaywall and the PDF host with `responses`.

**`tests/test_filters.py`**

```python
from datetime import date

from app.filters.services import (filters_from_args, get_departments, get_stats, parse_date,
                                  query_papers)
from tests.factories import make_author, make_paper


def seed():
    cs1 = make_author(name="Ada", department="Computer Science")
    cs2 = make_author(name="Alan", department="Computer Science")
    ee = make_author(name="Nikola", department="Electrical")
    make_paper(authors=[cs1, cs2], title="Neural Nets", doi="10.1000/nn", publication_date=date(2024, 6, 1),
               publication_type="Journal Article")                      # two CS authors, one paper
    make_paper(authors=[ee], title="Power Grids", publication_date=date(2023, 1, 15),
               publication_type="Conference Paper")
    make_paper(authors=[cs1, ee], title="Hybrid Systems", publication_date=date(2025, 3, 9),
               publication_type="Journal Article")


def titles(**kw):
    return [p.title for p in query_papers(**kw)]


def test_no_filters_newest_first(app):
    with app.app_context():
        seed()
        assert titles() == ["Hybrid Systems", "Neural Nets", "Power Grids"]


def test_department_filter_no_duplicates(app):
    with app.app_context():
        seed()
        assert titles(department="Computer Science") == ["Hybrid Systems", "Neural Nets"]
        assert titles(department="Electrical") == ["Hybrid Systems", "Power Grids"]


def test_date_range_inclusive(app):
    with app.app_context():
        seed()
        assert titles(date_from=date(2024, 6, 1)) == ["Hybrid Systems", "Neural Nets"]
        assert titles(date_to=date(2023, 1, 15)) == ["Power Grids"]
        assert titles(date_from=date(2024, 1, 1), date_to=date(2024, 12, 31)) == ["Neural Nets"]


def test_type_filter_and_combination(app):
    with app.app_context():
        seed()
        assert titles(publication_type="Conference Paper") == ["Power Grids"]
        assert titles(department="Computer Science", publication_type="Journal Article",
                      date_from=date(2025, 1, 1)) == ["Hybrid Systems"]
        assert titles(department="Electrical", publication_type="Book") == []


def test_search_title_doi_author(app):
    with app.app_context():
        seed()
        assert titles(search="neural") == ["Neural Nets"]
        assert titles(search="10.1000/NN") == ["Neural Nets"]
        assert titles(search="nikola") == ["Hybrid Systems", "Power Grids"]


def test_helpers(app):
    with app.app_context():
        seed()
        assert get_departments() == ["Computer Science", "Electrical"]
        assert get_stats() == {"papers": 3, "authors": 3, "departments": 2}
    assert parse_date("nonsense") is None and parse_date("") is None and parse_date(None) is None
    assert parse_date("2025-02-03") == date(2025, 2, 3)
    args = {"q": " x ", "department": "", "date_from": "bad", "type": "Book"}
    assert filters_from_args(args) == {"search": "x", "department": None, "date_from": None,
                                       "date_to": None, "publication_type": "Book"}


def test_page_filters_and_keeps_values(client, app):
    with app.app_context():
        seed()
    page = client.get("/filter?department=Electrical&type=Conference+Paper")
    assert page.status_code == 200 and b"Power Grids" in page.data and b"Neural Nets" not in page.data
    assert b'<option value="Electrical" selected>' in page.data


def test_page_empty_state_and_bad_date(client, app):
    with app.app_context():
        seed()
    assert b"No publications match your filters." in client.get("/filter?q=zzzz").data
    assert client.get("/filter?date_from=not-a-date").status_code == 200
```

**`tests/test_reports.py`**

```python
import csv
import io
from datetime import date

import requests
import responses

from app.reports.services import find_open_access_pdf, is_allowed_url
from tests.factories import make_author, make_paper

UNPAYWALL = "https://api.unpaywall.org/v2/10.1000/oa"
PDF_URL = "https://repo.example.org/paper.pdf"


def rows(resp):
    return list(csv.reader(io.StringIO(resp.get_data(as_text=True))))


def test_csv_headers_rows_and_filters(client, app):
    with app.app_context():
        cs = make_author(name="Ada", department="Computer Science")
        ee = make_author(name="Nikola", department="Electrical")
        make_paper(authors=[cs, ee], title="Both", publication_date=date(2025, 1, 2), doi="10.1000/b")
        make_paper(authors=[ee], title="Only EE", publication_date=date(2020, 1, 1),
                   publication_type="Conference Paper")
    resp = client.get("/reports/export")
    assert resp.mimetype == "text/csv" and "attachment" in resp.headers["Content-Disposition"]
    data = rows(resp)
    assert data[0] == ["Paper ID", "Title", "DOI", "Publication Date", "Venue", "Publication Type",
                       "Authors", "Departments"]
    assert len(data) == 3
    both = next(r for r in data if r[1] == "Both")
    assert both[6] == "Ada; Nikola" and both[7] == "Computer Science; Electrical"
    filtered = rows(client.get("/reports/export?type=Conference+Paper"))
    assert [r[1] for r in filtered[1:]] == ["Only EE"]          # same filters as the page


def test_csv_blocks_formula_injection(client, app):
    with app.app_context():
        make_paper(authors=[make_author()], title="=HYPERLINK(\"http://evil\")")
    assert rows(client.get("/reports/export"))[1][1].startswith("'=")


@responses.activate
def test_find_pdf_best_location(app):
    responses.add(responses.GET, UNPAYWALL, json={"is_oa": True,
                  "best_oa_location": {"url_for_pdf": PDF_URL}})
    with app.app_context():
        assert find_open_access_pdf("10.1000/oa") == PDF_URL
    assert "email=" in responses.calls[0].request.url


@responses.activate
def test_find_pdf_falls_back_to_other_locations(app):
    responses.add(responses.GET, UNPAYWALL, json={"is_oa": True, "best_oa_location": {"url_for_pdf": None},
                  "oa_locations": [{"url_for_pdf": None}, {"url_for_pdf": PDF_URL}]})
    with app.app_context():
        assert find_open_access_pdf("10.1000/oa") == PDF_URL


@responses.activate
def test_find_pdf_none_cases(app):
    responses.add(responses.GET, UNPAYWALL, json={"is_oa": False})
    with app.app_context():
        assert find_open_access_pdf("10.1000/oa") is None
    responses.replace(responses.GET, UNPAYWALL, json={"is_oa": True, "best_oa_location": {"url_for_pdf": None}})
    with app.app_context():
        assert find_open_access_pdf("10.1000/oa") is None
    responses.replace(responses.GET, UNPAYWALL, body=requests.Timeout())
    with app.app_context():
        assert find_open_access_pdf("10.1000/oa") is None
        assert find_open_access_pdf("junk") is None


def test_url_guard():
    assert is_allowed_url("https://example.org/a.pdf")
    for bad in ["http://example.org/a.pdf", "https://localhost/a", "https://127.0.0.1/a",
                "https://10.0.0.5/a", "https://192.168.1.1/a", "ftp://x.org/a", "", None]:
        assert not is_allowed_url(bad)


def seed_paper(app, doi="10.1000/oa"):
    with app.app_context():
        return make_paper(authors=[make_author()], doi=doi).paper_id


@responses.activate
def test_download_returns_pdf(client, app):
    pid = seed_paper(app)
    responses.add(responses.GET, UNPAYWALL, json={"is_oa": True, "best_oa_location": {"url_for_pdf": PDF_URL}})
    responses.add(responses.GET, PDF_URL, body=b"%PDF-1.4 fake", content_type="application/pdf")
    resp = client.get(f"/papers/{pid}/download")
    assert resp.status_code == 200 and resp.mimetype == "application/pdf"
    assert resp.data.startswith(b"%PDF") and "10.1000_oa.pdf" in resp.headers["Content-Disposition"]


@responses.activate
def test_download_not_oa_redirects_with_message(client, app):
    pid = seed_paper(app)
    responses.add(responses.GET, UNPAYWALL, json={"is_oa": False})
    resp = client.get(f"/papers/{pid}/download", follow_redirects=True)
    assert b"No freely accessible PDF found" in resp.data


@responses.activate
def test_download_rejects_non_pdf_and_http_errors_and_timeouts(client, app):
    pid = seed_paper(app)
    responses.add(responses.GET, UNPAYWALL, json={"is_oa": True, "best_oa_location": {"url_for_pdf": PDF_URL}})
    responses.add(responses.GET, PDF_URL, body=b"<html>login wall</html>")
    assert b"No freely accessible PDF" in client.get(f"/papers/{pid}/download", follow_redirects=True).data
    responses.replace(responses.GET, PDF_URL, status=403)
    assert b"No freely accessible PDF" in client.get(f"/papers/{pid}/download", follow_redirects=True).data
    responses.replace(responses.GET, PDF_URL, body=requests.Timeout())
    assert b"No freely accessible PDF" in client.get(f"/papers/{pid}/download", follow_redirects=True).data


def test_download_too_large(client, app):
    pid = seed_paper(app)
    app.config["MAX_PDF_BYTES"] = 10
    with responses.RequestsMock() as rsps:
        rsps.add(responses.GET, UNPAYWALL, json={"is_oa": True, "best_oa_location": {"url_for_pdf": PDF_URL}})
        rsps.add(responses.GET, PDF_URL, body=b"%PDF" + b"x" * 100)
        assert b"No freely accessible PDF" in client.get(f"/papers/{pid}/download", follow_redirects=True).data


def test_download_without_doi_and_missing_paper(client, app):
    pid = seed_paper(app, doi=None)
    assert b"no DOI" in client.get(f"/papers/{pid}/download", follow_redirects=True).data
    assert client.get("/papers/9999/download").status_code == 404
```

```bash
pytest tests/test_filters.py tests/test_reports.py -v
pytest -v
```

## 7. Step 6: manual check in the browser

1. Create two authors in different departments and three papers (through the forms once the other modules are merged).
2. `/filter`: select a department, Apply. Only those papers remain, the dropdown keeps its value.
3. Add a date range and a type: results shrink. Reset restores everything.
4. Click **Export CSV** with filters applied. Open the file: only the filtered rows.
5. Open a paper whose DOI is open access, for example `10.1038/s41586-020-2649-2`, and click **Download PDF**. A PDF downloads. (Check availability first; free access can change.)
6. Try a paper with a paywalled DOI: you see the friendly message, not an error page.

## 8. Step 7 (last): the integration test

After the three feature branches are merged, add `tests/test_integration.py` ([doc 08](08_TESTING.md)). It walks through the whole user journey and proves the modules fit together.

## 9. Checklist before the PR

- [ ] `pytest -v` fully green; no test calls the real internet
- [ ] Only files from the ownership list changed
- [ ] Page and CSV use the same `query_papers`
- [ ] No filter crashes on bad input
- [ ] PDF download never raises a 500 for a network or content problem
- [ ] Commits named `discovery: ...`; PR description says "needs review from Member 2"

## 10. Common mistakes

| Mistake | Effect | Fix |
|---|---|---|
| Joining `papers` to `authors` and filtering by department | duplicate rows | use `.any()` |
| Hiding rows with JavaScript | export does not match the screen | filter in the database query |
| Writing the CSV without escaping | broken columns | use the `csv` module |
| Passing `request.args` straight into `query_papers` | wrong types (strings, not dates) | `filters_from_args()` |
| Trusting the download URL | SSRF, huge files, HTML saved as PDF | `is_allowed_url`, size limit, `%PDF` check |
| Using the real Unpaywall in tests | slow, flaky tests | `responses` |
