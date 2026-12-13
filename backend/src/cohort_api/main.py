import secrets
from typing import Annotated

from cohort_platform import RunResult
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from cohort_api import db
from cohort_api.settings import Settings
from cohort_api.workflow import build_workflow


class RunRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = db.connect(settings.database_url)
    workflow = build_workflow(settings)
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

    if settings.static_dir:
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True))
    return app
