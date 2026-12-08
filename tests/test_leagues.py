def test_create_league_unauthenticated(client):
    response = client.post("/leagues/", json={"name": "Test", "sport": "test", "max_teams": 8})
    assert response.status_code == 401


def test_create_league(client):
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
        "/leagues/", json={"name": "Test", "sport": "test", "max_teams": 8}, headers=headers
    )
    assert response.status_code == 201


def test_get_leagues(client):
    response = client.get("/leagues/")
    assert response.status_code == 200


def test_get_league_not_found(client):
    response = client.get("/leagues/999")
    assert response.status_code == 404


def test_join_league(client):
    # Resiter User
    client.post(
        "/auth/register", json={"username": "luis", "email": "luis@test.com", "password": "test123"}
    )
    # Login to get a token
    login = client.post("/auth/login", data={"username": "luis", "password": "test123"})
    token = login.json()["access_token"]
    # Use the token
    headers = {"Authorization": f"Bearer {token}"}
    # Create a league
    league = client.post(
        "/leagues/", json={"name": "Test", "sport": "test", "max_teams": 8}, headers=headers
    )
    invite_code = league.json()["invite_code"]
    response = client.post(
        "/leagues/1/join", json={"name": "My Team", "invite_code": invite_code}, headers=headers
    )
    assert response.status_code == 201


def test_join_league_with_other_leagues_invite_code(client):
    client.post(
        "/auth/register", json={"username": "luis", "email": "luis@test.com", "password": "test123"}
    )
    login = client.post("/auth/login", data={"username": "luis", "password": "test123"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    # Create two leagues, each with its own invite code
    league1 = client.post(
        "/leagues/", json={"name": "One", "sport": "test", "max_teams": 8}, headers=headers
    ).json()
    league2 = client.post(
        "/leagues/", json={"name": "Two", "sport": "test", "max_teams": 8}, headers=headers
    ).json()
    assert league1["invite_code"] != league2["invite_code"]
    # League 2's code must not grant access to league 1
    response = client.post(
        f"/leagues/{league1['id']}/join",
        json={"name": "My Team", "invite_code": league2["invite_code"]},
        headers=headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Invalid invite code"
