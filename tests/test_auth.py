import re
from app.db import col


def _csrf(html):
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1) if m else ""


def test_register_login_logout_and_role_check(client):
    col("users").delete_many({})
    col("login_attempts").delete_many({})

    r = client.get("/register")
    assert r.status_code == 200
    token = _csrf(r.text)

    r = client.post(
        "/register",
        data={
            "csrf_token": token,
            "name": "Test Analyst",
            "email": "analyst@test.org",
            "password": "password123",
            "confirm": "password123",
        },
        follow_redirects=False,
    )
    assert r.status_code == 302
    assert client.get("/").status_code == 200
    assert client.get("/admin/users").status_code == 403

    client.get("/logout")
    assert client.get("/").status_code == 302

    for _ in range(5):
        r_login = client.get("/login")
        tok = _csrf(r_login.text)
        res = client.post(
            "/login",
            data={"csrf_token": tok, "email": "analyst@test.org", "password": "wrongpass1"},
        )
        assert res.status_code == 401

    r_login = client.get("/login")
    tok = _csrf(r_login.text)
    locked = client.post(
        "/login",
        data={"csrf_token": tok, "email": "analyst@test.org", "password": "password123"},
    )
    assert locked.status_code == 429
