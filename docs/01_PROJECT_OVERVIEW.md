# 01. Project Overview

## 1. What ReQuaero is

ReQuaero is a web application for a college faculty team. It keeps one central list of research papers, one profile per author, lets users filter the list, and exports reports. It is a three-person student project, so the design stays a simple **monolith**: one Flask application, one database, one deployment.

## 2. Requirements and where each one is delivered

| Requirement (from the brief) | Delivered by | Owner |
|---|---|---|
| 1a-i. Paper has title, date, author, venue, publication type | `papers` table, `/papers/new`, `app/papers/services.py` | M2 |
| 1a-ii. Use the DOI instead of uploading a document | DOI field + "Fetch details from DOI" (Crossref) | M2 |
| 1b-i. Create authors: name, department, position, email, research areas, short biography | `authors` table, `/authors/new`, `app/authors/services.py` | M1 |
| 1c-i. Filter by faculty, date, publication type | `/filter`, `query_papers()` | M3 |
| 1d-i. Download the paper by DOI when free access | `/papers/<id>/download` via Unpaywall | M3 |
| 1d. Export reports | `/reports/export` (CSV, honours the filters) | M3 |
| 2a. Python | Python 3.12 | all |
| 2b. GitHub collaboration | Branches, PRs, reviews (doc 09) | all |
| 2c. Automated pytest | `tests/` (96 tests in the reference build) | all |
| 2d. GitHub Actions | `.github/workflows/tests.yml` | foundation |
| 2e. Flask with HTML/CSS | Blueprints + Jinja templates + `style.css` | all |
| 2f. Render deploy | `render.yaml`, doc 10 | M1 |
| 2g. Documentation | README + this `docs/` folder | M1 coordinates |

## 3. The three pages

| Page | Route | Purpose |
|---|---|---|
| Filter (home) | `/filter` (`/` redirects here) | Browse, filter, export CSV, open a paper, download PDF |
| New author | `/authors/new` | Create an author profile |
| New paper | `/papers/new` | Register a paper. A "+ Create New Author" button sends the user to the author page and brings them back with the new author selected |

Supporting pages: author profile `/authors/<id>`, author edit, paper detail `/papers/<id>`, paper edit, paper delete, `/health`.

## 4. Design decisions (and why)

1. **One database, three tables**, not two databases. A paper can have several authors and an author can have several papers. That is a many-to-many relationship, which needs a link table (`paper_authors`). Two separate databases cannot enforce it.
2. **"Faculty" means the author's department.** The filter dropdown lists the distinct `authors.department` values. A paper matches when any of its authors is in that department.
3. **DOI is optional but unique.** Some papers have no DOI. When present, a DOI is stored in normalized form (lowercase, no `https://doi.org/` prefix) so duplicates are caught.
4. **A DOI is not a PDF.** Fetching metadata (Crossref) and finding a free PDF (Unpaywall) are two separate steps and either can fail. Failures show a friendly message, never a crash.
5. **Only open-access PDFs are downloaded.** No paywall or login bypass, ever.
6. **No login in v1.** Keeps the scope small. Listed under future work.
7. **No JavaScript framework.** Plain HTML forms. The "new author" round trip works with form buttons and the Flask session.
8. **Business logic lives in `services.py`**, not in route functions, so it is unit-testable without HTTP.

## 5. Out of scope for version 1

Login and roles, audit history, ZIP download of many PDFs, PDF-formatted reports, Flask-Migrate migrations, pagination, DataCite fallback for non-Crossref DOIs.

## 6. Team and ownership

| Member | Module | Main folders |
|---|---|---|
| Member 1 | Authors, deployment, README | `app/authors/`, `render.yaml`, `README.md` |
| Member 2 | Papers and DOI metadata | `app/papers/` |
| Member 3 | Discovery: filters, CSV, PDF | `app/filters/`, `app/reports/` |

Rule of the project: **you edit only your own folders.** Shared files change only through a small separate PR after telling the team (doc 09).
