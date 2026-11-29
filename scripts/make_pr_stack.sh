#!/usr/bin/env bash
# Builds the 5 stacked foundation branches (15 commits) inside YOUR git clone of the repo.
#
# Usage (run from the root of your clean clone, on `main`):
#     bash /path/to/full-foundation/scripts/make_pr_stack.sh /path/to/full-foundation
#
# It only creates local branches and commits. It never pushes. Push them yourself (docs/11).
set -euo pipefail

SRC="${1:?Usage: make_pr_stack.sh <path to the unzipped full foundation folder>}"
[ -d "$SRC/app" ] || { echo "'$SRC' does not look like the foundation folder (no app/)"; exit 1; }
[ -z "$(git status --porcelain)" ] || { echo "Working tree not clean. Commit or stash first."; exit 1; }
git switch -q main

commit() {   # commit "message" file1 file2 ...   (files are copied from $SRC then committed)
  local msg="$1"; shift
  for f in "$@"; do mkdir -p "$(dirname "$f")"; cp -r "$SRC/$f" "$f"; done
  git add -- "$@"
  git commit -q -m "$msg"
  echo "  committed: $msg"
}

echo "PR 1/5  chore/project-setup"
git switch -q -c chore/project-setup main
commit "chore: add dependencies and env example" requirements.txt .env.example
commit "chore: configure pytest and ignore local database files" pytest.ini .gitignore
commit "feat(config): add Config and TestConfig with DATABASE_URL handling" config.py
mkdir -p app tests && : > app/__init__.py && : > tests/__init__.py
cp "$SRC/app/utils.py" app/utils.py; cp "$SRC/tests/test_utils.py" tests/test_utils.py
git add app/__init__.py app/utils.py tests/__init__.py tests/test_utils.py
git commit -q -m "feat(utils): add normalize_doi and is_safe_next with tests"; echo "  committed: feat(utils): add normalize_doi and is_safe_next with tests"
commit "ci: run pytest on push and pull request" .github/workflows/tests.yml

echo "PR 2/5  feat/data-models"
git switch -q -c feat/data-models
commit "feat(db): add SQLAlchemy extension instance" app/extensions.py
commit "feat(models): add Author, Paper and paper_authors many-to-many" \
  app/models/__init__.py app/models/author.py app/models/paper.py

echo "PR 3/5  feat/ui-shell"
git switch -q -c feat/ui-shell
commit "feat(ui): add base template with navigation and flash messages" app/templates/base.html
commit "feat(ui): add base stylesheet" app/static/css/style.css app/static/js/main.js
commit "feat(ui): add placeholder filter, author, paper and error templates" \
  app/templates/error.html app/templates/filter.html app/templates/new_author.html app/templates/new_paper.html

echo "PR 4/5  feat/app-factory"
git switch -q -c feat/app-factory
commit "feat(app): add blueprint stubs for authors, papers, filters and reports" \
  app/authors/__init__.py app/authors/routes.py \
  app/papers/__init__.py app/papers/routes.py app/papers/services.py app/papers/doi_service.py \
  app/filters/__init__.py app/filters/routes.py app/filters/services.py \
  app/reports/__init__.py app/reports/routes.py
commit "feat(app): add create_app factory, health check, error handlers and run.py" app/__init__.py run.py
commit "test: add fixtures, factories, contract, model and smoke tests" \
  tests/conftest.py tests/factories.py tests/test_contracts.py tests/test_models.py tests/test_smoke.py

echo "PR 5/5  docs/team-guide"
git switch -q -c docs/team-guide
commit "docs: add project documentation and helper scripts" docs scripts
commit "docs: write final README with setup and test instructions" README.md

echo
echo "Done. Branches (each is based on the one before it):"
git log --oneline --graph --decorate -n 20
