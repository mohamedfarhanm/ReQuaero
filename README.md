# ReQuaero

**Research Paper Maintenance and Publication Analytics System**

ReQuaero is a web application for a college faculty team. It keeps one central list of research papers, one profile per author, lets you filter publications, export a CSV report, and download the PDF when a paper is freely available through its DOI.

> Live demo: **<ADD-RENDER-URL-HERE>** (free hosting; the first load may take a minute)

## Features

- **Papers**: register by title, date, venue, publication type, authors and DOI. Enter a DOI and fetch the details automatically from Crossref, then review and save.
- **Authors**: create and edit profiles (name, department, position, email, research areas, short biography). Create a missing author from the paper form and return with your entries kept.
- **Filter**: by faculty (department), date range, publication type, and free-text search (title, DOI, author).
- **Export**: download the filtered list as CSV.
- **Free PDFs**: download the open-access PDF of a paper through Unpaywall; a clear message appears when none exists. Paywalls are never bypassed.
- **Quality**: automated pytest suite (96 tests in the reference build) with all external APIs mocked, GitHub Actions CI, deployed on Render with PostgreSQL.

## Pages

| Page | URL |
|---|---|
| Filter (home) | `/filter` |
| Add author | `/authors/new` |
| Add paper | `/papers/new` |
| Paper / author details | `/papers/<id>`, `/authors/<id>` |
| CSV export | `/reports/export` |
| Health check | `/health` |

## Technology

Python 3.12 · Flask 3 · Jinja2 · HTML/CSS · Flask-SQLAlchemy · SQLite (development) / PostgreSQL (production) · requests · pytest + responses · GitHub Actions · gunicorn · Render.

## Architecture

A modular monolith: one Flask app with four Blueprints (`filters`, `authors`, `papers`, `reports`), one database with three tables (`authors`, `papers`, `paper_authors`). Routes stay thin; business logic lives in `services.py` files; Crossref and Unpaywall are called only by the backend.

```
Browser -> Flask (Blueprints: filters, authors, papers, reports)
        -> SQLAlchemy models (Author, Paper, paper_authors)
        -> SQLite / PostgreSQL
Backend only: Crossref (metadata), Unpaywall (free PDF)
```

Details: [docs/02_ARCHITECTURE.md](docs/02_ARCHITECTURE.md), [docs/03_DATABASE.md](docs/03_DATABASE.md).

## Project structure

```
app/            application package (factory, models, authors/, papers/, filters/, reports/, templates/, static/)
tests/          pytest suite (conftest, factories, one test file per module)
docs/           full project documentation
scripts/        seed_demo.py, make_pr_stack.sh
.github/        GitHub Actions workflow
config.py  run.py  requirements.txt  render.yaml  .env.example
```

## Getting started

```bash
git clone <repo-url>
cd ReQuaero
python -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env                 # Windows: copy .env.example .env
python scripts/seed_demo.py          # optional: sample authors and papers
python run.py                        # open http://127.0.0.1:5000
```

### Environment variables

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | signs the session cookie (use a long random value in production) |
| `DATABASE_URL` | PostgreSQL URL on Render; leave empty locally to use SQLite |
| `UNPAYWALL_EMAIL` | a real email address, required by the Unpaywall API |

Never commit `.env`.

## Running the tests

```bash
pytest -v
```

External services are faked, so the tests need no internet connection. The same command runs in GitHub Actions on every push and pull request.

## External services

| Service | Used for | Called from |
|---|---|---|
| [Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) | title, date, venue, type from a DOI | `app/papers/doi_service.py` |
| [Unpaywall API](https://unpaywall.org/products/api) | finding a legal open-access PDF | `app/reports/services.py` |

## Deployment

Deployed on Render with a PostgreSQL database. Build command `pip install -r requirements.txt`, start command `gunicorn run:app`, health check `/health`. Step by step: [docs/10_RENDER_DEPLOYMENT.md](docs/10_RENDER_DEPLOYMENT.md).

## Documentation

Start at [docs/00_INDEX.md](docs/00_INDEX.md): overview, architecture, database, shared contracts, one build guide per team member, testing, Git and CI workflow, deployment, PR stack, demo script, prompts, troubleshooting.

## Team

| Member | Responsibility |
|---|---|
| <NAME 1> | Authors module, deployment, README |
| <NAME 2> | Papers module, DOI metadata |
| <NAME 3> | Filters, CSV export, PDF download |

## Screenshots

<!-- Add after the demo: filter page, add paper, add author, CI run, Render dashboard -->

## Future improvements

Login and roles, Flask-Migrate migrations, pagination, DataCite fallback for non-Crossref DOIs, PDF reports, bulk PDF download, audit history.
abcd