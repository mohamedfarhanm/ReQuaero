# 04. Shared Contracts (frozen)

These are the agreements between the three modules. They are what lets three people work in parallel without conflicts. **Do not change a contract on your own.** The test file `tests/test_contracts.py` fails if an endpoint name or URL is changed.

To propose a change: tell the team in chat, agree, then send a tiny separate PR that changes the contract, the code that uses it, and this document.

## 1. Endpoints (name, URL, methods, owner)

| Endpoint name (use in `url_for`) | URL | Methods | Owner |
|---|---|---|---|
| `index` | `/` | GET (redirects to `/filter`) | foundation |
| `health` | `/health` | GET (`{"status": "ok"}`) | foundation |
| `filters.filter_page` | `/filter` | GET | M3 |
| `authors.new_author` | `/authors/new` | GET, POST | M1 |
| `authors.view_author` | `/authors/<int:author_id>` | GET | M1 |
| `authors.edit_author` | `/authors/<int:author_id>/edit` | GET, POST | M1 |
| `papers.new_paper` | `/papers/new` | GET, POST | M2 |
| `papers.fetch_metadata` | `/papers/metadata` | POST (JSON reply) | M2 |
| `papers.view_paper` | `/papers/<int:paper_id>` | GET | M2 |
| `papers.edit_paper` | `/papers/<int:paper_id>/edit` | GET, POST | M2 |
| `papers.delete_paper` | `/papers/<int:paper_id>/delete` | POST | M2 |
| `reports.export_csv` | `/reports/export` | GET | M3 |
| `reports.download_pdf` | `/papers/<int:paper_id>/download` | GET | M3 |

The foundation already contains a stub for every endpoint (returns HTTP 501 until its owner implements it). That is why one module's template can safely link to another module's page with `url_for(...)` before that page exists.

## 2. Function contracts

| Function | File | Returns / raises |
|---|---|---|
| `normalize_doi(raw)` | `app/utils.py` | lowercase DOI string, or `None` |
| `is_safe_next(target)` | `app/utils.py` | `True` only for in-app paths such as `/papers/new` |
| `create_author(raw)`, `update_author(author, raw)` | `app/authors/services.py` | `Author`; raises `ValidationError` / `DuplicateEmailError` (both have `.errors` dict) |
| `create_paper(data, author_ids)`, `update_paper(paper, data, author_ids)`, `delete_paper(paper)` | `app/papers/services.py` | `Paper`; raises `ValidationError` / `DuplicateDOIError` (`.errors` dict) |
| `fetch_doi_metadata(doi)` | `app/papers/doi_service.py` | `{"title", "publication_date" (date or None), "venue", "publication_type"}` or `None`. Never raises |
| `query_papers(search, department, date_from, date_to, publication_type)` | `app/filters/services.py` | `list[Paper]`, newest first |
| `filters_from_args(args)` | `app/filters/services.py` | kwargs dict for `query_papers` |
| `find_open_access_pdf(doi)` | `app/reports/services.py` | PDF URL string or `None`. Never raises |
| `download_pdf_bytes(url)` | `app/reports/services.py` | `bytes`; raises `PdfDownloadError` |

Every `ValidationError` has `.errors`, a dict mapping a **form field name** to a message, for example `{"email": "Enter a valid email address."}`. Templates print `errors.get("email")` beside the field.

## 3. Query-string and form field names

### Filter page and CSV export (same names, so the Export button can pass them through)

| Parameter | Meaning | Example |
|---|---|---|
| `q` | search text (title, DOI, author name) | `neural` |
| `department` | exact department name | `Computer Science` |
| `date_from`, `date_to` | ISO dates, inclusive | `2024-01-01` |
| `type` | one of `PUBLICATION_TYPES` | `Journal Article` |

### Author form fields

`name`, `department`, `position`, `email`, `research_areas`, `biography`, and an optional hidden `next`.

### Paper form fields

`title`, `doi`, `publication_date` (`YYYY-MM-DD`), `venue`, `publication_type`, `abstract`, `author_ids` (repeated, one per selected author), and `action` which is one of `save`, `fetch`, `new_author`.

## 4. The new-author round trip (the only cross-module flow)

```
/papers/new  --(button action=new_author)-->  POST saves form in session["paper_draft"]
                                              redirect  /authors/new?next=/papers/new
/authors/new?next=/papers/new  --(save)-->    redirect  /papers/new?author_id=<new id>
/authors/new?next=/papers/new  --(Cancel)-->  link      /papers/new?resume=1
/papers/new?author_id=7  or  ?resume=1 -->    GET reads session["paper_draft"], refills the form,
                                              selects author 7 as well
/papers/new  (plain visit)  -->               clears any old draft, shows an empty form
```

Rules:
- M1 must accept `next` from `request.values`, validate it with `is_safe_next()`, carry it in a hidden input across a failed submit, and append `author_id=<id>` (or `resume=1` for Cancel) to it.
- M2 owns `session["paper_draft"]`. It is a dict: the six text fields plus `author_ids` (list of strings).
- Never put unsaved paper data in the URL.

## 5. Conventions

| Topic | Rule |
|---|---|
| Messages | `flash(text, "success")` or `flash(text, "error")`. `base.html` already renders them |
| Form errors | Re-render the **same template** with HTTP 200, keep the entered values, show `errors` |
| After a successful POST | `redirect(...)` (never render directly) |
| Missing record | `db.get_or_404(Model, id)` |
| Dates | ISO strings `YYYY-MM-DD` in forms and CSV |
| DOI | Store normalized; build links as `https://doi.org/<doi>` |
| Exceptions | Each `services.py` defines its own `ValidationError(ValueError)` with `.errors` |
| HTTP calls | Always `timeout=app.config["HTTP_TIMEOUT"]`; catch `requests.RequestException`; return `None` or raise a module-specific error |
| Tests | Never call real external services; use the `responses` library |
| CSS | Add styles only in your own marked block at the **end** of `style.css`: `/* authors */`, `/* papers */`, `/* filter */` |
| Templates | Every page extends `base.html` and fills `{% block title %}` and `{% block content %}` |

## 6. Template inventory and context variables

| Template | Owner | Rendered by | Variables it expects |
|---|---|---|---|
| `base.html`, `error.html` | foundation | everyone | `error.html`: `code`, `message` |
| `filter.html` | M3 | `filters.filter_page` | `papers`, `stats` (`papers`, `authors`, `departments`), `departments`, `publication_types`, `selected` (the query args) |
| `new_author.html`, `author_edit.html` | M1 | authors routes | `form` (dict of strings), `errors` (dict), `next_url`, `cancel_url`; edit also `author` |
| `_author_form.html` | M1 | included by the two above | same, plus `submit_label` |
| `author_view.html` | M1 | `authors.view_author` | `author` |
| `new_paper.html`, `paper_edit.html` | M2 | papers routes | `values` (dict of strings, `author_ids` list of strings), `errors`, `authors`, `publication_types`; edit also `paper` |
| `_paper_form.html` | M2 | included by the two above | same, plus `mode` (`new` or `edit`) |
| `paper_view.html` | M2 | `papers.view_paper` | `paper` |

## 7. Ownership of shared files

| File | Rule |
|---|---|
| `app/models/*`, `app/utils.py`, `app/__init__.py`, `app/extensions.py`, `config.py` | Frozen. Change only through an agreed tiny PR |
| `app/templates/base.html` | Frozen. Navigation already links to all three pages |
| `app/static/css/style.css` | Each member appends to their own block only |
| `requirements.txt` | A new dependency goes in its own one-line PR |
| `.github/workflows/tests.yml` | Frozen |
| `tests/conftest.py`, `tests/factories.py` | Frozen. Use them, do not edit them |
| `README.md` | Member 1 coordinates; others send small PRs for their section |
