import httpx
import pytest
from cohort_platform import Client


def test_run_sends_token_and_parses_reply():
    def handler(request):
        assert request.headers["authorization"] == "Bearer t"
        assert request.url.path == "/api/run"
        return httpx.Response(200, json={"id": 1, "output": "ok"})

    with Client("http://x", "t", transport=httpx.MockTransport(handler)) as client:
        assert client.run("hi").output == "ok"


def test_http_error_raises():
    transport = httpx.MockTransport(lambda r: httpx.Response(401))
    with Client("http://x", "bad", transport=transport) as client:
        with pytest.raises(httpx.HTTPStatusError):
            client.run("hi")
