# 06. Member 2: Papers and DOI Metadata

**Your branch:** `feature/papers`.

**Files you own (edit only these):**

```
app/papers/doi_service.py   app/papers/services.py   app/papers/routes.py
app/templates/new_paper.html  app/templates/paper_edit.html
app/templates/paper_view.html app/templates/_paper_form.html
tests/test_doi.py   tests/test_papers.py
(at the end of app/static/css/style.css:  /* papers */ block)
```

**Do not touch:** models, `utils.py`, `base.html`, `config.py`, `app/__init__.py`, other members' folders.

## 0. Before you start

```bash
git switch main && git pull
git switch -c feature/papers
pytest -v
```

Your pages need authors to exist. Load sample data once with `python scripts/seed_demo.py` (it uses the models directly, so it works with only the foundation merged), or use `make_author()` from `tests/factories.py` inside tests.

## 1. What you are building

| Page / function | Behaviour |
|---|---|
| `fetch_doi_metadata(doi)` | Asks Crossref for title, date, venue, type. Returns a dict or `None` |
| `/papers/new` | One form with three buttons: **Fetch details from DOI**, **+ Create New Author**, **Save Paper** |
| `/papers/<id>` | Paper details, authors (linked), DOI link, Download PDF button, Edit, Delete |
| `/papers/<id>/edit`, `/papers/<id>/delete` | Edit and delete with confirmation |
| `POST /papers/metadata` | JSON version of the Crossref lookup (optional use) |

## 2. Step 1: Crossref client (`doi_service.py`)

How Crossref works: `GET https://api.crossref.org/works/<doi>` returns JSON `{"message": {...}}`. Fields used:

| Crossref field | Our field | Notes |
|---|---|---|
| `title[0]` | title | list; may be empty |
| `published-print`, else `published-online`, else `issued`, else `created` → `date-parts[0]` | publication_date | `[2024]`, `[2024, 5]` or `[2024, 5, 17]`; missing month/day become 1 |
| `container-title[0]` | venue | journal or conference name |
| `type` | publication_type | `journal-article`→Journal Article, `proceedings-article`→Conference Paper, `book-chapter`→Book Chapter, `book`→Book, anything else→Other |

The function **never raises**: network error, timeout, 404, bad JSON all return `None`. Crossref asks clients to identify themselves, so the `User-Agent` contains the project email.

**`app/papers/doi_service.py`**

```python
"""Crossref metadata lookup. Contract: fetch_doi_metadata(doi) -> dict | None (never raises)."""
import logging
from datetime import date
from urllib.parse import quote

import requests
from flask import current_app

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
        parts = (message.get(key) or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            year, month, day = (list(parts[0]) + [None, None])[:3]
            try:
                return date(int(year), int(month or 1), int(day or 1))
            except (TypeError, ValueError):
                continue
    return None


def fetch_doi_metadata(doi):
    """Return {"title", "publication_date" (date|None), "venue", "publication_type"} or None."""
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
    except (ValueError, KeyError):
        return None
    return {
        "title": (message.get("title") or [""])[0],
        "publication_date": _parse_date(message),
        "venue": (message.get("container-title") or [""])[0],
        "publication_type": TYPE_MAP.get(message.get("type"), "Other"),
    }
```

## 3. Step 2: service layer (`services.py`)

Rules implemented:

- Required: title (max 500), venue (max 255), publication date (ISO), publication type (in `PUBLICATION_TYPES`), at least one author that exists.
- DOI optional. If given it is normalized; an invalid DOI is an error; a DOI already used by **another** paper raises `DuplicateDOIError`.
- Authors are stored in the order they were selected (`author_order`). Duplicate ids in the selection are ignored.
- The paper and its author links are committed in **one transaction**; on failure `rollback()`.
- Editing excludes the paper itself from the duplicate-DOI check.

**`app/papers/services.py`**

```python
"""Business logic for papers. No Flask request/response objects in here."""
from datetime import date

from sqlalchemy import and_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import PUBLICATION_TYPES, Author, Paper, paper_authors
from app.utils import normalize_doi


class ValidationError(ValueError):
    def __init__(self, errors):
        self.errors = errors
        super().__init__("; ".join(errors.values()))


class DuplicateDOIError(ValidationError):
    pass


def find_paper_by_doi(doi):
    doi = normalize_doi(doi)
    return Paper.query.filter_by(doi=doi).first() if doi else None


def _prepare(data, author_ids, exclude_id=None):
    """Validate raw form strings. Returns (fields dict ready for Paper, ordered list[Author])."""
    errors, duplicate = {}, False
    title = (data.get("title") or "").strip()
    venue = (data.get("venue") or "").strip()
    ptype = (data.get("publication_type") or "").strip()
    abstract = (data.get("abstract") or "").strip() or None

    if not title:
        errors["title"] = "Title is required."
    elif len(title) > 500:
        errors["title"] = "Title must be at most 500 characters."
    if not venue:
        errors["venue"] = "Venue is required."
    elif len(venue) > 255:
        errors["venue"] = "Venue must be at most 255 characters."
    if ptype not in PUBLICATION_TYPES:
        errors["publication_type"] = "Choose a publication type."

    pub_date = None
    try:
        pub_date = date.fromisoformat((data.get("publication_date") or "").strip())
    except ValueError:
        errors["publication_date"] = "Enter a valid publication date."

    doi = None
    raw_doi = (data.get("doi") or "").strip()
    if raw_doi:
        doi = normalize_doi(raw_doi)
        if not doi:
            errors["doi"] = "Enter a valid DOI such as 10.1038/s41586-020-2649-2."
        else:
            existing = find_paper_by_doi(doi)
            if existing and existing.paper_id != exclude_id:
                errors["doi"] = "A paper with this DOI already exists."
                duplicate = True

    ids = []
    for raw in author_ids or []:
        try:
            value = int(raw)
        except (TypeError, ValueError):
            continue
        if value not in ids:
            ids.append(value)
    authors = []
    if not ids:
        errors["author_ids"] = "Select at least one author."
    else:
        found = {a.author_id: a for a in Author.query.filter(Author.author_id.in_(ids)).all()}
        if len(found) != len(ids):
            errors["author_ids"] = "One of the selected authors does not exist."
        else:
            authors = [found[i] for i in ids]

    if errors:
        raise (DuplicateDOIError if duplicate and len(errors) == 1 else ValidationError)(errors)
    fields = dict(title=title, doi=doi, publication_date=pub_date, venue=venue,
                  publication_type=ptype, abstract=abstract)
    return fields, authors


def _store_author_order(paper, authors):
    for position, author in enumerate(authors):
        db.session.execute(
            paper_authors.update()
            .where(and_(paper_authors.c.paper_id == paper.paper_id,
                        paper_authors.c.author_id == author.author_id))
            .values(author_order=position)
        )


def _commit_with_order(paper, authors):
    try:
        db.session.flush()                      # makes sure paper_id and link rows exist
        _store_author_order(paper, authors)
        db.session.commit()                     # ONE transaction for paper + authors
    except IntegrityError:
        db.session.rollback()
        raise DuplicateDOIError({"doi": "A paper with this DOI already exists."})
    except SQLAlchemyError:
        db.session.rollback()
        raise
    db.session.expire(paper)                    # reload so paper.authors honours author_order


def create_paper(data, author_ids):
    fields, authors = _prepare(data, author_ids)
    paper = Paper(**fields)
    paper.authors = authors
    db.session.add(paper)
    _commit_with_order(paper, authors)
    return paper


def update_paper(paper, data, author_ids):
    fields, authors = _prepare(data, author_ids, exclude_id=paper.paper_id)
    for key, value in fields.items():
        setattr(paper, key, value)
    paper.authors = authors
    _commit_with_order(paper, authors)
    return paper


def delete_paper(paper):
    db.session.delete(paper)    # link rows are removed automatically
    db.session.commit()
```

## 4. Step 3: routes

The form has three submit buttons with the same field name `action`:

| Button | `action` | What the route does |
|---|---|---|
| Fetch details from DOI | `fetch` | Calls Crossref, overwrites title/venue/type/date in the form values, re-renders. **Nothing is saved** |
| + Create New Author | `new_author` | Saves the current values in `session["paper_draft"]`, redirects to `/authors/new?next=/papers/new` |
| Save Paper | `save` | Calls `create_paper`; on success clears the draft and redirects to the detail page |

On `GET /papers/new` the draft is used **only** when the URL contains `author_id` or `resume` (coming back from the author page); a plain visit clears it. This prevents an old draft from showing up weeks later.

**`app/papers/routes.py`**

```python
"""OWNER: Member 2 (Papers). Routes: /papers/new, /papers/metadata, /papers/<id>, edit, delete"""
from flask import flash, jsonify, redirect, render_template, request, session, url_for

from app.extensions import db
from app.models import PUBLICATION_TYPES, Author, Paper

from . import bp
from .doi_service import fetch_doi_metadata
from . import services
from .services import ValidationError, create_paper, update_paper

DRAFT_KEY = "paper_draft"
FIELDS = ["title", "doi", "publication_date", "venue", "publication_type", "abstract"]


def _empty_values():
    return {**{f: "" for f in FIELDS}, "author_ids": []}


def _values_from_form(form):
    values = {f: form.get(f, "") for f in FIELDS}
    values["author_ids"] = form.getlist("author_ids")
    return values


def _values_from_paper(paper):
    return {
        "title": paper.title, "doi": paper.doi or "",
        "publication_date": paper.publication_date.isoformat(), "venue": paper.venue,
        "publication_type": paper.publication_type, "abstract": paper.abstract or "",
        "author_ids": [str(a.author_id) for a in paper.authors],
    }


def _render_form(template, values, errors, **extra):
    authors = Author.query.order_by(Author.name).all()
    return render_template(template, values=values, errors=errors, authors=authors,
                           publication_types=PUBLICATION_TYPES, **extra)


@bp.route("/new", methods=["GET", "POST"])
def new_paper():
    errors = {}
    if request.method == "POST":
        values = _values_from_form(request.form)
        action = request.form.get("action", "save")

        if action == "new_author":      # keep what was typed, go create the author, come back
            session[DRAFT_KEY] = values
            return redirect(url_for("authors.new_author", next=url_for("papers.new_paper")))

        if action == "fetch":           # prefill from Crossref, do NOT save
            meta = fetch_doi_metadata(values["doi"])
            if meta:
                values["title"] = meta["title"] or values["title"]
                values["venue"] = meta["venue"] or values["venue"]
                values["publication_type"] = meta["publication_type"]
                if meta["publication_date"]:
                    values["publication_date"] = meta["publication_date"].isoformat()
                flash("Details fetched. Please review them before saving.", "success")
            else:
                flash("Could not fetch details for that DOI. Please enter them manually.", "error")
            return _render_form("new_paper.html", values, errors)

        try:
            paper = create_paper(values, values["author_ids"])
        except ValidationError as exc:
            errors = exc.errors
        else:
            session.pop(DRAFT_KEY, None)
            flash("Paper saved.", "success")
            return redirect(url_for("papers.view_paper", paper_id=paper.paper_id))
        return _render_form("new_paper.html", values, errors)

    # GET: only reuse the draft when coming back from the author page
    if "author_id" in request.args or "resume" in request.args:
        values = {**_empty_values(), **(session.get(DRAFT_KEY) or {})}
        new_id = request.args.get("author_id", "")
        if new_id.isdigit() and new_id not in values["author_ids"]:
            values["author_ids"] = [*values["author_ids"], new_id]
    else:
        session.pop(DRAFT_KEY, None)
        values = _empty_values()
    return _render_form("new_paper.html", values, errors)


@bp.post("/metadata")
def fetch_metadata():
    meta = fetch_doi_metadata(request.form.get("doi", ""))
    if not meta:
        return jsonify(ok=False, message="Could not fetch details for that DOI."), 404
    pub_date = meta["publication_date"]
    return jsonify(ok=True, title=meta["title"], venue=meta["venue"],
                   publication_type=meta["publication_type"],
                   publication_date=pub_date.isoformat() if pub_date else "")


@bp.get("/<int:paper_id>")
def view_paper(paper_id):
    paper = db.get_or_404(Paper, paper_id)
    return render_template("paper_view.html", paper=paper)


@bp.route("/<int:paper_id>/edit", methods=["GET", "POST"])
def edit_paper(paper_id):
    paper = db.get_or_404(Paper, paper_id)
    errors, values = {}, _values_from_paper(paper)
    if request.method == "POST":
        values = _values_from_form(request.form)
        try:
            update_paper(paper, values, values["author_ids"])
        except ValidationError as exc:
            errors = exc.errors
        else:
            flash("Paper updated.", "success")
            return redirect(url_for("papers.view_paper", paper_id=paper.paper_id))
    return _render_form("paper_edit.html", values, errors, paper=paper)


@bp.post("/<int:paper_id>/delete")
def delete_paper(paper_id):
    paper = db.get_or_404(Paper, paper_id)
    services.delete_paper(paper)
    flash("Paper deleted.", "success")
    return redirect(url_for("filters.filter_page"))
```

## 5. Step 4: templates

**`app/templates/_paper_form.html`**

```html
{# Shared by new_paper.html and paper_edit.html. Expects: values, errors, authors, publication_types, mode ('new'|'edit') #}
<form method="post" class="card" novalidate>
  <label for="doi">DOI <span class="muted">(optional, e.g. 10.1038/s41586-020-2649-2)</span></label>
  <div class="row">
    <input id="doi" name="doi" type="text" value="{{ values.doi }}">
    {% if mode == 'new' %}<button class="btn secondary" type="submit" name="action" value="fetch">Fetch details from DOI</button>{% endif %}
  </div>
  {% if errors.doi %}<div class="field-error">{{ errors.doi }}</div>{% endif %}

  <label for="title">Title *</label>
  <input id="title" name="title" type="text" value="{{ values.title }}">
  {% if errors.title %}<div class="field-error">{{ errors.title }}</div>{% endif %}

  <label for="publication_date">Publication date *</label>
  <input id="publication_date" name="publication_date" type="date" value="{{ values.publication_date }}">
  {% if errors.publication_date %}<div class="field-error">{{ errors.publication_date }}</div>{% endif %}

  <label for="venue">Venue (journal / conference) *</label>
  <input id="venue" name="venue" type="text" value="{{ values.venue }}">
  {% if errors.venue %}<div class="field-error">{{ errors.venue }}</div>{% endif %}

  <label for="publication_type">Publication type *</label>
  <select id="publication_type" name="publication_type">
    <option value="">Choose...</option>
    {% for t in publication_types %}<option value="{{ t }}" {% if values.publication_type == t %}selected{% endif %}>{{ t }}</option>{% endfor %}
  </select>
  {% if errors.publication_type %}<div class="field-error">{{ errors.publication_type }}</div>{% endif %}

  <label for="author_ids">Authors * <span class="muted">(Ctrl/Cmd-click to select several; order = selection order on save)</span></label>
  <select id="author_ids" name="author_ids" multiple size="6">
    {% for a in authors %}<option value="{{ a.author_id }}" {% if a.author_id|string in values.author_ids %}selected{% endif %}>{{ a.name }} ({{ a.department }})</option>{% endfor %}
  </select>
  {% if errors.author_ids %}<div class="field-error">{{ errors.author_ids }}</div>{% endif %}
  {% if mode == 'new' %}<p><button class="btn secondary" type="submit" name="action" value="new_author">+ Create New Author</button></p>{% endif %}

  <label for="abstract">Abstract <span class="muted">(optional)</span></label>
  <textarea id="abstract" name="abstract" rows="4">{{ values.abstract }}</textarea>

  <p>
    <button class="btn" type="submit" name="action" value="save">Save Paper</button>
    <a class="btn secondary" href="{{ url_for('filters.filter_page') }}">Cancel</a>
  </p>
</form>
```

**`app/templates/new_paper.html`**

```html
{% extends "base.html" %}
{% block title %}New Paper{% endblock %}
{% block content %}
<h1>Add Publication</h1>
{% with mode="new" %}{% include "_paper_form.html" %}{% endwith %}
{% endblock %}
```

**`app/templates/paper_edit.html`**

```html
{% extends "base.html" %}
{% block title %}Edit paper{% endblock %}
{% block content %}
<h1>Edit Publication</h1>
{% with mode="edit" %}{% include "_paper_form.html" %}{% endwith %}
{% endblock %}
```

**`app/templates/paper_view.html`**

```html
{% extends "base.html" %}
{% block title %}{{ paper.title }}{% endblock %}
{% block content %}
<h1>{{ paper.title }}</h1>
<div class="card">
  <p><strong>Authors:</strong>
    {% for a in paper.authors %}<a href="{{ url_for('authors.view_author', author_id=a.author_id) }}">{{ a.name }}</a>{% if not loop.last %}, {% endif %}{% endfor %}
  </p>
  <p><strong>Published:</strong> {{ paper.publication_date }} &middot; <strong>Venue:</strong> {{ paper.venue }} &middot; <strong>Type:</strong> {{ paper.publication_type }}</p>
  {% if paper.doi %}<p><strong>DOI:</strong> <a href="https://doi.org/{{ paper.doi }}" target="_blank" rel="noopener">{{ paper.doi }}</a></p>{% endif %}
  {% if paper.abstract %}<p>{{ paper.abstract }}</p>{% endif %}
  <p>
    {% if paper.doi %}<a class="btn" href="{{ url_for('reports.download_pdf', paper_id=paper.paper_id) }}">Download PDF (open access)</a>{% endif %}
    <a class="btn secondary" href="{{ url_for('papers.edit_paper', paper_id=paper.paper_id) }}">Edit</a>
  </p>
  <form method="post" action="{{ url_for('papers.delete_paper', paper_id=paper.paper_id) }}"
        onsubmit="return confirm('Delete this paper permanently?');">
    <button class="btn danger" type="submit">Delete</button>
  </form>
</div>
{% endblock %}
```

Append to the **end** of `app/static/css/style.css`:

```css
/* papers */
.row { display: flex; gap: 10px; align-items: center; }
.row input { flex: 1; }
.btn.danger { background: var(--err); }
```

## 6. Step 5: tests

Fake Crossref with the `responses` library. A decorator `@responses.activate` blocks real network access and returns the JSON you register. **Use realistic DOIs** such as `10.1000/abc`: the registrant part must have 4 to 9 digits, so `10.1/abc` is treated as invalid by `normalize_doi`.

**`tests/test_doi.py`**

```python
import pytest
import requests
import responses

from app.papers.doi_service import fetch_doi_metadata

URL = "https://api.crossref.org/works/10.1000/abc"


def body(**message):
    base = {"title": ["A Title"], "container-title": ["Nature"], "type": "journal-article",
            "issued": {"date-parts": [[2024, 5, 17]]}}
    base.update(message)
    return {"message": base}


@responses.activate
def test_success_mapping(app):
    responses.add(responses.GET, URL, json=body())
    with app.app_context():
        meta = fetch_doi_metadata("https://doi.org/10.1000/ABC")     # normalized before the call
    assert meta["title"] == "A Title" and meta["venue"] == "Nature"
    assert meta["publication_type"] == "Journal Article"
    assert meta["publication_date"].isoformat() == "2024-05-17"


@responses.activate
def test_missing_month_and_day_default_to_first(app):
    responses.add(responses.GET, URL, json=body(issued={"date-parts": [[2023]]}))
    with app.app_context():
        assert fetch_doi_metadata("10.1000/abc")["publication_date"].isoformat() == "2023-01-01"


@responses.activate
def test_prefers_print_date(app):
    responses.add(responses.GET, URL, json=body(**{"published-print": {"date-parts": [[2022, 3]]}}))
    with app.app_context():
        assert fetch_doi_metadata("10.1000/abc")["publication_date"].isoformat() == "2022-03-01"


@responses.activate
@pytest.mark.parametrize("crossref,ours", [("proceedings-article", "Conference Paper"),
                                           ("book-chapter", "Book Chapter"), ("book", "Book"),
                                           ("posted-content", "Other")])
def test_type_mapping(app, crossref, ours):
    responses.add(responses.GET, URL, json=body(type=crossref))
    with app.app_context():
        assert fetch_doi_metadata("10.1000/abc")["publication_type"] == ours


@responses.activate
def test_not_found_returns_none(app):
    responses.add(responses.GET, URL, status=404)
    with app.app_context():
        assert fetch_doi_metadata("10.1000/abc") is None


@responses.activate
def test_timeout_returns_none(app):
    responses.add(responses.GET, URL, body=requests.Timeout())
    with app.app_context():
        assert fetch_doi_metadata("10.1000/abc") is None


@responses.activate
def test_bad_json_returns_none(app):
    responses.add(responses.GET, URL, body="<html>not json</html>")
    with app.app_context():
        assert fetch_doi_metadata("10.1000/abc") is None


@responses.activate
def test_invalid_doi_makes_no_http_call(app):
    with app.app_context():
        assert fetch_doi_metadata("not a doi") is None
    assert len(responses.calls) == 0
```

**`tests/test_papers.py`**

```python
from datetime import date

import pytest
import responses

from app.extensions import db
from app.models import Paper
from app.papers.services import (DuplicateDOIError, ValidationError, create_paper,
                                 delete_paper, update_paper)
from tests.factories import make_author, make_paper

DATA = {"title": "Deep Things", "doi": "", "publication_date": "2025-02-03", "venue": "Nature",
        "publication_type": "Journal Article", "abstract": ""}


def test_create_with_several_authors_keeps_order(app):
    with app.app_context():
        a, b, c = make_author(name="A"), make_author(name="B"), make_author(name="C")
        paper = create_paper(DATA, [c.author_id, a.author_id, b.author_id])
        assert [x.name for x in paper.authors] == ["C", "A", "B"]
        assert paper.publication_date == date(2025, 2, 3)


@pytest.mark.parametrize("field", ["title", "venue", "publication_type", "publication_date"])
def test_missing_required(app, field):
    with app.app_context():
        a = make_author()
        with pytest.raises(ValidationError) as exc:
            create_paper({**DATA, field: ""}, [a.author_id])
        assert field in exc.value.errors


def test_bad_type_and_no_authors(app):
    with app.app_context():
        a = make_author()
        with pytest.raises(ValidationError):
            create_paper({**DATA, "publication_type": "Blog"}, [a.author_id])
        with pytest.raises(ValidationError) as exc:
            create_paper(DATA, [])
        assert "author_ids" in exc.value.errors
        with pytest.raises(ValidationError):
            create_paper(DATA, [9999])


def test_doi_normalized_and_duplicate_rejected(app):
    with app.app_context():
        a = make_author()
        p = create_paper({**DATA, "doi": "https://doi.org/10.1000/ABC"}, [a.author_id])
        assert p.doi == "10.1000/abc"
        with pytest.raises(DuplicateDOIError):
            create_paper({**DATA, "doi": "10.1000/abc"}, [a.author_id])
        assert Paper.query.count() == 1               # nothing half-saved


def test_invalid_doi_rejected(app):
    with app.app_context():
        a = make_author()
        with pytest.raises(ValidationError) as exc:
            create_paper({**DATA, "doi": "hello"}, [a.author_id])
        assert "doi" in exc.value.errors


def test_update_and_delete(app):
    with app.app_context():
        a, b = make_author(), make_author()
        p = make_paper(authors=[a], doi="10.1000/x")
        update_paper(p, {**DATA, "title": "New", "doi": "10.1000/x"}, [b.author_id, a.author_id])
        assert p.title == "New" and [x.author_id for x in p.authors] == [b.author_id, a.author_id]
        delete_paper(p)
        assert Paper.query.count() == 0 and len(a.papers) == 0


def form(author_ids, **over):
    return {**DATA, "author_ids": author_ids, "action": "save", **over}


def test_new_paper_page_save_redirects_to_detail(client, app):
    with app.app_context():
        aid = make_author().author_id
    r = client.post("/papers/new", data=form([str(aid)]))
    assert r.status_code == 302 and "/papers/" in r.headers["Location"]


def test_new_paper_error_keeps_values(client, app):
    with app.app_context():
        aid = make_author().author_id
    r = client.post("/papers/new", data=form([str(aid)], title=""))
    assert r.status_code == 200 and b"Title is required" in r.data and b"Nature" in r.data


@responses.activate
def test_fetch_action_prefills_without_saving(client, app):
    responses.add(responses.GET, "https://api.crossref.org/works/10.1000/abc",
                  json={"message": {"title": ["Fetched Title"], "container-title": ["Science"],
                                    "type": "journal-article", "issued": {"date-parts": [[2021, 7, 1]]}}})
    r = client.post("/papers/new", data={"doi": "10.1000/abc", "action": "fetch"})
    assert b"Fetched Title" in r.data and b"2021-07-01" in r.data
    with app.app_context():
        assert Paper.query.count() == 0


@responses.activate
def test_fetch_failure_shows_message(client):
    responses.add(responses.GET, "https://api.crossref.org/works/10.1000/abc", status=404)
    r = client.post("/papers/new", data={"doi": "10.1000/abc", "action": "fetch"})
    assert b"enter them manually" in r.data


def test_new_author_round_trip_keeps_draft_and_selects_author(client, app):
    with app.app_context():
        existing = make_author().author_id
    r = client.post("/papers/new", data={**DATA, "title": "Half typed", "author_ids": [str(existing)],
                                         "action": "new_author"})
    assert r.headers["Location"] == "/authors/new?next=/papers/new"
    with app.app_context():
        new_id = make_author(name="Brand New").author_id
    page = client.get(f"/papers/new?author_id={new_id}")
    assert b"Half typed" in page.data
    assert page.data.count(b"selected") >= 3            # existing + new author + type option


def test_plain_visit_clears_stale_draft(client):
    client.post("/papers/new", data={**DATA, "title": "Stale", "action": "new_author"})
    assert b"Stale" not in client.get("/papers/new").data


def test_metadata_json_endpoint(client):
    with responses.RequestsMock() as rsps:
        rsps.add(responses.GET, "https://api.crossref.org/works/10.1000/abc",
                 json={"message": {"title": ["T"], "container-title": ["V"], "type": "book",
                                   "issued": {"date-parts": [[2020]]}}})
        data = client.post("/papers/metadata", data={"doi": "10.1000/abc"}).get_json()
    assert data["ok"] and data["publication_type"] == "Book"
    assert client.post("/papers/metadata", data={"doi": "bad"}).status_code == 404


def test_detail_edit_delete_pages(client, app):
    with app.app_context():
        a = make_author(name="Zed")
        pid = make_paper(authors=[a], title="Shown", doi="10.1000/zz").paper_id
    page = client.get(f"/papers/{pid}")
    assert b"Shown" in page.data and b"Zed" in page.data and b"/download" in page.data
    assert client.get(f"/papers/{pid}/edit").status_code == 200
    assert client.post(f"/papers/{pid}/delete").status_code == 302
    assert client.get(f"/papers/{pid}").status_code == 404
```

```bash
pytest tests/test_doi.py tests/test_papers.py -v
pytest -v
```

## 7. Step 6: manual check in the browser

1. Have at least one author. Open `/papers/new`.
2. Type DOI `10.1038/s41586-020-2649-2` and click **Fetch details from DOI**. Title, date, venue and type fill in. Nothing is saved yet.
3. Break the network (or type a wrong DOI): you see "Could not fetch details ... enter them manually."
4. Select an author, click **Save Paper**: you land on the detail page.
5. Save the same DOI again: "A paper with this DOI already exists."
6. Type a title, click **+ Create New Author**, create the author: you return to `/papers/new` with your title still there and the new author selected.
7. Edit and delete a paper (the delete asks for confirmation).

## 8. Checklist before the PR

- [ ] `pytest -v` fully green; no test calls the real internet
- [ ] Only files from the ownership list changed
- [ ] DOI is normalized before saving and before duplicate checks
- [ ] Paper and author links commit in one transaction
- [ ] The three form buttons work; plain visit to `/papers/new` shows an empty form
- [ ] Commits named `papers: ...`; PR description says "needs review from Member 1"

## 9. Common mistakes

| Mistake | Effect | Fix |
|---|---|---|
| Test DOI `10.1/abc` | treated as invalid, mocked call never happens | use `10.1000/abc` |
| Putting the draft in the URL | long URLs, data leaks | `session["paper_draft"]` |
| Not clearing the draft after save | old data reappears | `session.pop("paper_draft", None)` |
| Trusting Crossref blindly | wrong data saved silently | prefill only; the user reviews and saves |
| Naming the view `delete_paper` and importing the service of the same name | the view shadows the service | `from . import services` and call `services.delete_paper` |
| Forgetting `db.session.expire(paper)` after setting `author_order` | authors shown in the wrong order | already in `_commit_with_order` |
