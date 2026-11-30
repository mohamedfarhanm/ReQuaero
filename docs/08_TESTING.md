# 08. Testing

## 1. Principles

1. Every member writes tests for their own module in their own test files. CI runs all of them.
2. Tests use an **in-memory SQLite** database (`TestConfig`). They never touch `instance/requaero.db` or PostgreSQL.
3. Tests **never call the real internet**. Crossref, Unpaywall and PDF hosts are faked with the `responses` library.
4. A PR is merged only when CI is green.
5. Test the service functions directly (fast, no HTTP) and the pages through the Flask test client.

## 2. What already exists (foundation, 29 tests)

| File | What it checks |
|---|---|
| `tests/conftest.py` | Fixtures `app` (fresh app + empty DB per test) and `client` |
| `tests/factories.py` | `make_author(**overrides)`, `make_paper(authors=[...], **overrides)` |
| `tests/test_utils.py` | `normalize_doi`, `is_safe_next` |
| `tests/test_models.py` | Many-to-many relationship |
| `tests/test_smoke.py` | Pages load, `/` redirects, 404 page |
| `tests/test_contracts.py` | Every agreed endpoint still exists with the agreed URL and method |

## 3. Fixtures and factories

```python
def test_example(app, client):
    with app.app_context():                 # needed for any database or config access
        author = make_author(name="Ada")    # saved and committed
        paper = make_paper(authors=[author], title="X", doi="10.1000/x")
    response = client.get("/filter")        # a request through the whole app
    assert response.status_code == 200
```

Rules: database code outside a request needs `with app.app_context():`. Read `author.author_id` **inside** the block (objects detach afterwards), and use the id after it.

## 4. Mocking HTTP with `responses`

```python
import responses

@responses.activate                       # blocks real network, serves what you register
def test_crossref(app):
    responses.add(responses.GET, "https://api.crossref.org/works/10.1000/abc",
                  json={"message": {"title": ["T"]}})
    ...

responses.add(responses.GET, URL, status=404)                 # server error
responses.add(responses.GET, URL, body=requests.Timeout())    # timeout
responses.add(responses.GET, URL, body=b"%PDF-1.4 fake")      # binary body
```

Use realistic DOIs (`10.1000/abc`); `10.1/abc` is invalid by design. If a registered response is never called, `responses.RequestsMock()` fails the test; this is how you catch "my code never made the request".

## 5. Test inventory (what must exist)

| File | Owner | Cases |
|---|---|---|
| `test_authors.py` | M1 | valid create; each required field missing; invalid emails; duplicate email in other capitalisation; edit keeps own email but rejects another's; POST redirects to `/filter`; error re-render keeps values; `next` adds `author_id`; unsafe `next` ignored; Cancel link `?resume=1`; profile lists papers; unknown id 404; edit saves |
| `test_doi.py` | M2 | Crossref mapping; missing month/day; print date preferred; type mapping for 4 types; 404 returns None; timeout returns None; bad JSON returns None; invalid DOI makes no HTTP call |
| `test_papers.py` | M2 | several authors keep order; missing required fields; bad type; no authors; unknown author; DOI normalized and duplicate rejected; invalid DOI; update and delete; save redirects; error keeps values; `fetch` prefills without saving; failed fetch message; new-author round trip; stale draft cleared; metadata JSON endpoint; detail/edit/delete pages |
| `test_filters.py` | M3 | no filters newest first; department without duplicates; date range inclusive; type and combination; search title/DOI/author; helpers (`get_departments`, `get_stats`, `parse_date`, `filters_from_args`); page keeps selected values; empty state; invalid date ignored |
| `test_reports.py` | M3 | CSV headers/rows/filters; formula-injection guard; Unpaywall best location; fallback location; not-open-access / no URL / timeout / junk DOI; URL guard; download success; not OA message; non-PDF, HTTP 403, timeout; too large; no DOI and missing paper |
| `test_integration.py` | M3 (after merge) | the full user journey below |

The complete code of each file is in the member guides (docs 05, 06, 07).

## 6. The integration test (add after all three modules are merged)

It proves that the modules fit together: draft round trip, save, filter, CSV, PDF.

**`tests/test_integration.py`**

```python
"""End-to-end happy path across all three modules. Added during the integration phase (docs/09)."""
import responses

AUTHOR = {"name": "Ada Lovelace", "department": "Computer Science", "position": "Professor",
          "email": "ada@example.edu", "research_areas": "Algorithms"}


@responses.activate
def test_full_user_journey(client):
    # 1. Start a paper, realise the author is missing, create the author, come back
    r = client.post("/papers/new", data={"title": "Engines", "doi": "", "publication_date": "2024-01-02",
                                         "venue": "Royal Society", "publication_type": "Journal Article",
                                         "action": "new_author"})
    assert r.headers["Location"].startswith("/authors/new?next=")
    r = client.post("/authors/new", data={**AUTHOR, "next": "/papers/new"})
    back_url = r.headers["Location"]
    assert back_url.startswith("/papers/new?author_id=")
    form_page = client.get(back_url)
    assert b"Engines" in form_page.data and b"Ada Lovelace" in form_page.data
    author_id = back_url.split("=")[1]

    # 2. Save the paper
    r = client.post("/papers/new", data={"title": "Engines", "doi": "https://doi.org/10.1000/oa",
                                         "publication_date": "2024-01-02", "venue": "Royal Society",
                                         "publication_type": "Journal Article",
                                         "author_ids": [author_id], "action": "save"})
    assert r.status_code == 302

    # 3. It shows up in the filter page and the CSV, with the same filters
    assert b"Engines" in client.get("/filter?department=Computer+Science&type=Journal+Article").data
    assert b"Engines" in client.get("/reports/export?department=Computer+Science").data
    assert b"Engines" not in client.get("/filter?department=Electrical").data

    # 4. Free PDF download works
    responses.add(responses.GET, "https://api.unpaywall.org/v2/10.1000/oa",
                  json={"is_oa": True, "best_oa_location": {"url_for_pdf": "https://repo.example.org/x.pdf"}})
    responses.add(responses.GET, "https://repo.example.org/x.pdf", body=b"%PDF-1.4 ok")
    assert client.get("/papers/1/download").data.startswith(b"%PDF")
```

## 7. Running tests

```bash
pytest -v                          # everything
pytest tests/test_authors.py -v    # one file
pytest -k duplicate -v             # tests whose name contains "duplicate"
pytest -x                          # stop at first failure
pytest --lf                        # re-run only the last failures
```

## 8. When a test fails

1. Read the **last** lines of the traceback first (the actual assertion).
2. `E   assert ... == ...` shows expected versus actual.
3. Add `print(response.data.decode())` before the assert to see the HTML.
4. A `DetachedInstanceError` means you used a model object outside `with app.app_context():`.
5. `AssertionError: Not all requests have been executed` means your code never called the URL you registered (often an invalid DOI).
6. A test that passes alone but fails in the full run shares state; every test must create its own data.
