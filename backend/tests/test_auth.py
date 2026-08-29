def test_register(client):
    response = client.post(
        "/auth/register", json={"email": "new@test.com", "password": "password123"}
    )
    assert response.status_code == 201
    assert response.json()["email"] == "new@test.com"


def test_register_duplicate_email(client, test_user):
    response = client.post(
        "/auth/register", json={"email": test_user.email, "password": "password123"}
    )
    assert response.status_code == 409


def test_login(client, test_user):
    response = client.post(
        "/auth/login", data={"username": test_user.email, "password": "password123"}
    )
    assert response.status_code == 200
    body = response.json()
    assert "access_token" in body
    assert "refresh_token" in body


def test_login_wrong_password(client, test_user):
    response = client.post(
        "/auth/login", data={"username": test_user.email, "password": "wrong-password"}
    )
    assert response.status_code == 401


def test_me_unauthorized(client):
    assert client.get("/auth/me").status_code == 401


def test_me_authorized(client, auth_headers):
    response = client.get("/auth/me", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["email"] == "test@example.com"


def test_refresh_token_flow(client, test_user):
    login = client.post(
        "/auth/login", data={"username": test_user.email, "password": "password123"}
    )
    refresh_token = login.json()["refresh_token"]

    response = client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_refresh_token_rejects_reuse(client, test_user):
    login = client.post(
        "/auth/login", data={"username": test_user.email, "password": "password123"}
    )
    refresh_token = login.json()["refresh_token"]

    first = client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert first.status_code == 200

    second = client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert second.status_code == 401
