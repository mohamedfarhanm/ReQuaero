# 14. Troubleshooting

## Setup and running

| Symptom | Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: No module named 'app'` when running pytest | not in the repo root, or `pytest.ini` missing | `cd` to the repository root; check `pytest.ini` has `pythonpath = .` |
| `ModuleNotFoundError: flask` | virtual environment not active | `source .venv/bin/activate`, then `pip install -r requirements.txt` |
| `python run.py` prints nothing and exits | wrong directory | run from the repo root |
| `OperationalError: no such column` after changing a model | old local database | delete `instance/requaero.db` and restart |
| `OperationalError: unable to open database file` | `instance/` folder missing | the app creates it; check write permission |
| Port 5000 already in use (macOS AirPlay) | system service | `flask --app run run --port 5001` |
| PowerShell blocks `Activate.ps1` | execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |

## Flask and templates

| Symptom | Cause | Fix |
|---|---|---|
| `BuildError: Could not build url for endpoint ...` | endpoint name mismatch | use the exact names in doc 04 section 1; run `pytest tests/test_contracts.py` |
| HTTP 501 on a page | that endpoint is still a foundation stub | its owner has not merged yet |
| `TemplateNotFound` | template file misnamed or in the wrong folder | files live in `app/templates/` and the name is case-sensitive |
| `jinja2.exceptions.UndefinedError: 'errors' is undefined` | route did not pass the variable | see the variable table in doc 04 section 6 |
| Form submits but nothing is saved | button has no `name="action" value="save"` (papers) or the form has no `method="post"` | check the `<form>` and button |
| Flash message not shown | `SECRET_KEY` not set in production | set it in Render |
| `RuntimeError: Working outside of application context` | database code outside a request | wrap with `with app.app_context():` |

## Database

| Symptom | Cause | Fix |
|---|---|---|
| `IntegrityError: UNIQUE constraint failed: authors.email` | duplicate email reached the DB | the service should catch it; check `validate_author` and lowercase email |
| Duplicate rows in the filter | joined `authors` | use `Paper.authors.any(...)` |
| Authors in the wrong order | `author_order` not written or object not expired | use `_commit_with_order` as in doc 06 |
| `DetachedInstanceError` in tests | model object used after the app context closed | read ids inside the `with` block |

## Tests

| Symptom | Cause | Fix |
|---|---|---|
| `Not all requests have been executed` | registered mock never called, often an invalid DOI | use `10.1000/abc` style DOIs |
| `ConnectionError: Connection refused by Responses` | code called a URL you did not register | add `responses.add(...)` for it, or fix the URL |
| Test passes alone, fails in the full run | shared state or leftover data | every test creates its own data; use the `app` fixture |
| CI fails but local passes | CI uses Python 3.12 and a clean install | `pip install -r requirements.txt` in a fresh venv; check you committed new dependencies |

## Git

| Symptom | Cause | Fix |
|---|---|---|
| `! [rejected] ... (non-fast-forward)` | remote has newer commits | `git pull --rebase`, then push |
| Cannot push to `main` | branch protection (intended) | push a feature branch and open a PR |
| PR shows other people's changes | branch started from an old `main` | `git merge main` (or rebase) and push |
| Committed a secret | `.env` added by accident | rotate the secret, `git rm --cached .env`, commit; ask the team for history cleanup |
| `git add .` added files you do not own | too broad | `git restore --staged <file>`; always add explicit paths |
