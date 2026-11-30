# 09. Git, Pull Requests and CI

Goal: three people work at once with almost no merge conflicts.

## 1. Golden rules

1. Nobody pushes to `main`. Everything goes through a pull request (PR).
2. A PR needs green CI and one approval before it is merged.
3. Edit only files you own (docs 05 to 07). Shared files change only through a tiny separate PR after telling the team.
4. Pull `main` into your branch at least once a day.
5. Small commits, clear messages.

## 2. Branch names

| Branch | Owner | Purpose |
|---|---|---|
| `feature/authors` | M1 | author module |
| `feature/papers` | M2 | paper module |
| `feature/discovery` | M3 | filters, CSV, PDF |
| `feature/deploy-docs` | M1 | Render config, README polish |
| `fix/<short-name>` | anyone | bug fixes |

## 3. Daily routine

```bash
git switch main && git pull                   # latest main
git switch feature/authors                    # your branch
git merge main                                # bring in others' merged work (or: git rebase main)
pytest -v                                     # green before you continue
# ... work ...
git add app/authors tests/test_authors.py     # add only YOUR files, never "git add ."
git commit -m "authors: validate duplicate email"
git push -u origin feature/authors            # first push; later just: git push
```

`git status` before every commit: if a file you do not own appears, stop and undo it with `git restore <file>`.

## 4. Commit messages

Format: `<area>: <what you did>` in the present tense. Examples: `authors: add duplicate email check`, `papers: map Crossref types`, `discovery: export filtered CSV`, `chore:`, `ci:`, `docs:`, `test:`. One idea per commit; roughly 5 to 10 commits per module.

## 5. Opening a pull request

1. Push your branch, open GitHub, click **Compare & pull request**. Base branch: `main`.
2. Title: `authors: author creation, profile and edit`.
3. Description (copy this template):

```markdown
## What
Short list of what this PR adds.

## Files
app/authors/..., tests/test_authors.py

## How to test
1. python run.py  2. open /authors/new  3. ...

## Checklist
- [ ] pytest -v is green
- [ ] Only my files changed
- [ ] Docs/contract unchanged (or updated)
```

4. Request a review. **Review order:** M1 reviews M2, M2 reviews M3, M3 reviews M1.
5. Fix comments with new commits on the same branch. When approved and green, click **Squash and merge**, then delete the branch.

## 6. What a reviewer checks

- Does CI pass? Do the new tests cover the cases in doc 08?
- Only owned files changed? (`Files changed` tab)
- Contracts in doc 04 respected (endpoint names, function names, field names)?
- Validation errors shown, no crash on bad input, external calls have timeouts?
- No secrets, no `print`, no commented-out code.

## 7. GitHub setup (repo owner, once)

1. Repo **Settings → Collaborators**: add the two teammates with *Write* access.
2. **Settings → Branches → Add branch ruleset** (or *Add rule*) for `main`:
   - Require a pull request before merging, 1 approval.
   - Require status checks to pass, select the **test** job (it appears after the first workflow run).
   - Block force pushes.
3. **Settings → General → Pull Requests**: enable *Allow squash merging*, enable *Automatically delete head branches*.

## 8. CI: GitHub Actions

`.github/workflows/tests.yml` runs on every push and pull request to `main`: checkout, Python 3.12, `pip install -r requirements.txt`, `pytest -v`. Open the **Actions** tab to see runs. A red cross on a PR means open the run, read the failing test, fix locally, push again.

**`.github/workflows/tests.yml`**

```yaml
name: ReQuaero Tests

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip
      - run: python -m pip install --upgrade pip
      - run: pip install -r requirements.txt
      - run: pytest -v
```

## 9. Resolving a merge conflict

Conflicts appear when two people edited the same lines (most often `style.css` or `requirements.txt`).

```bash
git switch feature/papers
git merge main                 # says: CONFLICT (content) in app/static/css/style.css
```

Open the file. Markers look like this:

```
<<<<<<< HEAD
/* papers */ ... your lines
=======
/* authors */ ... their lines
>>>>>>> main
```

Keep **both** blocks, delete the three marker lines, then:

```bash
pytest -v
git add app/static/css/style.css
git commit                      # accept the default merge message
git push
```

Avoid most conflicts by following the rule: your CSS only in your marked block at the end of the file, and one-line dependency PRs.

## 10. Undo cheat sheet

| Situation | Command |
|---|---|
| Discard changes in one file | `git restore path/to/file` |
| Unstage a file | `git restore --staged path/to/file` |
| Change the last commit message (not pushed) | `git commit --amend` |
| Committed to `main` by mistake (not pushed) | `git switch -c feature/x` then `git switch main && git reset --hard origin/main` |
| See what changed | `git diff` and `git diff --stat main` |
