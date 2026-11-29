# 05. Member 1: Authors, Deployment and README

**Your branches:** `feature/authors` first, then `feature/deploy-docs` after the other two modules are merged.

**Files you own (edit only these):**

```
app/authors/services.py        app/authors/routes.py
app/templates/new_author.html  app/templates/author_edit.html
app/templates/author_view.html app/templates/_author_form.html
tests/test_authors.py
(at the end of app/static/css/style.css:  /* authors */ block)
render.yaml   README.md
```

**Do not touch:** models, `utils.py`, `base.html`, `config.py`, `app/__init__.py`, other members' folders.

## 0. Before you start

```bash
git switch main && git pull
git switch -c feature/authors
pytest -v                 # must be green: the foundation has 29 tests
python run.py             # /authors/new shows a placeholder page
```

## 1. What you are building

| Page | URL | Behaviour |
|---|---|---|
| New author | `/authors/new` | Form with name, department, position, email, research areas, optional biography. Validates, saves, then redirects |
| Author profile | `/authors/<id>` | Shows the details and the list of their papers |
| Edit author | `/authors/<id>/edit` | Same form, prefilled |

Special behaviour: if the URL has `?next=/papers/new`, after saving redirect to `/papers/new?author_id=<new id>` so the paper form can pre-select the author (contract in doc 04, section 4).

## 2. Step 1: the service layer

Create `app/authors/services.py`. Rules implemented:

- Trim every string. Lowercase the email.
- Required: name, department, position, email, research_areas. Biography is optional and is stored as `NULL` when empty.
- Email must look like `x@y.z` (one `@`, a dot after it, no spaces).
- Maximum lengths come from the model (150/150/100/255).
- Duplicate email raises `DuplicateEmailError`. When editing, the author's own email does not count as a duplicate.
- A race (two saves at the same instant) is caught as `IntegrityError`, rolled back, and reported as a duplicate.

**`app/authors/services.py`**

```python
"""Business logic for authors. No Flask request/response objects in here."""
import re

from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Author

FIELDS = ["name", "department", "position", "email", "research_areas", "biography"]
REQUIRED = ["name", "department", "position", "email", "research_areas"]
MAX_LEN = {"name": 150, "department": 150, "position": 100, "email": 255}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ValidationError(ValueError):
    """`errors` maps field name -> message, e.g. {"email": "Enter a valid email address."}"""

    def __init__(self, errors):
        self.errors = errors
        super().__init__("; ".join(errors.values()))


class DuplicateEmailError(ValidationError):
    pass


def clean_author_data(raw):
    """Trim every field; lowercase the email. `raw` is any mapping (request.form or dict)."""
    data = {f: (raw.get(f) or "").strip() for f in FIELDS}
    data["email"] = data["email"].lower()
    return data


def validate_author(data, exclude_id=None):
    """Raise ValidationError / DuplicateEmailError if `data` (already cleaned) is invalid."""
    errors = {}
    for field in REQUIRED:
        if not data.get(field):
            errors[field] = f"{field.replace('_', ' ').capitalize()} is required."
    for field, limit in MAX_LEN.items():
        if field not in errors and len(data.get(field, "")) > limit:
            errors[field] = f"{field.capitalize()} must be at most {limit} characters."
    if "email" not in errors and not EMAIL_RE.match(data["email"]):
        errors["email"] = "Enter a valid email address."
    duplicate = False
    if "email" not in errors:
        query = Author.query.filter_by(email=data["email"])
        if exclude_id is not None:
            query = query.filter(Author.author_id != exclude_id)
        if query.first():
            errors["email"] = "An author with this email already exists."
            duplicate = True
    if errors:
        raise (DuplicateEmailError if duplicate and len(errors) == 1 else ValidationError)(errors)


def create_author(raw):
    data = clean_author_data(raw)
    validate_author(data)
    data["biography"] = data["biography"] or None
    author = Author(**data)
    db.session.add(author)
    try:
        db.session.commit()
    except IntegrityError:  # two people saved the same email at the same moment
        db.session.rollback()
        raise DuplicateEmailError({"email": "An author with this email already exists."})
    return author


def update_author(author, raw):
    data = clean_author_data(raw)
    validate_author(data, exclude_id=author.author_id)
    data["biography"] = data["biography"] or None
    for key, value in data.items():
        setattr(author, key, value)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise DuplicateEmailError({"email": "An author with this email already exists."})
    return author
```

Run a quick check in a Python shell if you like, but the real check is Step 5's tests.

## 3. Step 2: routes

Key points in `routes.py`:

- `next` is read from `request.values` (works for GET query string and POST hidden input) and is **only used if `is_safe_next()` says it is safe**. Without that check, `?next=https://evil.com` would be an open-redirect vulnerability.
- On a failed submit, `form` (what the user typed) and `errors` go back to the template.
- Cancel goes to `next?resume=1` when there is a `next`, otherwise to `/filter`.

**`app/authors/routes.py`**

```python
"""OWNER: Member 1 (Authors). Routes: /authors/new, /authors/<id>, /authors/<id>/edit"""
from urllib.parse import urlencode

from flask import flash, redirect, render_template, request, url_for

from app.extensions import db
from app.models import Author
from app.utils import is_safe_next

from . import bp
from .services import FIELDS, ValidationError, create_author, update_author


def _with_params(path, **params):
    """'/papers/new' + {author_id: 3} -> '/papers/new?author_id=3' (handles an existing '?')."""
    return f"{path}{'&' if '?' in path else '?'}{urlencode(params)}"


@bp.route("/new", methods=["GET", "POST"])
def new_author():
    # `next` travels in the query string on GET and in a hidden input on POST
    next_url = request.values.get("next", "")
    next_url = next_url if is_safe_next(next_url) else ""
    form, errors = {}, {}
    if request.method == "POST":
        form = {f: request.form.get(f, "") for f in FIELDS}
        try:
            author = create_author(request.form)
        except ValidationError as exc:
            errors = exc.errors
        else:
            flash(f"Author '{author.name}' saved.", "success")
            if next_url:
                return redirect(_with_params(next_url, author_id=author.author_id))
            return redirect(url_for("filters.filter_page"))
    cancel_url = _with_params(next_url, resume=1) if next_url else url_for("filters.filter_page")
    return render_template("new_author.html", form=form, errors=errors,
                           next_url=next_url, cancel_url=cancel_url)


@bp.get("/<int:author_id>")
def view_author(author_id):
    author = db.get_or_404(Author, author_id)
    return render_template("author_view.html", author=author)


@bp.route("/<int:author_id>/edit", methods=["GET", "POST"])
def edit_author(author_id):
    author = db.get_or_404(Author, author_id)
    form = {f: getattr(author, f) or "" for f in FIELDS}
    errors = {}
    if request.method == "POST":
        form = {f: request.form.get(f, "") for f in FIELDS}
        try:
            update_author(author, request.form)
        except ValidationError as exc:
            errors = exc.errors
        else:
            flash("Author updated.", "success")
            return redirect(url_for("authors.view_author", author_id=author.author_id))
    return render_template("author_edit.html", author=author, form=form, errors=errors,
                           next_url="", cancel_url=url_for("authors.view_author", author_id=author.author_id))
```

## 4. Step 3: templates

The form is a partial `_author_form.html`, included by both the new and edit pages, so the HTML exists once. It uses a Jinja `macro` for the repeated text inputs.

**`app/templates/_author_form.html`**

```html
{# Shared by new_author.html and author_edit.html. Expects: form, errors, next_url, cancel_url, submit_label #}
<form method="post" class="card" novalidate>
  {% if next_url %}<input type="hidden" name="next" value="{{ next_url }}">{% endif %}

  {% macro field(name, label, type="text", required=True) %}
    <label for="{{ name }}">{{ label }}{% if required %} *{% endif %}</label>
    <input id="{{ name }}" name="{{ name }}" type="{{ type }}" value="{{ form.get(name, '') }}">
    {% if errors.get(name) %}<div class="field-error">{{ errors[name] }}</div>{% endif %}
  {% endmacro %}

  {{ field("name", "Full name") }}
  {{ field("department", "Department / Faculty") }}
  {{ field("position", "Position / Title") }}
  {{ field("email", "Email address", "email") }}

  <label for="research_areas">Research areas * <span class="muted">(comma-separated)</span></label>
  <textarea id="research_areas" name="research_areas" rows="2">{{ form.get('research_areas', '') }}</textarea>
  {% if errors.get('research_areas') %}<div class="field-error">{{ errors['research_areas'] }}</div>{% endif %}

  <label for="biography">Short biography <span class="muted">(optional)</span></label>
  <textarea id="biography" name="biography" rows="4">{{ form.get('biography', '') }}</textarea>

  <p>
    <button class="btn" type="submit">{{ submit_label }}</button>
    <a class="btn secondary" href="{{ cancel_url }}">Cancel</a>
  </p>
</form>
```

**`app/templates/new_author.html`**

```html
{% extends "base.html" %}
{% block title %}New Author{% endblock %}
{% block content %}
<h1>Add Author</h1>
{% if next_url %}<p class="muted">After saving you will return to your paper form.</p>{% endif %}
{% with submit_label="Save Author" %}{% include "_author_form.html" %}{% endwith %}
{% endblock %}
```

**`app/templates/author_edit.html`**

```html
{% extends "base.html" %}
{% block title %}Edit {{ author.name }}{% endblock %}
{% block content %}
<h1>Edit Author</h1>
{% with submit_label="Save Changes" %}{% include "_author_form.html" %}{% endwith %}
{% endblock %}
```

**`app/templates/author_view.html`**

```html
{% extends "base.html" %}
{% block title %}{{ author.name }}{% endblock %}
{% block content %}
<h1>{{ author.name }}</h1>
<div class="card">
  <p><strong>{{ author.position }}</strong>, {{ author.department }}</p>
  <p>Email: <a href="mailto:{{ author.email }}">{{ author.email }}</a></p>
  <p><strong>Research areas:</strong> {{ author.research_areas }}</p>
  {% if author.biography %}<p>{{ author.biography }}</p>{% endif %}
  <a class="btn secondary" href="{{ url_for('authors.edit_author', author_id=author.author_id) }}">Edit</a>
</div>
<h2>Publications ({{ author.papers|length }})</h2>
<div class="card">
  <ul>
  {% for paper in author.papers %}
    <li><a href="{{ url_for('papers.view_paper', paper_id=paper.paper_id) }}">{{ paper.title }}</a>
        <span class="muted">({{ paper.publication_date.year }}, {{ paper.venue }})</span></li>
  {% else %}
    <li class="muted">No publications yet.</li>
  {% endfor %}
  </ul>
</div>
{% endblock %}
```

Append this at the **end** of `app/static/css/style.css` (nothing else in that file):

```css
/* authors */
.field-error { color: var(--err); font-size: .85rem; margin-top: 4px; }
```

## 5. Step 4: tests

Create `tests/test_authors.py`. The fixtures `app` and `client` come from `tests/conftest.py`; `make_author` and `make_paper` come from `tests/factories.py`.

**`tests/test_authors.py`**

```python
import pytest

from app.authors.services import DuplicateEmailError, ValidationError, create_author, update_author
from app.extensions import db
from app.models import Author
from tests.factories import make_author, make_paper

VALID = {"name": "Dr. Ada Lovelace", "department": "Computer Science", "position": "Professor",
         "email": "Ada@Example.edu", "research_areas": "Algorithms, AI", "biography": ""}


def test_create_author_ok(app):
    with app.app_context():
        author = create_author(VALID)
        assert author.author_id is not None
        assert author.email == "ada@example.edu"      # lowercased
        assert author.biography is None               # empty optional -> None


@pytest.mark.parametrize("missing", ["name", "department", "position", "email", "research_areas"])
def test_missing_required_field(app, missing):
    with app.app_context():
        with pytest.raises(ValidationError) as exc:
            create_author({**VALID, missing: "   "})
        assert missing in exc.value.errors


@pytest.mark.parametrize("bad", ["plain", "a@b", "a b@c.com", "@x.com"])
def test_invalid_email(app, bad):
    with app.app_context():
        with pytest.raises(ValidationError) as exc:
            create_author({**VALID, "email": bad})
        assert "email" in exc.value.errors


def test_duplicate_email_case_insensitive(app):
    with app.app_context():
        create_author(VALID)
        with pytest.raises(DuplicateEmailError):
            create_author({**VALID, "email": "ADA@example.EDU"})


def test_edit_keeps_own_email_but_rejects_others(app):
    with app.app_context():
        a = make_author(email="a@x.edu")
        make_author(email="b@x.edu")
        update_author(a, {**VALID, "email": "a@x.edu", "name": "New Name"})
        assert db.session.get(Author, a.author_id).name == "New Name"
        with pytest.raises(DuplicateEmailError):
            update_author(a, {**VALID, "email": "b@x.edu"})


def test_new_author_page_post_redirects_to_filter(client, app):
    r = client.post("/authors/new", data=VALID)
    assert r.status_code == 302 and r.headers["Location"].endswith("/filter")
    with app.app_context():
        assert Author.query.count() == 1


def test_post_error_rerenders_with_values(client):
    r = client.post("/authors/new", data={**VALID, "email": "bad"})
    assert r.status_code == 200
    assert b"valid email" in r.data and b"Ada Lovelace" in r.data


def test_next_redirect_adds_author_id(client, app):
    r = client.post("/authors/new", data={**VALID, "next": "/papers/new"})
    with app.app_context():
        new_id = Author.query.one().author_id
    assert r.headers["Location"] == f"/papers/new?author_id={new_id}"


def test_unsafe_next_is_ignored(client):
    r = client.post("/authors/new", data={**VALID, "next": "https://evil.com"})
    assert r.headers["Location"].endswith("/filter")


def test_cancel_link_resumes_paper_draft(client):
    r = client.get("/authors/new?next=/papers/new")
    assert b'href="/papers/new?resume=1"' in r.data


def test_profile_lists_papers_and_404(client, app):
    with app.app_context():
        a = make_author(name="Grace Hopper")
        make_paper(authors=[a], title="Compilers")
        aid = a.author_id
    page = client.get(f"/authors/{aid}")
    assert page.status_code == 200 and b"Grace Hopper" in page.data and b"Compilers" in page.data
    assert client.get("/authors/9999").status_code == 404


def test_edit_page_saves(client, app):
    with app.app_context():
        aid = make_author(email="e@x.edu").author_id
    r = client.post(f"/authors/{aid}/edit", data={**VALID, "email": "e@x.edu", "name": "Renamed"})
    assert r.status_code == 302
    with app.app_context():
        assert db.session.get(Author, aid).name == "Renamed"
```

Run only your tests while developing:

```bash
pytest tests/test_authors.py -v
```

Then run everything before opening the PR:

```bash
pytest -v
```

## 6. Step 5: manual check in the browser

1. `python run.py`, open `http://127.0.0.1:5000/authors/new`.
2. Submit empty: you should see "Name is required." and the other messages.
3. Submit a valid author: you land on `/filter` with a green "Author '...' saved." message.
4. Submit the same email again (any capitalisation): "An author with this email already exists."
5. Open `/authors/new?next=/papers/new`: the text "After saving you will return to your paper form." appears and Cancel points to `/papers/new?resume=1`. Open `/authors/new?next=https://evil.com`: no such text (the unsafe value is ignored).
6. Open `/authors/1`, then `/authors/1/edit`, change the name, save.

## 7. Checklist before the PR

- [ ] `pytest -v` is fully green
- [ ] Only files from the ownership list changed (`git diff --stat main`)
- [ ] `next` is validated with `is_safe_next`
- [ ] No `print()` or debug code left
- [ ] Commits are small and named `authors: ...`
- [ ] PR title `authors: author creation, profile and edit`; description lists the files, the tests, and says "needs review from Member 3"

## 8. Phase 2 (after the other modules are merged): deployment and README

Branch `feature/deploy-docs` from the updated `main`.

1. Add `render.yaml` (below) to the repository root.
2. Follow every step of [doc 10](10_RENDER_DEPLOYMENT.md).
3. Add `tests/test_integration.py` from [doc 08](08_TESTING.md) if it is not there yet, and make sure it passes.
4. Fill the remaining placeholders in `README.md` (live URL, screenshots, team names).
5. Walk through the demo script in [doc 12](12_DEMO_AND_SUBMISSION.md) on the deployed site.

**`render.yaml`**

```yaml
# Render Blueprint: Dashboard > New > Blueprint > pick this repo.
# Plans and free-tier limits change; check https://render.com/pricing before the demo.
services:
  - type: web
    name: requaero
    runtime: python
    plan: free
    buildCommand: pip install -r requirements.txt
    startCommand: gunicorn run:app
    healthCheckPath: /health
    envVars:
      - key: PYTHON_VERSION
        value: 3.12.3
      - key: SECRET_KEY
        generateValue: true
      - key: UNPAYWALL_EMAIL
        sync: false          # you type this in the Render dashboard
      - key: DATABASE_URL
        fromDatabase:
          name: requaero-db
          property: connectionString

databases:
  - name: requaero-db
    plan: free
```

## 9. Common mistakes

| Mistake | Effect | Fix |
|---|---|---|
| Forgetting to lowercase email | `Ada@x.edu` and `ada@x.edu` both saved | `clean_author_data` lowercases |
| Using `next` without `is_safe_next` | open redirect | always check |
| Saving `""` as biography | blank string instead of `NULL` | `data["biography"] or None` |
| Rendering after a successful POST | duplicate submit on browser refresh | always `redirect` |
| Editing `base.html` for your style | merge conflict with teammates | use your CSS block |
