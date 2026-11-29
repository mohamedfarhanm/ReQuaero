# 02. Architecture

## 1. Style: modular monolith

One Flask application started by `create_app()`. Inside it, four Blueprints. Each Blueprint is a folder with its own routes and services. No microservices, no Docker, no separate frontend.

```
Browser (HTML forms, tables)
   |  HTTP
Flask app  --  create_app()
   |-- filters Blueprint  /filter                         (Member 3)
   |-- authors Blueprint  /authors/...                    (Member 1)
   |-- papers  Blueprint  /papers/...                     (Member 2)
   |-- reports Blueprint  /reports/export, /papers/<id>/download   (Member 3)
   |
SQLAlchemy models: Author, Paper, paper_authors            (shared, frozen)
   |
SQLite (local development)   /   PostgreSQL (Render)

Backend-only outgoing calls:   Crossref (metadata)    Unpaywall (free PDF)
```

The browser never talks to Crossref or Unpaywall directly. Only the Flask backend does, with timeouts.

## 2. Folder layout

```
ReQuaero/
├── app/
│   ├── __init__.py          create_app(): config, db, blueprints, error pages, /health   (foundation)
│   ├── extensions.py        db = SQLAlchemy()                                            (foundation)
│   ├── utils.py             normalize_doi(), is_safe_next()                               (foundation)
│   ├── models/              Author, Paper, paper_authors, PUBLICATION_TYPES              (foundation, FROZEN)
│   ├── authors/             __init__.py (bp), routes.py, services.py                      (Member 1)
│   ├── papers/              __init__.py (bp), routes.py, services.py, doi_service.py      (Member 2)
│   ├── filters/             __init__.py (bp), routes.py, services.py                      (Member 3)
│   ├── reports/             __init__.py (bp), routes.py, services.py                      (Member 3)
│   ├── templates/           base.html, error.html, filter.html, new_author.html, ...
│   └── static/              css/style.css, js/main.js
├── tests/                   conftest.py, factories.py, test_*.py
├── docs/                    this documentation
├── scripts/                 make_pr_stack.sh
├── .github/workflows/       tests.yml
├── config.py                Config, TestConfig
├── run.py                   entry point:  app = create_app()
├── requirements.txt  pytest.ini  .env.example  .gitignore  render.yaml  README.md
```

## 3. Layering rules

| Layer | File | May do | Must not do |
|---|---|---|---|
| Route | `routes.py` | read `request`, call a service, `flash`, `redirect`, `render_template` | contain validation rules or SQL queries |
| Service | `services.py` | validate, query/save with SQLAlchemy, raise exceptions | import `request`, `session`, `flash`, `redirect` |
| External API client | `doi_service.py`, `reports/services.py` | call Crossref/Unpaywall with a timeout, return plain data or `None` | raise network errors to the user |
| Model | `app/models/` | describe tables and relationships | hold business logic |
| Template | `*.html` | display data, build forms | query the database |

## 4. Request flow example (saving a paper)

1. Browser `POST /papers/new` with form fields and `action=save`.
2. `papers.routes.new_paper` builds a `values` dict from `request.form` and calls `services.create_paper(values, author_ids)`.
3. The service validates, normalizes the DOI, checks for a duplicate DOI, builds a `Paper`, attaches the authors, sets `author_order`, and commits in **one transaction** (rolls back on failure).
4. On `ValidationError` the route re-renders the form with the entered values and the `errors` dict. On success it flashes a message and redirects to `/papers/<id>`.

## 5. Configuration

`config.py` reads environment variables (a local `.env` file is loaded by `run.py`):

| Variable | Default | Meaning |
|---|---|---|
| `SECRET_KEY` | `dev-only-change-me` | Signs the session cookie. Must be a long random value in production |
| `DATABASE_URL` | empty, which means SQLite at `instance/requaero.db` | Render gives a PostgreSQL URL. `postgres://` is converted to `postgresql://` automatically |
| `UNPAYWALL_EMAIL` | `requaero@example.com` | Unpaywall requires a real email in each request. Also sent in the Crossref `User-Agent` |

Constants in `Config`: `HTTP_TIMEOUT = 10` seconds, `MAX_PDF_BYTES = 25 MB`. `TestConfig` uses an in-memory SQLite database so tests never touch real data.

## 6. Tools and why

| Tool | Why |
|---|---|
| Flask 3 + Jinja2 | Required. Server-rendered pages need no frontend build |
| Flask-SQLAlchemy 3.1 | One schema for SQLite and PostgreSQL |
| `requests` | Simple HTTP with timeouts for Crossref/Unpaywall |
| `python-dotenv` | Loads `.env` locally |
| gunicorn | Production server on Render (`gunicorn run:app`) |
| psycopg2-binary | PostgreSQL driver |
| pytest + `responses` | Tests; `responses` fakes HTTP so tests never use the internet |
| GitHub Actions | Runs pytest on every push and PR |

## 7. Local setup (every member does this once)

```bash
git clone <your-repo-url>
cd ReQuaero
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell:  .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
pytest -v                          # all tests should pass before you start
python run.py                      # open http://127.0.0.1:5000
```

The tables are created automatically on first start. If you change a model column later, delete `instance/requaero.db` and restart (there are no migrations in v1).

## 8. Extension points (if the team has time)

Pagination in `query_papers`, Flask-Migrate, a login with Flask-Login, DataCite as a fallback in `doi_service.py`, PDF reports with a library such as ReportLab.
