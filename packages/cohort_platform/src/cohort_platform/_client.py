import httpx
from pydantic import BaseModel


class RunResult(BaseModel):
    id: int
    output: str


class Client:
    """HTTP client for the Cohort platform API."""

    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._http = httpx.Client(
            base_url=base_url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=timeout,
            transport=transport,
        )

    def run(self, text: str) -> RunResult:
        response = self._http.post("/api/run", json={"text": text})
        response.raise_for_status()
        return RunResult.model_validate(response.json())

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "Client":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
