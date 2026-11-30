# ReQuaero Documentation Index

Read the documents in this order. Every document is written so that a person (or an AI assistant) with no other context can follow it.

| # | Document | Who reads it | What it gives you |
|---|---|---|---|
| 01 | [Project overview](01_PROJECT_OVERVIEW.md) | Everyone | What we build, what we do not build, requirement-to-feature map |
| 02 | [Architecture](02_ARCHITECTURE.md) | Everyone | Folder layout, request flow, layering rules, tools, local setup |
| 03 | [Database](03_DATABASE.md) | Everyone | Tables, columns, relationships, how to inspect and reset |
| 04 | [Shared contracts](04_SHARED_CONTRACTS.md) | Everyone | The frozen interfaces between the three modules |
| 05 | [Member 1: Authors](05_MEMBER1_AUTHORS.md) | Member 1 | Step-by-step build with full tested code |
| 06 | [Member 2: Papers and DOI](06_MEMBER2_PAPERS_DOI.md) | Member 2 | Step-by-step build with full tested code |
| 07 | [Member 3: Filters, CSV, PDF](07_MEMBER3_DISCOVERY.md) | Member 3 | Step-by-step build with full tested code |
| 08 | [Testing](08_TESTING.md) | Everyone | Fixtures, mocking, every test case, integration test |
| 09 | [Git, PRs and CI](09_GIT_PR_CI.md) | Everyone | Branching, review, branch protection, conflict handling |
| 10 | [Render deployment](10_RENDER_DEPLOYMENT.md) | Member 1 | Click-by-click deployment with PostgreSQL |
| 11 | [Foundation PR stack](11_FOUNDATION_PR_STACK.md) | Integration owner | 5 stacked PRs, 15 commits, with a script |
| 12 | [Demo and submission](12_DEMO_AND_SUBMISSION.md) | Everyone | Demo script, screenshots, viva questions |
| 13 | [Prompts](13_PROMPTS.md) | Everyone | Ready-to-paste prompt for each member |
| 14 | [Troubleshooting](14_TROUBLESHOOTING.md) | Everyone | Common errors and fixes |

## The one-paragraph summary

ReQuaero is a Flask monolith with four Blueprints (`filters`, `authors`, `papers`, `reports`), one SQLAlchemy database with three tables (`authors`, `papers`, `paper_authors`), server-rendered Jinja templates, pytest tests with mocked HTTP, GitHub Actions CI, and a Render deployment on PostgreSQL. The foundation (app factory, models, shared helpers, templates shell, CI, 29 tests) is already written. Each member then fills in their own module without touching anyone else's files.

## Status legend used in the module guides

- **Reference code** blocks are complete, tested files. In this project they were run against the foundation and pass (96 tests). You may copy them, or write your own as long as the contracts in document 04 and the test cases in document 08 are satisfied.
- **Checklist** boxes mark what must be true before you open your pull request.
