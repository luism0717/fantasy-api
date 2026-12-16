from http.cookiejar import DefaultCookiePolicy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.middleware import CSRF_HEADER

if not settings.test_database_url:
    raise RuntimeError("TEST_DATABASE_URL must be set to run the tests")

# Every (method, route template, status) the suite produced, for the docs check below.
OBSERVED: set[tuple[str, str, int]] = set()


class _ObserveResponses:
    """Pure-ASGI middleware: records which status each matched route returned."""

    def __init__(self, asgi_app):
        self.app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        status = None

        async def capture(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        await self.app(scope, receive, capture)
        route = scope.get("route")
        if route is not None and status is not None:
            OBSERVED.add((scope["method"], route.path, status))


app.add_middleware(_ObserveResponses)

engine = create_engine(settings.test_database_url)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app, headers={CSRF_HEADER: "test"})
    # Don't store cookies: tests pass the auth cookie per request so several users can share a client.
    test_client.cookies.jar.set_policy(DefaultCookiePolicy(allowed_domains=[]))
    yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def admin_headers(client):
    """Auth headers for a freshly registered admin user."""
    client.post(
        "/api/v1/auth/register",
        json={"username": "admin", "email": "admin@test.com", "password": "test1234"},
    )
    from app import models

    db = TestingSessionLocal()
    try:
        db.query(models.User).filter(models.User.username == "admin").update({"is_admin": True})
        db.commit()
    finally:
        db.close()
    login = client.post("/api/v1/auth/login", data={"username": "admin", "password": "test1234"})
    return {"Cookie": f"access_token={login.cookies['access_token']}"}


def login_headers(client: TestClient, name: str = "luis") -> dict[str, str]:
    """Register `name` and return auth headers for them."""
    client.post(
        "/api/v1/auth/register",
        json={"username": name, "email": f"{name}@test.com", "password": "test1234"},
    )
    login = client.post("/api/v1/auth/login", data={"username": name, "password": "test1234"})
    return {"Cookie": f"access_token={login.cookies['access_token']}"}


# Statuses FastAPI/Starlette produce on their own (validation, wrong method), so routes need not declare them.
FRAMEWORK_CODES = {405, 422}

# Filled by the two hooks below so the "never tested" check runs only on a complete run.
_RUN = {"deselected": False, "files": set()}


def pytest_deselected(items):
    """Called for -k, -m, --deselect, --lf and similar."""
    _RUN["deselected"] = True


def pytest_collection_finish(session):
    _RUN["files"] = {item.path for item in session.items}


def _declared_error_codes():
    """(method, route template, status) for every 4xx/5xx the OpenAPI spec declares."""
    return {
        (method.upper(), path, int(code))
        for path, ops in app.openapi()["paths"].items()
        for method, op in ops.items()
        for code in op["responses"]
        if code.isdigit() and int(code) >= 400
    }


def pytest_sessionfinish(session, exitstatus):
    """Keep route docs honest: the declared `responses=` must match what the tests produce.

    - A 4xx a test saw that the route does not declare fails (always).
    - A declared 4xx no test triggered fails (only when every test file ran, nothing was
      deselected and the run is green, so partial runs don't report false gaps).
    FRAMEWORK_CODES (422, 405) are exempt both ways.
    shortcut: only checks codes the suite triggers, so an untested code path is invisible;
    upgrade to Schemathesis if the API gets external consumers.
    """
    declared = _declared_error_codes()
    paths = set(app.openapi()["paths"])
    seen = {
        o for o in OBSERVED if 400 <= o[2] < 500 and o[1] in paths and o[2] not in FRAMEWORK_CODES
    }
    problems = [f"undocumented: {m} {p} returned {c}" for m, p, c in sorted(seen - declared)]
    all_files = set(Path(__file__).parent.glob("test_*.py"))
    full_run = exitstatus == 0 and not _RUN["deselected"] and _RUN["files"] == all_files
    if full_run:
        problems += [
            f"declared but never tested: {m} {p} {c}"
            for m, p, c in sorted(declared - seen)
            if c not in FRAMEWORK_CODES and c < 500
        ]
    if problems:
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
        reporter = session.config.pluginmanager.get_plugin("terminalreporter")
        reporter.write_sep("=", "route docs out of sync with tests")
        for line in problems:
            reporter.write_line(line)
