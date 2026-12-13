def test_create_league_unauthenticated(client):
    response = client.post(
        "/api/v1/leagues/", json={"name": "Test", "sport": "test", "max_teams": 8}
    )
    assert response.status_code == 401


def test_create_league(client):
    # Resiter User
    client.post(
        "/api/v1/auth/register",
        json={"username": "luis", "email": "luis@test.com", "password": "test1234"},
    )
    # Login to get a token
    login = client.post("/api/v1/auth/login", data={"username": "luis", "password": "test1234"})
    token = login.json()["access_token"]
    # Use the token
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post(
        "/api/v1/leagues/", json={"name": "Test", "sport": "test", "max_teams": 8}, headers=headers
    )
    assert response.status_code == 201


def test_get_leagues(client):
    response = client.get("/api/v1/leagues/")
    assert response.status_code == 200


def test_get_league_not_found(client):
    response = client.get("/api/v1/leagues/999")
    assert response.status_code == 404


def test_join_league(client):
    # Resiter User
    client.post(
        "/api/v1/auth/register",
        json={"username": "luis", "email": "luis@test.com", "password": "test1234"},
    )
    # Login to get a token
    login = client.post("/api/v1/auth/login", data={"username": "luis", "password": "test1234"})
    token = login.json()["access_token"]
    # Use the token
    headers = {"Authorization": f"Bearer {token}"}
    # Create a league
    league = client.post(
        "/api/v1/leagues/", json={"name": "Test", "sport": "test", "max_teams": 8}, headers=headers
    )
    invite_code = league.json()["invite_code"]
    response = client.post(
        "/api/v1/leagues/1/join",
        json={"name": "My Team", "invite_code": invite_code},
        headers=headers,
    )
    assert response.status_code == 201


def test_join_league_with_other_leagues_invite_code(client):
    client.post(
        "/api/v1/auth/register",
        json={"username": "luis", "email": "luis@test.com", "password": "test1234"},
    )
    login = client.post("/api/v1/auth/login", data={"username": "luis", "password": "test1234"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    # Create two leagues, each with its own invite code
    league1 = client.post(
        "/api/v1/leagues/", json={"name": "One", "sport": "test", "max_teams": 8}, headers=headers
    ).json()
    league2 = client.post(
        "/api/v1/leagues/", json={"name": "Two", "sport": "test", "max_teams": 8}, headers=headers
    ).json()
    assert league1["invite_code"] != league2["invite_code"]
    # League 2's code must not grant access to league 1
    response = client.post(
        f"/api/v1/leagues/{league1['id']}/join",
        json={"name": "My Team", "invite_code": league2["invite_code"]},
        headers=headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Invalid invite code"


def test_create_league_rejects_invalid_max_teams(client, admin_headers):
    for bad in (-5, 0, 1, 33):
        res = client.post(
            "/api/v1/leagues/",
            json={"name": "Bad", "sport": "test", "max_teams": bad},
            headers=admin_headers,
        )
        assert res.status_code == 422


def _login(client, name):
    client.post(
        "/api/v1/auth/register",
        json={"username": name, "email": f"{name}@test.com", "password": "test1234"},
    )
    login = client.post("/api/v1/auth/login", data={"username": name, "password": "test1234"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_join_missing_league_returns_404(client):
    headers = _login(client, "luis")
    response = client.post(
        "/api/v1/leagues/999/join", json={"name": "Team", "invite_code": "ABC123"}, headers=headers
    )
    assert response.status_code == 404


def test_join_full_league_returns_400(client):
    owner = _login(client, "owner")
    league = client.post(
        "/api/v1/leagues/", json={"name": "Tiny", "sport": "test", "max_teams": 2}, headers=owner
    ).json()
    join = {"invite_code": league["invite_code"]}
    for name in ("owner", "second"):
        headers = owner if name == "owner" else _login(client, name)
        res = client.post(
            f"/api/v1/leagues/{league['id']}/join", json={"name": name, **join}, headers=headers
        )
        assert res.status_code == 201
    third = _login(client, "third")
    response = client.post(
        f"/api/v1/leagues/{league['id']}/join", json={"name": "third", **join}, headers=third
    )
    assert response.status_code == 400
