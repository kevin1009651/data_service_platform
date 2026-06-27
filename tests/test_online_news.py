"""網路新聞 RSS 搜尋、儲存、頁面與 API 測試（不連真實網路）。"""

from pathlib import Path
from uuid import uuid4

import pytest
import requests

import database.db as db
from app import create_app
from app import news_feed


RSS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <item>
    <title>人工智慧協助醫療研究 - Example News</title>
    <link>https://news.google.com/articles/ai-health</link>
    <pubDate>Fri, 27 Jun 2026 08:00:00 GMT</pubDate>
    <description><![CDATA[<p>研究團隊公布人工智慧醫療研究成果。</p>]]></description>
    <source url="https://example.com">Example News</source>
  </item>
  <item>
    <title>震驚！人工智慧消息立即轉發 - Unknown Blog</title>
    <link>https://news.google.com/articles/ai-rumor</link>
    <pubDate>Thu, 26 Jun 2026 08:00:00 GMT</pubDate>
    <description><![CDATA[<p>文章沒有列出完整研究來源。</p>]]></description>
    <source url="https://unknown.example.com">Unknown Blog</source>
  </item>
</channel></rss>""".encode("utf-8")


class FakeResponse:
    content = RSS_XML

    def raise_for_status(self):
        return None


@pytest.fixture()
def app(monkeypatch):
    test_db = Path(__file__).parent / f"test_online_{uuid4().hex}.db"
    monkeypatch.setattr(db, "DATABASE_PATH", test_db)
    monkeypatch.setattr(news_feed.requests, "get", lambda *args, **kwargs: FakeResponse())

    test_app = create_app()
    test_app.config.update(TESTING=True)
    yield test_app
    test_db.unlink(missing_ok=True)


@pytest.fixture()
def client(app):
    return app.test_client()


def test_fetch_online_news_saves_and_deduplicates(app):
    first = news_feed.fetch_online_news("人工智慧")
    assert first["status"] == "success"
    assert first["found"] == 2
    assert first["saved"] == 2
    assert first["skipped"] == 0

    article = db.query_one(
        "SELECT title, published_at, risk_reasons FROM articles WHERE url = ?",
        ("https://news.google.com/articles/ai-rumor",),
    )
    assert article["title"] == "震驚！人工智慧消息立即轉發"
    assert article["published_at"] == "2026-06-26"
    assert "risk words" in article["risk_reasons"]

    second = news_feed.fetch_online_news("人工智慧")
    assert second["saved"] == 0
    assert second["skipped"] == 2


def test_search_page_and_api(client):
    page = client.get("/news/search?q=人工智慧")
    assert page.status_code == 200
    assert "人工智慧協助醫療研究" in page.get_data(as_text=True)
    assert "不代表新聞已被判定為真或假" in page.get_data(as_text=True)

    assert client.post("/api/news/search", json={}).status_code == 400
    response = client.post("/api/news/search", json={"q": "人工智慧"})
    assert response.status_code == 200
    assert response.get_json()["found"] == 2


def test_network_failure_is_recorded(app, monkeypatch):
    def fail(*args, **kwargs):
        raise requests.Timeout("新聞來源連線逾時")

    monkeypatch.setattr(news_feed.requests, "get", fail)
    result = news_feed.fetch_online_news("測試")

    assert result["status"] == "failed"
    log = db.query_one("SELECT status, message FROM crawl_logs ORDER BY id DESC")
    assert log["status"] == "failed"
    assert "連線逾時" in log["message"]
