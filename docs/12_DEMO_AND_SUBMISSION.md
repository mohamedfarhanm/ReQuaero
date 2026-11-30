# 12. Demo and Submission

## 1. Prepare the demo data (5 minutes)

Use the deployed site (or local). Create through the forms:

1. Authors: two in *Computer Science*, one in *Electrical Engineering*.
2. Papers: one from a DOI via **Fetch details** (example `10.1038/s41586-020-2649-2`, check it opens free access before the demo), one typed manually without a DOI, one conference paper.

If demonstrating locally you can instead run `python scripts/seed_demo.py` for sample data.

## 2. Demo script (about 5 minutes)

| Step | Say / do | Shows requirement |
|---|---|---|
| 1 | Open `/filter`: three stat cards and the table | filtering page |
| 2 | Click **Add Paper**, type a title, click **+ Create New Author** | new-author flow |
| 3 | Create the author; you return with your title kept and the author selected | smooth round trip |
| 4 | Enter a DOI, click **Fetch details from DOI**, review, **Save Paper** | DOI instead of upload |
| 5 | Save the same DOI again: duplicate message | validation |
| 6 | On `/filter` filter by Faculty, date range, type; click **Reset** | filtering |
| 7 | Click **Export CSV** with a filter on; open the file | export reports |
| 8 | Open a paper with a free DOI, **Download PDF** | DOI download |
| 9 | Open a paywalled DOI: friendly "No freely accessible PDF found" | graceful failure |
| 10 | Show GitHub: PR list, green Actions run, branch protection | collaboration and CI |
| 11 | Show the Render dashboard and the live URL | deployment |

## 3. Evidence to collect (screenshots)

- [ ] `/filter` (with filters applied) · `/authors/new` · `/papers/new`
- [ ] Paper detail page and author profile page
- [ ] The opened CSV file
- [ ] A downloaded PDF opening
- [ ] GitHub Actions: green run with the pytest output
- [ ] GitHub: merged pull requests, contributor graph (all three have commits)
- [ ] Render: service **Live**, environment variable names (hide values), the database
- [ ] Terminal: `pytest -v` fully green

## 4. Submission checklist

- [ ] Repository link; `main` contains everything
- [ ] README complete: live URL, screenshots, team names filled
- [ ] `docs/` folder present
- [ ] Tests pass on CI
- [ ] No `.env`, no secrets, no database file in Git (`git ls-files | grep -E "\.env$|\.db$"` prints nothing)
- [ ] Each member can explain their module and one other

## 5. Likely viva questions and short answers

| Question | Answer |
|---|---|
| Why one database with three tables? | Papers and authors are many-to-many, which needs a link table; two databases cannot enforce it |
| Why Blueprints? | Each member owns one folder, so fewer merge conflicts |
| Why services separate from routes? | Logic can be unit tested without HTTP, and routes stay thin |
| Why not SQLite on Render? | Render's filesystem is ephemeral; data would be lost on restart |
| What is a DOI and why two APIs? | An identifier, not a file. Crossref gives metadata, Unpaywall finds legal free PDFs |
| How do you prevent paywall abuse? | Only Unpaywall-confirmed open-access URLs are fetched; no login or paywall handling at all |
| How is the redirect after creating an author kept safe? | `is_safe_next` allows only in-app relative paths |
| How do you test external APIs? | `responses` fakes them; tests never use the network |
| What does CI do? | On every push and PR it installs dependencies and runs pytest; merging requires green |
| What would you add next? | Login, Flask-Migrate, pagination, DataCite fallback, PDF reports |
| Why duplicate rows were a risk in the filter? | A join returns one row per author; `.any()` uses an EXISTS test so each paper appears once |
