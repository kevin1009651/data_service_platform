"""第二階段：登入、註冊與收藏流程測試。"""

from pathlib import Path
from uuid import uuid4

import pytest
from werkzeug.security import check_password_hash

import database.db as db
from app import create_app


@pytest.fixture()
def app(monkeypatch):
    """每個測試使用獨立 SQLite，避免修改正式資料。"""
    test_db = Path(__file__).parent / f"test_auth_{uuid4().hex}.db"
    monkeypatch.setattr(db, "DATABASE_PATH", test_db)

    test_app = create_app()
    test_app.config.update(TESTING=True)

    source_id = db.execute(
        """
        INSERT INTO news_sources (name, base_url, credibility_weight)
        VALUES (?, ?, ?)
        """,
        ("Test Source", "https://example.com", 80),
    )
    db.execute(
        """
        INSERT INTO articles
        (title, summary, content, source_id, url, risk_score, credibility_level)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "測試新聞",
            "測試摘要",
            "這是一篇用來驗證收藏流程的測試新聞內容。",
            source_id,
            "https://example.com/auth-test",
            20,
            "Low Risk",
        ),
    )

    yield test_app

    test_db.unlink(missing_ok=True)


@pytest.fixture()
def client(app):
    return app.test_client()


def test_register_login_bookmark_delete_and_logout(client):
    register_response = client.post(
        "/register",
        data={
            "username": "testuser",
            "email": "test@example.com",
            "password": "test123",
        },
        follow_redirects=True,
    )
    assert register_response.status_code == 200
    assert "註冊成功" in register_response.get_data(as_text=True)

    user = db.query_one(
        "SELECT id, password_hash FROM users WHERE username = ?",
        ("testuser",),
    )
    assert user is not None
    assert user["password_hash"] != "test123"
    assert check_password_hash(user["password_hash"], "test123")

    login_response = client.post(
        "/login",
        data={"account": "testuser", "password": "test123"},
        follow_redirects=True,
    )
    assert login_response.status_code == 200
    assert "歡迎，testuser" in login_response.get_data(as_text=True)

    article = db.query_one(
        "SELECT id FROM articles WHERE url = ?",
        ("https://example.com/auth-test",),
    )
    bookmark_response = client.post(
        f"/bookmark/{article['id']}",
        follow_redirects=True,
    )
    assert "已加入收藏" in bookmark_response.get_data(as_text=True)

    bookmark = db.query_one(
        "SELECT id FROM bookmarks WHERE user_id = ? AND article_id = ?",
        (user["id"], article["id"]),
    )
    assert bookmark is not None

    dashboard_response = client.get("/dashboard")
    assert "測試新聞" in dashboard_response.get_data(as_text=True)

    delete_response = client.post(
        f"/bookmarks/{bookmark['id']}/delete",
        follow_redirects=True,
    )
    assert "收藏已刪除" in delete_response.get_data(as_text=True)
    assert db.query_one(
        "SELECT id FROM bookmarks WHERE id = ?", (bookmark["id"],)
    ) is None

    client.get("/logout")
    protected_response = client.get("/dashboard")
    assert protected_response.status_code == 302
    assert "/login" in protected_response.headers["Location"]


def test_rejects_duplicate_registration(client):
    form = {
        "username": "duplicate",
        "email": "duplicate@example.com",
        "password": "test123",
    }
    client.post("/register", data=form)
    response = client.post("/register", data=form, follow_redirects=True)

    assert response.status_code == 200
    assert "已經被註冊" in response.get_data(as_text=True)
