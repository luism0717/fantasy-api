import json
import logging

from fastapi.testclient import TestClient

from app.main import app


def test_generates_request_id(client):
    r = client.get("/")
    assert len(r.headers["X-Request-ID"]) == 32


def test_honors_valid_incoming_request_id(client):
    r = client.get("/", headers={"X-Request-ID": "abc-123"})
    assert r.headers["X-Request-ID"] == "abc-123"


def test_rejects_unsafe_incoming_request_id(client):
    r = client.get("/", headers={"X-Request-ID": "bad id\twith spaces"})
    assert r.headers["X-Request-ID"] != "bad id\twith spaces"


def test_access_log_has_request_id(client, caplog):
    with caplog.at_level(logging.INFO, logger="app.request"):
        r = client.get("/")
    rec = next(x for x in caplog.records if x.name == "app.request")
    assert rec.status_code == 200
    assert rec.method == "GET"
    assert rec.request_id == r.headers["X-Request-ID"]


def test_unhandled_exception_returns_500_with_request_id(caplog):
    @app.get("/_boom")
    def boom():
        raise RuntimeError("kaboom")

    try:
        with caplog.at_level(logging.ERROR):
            r = TestClient(app).get("/_boom")
    finally:
        app.router.routes.pop()
    assert r.status_code == 500
    assert r.json()["request_id"] == r.headers["X-Request-ID"]
    assert any(x.exc_info for x in caplog.records)


def test_json_formatter_includes_extras():
    from app.logging_config import JsonFormatter

    rec = logging.LogRecord("x", logging.INFO, "f", 1, "hi %s", ("there",), None)
    rec.duration_ms = 5
    out = json.loads(JsonFormatter().format(rec))
    assert out["message"] == "hi there"
    assert out["duration_ms"] == 5
