def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_health_and_register_login(client):
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").status_code == 200
    assert (
        client.post(
            "/auth/register",
            json={"email": "a@example.com", "name": "A", "password": "long-password"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/auth/login", json={"email": "a@example.com", "password": "long-password"}
        ).status_code
        == 200
    )


def test_ticket_ownership_and_history(client, user_token):
    r = client.post(
        "/tickets",
        headers=auth(user_token),
        json={
            "title": "Cannot connect database",
            "description": "Application fails to connect to PostgreSQL after restart",
            "category": "database",
            "priority": "high",
        },
    )
    assert r.status_code == 201
    ticket = r.json()
    assert ticket["public_id"].startswith("RAD-") and ticket["status"] == "open"
    assert (
        len(
            client.get(
                f"/tickets/{ticket['id']}/history", headers=auth(user_token)
            ).json()
        )
        == 1
    )
    assert client.get("/tickets", headers=auth(user_token)).json()["total"] == 1
    client.post(
        "/auth/register",
        json={"email": "b@example.com", "name": "B", "password": "long-password"},
    )
    tok = client.post(
        "/auth/login", json={"email": "b@example.com", "password": "long-password"}
    ).json()["access_token"]
    assert client.get(f"/tickets/{ticket['id']}", headers=auth(tok)).status_code == 403


def test_auth_and_validation(client, user_token):
    assert client.get("/tickets").status_code == 401
    assert (
        client.post(
            "/tickets",
            headers=auth(user_token),
            json={"title": "x", "description": "short"},
        ).status_code
        == 422
    )


def test_assistant_local_mode(client, user_token):
    r = client.post(
        "/assistant",
        headers=auth(user_token),
        json={"question": "How do Docker containers use persistent storage?"},
    )
    assert r.status_code == 200
    assert r.json()["mode"] == "local-retrieval"
    assert all(x["url"].startswith("https://") for x in r.json()["sources"])


def test_regular_user_cannot_admin(client, user_token):
    assert client.get("/admin/summary", headers=auth(user_token)).status_code == 403
