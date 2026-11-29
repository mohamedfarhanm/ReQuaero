# 11. Foundation: Commit Breakdown and Stacked PRs

Owner: the **integration owner** (one person; the other two review). Goal: put the foundation into the repository as 5 small, reviewable, stacked pull requests (15 commits) instead of one giant commit. CI is green at every level.

## 1. The stack

Each PR is based on the previous PR's branch.

| # | Branch | Base | Contents | Commits |
|---|---|---|---|---|
| 1 | `chore/project-setup` | `main` | requirements, env example, pytest config, `config.py`, `utils.py` + tests, CI workflow | 5 |
| 2 | `feat/data-models` | PR 1 | `extensions.py`, `models/` | 2 |
| 3 | `feat/ui-shell` | PR 2 | base template, stylesheet, placeholder pages | 3 |
| 4 | `feat/app-factory` | PR 3 | Blueprint stubs, `create_app`, `run.py`, fixtures, factories, contract/model/smoke tests | 3 |
| 5 | `docs/team-guide` | PR 4 | `docs/`, `scripts/`, README | 2 |

## 2. The 15 commits

1. PR 1 `chore/project-setup`
    1. `chore: add dependencies and env example` (`requirements.txt`, `.env.example`)
    2. `chore: configure pytest and ignore local database files` (`pytest.ini`, `.gitignore`)
    3. `feat(config): add Config and TestConfig with DATABASE_URL handling` (`config.py`)
    4. `feat(utils): add normalize_doi and is_safe_next with tests` (empty `app/__init__.py`, `app/utils.py`, `tests/__init__.py`, `tests/test_utils.py`)
    5. `ci: run pytest on push and pull request` (`.github/workflows/tests.yml`)
2. PR 2 `feat/data-models`
    1. `feat(db): add SQLAlchemy extension instance` (`app/extensions.py`)
    2. `feat(models): add Author, Paper and paper_authors many-to-many` (`app/models/*`)
3. PR 3 `feat/ui-shell`
    1. `feat(ui): add base template with navigation and flash messages`
    2. `feat(ui): add base stylesheet`
    3. `feat(ui): add placeholder filter, author, paper and error templates`
4. PR 4 `feat/app-factory`
    1. `feat(app): add blueprint stubs for authors, papers, filters and reports`
    2. `feat(app): add create_app factory, health check, error handlers and run.py`
    3. `test: add fixtures, factories, contract, model and smoke tests`
5. PR 5 `docs/team-guide`
    1. `docs: add project documentation and helper scripts` (`docs/`, `scripts/`)
    2. `docs: write final README with setup and test instructions`

## 3. Easiest way: run the script

The zip contains `scripts/make_pr_stack.sh`, which builds exactly these branches and commits from the full folder. It only creates **local** branches and commits; it never pushes.

```bash
# 1. Unzip the full foundation somewhere, e.g. ~/ReQuaero-full
# 2. Use a CLEAN clone of the real repository, on main
git clone <your-repo-url> ReQuaero-repo && cd ReQuaero-repo
git switch main
bash ~/ReQuaero-full/scripts/make_pr_stack.sh ~/ReQuaero-full
# 3. Check the result
git log --oneline --graph --all
```

On Windows run it in **Git Bash** (installed with Git for Windows).

Verify each level is green (this is what CI will do):

```bash
for b in chore/project-setup feat/data-models feat/ui-shell feat/app-factory docs/team-guide; do
  git switch -q $b && echo "== $b" && pytest -q
done
```

Expected: PR 1 runs 9 tests (the `test_utils` cases); PR 2 and PR 3 run the same 9 (no new tests); PR 4 and PR 5 run all 29.

## 4. Push and open the stacked PRs

```bash
git push -u origin chore/project-setup feat/data-models feat/ui-shell feat/app-factory docs/team-guide
```

On GitHub open five PRs, each **with its own base**:

| PR | head (compare) | base |
|---|---|---|
| 1/5 | `chore/project-setup` | `main` |
| 2/5 | `feat/data-models` | `chore/project-setup` |
| 3/5 | `feat/ui-shell` | `feat/data-models` |
| 4/5 | `feat/app-factory` | `feat/ui-shell` |
| 5/5 | `docs/team-guide` | `feat/app-factory` |

Title format: `[stack 2/5] feat(models): Author, Paper, paper_authors`. In each description write what it adds and link the next PR. Because every PR is based on the previous branch, each shows only its own diff.

## 5. Review and merge order (bottom up)

1. Reviewers read PR 1, approve; CI is green; merge it (**Create a merge commit** keeps the stack intact; if you must squash, see step 3).
2. GitHub automatically retargets PR 2 to `main` when the PR 1 branch is deleted. Merge PR 2, and so on to PR 5.
3. If you squash-merged a lower PR, the branches above it need rebasing onto the new `main`:

```bash
git fetch origin
git rebase --onto origin/main <old-parent-branch> <next-branch>
git push --force-with-lease
```

4. A fix requested in a lower PR: commit it there, then rebase every branch above it (`git rebase <fixed-branch>` on each, in order) and `git push --force-with-lease`.

## 6. After PR 5 is merged

1. Repo owner turns on branch protection ([doc 09](09_GIT_PR_CI.md), section 7).
2. Every member does the local setup ([doc 02](02_ARCHITECTURE.md), section 7) and runs `pytest -v` (29 passed).
3. Members create their feature branches from the updated `main` and start. Nobody starts a feature branch before PR 5 is merged.

## 7. Doing it by hand (without the script)

For PR 1: `git switch -c chore/project-setup main`, copy the listed files from the full folder, `git add <those files>`, `git commit -m "<message above>"`, repeat per commit. Then `git switch -c feat/data-models` (no base needed: it branches from where you are) and continue the same way.
