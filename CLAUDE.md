# Cohort platform

- Python 3.12 only. React + TypeScript frontend, FastAPI backend.
- Repos `platform`, `client1`, `client2`, `client3` are under `JanardhanAIConsultant` and are
  public. Never commit credentials, tokens or personal email addresses.
- `main` is protected: branch, open a pull request, and leave merging to a person.
- `packages/cohort_platform` holds the platform logic (API, auth, workflow, storage). Clients
  install it and run it in their own apps. Runtime modules only, never deployment assets.
  `backend/` is only the platform team's staging deployment.
- `frontend/src/lib` is the shared UI, released as the `@cohort/ui` package.
- Public API is what `cohort_platform/__init__.py` exports; breaking it needs a major version.
- Each client repo holds a read-only copy of the library and UI source in `platform/`, made by
  `scripts/sync_platform.py` from a release tag. Their CI runs that script from this repo's `main`.
- One owner per path when using .claude/agents; run security-reviewer before opening a PR.

## Releases
Bump the version in the library's `pyproject.toml` and in `frontend/package.json`, merge, then
tag `vX.Y.Z`. The release attaches the wheel and UI package. Clients pin both release URLs.
No migrations yet (tables are created at startup): add Alembic before changing the schema.

## AI PR reviewer
- `scripts/ai_review.py` (Groq) reviews PRs in all four repos and runs from this repo's `main`,
  so a merged change applies everywhere. The secret is `GROQ_API_KEY`.
- The prompt is `INSTRUCTIONS`; tests check its headings and verdict labels.
- The script forces DO NOT MERGE on listed Critical or Important findings, and warns when files
  were not reviewed. Keep both checks. Verdicts are advice.
- Free-tier limits are tight: keep the prompt and this file short.

## Daily PR digest
`scripts/pr_digest.py` covers all four repos. The recipient is the `PR_REPORT_TO` secret. It
sends only when the `DIGEST_SEND` variable is `true`. Never print report contents in Actions logs.
Reports cover the week, Monday to Sunday IST, up to the run; the scheduled Monday run covers the previous week.

## Checks
    uv sync --all-packages
    uv run pytest -q && uv run ruff check . && uv run ruff format --check .
    uv run mypy packages/cohort_platform/src backend/src scripts
    uv build --package cohort-platform --wheel -o dist && uv run python scripts/check_wheel.py dist/*.whl
    cd frontend && npm ci && npm run build
