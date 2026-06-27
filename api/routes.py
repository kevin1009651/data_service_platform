"""
api/routes.py
REST API 路由。

API 的任務：
1. 讓外部系統可以用 JSON 格式取得資料
2. 對應課程中的 REST API 與 Data API Service
"""

from flask import Blueprint, jsonify, request
from flask_login import current_user
from app.crawler import crawl_demo_news
from app.news_feed import fetch_online_news
from app.vision import analyze_image_file, save_analysis_result, save_uploaded_image
from database.db import query_all, query_one
from utils.validators import allowed_image_file

api_bp = Blueprint("api", __name__, url_prefix="/api")


def row_to_dict(row):
    """
    將 sqlite3.Row 轉成 dict。
    jsonify 不能直接完整處理 sqlite3.Row，所以先轉成一般字典。
    """
    if row is None:
        return None
    return dict(row)


@api_bp.route("/articles", methods=["GET"])
def get_articles():
    """
    GET /api/articles
    回傳所有新聞資料。
    """
    articles = query_all(
        """
        SELECT 
            articles.id,
            articles.title,
            articles.summary,
            articles.url,
            articles.published_at,
            articles.risk_score,
            articles.credibility_level,
            news_sources.name AS source_name
        FROM articles
        LEFT JOIN news_sources ON articles.source_id = news_sources.id
        ORDER BY articles.created_at DESC
        """
    )

    return jsonify({
        "count": len(articles),
        "articles": [row_to_dict(article) for article in articles]
    })


@api_bp.route("/articles/<int:article_id>", methods=["GET"])
def get_article(article_id):
    """
    GET /api/articles/<id>
    回傳單一新聞資料。
    """
    article = query_one(
        """
        SELECT 
            articles.*,
            news_sources.name AS source_name
        FROM articles
        LEFT JOIN news_sources ON articles.source_id = news_sources.id
        WHERE articles.id = ?
        """,
        (article_id,)
    )

    if article is None:
        return jsonify({"error": "Article not found"}), 404

    return jsonify(row_to_dict(article))


@api_bp.route("/search", methods=["GET"])
def search_articles():
    """
    GET /api/search?q=關鍵字
    使用查詢參數 q 搜尋新聞標題或摘要。
    """
    keyword = request.args.get("q", "").strip()

    if not keyword:
        return jsonify({"error": "Missing query parameter q"}), 400

    like_keyword = f"%{keyword}%"

    articles = query_all(
        """
        SELECT 
            articles.id,
            articles.title,
            articles.summary,
            articles.published_at,
            articles.risk_score,
            articles.credibility_level,
            news_sources.name AS source_name
        FROM articles
        LEFT JOIN news_sources ON articles.source_id = news_sources.id
        WHERE articles.title LIKE ? OR articles.summary LIKE ? OR articles.content LIKE ?
        ORDER BY articles.created_at DESC
        """,
        (like_keyword, like_keyword, like_keyword)
    )

    return jsonify({
        "query": keyword,
        "count": len(articles),
        "articles": [row_to_dict(article) for article in articles]
    })


@api_bp.route("/sources", methods=["GET"])
def get_sources():
    """
    GET /api/sources
    回傳新聞來源列表。
    """
    sources = query_all(
        """
        SELECT id, name, base_url, credibility_weight, created_at
        FROM news_sources
        ORDER BY credibility_weight DESC
        """
    )

    return jsonify({
        "count": len(sources),
        "sources": [row_to_dict(source) for source in sources]
    })


@api_bp.route("/crawl", methods=["POST"])
def api_crawl():
    """POST /api/crawl：手動觸發本地 Demo 新聞爬蟲。"""
    result = crawl_demo_news()
    if result["status"] == "failed":
        return jsonify(result), 500
    return jsonify(result)


@api_bp.route("/news/search", methods=["POST"])
def api_search_online_news():
    """POST /api/news/search，JSON 格式：{"q": "關鍵字"}。"""
    payload = request.get_json(silent=True) or {}
    keyword = str(payload.get("q", "")).strip()
    if not keyword:
        return jsonify({"error": "Missing JSON field q"}), 400

    result = fetch_online_news(keyword)
    status_code = 200 if result["status"] == "success" else 502
    return jsonify(result), status_code


@api_bp.route("/vision/analyze", methods=["POST"])
def api_vision_analyze():
    """以 multipart/form-data 上傳 image，並可附加 keyword 搜尋新聞。"""
    file = request.files.get("image")
    keyword = request.form.get("keyword", "").strip()
    if file is None or not file.filename:
        return jsonify({"error": "Missing image file"}), 400
    if not allowed_image_file(file.filename):
        return jsonify({"error": "Only png, jpg, jpeg files are allowed"}), 400

    image_path = None
    try:
        filename, image_path = save_uploaded_image(file)
        result = analyze_image_file(image_path)
        user_id = current_user.id if current_user.is_authenticated else None
        analysis_id = save_analysis_result(user_id, filename, result)
        news_result = fetch_online_news(keyword, limit=8) if keyword else None
        return jsonify(
            {
                "analysis_id": analysis_id,
                "filename": filename,
                "result": result,
                "news_search": news_result,
            }
        )
    except Exception as error:
        if image_path is not None:
            image_path.unlink(missing_ok=True)
        return jsonify({"error": str(error)}), 500
