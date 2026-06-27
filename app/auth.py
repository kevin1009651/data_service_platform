"""
app/auth.py
使用者登入、註冊、登出、Dashboard、收藏新聞功能。
"""

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import (
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from werkzeug.security import check_password_hash, generate_password_hash

from app.crawler import crawl_demo_news
from database.db import execute, query_all, query_one


auth_bp = Blueprint("auth", __name__)


class User(UserMixin):
    """提供 Flask-Login 所需介面的使用者物件。"""

    def __init__(self, id, username, email, role):
        self.id = str(id)
        self.username = username
        self.email = email
        self.role = role

    @staticmethod
    def get(user_id):
        """根據 user_id 從 SQLite 查詢使用者資料。"""
        user = query_one(
            """
            SELECT id, username, email, role
            FROM users
            WHERE id = ?
            """,
            (user_id,)
        )

        if user is None:
            return None

        return User(
            id=user["id"],
            username=user["username"],
            email=user["email"],
            role=user["role"]
        )


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """顯示註冊表單，並建立密碼已雜湊的新使用者。"""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()

        if not username or not email or not password:
            flash("所有欄位都必須填寫。", "error")
            return redirect(url_for("auth.register"))

        if len(password) < 6:
            flash("密碼長度至少需要 6 個字元。", "error")
            return redirect(url_for("auth.register"))

        existing_user = query_one(
            """
            SELECT id
            FROM users
            WHERE username = ? OR email = ?
            """,
            (username, email)
        )

        if existing_user:
            flash("使用者名稱或 Email 已經被註冊。", "error")
            return redirect(url_for("auth.register"))

        password_hash = generate_password_hash(password)

        execute(
            """
            INSERT INTO users (username, email, password_hash, role)
            VALUES (?, ?, ?, ?)
            """,
            (username, email, password_hash, "user")
        )

        flash("註冊成功，請登入。", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """使用 username 或 email 登入。"""
    if request.method == "POST":
        account = request.form.get("account", "").strip()
        password = request.form.get("password", "").strip()

        if not account or not password:
            flash("請輸入帳號與密碼。", "error")
            return redirect(url_for("auth.login"))

        user_row = query_one(
            """
            SELECT id, username, email, password_hash, role
            FROM users
            WHERE username = ? OR email = ?
            """,
            (account, account)
        )

        if user_row is None or not check_password_hash(
            user_row["password_hash"], password
        ):
            flash("帳號或密碼錯誤。", "error")
            return redirect(url_for("auth.login"))

        user = User(
            id=user_row["id"],
            username=user_row["username"],
            email=user_row["email"],
            role=user_row["role"]
        )

        login_user(user)
        flash("登入成功。", "success")
        return redirect(url_for("auth.dashboard"))

    return render_template("login.html")


@auth_bp.route("/logout")
@login_required
def logout():
    """登出目前使用者。"""
    logout_user()
    flash("你已成功登出。", "success")
    return redirect(url_for("main.index"))


@auth_bp.route("/dashboard")
@login_required
def dashboard():
    """顯示目前使用者的基本資料與收藏新聞。"""
    bookmarks = query_all(
        """
        SELECT
            bookmarks.id AS bookmark_id,
            articles.id AS article_id,
            articles.title,
            articles.summary,
            articles.risk_score,
            articles.credibility_level,
            news_sources.name AS source_name,
            bookmarks.created_at AS bookmarked_at
        FROM bookmarks
        JOIN articles ON bookmarks.article_id = articles.id
        LEFT JOIN news_sources ON articles.source_id = news_sources.id
        WHERE bookmarks.user_id = ?
        ORDER BY bookmarks.created_at DESC
        """,
        (current_user.id,)
    )

    return render_template("dashboard.html", bookmarks=bookmarks)


@auth_bp.route("/bookmark/<int:article_id>", methods=["POST"])
@login_required
def bookmark_article(article_id):
    """將指定新聞加入目前使用者的收藏。"""
    article = query_one("SELECT id FROM articles WHERE id = ?", (article_id,))

    if article is None:
        flash("找不到這則新聞。", "error")
        return redirect(url_for("main.index"))

    existing_bookmark = query_one(
        """
        SELECT id
        FROM bookmarks
        WHERE user_id = ? AND article_id = ?
        """,
        (current_user.id, article_id)
    )

    if existing_bookmark:
        flash("這則新聞已經在你的收藏中。", "error")
        return redirect(url_for("main.article_detail", article_id=article_id))

    execute(
        """
        INSERT INTO bookmarks (user_id, article_id)
        VALUES (?, ?)
        """,
        (current_user.id, article_id)
    )

    flash("已加入收藏。", "success")
    return redirect(url_for("main.article_detail", article_id=article_id))


@auth_bp.route("/bookmarks/<int:bookmark_id>/delete", methods=["POST"])
@login_required
def delete_bookmark(bookmark_id):
    """刪除目前使用者自己的收藏。"""
    execute(
        """
        DELETE FROM bookmarks
        WHERE id = ? AND user_id = ?
        """,
        (bookmark_id, current_user.id)
    )

    flash("收藏已刪除。", "success")
    return redirect(url_for("auth.dashboard"))


@auth_bp.route("/admin", methods=["GET", "POST"])
@login_required
def admin_panel():
    """只允許管理員執行 Demo 爬蟲並查看最近紀錄。"""
    if current_user.role != "admin":
        abort(403)

    if request.method == "POST":
        result = crawl_demo_news()
        if result["status"] == "success":
            flash(
                f"爬蟲完成：找到 {result['found']} 筆新聞，"
                f"新增 {result['saved']} 筆，略過 {result['skipped']} 筆。",
                "success",
            )
        else:
            flash(f"爬蟲失敗：{result['message']}", "error")
        return redirect(url_for("auth.admin_panel"))

    logs = query_all(
        """
        SELECT id, source_name, status, message, article_count, created_at
        FROM crawl_logs
        ORDER BY id DESC
        LIMIT 20
        """
    )
    article_count = query_one("SELECT COUNT(*) AS count FROM articles")
    source_count = query_one("SELECT COUNT(*) AS count FROM news_sources")
    return render_template(
        "admin.html",
        logs=logs,
        article_count=article_count["count"],
        source_count=source_count["count"],
    )
