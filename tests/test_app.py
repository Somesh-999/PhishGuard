import pytest

from app import app
from detector import analyze


def test_detector():
    assert analyze("https://www.google.com")["level"] == "low"
    assert analyze("http://paypal.verify-account-login.xyz")["level"] == "high"
    assert analyze("https://amaz0n-reward.top/claim")["level"] in ("high", "suspicious")
    with pytest.raises(ValueError):
        analyze("http://[bad")


def test_official_domain_not_fooled():
    r = analyze("https://google.com.evil.xyz/login")
    assert r["level"] == "high"


def test_pages(tmp_path):
    app.config["DATABASE"] = str(tmp_path / "t.db")
    app.config["TESTING"] = True
    c = app.test_client()
    r = c.post("/", data={"url": "http://192.168.10.5/secure/update"})
    assert r.status_code == 200
    hist = c.get("/history")
    assert b"192.168.10.5" in hist.data
    # CSRF must be present after visiting history
    assert c.post("/history").status_code == 400
    with c.session_transaction() as s:
        token = s["csrf"]
    assert c.post("/history", data={"csrf": token}).status_code == 302
    assert c.post("/api/scan", json={"url": "http://[bad"}).status_code == 400


def test_delete_single_row(tmp_path):
    app.config["DATABASE"] = str(tmp_path / "t3.db")
    app.config["TESTING"] = True
    c = app.test_client()
    c.post("/", data={"url": "https://www.google.com"})
    c.post("/", data={"url": "https://paypal.com"})
    assert c.get("/history").data.count(b"<tr data-row-id") == 2
    with c.session_transaction() as s:
        token = s["csrf"]
    # missing CSRF → 400
    assert c.post("/history/delete/1").status_code == 400
    # with CSRF → deletes and redirects
    r = c.post("/history/delete/1", data={"csrf": token})
    assert r.status_code == 302
    body = c.get("/history").data
    assert b"google.com" not in body
    assert b"paypal.com" in body
    # deleting an unknown id → 404
    assert c.post("/history/delete/9999", data={"csrf": token}).status_code == 404


def test_security_headers(tmp_path):
    app.config["DATABASE"] = str(tmp_path / "t2.db")
    app.config["TESTING"] = True
    c = app.test_client()
    r = c.get("/")
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert r.headers.get("X-Frame-Options") == "DENY"
    assert "Content-Security-Policy" in r.headers
