import re

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.security import get_current_user


def _dependency_calls(dependant):
    for dep in dependant.dependencies:
        yield dep.call
        yield from _dependency_calls(dep)


PROTECTED_ROUTES = [
    r
    for r in app.routes
    if isinstance(r, APIRoute) and get_current_user in set(_dependency_calls(r.dependant))
]


@pytest.mark.parametrize(
    "route", PROTECTED_ROUTES, ids=lambda r: f"{sorted(r.methods)[0]} {r.path}"
)
def test_protected_route_rejects_missing_token(client, route):
    path = re.sub(r"\{[^}]+\}", "1", route.path)
    assert client.request(sorted(route.methods)[0], path, json={}).status_code == 401


def test_register_user(client):
    # Resiter User
    response = client.post(
        "/api/v1/auth/register",
        json={"username": "luis", "email": "luis@test.com", "password": "test1234"},
    )
    assert response.status_code == 201


def test_register_does_not_return_password(client):
    response = client.post(
        "/api/v1/auth/register",
        json={"username": "luis", "email": "luis@test.com", "password": "test1234"},
    )
    body = response.json()
    assert "hashed_password" not in body
    assert "password" not in body
    assert body["username"] == "luis"
    assert body["email"] == "luis@test.com"


def test_register_duplicate_email(client):
    client.post(
        "/api/v1/auth/register",
        json={"username": "luis", "email": "luis@test.com", "password": "test1234"},
    )
    second_response = client.post(
        "/api/v1/auth/register",
        json={"username": "luis", "email": "luis@test.com", "password": "test1234"},
    )
    assert second_response.status_code == 400


def test_register_duplicate_username(client):
    client.post(
        "/api/v1/auth/register",
        json={"username": "luis", "email": "luis@test.com", "password": "test1234"},
    )
    response = client.post(
        "/api/v1/auth/register",
        json={"username": "luis", "email": "other@test.com", "password": "test1234"},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Username already exists."


def _register_and_login(client):
    client.post(
        "/api/v1/auth/register",
        json={"username": "luis", "email": "luis@test.com", "password": "test1234"},
    )
    return client.post("/api/v1/auth/login", data={"username": "luis", "password": "test1234"})


def test_login_sets_httponly_cookie_and_no_body_token(client, monkeypatch):
    monkeypatch.setattr(settings, "cookie_secure", True)
    login = _register_and_login(client)
    assert login.status_code == 204
    cookie = login.headers["set-cookie"].lower()
    assert "access_token=" in cookie
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=lax" in cookie
    assert login.content == b""


def test_me_returns_current_user_from_cookie(client):
    login = _register_and_login(client)
    me = client.get(
        "/api/v1/auth/me", headers={"Cookie": f"access_token={login.cookies['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["username"] == "luis"


def test_me_without_cookie_is_unauthorized(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_bearer_header_is_not_accepted(client):
    login = _register_and_login(client)
    token = login.cookies["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 401


def test_logout_clears_cookie(client):
    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 204
    cookie = response.headers["set-cookie"].lower()
    assert "access_token=" in cookie
    assert "max-age=0" in cookie


def test_state_changing_request_without_csrf_header_is_forbidden(client):
    bare = TestClient(app)
    response = bare.post("/api/v1/auth/logout", headers={"Cookie": "access_token=x"})
    assert response.status_code == 403
    assert bare.get("/api/v1/auth/me").status_code == 401


def test_request_without_auth_cookie_needs_no_csrf_header(client):
    bare = TestClient(app)
    response = bare.post(
        "/api/v1/auth/register",
        json={"username": "luis", "email": "luis@test.com", "password": "test1234"},
    )
    assert response.status_code == 201


def test_login_wrong_password(client):
    client.post(
        "/api/v1/auth/register",
        json={"username": "luis", "email": "luis@test.com", "password": "test1234"},
    )
    login = client.post("/api/v1/auth/login", data={"username": "luis", "password": "test12344"})
    assert login.status_code == 401


def test_token_with_non_numeric_subject_is_rejected(client):
    from jose import jwt

    from app.config import settings

    token = jwt.encode({"sub": "abc"}, settings.secret_key, algorithm=settings.jwt_algorithm)
    response = client.post(
        "/api/v1/leagues/",
        json={"name": "x"},
        headers={"Cookie": f"access_token={token}"},
    )
    assert response.status_code == 401


def test_register_rejects_invalid_input(client):
    base = {"username": "luis", "email": "luis@test.com", "password": "test1234"}
    for override in ({"password": ""}, {"password": "short"}, {"email": "not-an-email"}):
        res = client.post("/api/v1/auth/register", json={**base, **override})
        assert res.status_code == 422
