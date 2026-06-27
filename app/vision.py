"""OpenCV 圖片分析，以及使用者提供關鍵字的相關新聞搜尋。"""

import uuid
from pathlib import Path

import cv2
import numpy as np
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.news_feed import fetch_online_news
from database.db import execute, query_all
from utils.validators import allowed_image_file


vision_bp = Blueprint("vision", __name__)


def save_uploaded_image(file_storage):
    """以 UUID 檔名儲存圖片，避免檔名衝突與路徑穿越。"""
    extension = Path(file_storage.filename).suffix.lower().lstrip(".")
    unique_filename = f"{uuid.uuid4().hex}.{extension}"
    upload_folder = Path(current_app.config["UPLOAD_FOLDER"])
    upload_folder.mkdir(parents=True, exist_ok=True)
    save_path = upload_folder / unique_filename
    file_storage.save(save_path)
    return unique_filename, save_path


def analyze_image_file(image_path):
    """分析人臉數、清晰度、亮度、邊緣密度與基本品質。"""
    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError("OpenCV 無法讀取圖片，請確認檔案內容與格式是否正確。")

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    face_cascade = cv2.CascadeClassifier(cascade_path)
    if face_cascade.empty():
        raise RuntimeError("無法載入 Haar Cascade 人臉偵測模型。")

    faces = face_cascade.detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30)
    )
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(np.mean(gray))
    edges = cv2.Canny(gray, 100, 200)
    edge_density = float(np.count_nonzero(edges) / edges.size)

    warnings = []
    if blur_score < 80:
        warnings.append("圖片可能過於模糊")
    if brightness < 40:
        warnings.append("圖片可能過暗")
    if brightness > 220:
        warnings.append("圖片可能過亮")

    return {
        "face_count": int(len(faces)),
        "blur_score": round(blur_score, 2),
        "brightness": round(brightness, 2),
        "edge_density": round(edge_density, 4),
        "image_quality": "Low" if warnings else "Normal",
        "warnings": warnings,
    }


def save_analysis_result(user_id, filename, result):
    """將圖片分析結果寫入 SQLite。"""
    return execute(
        """
        INSERT INTO image_analysis
        (user_id, filename, face_count, blur_score, brightness, edge_density, image_quality)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id, filename, result["face_count"], result["blur_score"],
            result["brightness"], result["edge_density"], result["image_quality"],
        ),
    )


def get_related_articles(article_ids):
    """依新聞搜尋回傳的 IDs 取得顯示資料。"""
    if not article_ids:
        return []
    placeholders = ",".join("?" for _ in article_ids)
    return query_all(
        f"""
        SELECT articles.id, articles.title, articles.summary, articles.url,
               articles.published_at, articles.risk_score,
               articles.credibility_level, news_sources.name AS source_name
        FROM articles
        LEFT JOIN news_sources ON articles.source_id = news_sources.id
        WHERE articles.id IN ({placeholders})
        ORDER BY articles.published_at DESC, articles.id DESC
        """,
        tuple(article_ids),
    )


@vision_bp.route("/vision", methods=["GET", "POST"])
@login_required
def vision_page():
    """上傳圖片、執行 OpenCV，並依使用者輸入的關鍵字搜尋新聞。"""
    analysis_result = None
    uploaded_filename = None
    related_articles = []
    news_result = None
    keyword = ""

    if request.method == "POST":
        file = request.files.get("image")
        keyword = request.form.get("keyword", "").strip()

        if file is None or not file.filename:
            flash("請選擇要上傳的圖片。", "error")
            return redirect(url_for("vision.vision_page"))
        if not allowed_image_file(file.filename):
            flash("只允許上傳 png、jpg、jpeg 圖片。", "error")
            return redirect(url_for("vision.vision_page"))

        image_path = None
        try:
            uploaded_filename, image_path = save_uploaded_image(file)
            analysis_result = analyze_image_file(image_path)
            save_analysis_result(current_user.id, uploaded_filename, analysis_result)
            flash("圖片分析完成。", "success")

            if keyword:
                news_result = fetch_online_news(keyword, limit=8)
                if news_result["status"] == "success":
                    related_articles = get_related_articles(news_result["article_ids"])
                else:
                    flash(f"相關新聞搜尋失敗：{news_result['message']}", "error")
        except Exception as error:
            if image_path is not None:
                image_path.unlink(missing_ok=True)
            flash(f"圖片分析失敗：{error}", "error")
            return redirect(url_for("vision.vision_page"))

    records = query_all(
        """
        SELECT id, filename, face_count, blur_score, brightness,
               edge_density, image_quality, created_at
        FROM image_analysis
        WHERE user_id = ?
        ORDER BY id DESC LIMIT 10
        """,
        (current_user.id,),
    )
    return render_template(
        "upload_image.html",
        analysis_result=analysis_result,
        uploaded_filename=uploaded_filename,
        records=records,
        keyword=keyword,
        news_result=news_result,
        related_articles=related_articles,
    )
