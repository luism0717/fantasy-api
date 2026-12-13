def test_get_players(client):
    response = client.get("/api/v1/players/")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_get_player_not_found(client):
    # GET /players/999 should return 404
    response = client.get("/api/v1/players/999")
    assert response.status_code == 404


def test_create_player_unauthenticated(client):
    # POST /players without a token should return 401
    response = client.post(
        "/api/v1/players/", json={"name": "Test", "position": "QB", "nfl_team": "Test Team"}
    )
    assert response.status_code == 401


def test_create_player_forbidden_for_non_admin(client):
    headers = _auth(client, "luis")
    response = client.post(
        "/api/v1/players/",
        json={"name": "Test", "position": "QB", "nfl_team": "Test Team"},
        headers=headers,
    )
    assert response.status_code == 403


def test_create_player(client, admin_headers):
    response = client.post(
        "/api/v1/players/",
        json={"name": "Test", "position": "QB", "nfl_team": "Test Team"},
        headers=admin_headers,
    )
    assert response.status_code == 201


def _auth(client, username):
    client.post(
        "/api/v1/auth/register",
        json={"username": username, "email": f"{username}@test.com", "password": "test1234"},
    )
    login = client.post("/api/v1/auth/login", data={"username": username, "password": "test1234"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_delete_player_unauthenticated(client):
    response = client.delete("/api/v1/players/1")
    assert response.status_code == 401


def test_delete_player_forbidden_for_non_admin(client, admin_headers):
    player = client.post(
        "/api/v1/players/",
        json={"name": "Test", "position": "QB", "nfl_team": "Test Team"},
        headers=admin_headers,
    ).json()
    user = _auth(client, "user")
    assert client.delete(f"/api/v1/players/{player['id']}", headers=user).status_code == 403


def test_admin_delete_player_removes_roster_entries(client, admin_headers):
    owner = _auth(client, "owner")
    player = client.post(
        "/api/v1/players/",
        json={"name": "Test", "position": "QB", "nfl_team": "Test Team"},
        headers=admin_headers,
    ).json()
    league = client.post(
        "/api/v1/leagues/", json={"name": "Test", "sport": "nfl", "max_teams": 8}, headers=owner
    ).json()
    team = client.post(
        f"/api/v1/leagues/{league['id']}/join",
        json={"name": "My Team", "invite_code": league["invite_code"]},
        headers=owner,
    ).json()
    client.post(
        "/api/v1/rosters/", json={"team_id": team["id"], "player_id": player["id"]}, headers=owner
    )

    assert (
        client.delete(f"/api/v1/players/{player['id']}", headers=admin_headers).status_code == 200
    )
    assert client.get(f"/api/v1/rosters/{team['id']}").json() == []


def test_list_players_pagination(client, admin_headers):
    for i in range(5):
        client.post(
            "/api/v1/players/",
            json={"name": f"P{i}", "position": "QB", "nfl_team": "T"},
            headers=admin_headers,
        )
    page = client.get("/api/v1/players/?limit=2&offset=1").json()
    assert [p["name"] for p in page] == ["P1", "P2"]
    assert client.get("/api/v1/players/?limit=0").status_code == 422
    assert client.get("/api/v1/players/?limit=101").status_code == 422
    assert client.get("/api/v1/players/?offset=-1").status_code == 422


def test_delete_missing_player_returns_404(client, admin_headers):
    assert client.delete("/api/v1/players/999", headers=admin_headers).status_code == 404
