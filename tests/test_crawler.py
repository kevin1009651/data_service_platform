"""第三階段：Demo 爬蟲、API 與管理員權限測試。"""

from pathlib import Path
from uuid import uuid4

import pytest
from werkzeug.security import generate_password_hash

import database.db as db
from app import create_app
from app.crawler import crawl_demo_news


@pytest.fixture()
def app(monkeypatch):
    test_db = Path(__file__).parent / f"test_crawler_{uuid4().hex}.db"
    monkeypatch.setattr(db, "DATABASE_PATH", test_db)

    test_app = create_app()
    test_app.config.update(TESTING=True)

    for username, password, role in (
        ("admin", "admin123", "admin"),
        ("user", "user123", "user"),
    ):
        db.execute(
            """
            INSERT INTO users (username, email, password_hash, role)
            VALUES (?, ?, ?, ?)
            """,
            (
                username,
                f"{username}@example.com",
                generate_password_hash(password),
                role,
            ),
        )

    yield test_app
    test_db.unlink(missing_ok=True)


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, account, password):
    return client.post(
        "/login",
        data={"account": account, "password": password},
        follow_redirects=True,
    )


def test_crawler_is_idempotent_and_writes_logs(app):
    first = crawl_demo_news()
    assert first == {
        "status": "success",
        "message": "Demo crawler completed. Found 8 articles.",
        "found": 8,
        "saved": 8,
        "skipped": 0,
    }
    assert db.query_one("SELECT COUNT(*) AS count FROM articles")["count"] == 8

    invalid_url_article = db.query_one(
        "SELECT published_at, risk_reasons FROM articles WHERE url = ?",
        ("not-a-valid-url",),
    )
    assert invalid_url_article["published_at"] == ""
    assert "Invalid URL format" in invalid_url_article["risk_reasons"]

    second = crawl_demo_news()
    assert second["saved"] == 0
    assert second["skipped"] == 8
    assert db.query_one("SELECT COUNT(*) AS count FROM articles")["count"] == 8
    assert db.query_one("SELECT COUNT(*) AS count FROM crawl_logs")["count"] == 2


def test_admin_permissions_and_api_crawl(client):
    assert client.get("/admin").status_code == 302

    login(client, "user", "user123")
    assert client.get("/admin").status_code == 403

    client.get("/logout")
    login(client, "admin", "admin123")
    admin_page = client.get("/admin")
    assert admin_page.status_code == 200
    assert "管理員後台" in admin_page.get_data(as_text=True)

    admin_crawl = client.post("/admin", follow_redirects=True)
    assert admin_crawl.status_code == 200
    assert "找到 8 筆新聞" in admin_crawl.get_data(as_text=True)

    api_result = client.post("/api/crawl")
    assert api_result.status_code == 200
    assert api_result.get_json()["found"] == 8
    assert api_result.get_json()["saved"] == 0
