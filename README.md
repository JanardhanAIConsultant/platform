# Cohort platform

Canonical shared source for client1, client2 and client3.

## What clients get
- **Python package `cohort-platform`:** the API, authentication, workflow and storage. Each client
  runs it in its own app, with its own database and keys.
- **UI package `@cohort/ui`:** the React screen, shown with the client's title and content.

    from cohort_platform import Settings, create_app
    app = create_app(Settings(), respond=my_step, routers=[my_router])

## How the application works

![Animated diagram of a request going from the screen to the API, workflow and database, and back](docs/application-flow.svg)

1. **Screen:** you enter an access token and a message, then press **Run**.
2. **API:** `POST /api/run` checks the token. A wrong or missing one gets `401`, and a message
   that is empty or over 4000 characters is rejected.
3. **Workflow:** one LangGraph step produces the reply, from the model or from the client's own
   `respond` function.
4. **Database:** the message and reply are saved under the token's name, so each name sees only
   its own history.
5. **Reply:** the answer comes back and appears on the screen.

| Route | Token | Returns |
|---|---|---|
| `POST /api/run` | required | the new reply and its id |
| `GET /api/runs` | required | your last 50 replies |
| `GET /health` | not needed | `{"status": "ok"}` |

Routes a client adds through `routers=` also require a token.

## Run locally
    uv sync --all-packages
    COHORT_API_TOKENS='{"dev-token":"dev"}' uv run uvicorn cohort_api.main:create_app --factory
    cd frontend && npm install && npm run dev

Staging with Postgres: `docker compose -f deploy/compose.yaml up --build`.
Without `COHORT_OPENAI_API_KEY` the workflow echoes its input.

## Client copies
Each client keeps this source, read-only, in its `platform/` folder. To update one:

    git clone --branch vX.Y.Z https://github.com/JanardhanAIConsultant/platform release
    python scripts/sync_platform.py release ../client1

## Release
Bump the version in `packages/cohort_platform/pyproject.toml` and `frontend/package.json`,
merge, then tag `vX.Y.Z`.

## Secrets and variables
| Name | Kind | Used by |
|---|---|---|
| GROQ_API_KEY | secret | AI review (all four repos) |
| GROQ_MODEL, GROQ_MAX_CHARS, GROQ_MAX_TOKENS | variable, optional | AI review model and size limits |
| PR_REPORT_TO | secret | digest recipient |
| SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM | secret | digest delivery |
| DIGEST_GH_TOKEN | secret, optional | read-only fine-grained token (pull requests, checks) |
| DIGEST_SEND | variable | set to `true` to send; otherwise the report is only printed |
