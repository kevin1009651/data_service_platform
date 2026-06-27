"""
database/seed.py
建立範例資料。

執行方式：
    uv run database/seed.py

功能：
1. 初始化資料庫
2. 建立範例新聞來源
3. 建立範例新聞文章
4. 幫每則新聞計算 risk_score 與 credibility_level
"""

import sys
from pathlib import Path
from werkzeug.security import generate_password_hash

# 讓這個檔案直接執行時，也能 import 專案根目錄的模組
ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_DIR))

from database.db import init_db, execute, query_one
from app.credibility import calculate_risk_score
from utils.regex_cleaner import extract_keywords


def seed_users():
    """建立密碼經過雜湊的 Demo 使用者。"""
    users = [
        {
            "username": "admin",
            "email": "admin@example.com",
            "password": "admin123",
            "role": "admin"
        },
        {
            "username": "user",
            "email": "user@example.com",
            "password": "user123",
            "role": "user"
        }
    ]

    for user in users:
        password_hash = generate_password_hash(user["password"])
        execute(
            """
            INSERT OR IGNORE INTO users (username, email, password_hash, role)
            VALUES (?, ?, ?, ?)
            """,
            (user["username"], user["email"], password_hash, user["role"])
        )


def seed_sources():
    """建立範例新聞來源。"""

    sources = [
        ("Campus News", "https://example.com/campus", 85),
        ("Daily Health Report", "https://example.com/health", 75),
        ("Unknown Blog", "https://unknown.example.com", 35),
    ]

    for name, base_url, weight in sources:
        # INSERT OR IGNORE：如果來源名稱已存在，就跳過，避免 UNIQUE 錯誤
        execute(
            """
            INSERT OR IGNORE INTO news_sources (name, base_url, credibility_weight)
            VALUES (?, ?, ?)
            """,
            (name, base_url, weight)
        )


def get_source_id(name):
    """依照來源名稱取得 source_id。"""
    source = query_one("SELECT id FROM news_sources WHERE name = ?", (name,))
    return source["id"] if source else None


def seed_articles():
    """建立範例新聞。"""

    raw_articles = [
        {
            "title": "校園資訊中心推出新的資料服務平台",
            "summary": "校方宣布將整合公告、活動與資料 API，提升資訊查詢效率。",
            "content": "校園資訊中心表示，新的資料服務平台將支援公告查詢、活動資料整理與 API 介接，方便學生與教師取得即時資訊。",
            "source_name": "Campus News",
            "url": "https://example.com/campus/news-1",
            "author": "Campus Editor",
            "published_at": "2026-06-27"
        },
        {
            "title": "震驚！網友全怒了，這項消息立即轉發",
            "summary": "一則未具名來源消息在社群平台快速流傳。",
            "content": "該文章未提供明確作者，也沒有完整資料來源，只以情緒性標題吸引點閱。",
            "source_name": "Unknown Blog",
            "url": "https://unknown.example.com/post-99",
            "author": "",
            "published_at": ""
        },
        {
            "title": "研究指出良好睡眠與學習效率有關",
            "summary": "健康報告整理近期睡眠與學習效率之間的觀察資料。",
            "content": "報告指出，穩定睡眠、規律作息與適度運動可能有助於維持學習效率。內容提醒讀者仍需依個人狀況調整。",
            "source_name": "Daily Health Report",
            "url": "https://example.com/health/sleep-study",
            "author": "Health Desk",
            "published_at": "2026-06-25"
        },
        {
            "title": "獨家爆料：醫師不敢說的保證有效方法",
            "summary": "文章聲稱某方法可以快速改善所有健康問題。",
            "content": "內容缺乏作者、日期與明確來源，也沒有提供可追蹤資料。",
            "source_name": "Unknown Blog",
            "url": "https://unknown.example.com/post-100",
            "author": "",
            "published_at": "2026-06-24"
        }
    ]

    for item in raw_articles:
        source_id = get_source_id(item["source_name"])
        source = query_one("SELECT credibility_weight FROM news_sources WHERE id = ?", (source_id,))
        source_weight = source["credibility_weight"] if source else 50

        keywords = ",".join(extract_keywords(item["title"] + " " + item["summary"]))

        # 計算風險分數與原因
        result = calculate_risk_score(item, source_weight=source_weight)

        execute(
            """
            INSERT OR IGNORE INTO articles
            (title, summary, content, source_id, url, author, published_at, keywords,
             risk_score, credibility_level, risk_reasons)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item["title"],
                item["summary"],
                item["content"],
                source_id,
                item["url"],
                item["author"],
                item["published_at"],
                keywords,
                result["risk_score"],
                result["credibility_level"],
                result["risk_reasons"]
            )
        )


def main():
    """seed.py 的主流程。"""
    init_db()
    seed_users()
    seed_sources()
    seed_articles()
    print("資料庫初始化、Demo 帳號與範例資料建立完成。")


if __name__ == "__main__":
    main()
