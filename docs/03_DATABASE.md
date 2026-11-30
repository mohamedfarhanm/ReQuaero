# 03. Database

One relational database, three tables. The models are **frozen**: they already exist in `app/models/`. Do not edit them; if you believe a change is needed, stop and ask the team (see doc 09).

## 1. Entity relationship

```
authors (1) ----< paper_authors >---- (1) papers
   author_id PK        paper_id  PK,FK         paper_id PK
   name                author_id PK,FK         title
   department          author_order            doi (unique, nullable)
   position                                    publication_date
   email (unique)                              venue
   research_areas                              publication_type
   biography                                   abstract
   created_at                                  created_at
```

One author has many papers, one paper has many authors. `paper_authors` stores each pairing once (composite primary key) plus `author_order`, the position of the author on the paper (0 is first author).

## 2. Tables

### authors

| Column | Type | Rules |
|---|---|---|
| `author_id` | Integer | Primary key, auto-increment |
| `name` | String(150) | Required |
| `department` | String(150) | Required. This is the "faculty" used by the filter |
| `position` | String(100) | Required |
| `email` | String(255) | Required, **unique**, stored **lowercase** |
| `research_areas` | Text | Required, comma-separated text |
| `biography` | Text | Optional (store `NULL`, not an empty string) |
| `created_at` | DateTime | Set automatically (UTC) |

### papers

| Column | Type | Rules |
|---|---|---|
| `paper_id` | Integer | Primary key |
| `title` | String(500) | Required |
| `doi` | String(255) | **Unique**, nullable. Always stored **normalized** (see below) |
| `publication_date` | Date | Required |
| `venue` | String(255) | Required (journal or conference name) |
| `publication_type` | String(50) | Must be one of `PUBLICATION_TYPES` |
| `abstract` | Text | Optional |
| `created_at` | DateTime | Set automatically. Different from `publication_date` |

`PUBLICATION_TYPES = ["Journal Article", "Conference Paper", "Book Chapter", "Review Article", "Book", "Other"]` (import it from `app.models`).

### paper_authors

| Column | Type | Rules |
|---|---|---|
| `paper_id` | Integer | FK to `papers.paper_id`, part of the primary key |
| `author_id` | Integer | FK to `authors.author_id`, part of the primary key |
| `author_order` | Integer | Not null, default 0 |

## 3. Using the relationships

```python
paper.authors          # list[Author], already sorted by paper_authors.author_order
author.papers          # list[Paper]
paper.authors = [a, b] # replaces the links; SQLAlchemy inserts/deletes link rows
db.session.delete(paper)   # also removes the link rows automatically
```

`author_order` is **not** written by simply assigning `paper.authors`; the link rows get the default 0. The papers service therefore updates `author_order` explicitly after a flush (code in doc 06). Reading `paper.authors` after `db.session.expire(paper)` returns the authors in the stored order.

## 4. DOI normalization

Users type DOIs in many forms. Always call `app.utils.normalize_doi()` before comparing or saving.

| Input | Result |
|---|---|
| `10.1038/S41586-020-2649-2` | `10.1038/s41586-020-2649-2` |
| `https://doi.org/10.1038/s41586-020-2649-2` | `10.1038/s41586-020-2649-2` |
| `http://dx.doi.org/10.1038/s41586-020-2649-2` | same |
| `doi: 10.1038/s41586-020-2649-2` | same |
| `hello`, empty, `10.1/abc` (registrant must be 4 to 9 digits) | `None` |

## 5. Inspecting and resetting the local database

```bash
# open the SQLite file (install sqlite3 or use "DB Browser for SQLite")
sqlite3 instance/requaero.db
sqlite> .tables
sqlite> SELECT paper_id, title, doi FROM papers;
sqlite> .quit

# start from scratch (safe, local only)
rm instance/requaero.db        # Windows: del instance\requaero.db
python run.py                  # tables are recreated automatically
```

## 6. Local SQLite versus Render PostgreSQL

The same models run on both. Differences to remember:

- `ILIKE` in `query_papers` works on PostgreSQL; SQLAlchemy's `.ilike()` emulates it on SQLite. Always use `.ilike()`, never raw `LIKE` for case-insensitive search.
- Render's free PostgreSQL has a time limit (see doc 10); the web service filesystem is ephemeral, so **never** use SQLite in production.
- If a column is added after the first deploy, `db.create_all()` does not alter existing tables. For the demo, drop and recreate the database on Render (or add Flask-Migrate later).
