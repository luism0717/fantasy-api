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


def test_login_success(client):
    client.post(
        "/api/v1/auth/register",
        json={"username": "luis", "email": "luis@test.com", "password": "test1234"},
    )
    # Login to get a token
    login = client.post("/api/v1/auth/login", data={"username": "luis", "password": "test1234"})
    assert login.status_code == 200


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
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


def test_register_rejects_invalid_input(client):
    base = {"username": "luis", "email": "luis@test.com", "password": "test1234"}
    for override in ({"password": ""}, {"password": "short"}, {"email": "not-an-email"}):
        res = client.post("/api/v1/auth/register", json={**base, **override})
        assert res.status_code == 422
