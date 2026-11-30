import hashlib

import database


def _login(client, username, password):
    return client.post("/login", data={"username": username, "password": password},
                       follow_redirects=False)


def test_login_page(client):
    resp = client.get("/login")
    assert resp.status_code == 200


def test_admin_login_success(client):
    resp = _login(client, "admin", "admin123")
    assert resp.status_code == 302
    assert "/admin" in resp.headers["Location"]


def test_staff_login_success(client):
    resp = _login(client, "staff", "staff123")
    assert resp.status_code == 302
    assert "/support" in resp.headers["Location"]


def test_login_wrong_password(client):
    resp = _login(client, "admin", "wrong")
    assert resp.status_code == 401


def test_admin_requires_login(client):
    resp = client.get("/admin")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_staff_cannot_access_admin(client):
    _login(client, "staff", "staff123")
    resp = client.get("/admin")
    assert resp.status_code == 403


def test_admin_dashboard(client):
    _login(client, "admin", "admin123")
    resp = client.get("/admin")
    assert resp.status_code == 200


def test_support_dashboard(client):
    _login(client, "staff", "staff123")
    resp = client.get("/support")
    assert resp.status_code == 200


def test_faq_management_requires_admin(client):
    _login(client, "staff", "staff123")
    assert client.get("/admin/faqs").status_code == 403


def test_admin_add_faq(client):
    _login(client, "admin", "admin123")
    resp = client.post("/admin/faqs/add", data={
        "question": "Do you ship internationally?",
        "answer": "Yes, we ship worldwide.",
        "category": "orders",
        "keywords": "international shipping",
    }, follow_redirects=False)
    assert resp.status_code == 302
