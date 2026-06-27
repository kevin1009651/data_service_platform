"""
app/routes.py
一般網頁路由。

目前先完成：
1. 首頁：顯示新聞列表
2. 新聞詳細頁：顯示單一新聞內容

之後會加入：
1. 登入頁
2. Dashboard
3. 圖片分析頁
4. 聊天室頁
"""

from flask import Blueprint, abort, current_app, flash, render_template, request
from app.news_feed import fetch_online_news, refresh_hot_news_if_stale
from database.db import query_all, query_one

# Blueprint 可以把同一類路由整理在一起
main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """
    首頁。
    從 SQLite 讀取所有新聞，依建立時間由新到舊排序。
    """
    refresh_result = None
    if not current_app.testing:
        refresh_result = refresh_hot_news_if_stale()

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
        ORDER BY
            CASE WHEN articles.published_at IS NULL OR articles.published_at = '' THEN 1 ELSE 0 END,
            articles.published_at DESC,
            articles.created_at DESC
        LIMIT 30
        """
    )

    return render_template("index.html", articles=articles, refresh_result=refresh_result)


@main_bp.route("/news/search")
def search_news():
    """依使用者關鍵字從網路新聞 RSS 搜尋、分析並顯示結果。"""
    keyword = request.args.get("q", "").strip()
    articles = []
    result = None

    if keyword:
        result = fetch_online_news(keyword)
        if result["status"] == "failed":
            flash(f"新聞搜尋失敗：{result['message']}", "error")
        elif result["article_ids"]:
            placeholders = ",".join("?" for _ in result["article_ids"])
            articles = query_all(
                f"""
                SELECT articles.id, articles.title, articles.summary, articles.url,
                       articles.published_at, articles.risk_score,
                       articles.credibility_level,
                       news_sources.name AS source_name
                FROM articles
                LEFT JOIN news_sources ON articles.source_id = news_sources.id
                WHERE articles.id IN ({placeholders})
                ORDER BY articles.published_at DESC, articles.id DESC
                """,
                tuple(result["article_ids"]),
            )

    return render_template(
        "news_search.html", keyword=keyword, articles=articles, result=result
    )


@main_bp.route("/articles/<int:article_id>")
def article_detail(article_id):
    """
    新聞詳細頁。
    article_id 由網址帶入，例如 /articles/1。
    """
    article = query_one(
        """
        SELECT 
            articles.*,
            news_sources.name AS source_name,
            news_sources.credibility_weight
        FROM articles
        LEFT JOIN news_sources ON articles.source_id = news_sources.id
        WHERE articles.id = ?
        """,
        (article_id,)
    )

    # 如果查不到新聞，就回傳 404
    if article is None:
        abort(404)

    return render_template("article_detail.html", article=article)
