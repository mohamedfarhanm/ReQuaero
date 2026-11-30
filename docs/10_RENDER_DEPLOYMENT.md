# 10. Deploying to Render (with PostgreSQL)

Owner: Member 1. Do this after the three modules are merged into `main` and CI is green.

Render's screens and free-plan rules change over time. Where a step below disagrees with what you see, trust the screen and the official guide (Render Docs, "Deploy a Flask App") and keep the same intent.

## 0. Why PostgreSQL

Render's web service filesystem is **ephemeral**: files written at runtime (like a SQLite file) vanish on restart or redeploy. Production therefore uses a Render PostgreSQL database. The same SQLAlchemy models work on both. The free database may expire after a limited time (about 30 days at the time of writing); verify on Render's pricing page and plan the demo date accordingly.

## 1. What the repository already has

| Need | Where |
|---|---|
| Entry point `app` object | `run.py` (`gunicorn run:app`) |
| PostgreSQL driver | `psycopg2-binary` in `requirements.txt` |
| `postgres://` fix | `config.py` converts to `postgresql://` |
| Health endpoint | `/health` |
| Blueprint file (optional) | `render.yaml` (in doc 05, section 8) |

## 2. Option A: Blueprint (fastest)

1. Make sure `render.yaml` is committed on `main`.
2. Create an account at render.com and **connect GitHub** (Account Settings → GitHub).
3. Dashboard → **New → Blueprint** → choose the ReQuaero repository → **Apply**.
4. Render shows the web service `requaero` and the database `requaero-db`. It asks for the value of `UNPAYWALL_EMAIL` (marked `sync: false`): enter a real email address.
5. Wait for the first deploy (the log ends with "Your service is live").

## 3. Option B: manual (if the Blueprint is rejected)

### 3.1 Create the database
1. **New → PostgreSQL**. Name `requaero-db`, region nearest to you, plan **Free**. Create.
2. When it is ready, open it and copy the **Internal Database URL** (use *External* only to connect from your own laptop).

### 3.2 Create the web service
1. **New → Web Service** → connect the repository, branch `main`.
2. Settings:

| Field | Value |
|---|---|
| Name | `requaero` |
| Language / Runtime | Python 3 |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn run:app` |
| Instance type | Free |
| Health Check Path (Advanced) | `/health` |

3. **Environment variables** (Advanced → Add):

| Key | Value |
|---|---|
| `PYTHON_VERSION` | `3.12.3` |
| `SECRET_KEY` | a long random string (generate with `python -c "import secrets; print(secrets.token_hex(32))"`) |
| `DATABASE_URL` | the Internal Database URL from step 3.1 |
| `UNPAYWALL_EMAIL` | a real email address |

4. **Create Web Service**. Auto-deploy on every push to `main` is on by default.

## 4. First-run checks

Open the URL Render shows (like `https://requaero.onrender.com`).

1. `/health` returns `{"status":"ok"}`.
2. `/filter` loads (the tables were created on the first start).
3. Create an author, then a paper from a DOI, filter, export CSV, download a PDF (the demo script, doc 12).
4. Open the Render **Logs** tab while testing and watch for tracebacks.

## 5. Notes about the free plan

- A free web service **sleeps** after inactivity; the first request afterwards takes about a minute. Open the site a few minutes before a demo.
- The free database may be deleted after its time limit. Keep screenshots and a CSV export as proof, and re-create the database (and seed data) if needed.
- To load demo data on Render without shell access, create the authors and papers through the website. (`scripts/seed_demo.py` is for local use.)

## 6. Changing a database column later

`db.create_all()` creates missing tables but does not alter existing ones. If the schema changes after deployment: in the Render dashboard create a new empty PostgreSQL database, update `DATABASE_URL`, and redeploy. (Adding Flask-Migrate is the long-term fix and is listed under future work.)

## 7. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Build fails on `psycopg2` | Make sure `psycopg2-binary` (not `psycopg2`) is in `requirements.txt`; set `PYTHON_VERSION=3.12.3` |
| `ModuleNotFoundError: app` or `run` | Start command must be exactly `gunicorn run:app`, run from the repository root |
| `sqlalchemy.exc.NoSuchModuleError: postgres` | Old URL style; `config.py` already converts it, check you did not overwrite `config.py` |
| `OperationalError: could not connect` | Wrong `DATABASE_URL`, or database and service in different regions (use the Internal URL) |
| Data disappears after redeploy | You are on SQLite: `DATABASE_URL` is missing. Set it |
| Forms say "session expired" or flash messages vanish | `SECRET_KEY` missing or changing; set a fixed value |
| Deploy "live" but 502 | Open Logs; a Python error at import time. Run `gunicorn run:app` locally to reproduce |
| PDF download always fails | Check `UNPAYWALL_EMAIL` is a real address; Unpaywall rejects fake ones |
| Site very slow at first load | Free instance waking up |

## 8. Final deployment checklist

- [ ] Blueprint or manual setup done; service shows **Live**
- [ ] Environment variables set (never committed to Git)
- [ ] `/health`, `/filter`, `/authors/new`, `/papers/new` work on the live URL
- [ ] Live URL written into `README.md`
- [ ] Screenshot of the live site and of the Render dashboard saved for submission
