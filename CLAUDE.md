# Cohort platform

- Python 3.12 only. React + TypeScript frontend, FastAPI backend.
- Repos `platform`, `client1`, `client2`, `client3` are under `JanardhanAIConsultant` and are
  public. Never commit credentials, tokens or personal email addresses.
- `main` is protected: branch, open a pull request, and leave merging to a person.
- `packages/cohort_platform` is the client-installable library: runtime modules only, never
  deployment assets. `backend/` (cohort_api) is the deployable app and is never published.
- Public API is what `cohort_platform/__init__.py` exports; breaking it needs a major version.
- Client repos consume releases and cannot write to this repository.
- One owner per path when using .claude/agents; run security-reviewer before opening a PR.

## Releases
Bump the version in `packages/cohort_platform/pyproject.toml`, merge, then tag `vX.Y.Z`. The
release workflow attaches the wheel. Each client pins the version and wheel URL, then `uv lock`.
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

## Checks
    uv sync --all-packages
    uv run pytest -q && uv run ruff check . && uv run ruff format --check .
    uv run mypy packages/cohort_platform/src backend/src scripts
    uv build --package cohort-platform --wheel -o dist && uv run python scripts/check_wheel.py dist/*.whl
    cd frontend && npm ci && npm run build
