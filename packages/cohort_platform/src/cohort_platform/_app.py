import secrets
from collections.abc import Callable, Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from cohort_platform import _db as db
from cohort_platform._models import RunResult
from cohort_platform._settings import Settings
from cohort_platform._workflow import build_workflow


class RunRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


def create_app(
    settings: Settings | None = None,
    *,
    respond: Callable[[str], str] | None = None,
    routers: Sequence[APIRouter] = (),
) -> FastAPI:
    """Build the platform app.

    respond replaces the workflow step (text in, reply out). routers adds client routes,
    which require a valid token like the built-in ones.
    """
    settings = settings or Settings()
    engine = db.connect(settings.database_url)
    workflow = build_workflow(settings, respond)
    bearer = HTTPBearer(auto_error=False)
    app = FastAPI(title="Cohort Platform API")

    def tenant(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> str:
        if credentials:
            given = credentials.credentials.encode()
            for token, name in settings.api_tokens.items():
                if secrets.compare_digest(given, token.encode()):
                    return name
        raise HTTPException(401, "Invalid or missing token")

    Tenant = Annotated[str, Depends(tenant)]

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/run")
    def run(request: RunRequest, who: Tenant) -> RunResult:
        output = workflow.invoke({"text": request.text, "output": ""})["output"]
        return RunResult(id=db.save_run(engine, who, request.text, output), output=output)

    @app.get("/api/runs")
    def runs(who: Tenant) -> list[RunResult]:
        return [RunResult(id=r.id, output=r.output) for r in db.list_runs(engine, who)]

    for router in routers:
        app.include_router(router, dependencies=[Depends(tenant)])

    if settings.static_dir:
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True))
    return app
