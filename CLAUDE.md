# Cohort platform

- Python 3.12 only. React + TypeScript frontend, FastAPI backend.
- `packages/cohort_platform` is the client-installable library: runtime modules only, never
  deployment assets. `backend/` (cohort_api) is the deployable app and is never published.
- Public API is what `cohort_platform/__init__.py` exports; breaking it needs a major version.
- Client repos consume releases and cannot write to this repository.
- Daily PR digest covers platform, client1, client2, client3; recipient is the PR_REPORT_TO secret.
- Never commit credentials, tokens or personal email addresses: this repository is public.
- One owner per path when using .claude/agents; run security-reviewer before opening a PR.

## Checks
    uv sync --all-packages
    uv run pytest -q && uv run ruff check . && uv run ruff format --check .
    uv run mypy packages/cohort_platform/src backend/src scripts
    uv build --package cohort-platform --wheel -o dist && uv run python scripts/check_wheel.py dist/*.whl
    cd frontend && npm ci && npm run build
