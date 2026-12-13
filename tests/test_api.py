import pytest
from cohort_api.main import create_app
from cohort_api.settings import Settings
from fastapi.testclient import TestClient


@pytest.fixture
def api(tmp_path):
    settings = Settings(
        api_tokens={"tok-a": "client1", "tok-b": "client2"},
        database_url=f"sqlite:///{tmp_path}/t.db",
    )
    with TestClient(create_app(settings)) as client:
        yield client


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_health_is_open(api):
    assert api.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("headers", [{}, auth("nope")])
def test_run_requires_valid_token(api, headers):
    assert api.post("/api/run", json={"text": "hi"}, headers=headers).status_code == 401


def test_run_and_tenant_isolation(api):
    body = api.post("/api/run", json={"text": "hi"}, headers=auth("tok-a")).json()
    assert body["output"] == "echo: hi"
    assert len(api.get("/api/runs", headers=auth("tok-a")).json()) == 1
    assert api.get("/api/runs", headers=auth("tok-b")).json() == []


def test_empty_text_rejected(api):
    assert api.post("/api/run", json={"text": ""}, headers=auth("tok-a")).status_code == 422
