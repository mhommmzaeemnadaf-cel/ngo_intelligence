"""Authentication and RBAC permission tests."""
from tests.conftest import login_as


def test_dashboard_requires_login(client):
    res = client.get("/dashboard", follow_redirects=False)
    assert res.status_code == 302
    assert "/login" in res.headers["Location"]


def test_admin_login_and_logout(client):
    res = login_as(client, "admin@ngointelligence.org", "Admin@NGO2026!")
    assert res.status_code == 200
    assert b"NGO Intelligence" in res.data
    assert b"Total Donations" in res.data

    out = client.post("/logout", follow_redirects=True)
    assert out.status_code == 200
    assert b"Sign In" in out.data


def test_invalid_login_rejected(client):
    res = client.post("/login", data={"email": "admin@ngointelligence.org", "password": "wrong"})
    assert res.status_code == 401


def test_volunteer_cannot_access_user_management(client):
    login_as(client, "volunteer@ngointelligence.org", "Volunteer@NGO2026!")
    res = client.get("/users/")
    assert res.status_code == 403


def test_self_registration_assigns_volunteer_role(client):
    res = client.post("/register", data={
        "full_name": "New Helper",
        "email": "newhelper@example.org",
        "phone": "9999999999",
        "password": "StrongPassword!1",
        "confirm_password": "StrongPassword!1",
    }, follow_redirects=True)
    assert res.status_code == 200
    login_as(client, "newhelper@example.org", "StrongPassword!1")
    assert client.get("/users/").status_code == 403
