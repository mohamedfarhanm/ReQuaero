# 13. Prompts for Each Member

How to use: open a new chat with your AI assistant, attach (or let it read) the repository and the `docs/` folder, and paste **your** prompt exactly. If the assistant works in your repository (for example Claude Code), it can read the files itself; otherwise paste the contents of the documents named in the prompt.

Every prompt follows the same shape: role, what to read, which branch, which files are allowed, ordered steps with tests, and the finish line. Do not shorten them.

---

## Prompt A: Integration owner (foundation PR stack)

```text
I am the integration owner of ReQuaero, a Flask research-paper manager built by a team of 3. The full foundation folder is at <PATH_TO_FULL_FOUNDATION> and my clean clone of the repository is at <PATH_TO_CLONE> on branch main.

Read docs/11_FOUNDATION_PR_STACK.md and scripts/make_pr_stack.sh first.

Task: create the 5 stacked branches and 15 commits exactly as the document describes, by running the script from the clone. Then, for every branch in order, run `pytest -q` and report the number of passed tests (expected 9, 9, 9, 29, 29). Do not push. Print `git log --oneline --graph --all`. If any step fails, stop and show me the error instead of improvising. Finally give me the exact `git push` command and the five PR titles and bases from section 4 of the document.
```

---

## Prompt B: Member 1 (Authors, then deployment and README)

```text
I am Member 1 of a 3-person team building ReQuaero, a Flask research-paper manager. The foundation (app factory, models, shared helpers, templates shell, CI, 29 tests) is already merged in this repository.

READ FIRST, completely and in this order: docs/04_SHARED_CONTRACTS.md, docs/03_DATABASE.md, docs/05_MEMBER1_AUTHORS.md, docs/08_TESTING.md, docs/09_GIT_PR_CI.md.

Work on a new branch named feature/authors, created from the latest main.

STRICT FILE RULES. You may create or edit only: app/authors/services.py, app/authors/routes.py, app/templates/new_author.html, app/templates/author_edit.html, app/templates/author_view.html, app/templates/_author_form.html, tests/test_authors.py, and a block marked /* authors */ appended at the END of app/static/css/style.css. Do NOT change models, utils.py, base.html, config.py, app/__init__.py, tests/conftest.py, tests/factories.py, requirements.txt, the workflow, or any other member's folder. If you believe one of those must change, STOP and tell me why instead of changing it.

STEPS, in order, running `pytest -v` after each and fixing failures before moving on:
1. app/authors/services.py: clean_author_data, validate_author, create_author, update_author, ValidationError (with an .errors dict), DuplicateEmailError. Follow the rules in section 2 of docs/05 (trim, lowercase email, required fields, length limits, email shape, duplicate email case-insensitive, own email allowed on edit, IntegrityError rollback).
2. app/authors/routes.py: GET/POST /authors/new with ?next= handling (validate with utils.is_safe_next, hidden input, redirect to next?author_id=<id>, Cancel to next?resume=1), GET /authors/<id>, GET/POST /authors/<id>/edit. Keep the endpoint names authors.new_author, authors.view_author, authors.edit_author.
3. Templates exactly as listed in section 4 of docs/05.
4. tests/test_authors.py covering every case listed for it in docs/08 section 5.
The docs contain complete reference code for each file. You may use it, but you must understand it and everything must pass.

FINISH LINE: `pytest -v` fully green (the foundation tests too); `git diff --stat main` shows only the allowed files; make small commits named `authors: <what>`; then give me (a) the list of commands to push, and (b) a pull request description using the template in docs/09 section 5, stating that it needs review from Member 3.

PHASE 2 (only after I tell you Member 2's and Member 3's modules are merged into main): create branch feature/deploy-docs from main. Add render.yaml (docs/05 section 8), follow docs/10_RENDER_DEPLOYMENT.md step by step and explain to me each click I must do in the Render dashboard, add tests/test_integration.py from docs/08 section 6 if missing and make it pass, then finish README.md placeholders (live URL, screenshots, team names) and walk me through docs/12_DEMO_AND_SUBMISSION.md.
```

---

## Prompt C: Member 2 (Papers and DOI)

```text
I am Member 2 of a 3-person team building ReQuaero, a Flask research-paper manager. The foundation (app factory, models, shared helpers, templates shell, CI, 29 tests) is already merged in this repository.

READ FIRST, completely and in this order: docs/04_SHARED_CONTRACTS.md, docs/03_DATABASE.md, docs/06_MEMBER2_PAPERS_DOI.md, docs/08_TESTING.md, docs/09_GIT_PR_CI.md.

Work on a new branch named feature/papers, created from the latest main.

STRICT FILE RULES. You may create or edit only: app/papers/doi_service.py, app/papers/services.py, app/papers/routes.py, app/templates/new_paper.html, app/templates/paper_edit.html, app/templates/paper_view.html, app/templates/_paper_form.html, tests/test_doi.py, tests/test_papers.py, and a block marked /* papers */ appended at the END of app/static/css/style.css. Do NOT change models, utils.py, base.html, config.py, app/__init__.py, tests/conftest.py, tests/factories.py, requirements.txt, the workflow, or any other member's folder. If you believe one of those must change, STOP and tell me why.

IMPORTANT: tests must NEVER call the real Crossref or any real URL. Fake HTTP with the `responses` library. Use realistic DOIs such as 10.1000/abc (the registrant part needs 4 to 9 digits; 10.1/abc is invalid by design).

STEPS, in order, running `pytest -v` after each and fixing failures before moving on:
1. app/papers/doi_service.py: fetch_doi_metadata(doi) using Crossref with timeout and User-Agent, the field mapping in section 2 of docs/06, returning None on every failure (never raising).
2. app/papers/services.py: validation, normalized DOI, DuplicateDOIError, authors stored in selection order via author_order, one transaction with rollback, create_paper, update_paper, delete_paper, find_paper_by_doi.
3. app/papers/routes.py: /papers/new with the three buttons (action=fetch, new_author, save) and the session["paper_draft"] round trip (draft used only when the URL has author_id or resume), POST /papers/metadata (JSON), /papers/<id>, edit, delete. Keep endpoint names papers.new_paper, papers.fetch_metadata, papers.view_paper, papers.edit_paper, papers.delete_paper.
4. Templates exactly as listed in section 5 of docs/06.
5. tests/test_doi.py and tests/test_papers.py covering every case listed for them in docs/08 section 5.
The docs contain complete reference code for each file. You may use it, but you must understand it and everything must pass.

FINISH LINE: `pytest -v` fully green (foundation tests too); `git diff --stat main` shows only allowed files; small commits named `papers: <what>`; then give me (a) the push commands and (b) a pull request description using the template in docs/09 section 5, stating that it needs review from Member 1.
```

---

## Prompt D: Member 3 (Filters, CSV, PDF)

```text
I am Member 3 of a 3-person team building ReQuaero, a Flask research-paper manager. The foundation (app factory, models, shared helpers, templates shell, CI, 29 tests) is already merged in this repository.

READ FIRST, completely and in this order: docs/04_SHARED_CONTRACTS.md, docs/03_DATABASE.md, docs/07_MEMBER3_DISCOVERY.md, docs/08_TESTING.md, docs/09_GIT_PR_CI.md.

Work on a new branch named feature/discovery, created from the latest main.

STRICT FILE RULES. You may create or edit only: app/filters/services.py, app/filters/routes.py, app/reports/services.py, app/reports/routes.py, app/templates/filter.html, tests/test_filters.py, tests/test_reports.py, and a block marked /* filter */ appended at the END of app/static/css/style.css. Do NOT change models, utils.py, base.html, config.py, app/__init__.py, tests/conftest.py, tests/factories.py, requirements.txt, the workflow, or any other member's folder. If you believe one of those must change, STOP and tell me why.

IMPORTANT: tests must NEVER call the real Unpaywall or any publisher URL; fake HTTP with the `responses` library. Only open-access PDFs may ever be downloaded; never try to bypass a paywall or login. Build your test data with make_author and make_paper from tests/factories.py; you do not need the other modules to be finished.

STEPS, in order, running `pytest -v` after each and fixing failures before moving on:
1. app/filters/services.py: parse_date, filters_from_args, query_papers (AND of all filters, department via Paper.authors.any(...) to avoid duplicate rows, inclusive dates, invalid dates ignored, search on title/DOI/author, newest first), get_departments, get_stats.
2. app/filters/routes.py and app/templates/filter.html: stat cards, filter form that keeps its values, results table, empty state, Export CSV button carrying the same parameters. Endpoint name must stay filters.filter_page.
3. app/reports/services.py: find_open_access_pdf via Unpaywall, is_allowed_url (https only, no localhost or private IPs), download_pdf_bytes (timeout, redirect check, size limit, %PDF check), PdfDownloadError.
4. app/reports/routes.py: GET /reports/export (CSV with the exact headers in docs/07, same query_papers as the page, formula-injection guard) and GET /papers/<id>/download with friendly flash messages for every failure. Keep endpoint names reports.export_csv and reports.download_pdf.
5. tests/test_filters.py and tests/test_reports.py covering every case listed for them in docs/08 section 5.
The docs contain complete reference code for each file. You may use it, but you must understand it and everything must pass.

FINISH LINE: `pytest -v` fully green (foundation tests too); `git diff --stat main` shows only allowed files; small commits named `discovery: <what>`; then give me (a) the push commands and (b) a pull request description using the template in docs/09 section 5, stating that it needs review from Member 2.

LAST STEP (only after I tell you all three modules are merged): add tests/test_integration.py from docs/08 section 6 on a new branch fix/integration-test, make it pass, and report the result.
```

---

## Prompt E: Whole team, final check before submission

```text
We are the ReQuaero team. Everything is merged into main. Read README.md and all documents in docs/.

Run the full test suite and report the count. Start the app locally with `python scripts/seed_demo.py` followed by `python run.py` and check each endpoint in docs/04 section 1 by name and URL. Check these specific behaviours and list any that fail: duplicate email rejected; duplicate DOI rejected; new-author round trip keeps the paper draft; filter by department, date range and type combine correctly; CSV equals the filtered table; PDF download shows a friendly message when no free PDF exists; unsafe ?next= is ignored. Then check docs/12 section 4 (submission checklist), including that no .env or database file is tracked by Git. Report problems as a short numbered list with the file and line of the cause. Do not change files unless I ask.
```
