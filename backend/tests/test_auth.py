from uuid import uuid4


def test_register_and_login_flow(client) -> None:
    email = f"user-{uuid4().hex[:8]}@example.com"
    payload = {
        "email": email,
        "full_name": "Ada Lovelace",
        "password": "super-secret-password",
    }

    register_response = client.post("/api/v1/auth/register", json=payload)
    assert register_response.status_code == 201
    assert register_response.json()["email"] == email
    assert register_response.json()["organization_id"] > 0

    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": payload["password"]},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    assert email not in token

    me_response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_response.status_code == 200
    assert me_response.json()["email"] == email
    assert me_response.json()["full_name"] == "Ada Lovelace"
    assert me_response.json()["organization_id"] == register_response.json()["organization_id"]


def test_login_rejects_invalid_credentials(client) -> None:
    email = f"user-{uuid4().hex[:8]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Grace Hopper",
            "password": "correct-password",
        },
    )

    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "invalid credentials"


def test_me_rejects_tampered_tokens(client) -> None:
    email = f"tampered-{uuid4().hex[:8]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Test User",
            "password": "a-long-test-password",
        },
    )
    token = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "a-long-test-password"},
    ).json()["access_token"]
    parts = token.split(".")
    parts[1] = ("A" if parts[1][0] != "A" else "B") + parts[1][1:]

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {'.'.join(parts)}"},
    )

    assert response.status_code == 401


def test_registration_rejects_short_passwords(client) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"short-{uuid4().hex[:8]}@example.com",
            "full_name": "Test User",
            "password": "short",
        },
    )

    assert response.status_code == 422
