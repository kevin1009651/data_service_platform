"""OpenCV 圖片上傳、分析、相關新聞與 API 測試。"""

from io import BytesIO
from pathlib import Path
from uuid import uuid4

import cv2
import numpy as np
import pytest
from werkzeug.security import generate_password_hash

import api.routes as api_routes
import database.db as db
from app import create_app
from app import vision


def make_png():
    """建立具有邊緣與不同亮度的有效測試圖片。"""
    image = np.zeros((160, 240, 3), dtype=np.uint8)
    image[:, :120] = (30, 80, 160)
    image[:, 120:] = (230, 200, 80)
    cv2.rectangle(image, (40, 40), (200, 120), (255, 255, 255), 3)
    success, encoded = cv2.imencode(".png", image)
    assert success
    return encoded.tobytes()


@pytest.fixture()
def app(monkeypatch):
    token = uuid4().hex
    test_db = Path(__file__).parent / f"test_vision_{token}.db"
    upload_dir = Path(__file__).parent / f"test_uploads_{token}"
    monkeypatch.setattr(db, "DATABASE_PATH", test_db)

    test_app = create_app()
    test_app.config.update(TESTING=True, UPLOAD_FOLDER=str(upload_dir))
    password_hash = generate_password_hash("user123")
    db.execute(
        """
        INSERT INTO users (username, email, password_hash, role)
        VALUES (?, ?, ?, ?)
        """,
        ("user", "user@example.com", password_hash, "user"),
    )
    source_id = db.execute(
        """
        INSERT INTO news_sources (name, base_url, credibility_weight)
        VALUES (?, ?, ?)
        """,
        ("Vision News", "https://example.com", 50),
    )
    article_id = db.execute(
        """
        INSERT INTO articles
        (title, summary, content, source_id, url, risk_score, credibility_level)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "人工智慧圖片相關新聞", "測試摘要", "測試內容", source_id,
            "https://example.com/vision-news", 30, "Medium Risk",
        ),
    )

    fake_news_result = {
        "status": "success", "keyword": "人工智慧", "found": 1,
        "saved": 0, "skipped": 1, "article_ids": [article_id],
    }
    monkeypatch.setattr(vision, "fetch_online_news", lambda *args, **kwargs: fake_news_result)
    monkeypatch.setattr(api_routes, "fetch_online_news", lambda *args, **kwargs: fake_news_result)

    yield test_app

    if upload_dir.exists():
        for image_file in upload_dir.iterdir():
            image_file.unlink()
        upload_dir.rmdir()
    test_db.unlink(missing_ok=True)


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client):
    return client.post(
        "/login",
        data={"account": "user", "password": "user123"},
        follow_redirects=True,
    )


def test_vision_page_analyzes_image_and_shows_related_news(client, app):
    assert client.get("/vision").status_code == 302
    login(client)
    assert client.get("/vision").status_code == 200

    response = client.post(
        "/vision",
        data={
            "keyword": "人工智慧",
            "image": (BytesIO(make_png()), "news.png"),
        },
        content_type="multipart/form-data",
    )
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "圖片分析完成" in body
    assert "人工智慧圖片相關新聞" in body
    assert "不是由 OpenCV 自動辨識圖片語意" in body

    record = db.query_one(
        "SELECT face_count, brightness, image_quality FROM image_analysis"
    )
    assert record is not None
    assert record["face_count"] >= 0
    assert record["brightness"] > 0
    assert record["image_quality"] in {"Normal", "Low"}
    assert len(list(Path(app.config["UPLOAD_FOLDER"]).iterdir())) == 1


def test_rejects_invalid_or_corrupted_images(client, app):
    login(client)
    invalid_extension = client.post(
        "/vision",
        data={"image": (BytesIO(b"not an image"), "fake.gif")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert "只允許上傳" in invalid_extension.get_data(as_text=True)

    corrupt_jpg = client.post(
        "/vision",
        data={"image": (BytesIO(b"not an image"), "fake.jpg")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert "OpenCV 無法讀取圖片" in corrupt_jpg.get_data(as_text=True)
    upload_dir = Path(app.config["UPLOAD_FOLDER"])
    assert not upload_dir.exists() or not list(upload_dir.iterdir())


def test_vision_api_accepts_image_and_keyword(client):
    response = client.post(
        "/api/vision/analyze",
        data={
            "keyword": "人工智慧",
            "image": (BytesIO(make_png()), "api-image.png"),
        },
        content_type="multipart/form-data",
    )
    payload = response.get_json()
    assert response.status_code == 200
    assert payload["result"]["face_count"] >= 0
    assert payload["news_search"]["found"] == 1
    assert db.query_one(
        "SELECT user_id FROM image_analysis WHERE id = ?", (payload["analysis_id"],)
    )["user_id"] is None
