def test_add_to_roster_unauthenticated(client):
    reponse = client.post("/api/v1/rosters/", json={"team_id": 1, "player_id": 1})
    assert reponse.status_code == 401


def test_add_to_roster(client, admin_headers):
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
    # Create a player
    player = client.post(
        "/api/v1/players/",
        json={"name": "Test", "position": "QB", "nfl_team": "Test Team"},
        headers=admin_headers,
    )
    # Create a league
    league = client.post(
        "/api/v1/leagues/", json={"name": "Test", "sport": "nfl", "max_teams": 8}, headers=headers
    )
    invite_code = league.json()["invite_code"]
    # Join the league to create a team
    team = client.post(
        "/api/v1/leagues/1/join",
        json={"name": "My Team", "invite_code": invite_code},
        headers=headers,
    )
    # Now add player to roster using real ids
    response = client.post(
        "/api/v1/rosters/",
        json={"team_id": team.json()["id"], "player_id": player.json()["id"]},
        headers=headers,
    )
    assert response.status_code == 201


def test_add_duplicate_player_to_roster(client, admin_headers):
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
    # Create a player
    player = client.post(
        "/api/v1/players/",
        json={"name": "Test", "position": "QB", "nfl_team": "Test Team"},
        headers=admin_headers,
    )
    # Create a league
    league = client.post(
        "/api/v1/leagues/", json={"name": "Test", "sport": "nfl", "max_teams": 8}, headers=headers
    )
    invite_code = league.json()["invite_code"]
    # Join the league to create a team
    team = client.post(
        "/api/v1/leagues/1/join",
        json={"name": "My Team", "invite_code": invite_code},
        headers=headers,
    )
    # Now add player to roster using real ids
    client.post(
        "/api/v1/rosters/",
        json={"team_id": team.json()["id"], "player_id": player.json()["id"]},
        headers=headers,
    )
    response = client.post(
        "/api/v1/rosters/",
        json={"team_id": team.json()["id"], "player_id": player.json()["id"]},
        headers=headers,
    )
    assert response.status_code == 400


def test_get_roster(client):
    response = client.get("/api/v1/rosters/1")
    assert response.status_code == 200


def _register_login(client, name):
    client.post(
        "/api/v1/auth/register",
        json={"username": name, "email": f"{name}@test.com", "password": "test1234"},
    )
    login = client.post("/api/v1/auth/login", data={"username": name, "password": "test1234"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _setup_team(client, admin_headers):
    owner = _register_login(client, "owner")
    player = client.post(
        "/api/v1/players/",
        json={"name": "Test", "position": "QB", "nfl_team": "Test Team"},
        headers=admin_headers,
    )
    league = client.post(
        "/api/v1/leagues/", json={"name": "Test", "sport": "nfl", "max_teams": 8}, headers=owner
    )
    team = client.post(
        "/api/v1/leagues/1/join",
        json={"name": "My Team", "invite_code": league.json()["invite_code"]},
        headers=owner,
    )
    return owner, team.json()["id"], player.json()["id"]


def test_add_to_roster_not_owner(client, admin_headers):
    owner, team_id, player_id = _setup_team(client, admin_headers)
    other = _register_login(client, "other")
    response = client.post(
        "/api/v1/rosters/", json={"team_id": team_id, "player_id": player_id}, headers=other
    )
    assert response.status_code == 403


def test_add_to_roster_team_not_found(client, admin_headers):
    owner, team_id, player_id = _setup_team(client, admin_headers)
    response = client.post(
        "/api/v1/rosters/", json={"team_id": 999, "player_id": player_id}, headers=owner
    )
    assert response.status_code == 404


def test_remove_from_roster_not_owner(client, admin_headers):
    owner, team_id, player_id = _setup_team(client, admin_headers)
    roster = client.post(
        "/api/v1/rosters/", json={"team_id": team_id, "player_id": player_id}, headers=owner
    )
    other = _register_login(client, "other")
    response = client.delete(f"/api/v1/rosters/{roster.json()['id']}", headers=other)
    assert response.status_code == 403


def test_add_nonexistent_player_to_roster(client, admin_headers):
    owner, team_id, _ = _setup_team(client, admin_headers)
    response = client.post(
        "/api/v1/rosters/", json={"team_id": team_id, "player_id": 999}, headers=owner
    )
    assert response.status_code == 404


def test_remove_missing_roster_entry_returns_404(client):
    owner = _register_login(client, "owner")
    assert client.delete("/api/v1/rosters/999", headers=owner).status_code == 404
