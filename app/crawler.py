"""使用 BeautifulSoup 與 Regex 清洗本地 Demo 新聞並寫入 SQLite。"""

from bs4 import BeautifulSoup

from app.credibility import calculate_risk_score
from config import BASE_DIR
from database.db import execute, query_one
from utils.regex_cleaner import clean_text, extract_date, extract_keywords


def get_or_create_source(source_name):
    """取得新聞來源；不存在時依名稱建立預設權重。"""
    source_name = clean_text(source_name) or "Unknown Source"
    source = query_one(
        "SELECT id, credibility_weight FROM news_sources WHERE name = ?",
        (source_name,),
    )
    if source:
        return source["id"], source["credibility_weight"]

    if "Unknown" in source_name:
        credibility_weight = 35
    elif "Campus" in source_name or "Public" in source_name:
        credibility_weight = 85
    else:
        credibility_weight = 60

    source_id = execute(
        """
        INSERT INTO news_sources (name, base_url, credibility_weight)
        VALUES (?, ?, ?)
        """,
        (source_name, "https://example.com", credibility_weight),
    )
    return source_id, credibility_weight


def parse_article(article_tag):
    """解析單一 article.news-item 並清洗文字、日期與關鍵字。"""
    def text(selector, default=""):
        tag = article_tag.select_one(selector)
        return clean_text(tag.get_text()) if tag else default

    url_tag = article_tag.select_one(".url")
    url = clean_text(url_tag.get("href", "")) if url_tag else ""
    title = text(".title")
    summary = text(".summary")

    return {
        "title": title,
        "summary": summary,
        "content": text(".content"),
        "source_name": text(".source", "Unknown Source"),
        "url": url,
        "author": text(".author"),
        "published_at": extract_date(text(".date")),
        "keywords": ",".join(extract_keywords(f"{title} {summary}")),
    }


def save_article(article):
    """新增尚未存在的 URL；回傳 True 代表本次真的新增。"""
    if query_one("SELECT id FROM articles WHERE url = ?", (article["url"],)):
        return False

    source_id, source_weight = get_or_create_source(article["source_name"])
    risk = calculate_risk_score(
        article, source_weight=source_weight, similar_source_count=1
    )
    execute(
        """
        INSERT INTO articles
        (title, summary, content, source_id, url, author, published_at, keywords,
         risk_score, credibility_level, risk_reasons)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            article["title"], article["summary"], article["content"], source_id,
            article["url"], article["author"], article["published_at"],
            article["keywords"], risk["risk_score"], risk["credibility_level"],
            risk["risk_reasons"],
        ),
    )
    return True


def write_crawl_log(source_name, status, message, article_count):
    """寫入成功或失敗的爬蟲紀錄。"""
    execute(
        """
        INSERT INTO crawl_logs (source_name, status, message, article_count)
        VALUES (?, ?, ?, ?)
        """,
        (source_name, status, message, article_count),
    )


def crawl_demo_news():
    """讀取本地 sample_news.html，解析、評分並儲存新聞。"""
    sample_path = BASE_DIR / "data" / "sample_news.html"

    try:
        if not sample_path.exists():
            raise FileNotFoundError(f"找不到檔案：{sample_path}")

        soup = BeautifulSoup(sample_path.read_text(encoding="utf-8"), "html.parser")
        article_tags = soup.select("article.news-item")
        if not article_tags:
            raise ValueError("sample_news.html 裡面找不到 article.news-item")

        inserted_count = 0
        skipped_count = 0
        for article_tag in article_tags:
            article = parse_article(article_tag)
            if not article["title"] or not article["url"]:
                skipped_count += 1
            elif save_article(article):
                inserted_count += 1
            else:
                skipped_count += 1

        message = f"Demo crawler completed. Found {len(article_tags)} articles."
        write_crawl_log("sample_news.html", "success", message, len(article_tags))
        return {
            "status": "success",
            "message": message,
            "found": len(article_tags),
            "saved": inserted_count,
            "skipped": skipped_count,
        }
    except Exception as error:
        error_message = str(error)
        write_crawl_log("sample_news.html", "failed", error_message, 0)
        return {
            "status": "failed",
            "message": error_message,
            "found": 0,
            "saved": 0,
            "skipped": 0,
        }
