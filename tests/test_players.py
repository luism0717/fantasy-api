from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_get_players(client):
    response = client.get("/players/")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_get_player_not_found(client):
    # GET /players/999 should return 404
    response = client.get("/players/999")
    assert response.status_code == 404


def test_create_player_unauthenticated(client):
    # POST /players without a token should return 401
    response = client.post(
        "/players/", json={"name": "Test", "position": "QB", "nfl_team": "Test Team"}
    )
    assert response.status_code == 401


def test_create_player(client):
    # POST /players with valid data should return 201
    # Resiter User
    client.post(
        "/auth/register", json={"username": "luis", "email": "luis@test.com", "password": "test123"}
    )
    # Login to get a token
    login = client.post("/auth/login", data={"username": "luis", "password": "test123"})
    token = login.json()["access_token"]
    # Use the token
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post(
        "/players/",
        json={"name": "Test", "position": "QB", "nfl_team": "Test Team"},
        headers=headers,
    )
    assert response.status_code == 201


def _auth(client, username):
    client.post(
        "/auth/register",
        json={"username": username, "email": f"{username}@test.com", "password": "test123"},
    )
    login = client.post("/auth/login", data={"username": username, "password": "test123"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_delete_player_unauthenticated(client):
    response = client.delete("/players/1")
    assert response.status_code == 401


def test_delete_player_on_another_users_team(client):
    owner = _auth(client, "owner")
    other = _auth(client, "other")
    player = client.post(
        "/players/", json={"name": "Test", "position": "QB", "nfl_team": "Test Team"}, headers=owner
    ).json()
    league = client.post(
        "/leagues/", json={"name": "Test", "sport": "nfl", "max_teams": 8}, headers=owner
    ).json()
    team = client.post(
        f"/leagues/{league['id']}/join",
        json={"name": "My Team", "invite_code": league["invite_code"]},
        headers=owner,
    ).json()
    client.post("/rosters/", json={"team_id": team["id"], "player_id": player["id"]}, headers=owner)

    assert client.delete(f"/players/{player['id']}", headers=other).status_code == 403
    assert client.delete(f"/players/{player['id']}", headers=owner).status_code == 200
