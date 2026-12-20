import re
from app.db import col


def _csrf(html):
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1) if m else ""


def test_health_and_api_auth(client):
    h = client.get("/health")
    assert h.status_code == 200
    assert h.get_json()["mongo_reachable"] is True

    assert client.get("/api/dataset").status_code == 401
    assert client.get("/api/live").status_code == 401

    col("users").delete_many({"email": "api_user@test.org"})
    r = client.get("/register")
    client.post(
        "/register",
        data={
            "csrf_token": _csrf(r.text),
            "name": "API User",
            "email": "api_user@test.org",
            "password": "password123",
            "confirm": "password123",
        },
    )

    assert client.get("/api/live").status_code == 200
    assert client.get("/api/alerts/rules").status_code == 200
    assert client.get("/api/support/tickets").status_code == 200
