"""從 Google News RSS 搜尋或同步近期熱門新聞。"""

from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup

from app.credibility import calculate_risk_score
from config import (
    NEWS_FETCH_LIMIT,
    NEWS_REFRESH_MINUTES,
    NEWS_REQUEST_TIMEOUT,
    NEWS_RSS_PARAMS,
    NEWS_RSS_SEARCH_URL,
    NEWS_RSS_TOP_URL,
)
from database.db import execute, query_one
from utils.regex_cleaner import clean_text, extract_keywords


USER_AGENT = "AI-FakeNews-Shield/1.0 (educational project)"
HOT_NEWS_LOG_NAME = "Google News 熱門"


def _element_text(item, name):
    element = item.find(name)
    return clean_text(element.text) if element is not None and element.text else ""


def _published_date(raw_date):
    if not raw_date:
        return ""
    try:
        return parsedate_to_datetime(raw_date).date().isoformat()
    except (TypeError, ValueError, OverflowError):
        return ""


def parse_google_news_rss(xml_content, limit=NEWS_FETCH_LIMIT):
    """解析 RSS XML，回傳標準化新聞資料。"""
    root = ElementTree.fromstring(xml_content)
    articles = []

    for item in root.findall("./channel/item")[:limit]:
        source_element = item.find("source")
        source_name = clean_text(source_element.text) if source_element is not None else "Unknown Source"
        source_url = (
            clean_text(source_element.attrib.get("url", ""))
            if source_element is not None
            else ""
        )
        title = _element_text(item, "title")
        suffix = f" - {source_name}"
        if source_name and title.endswith(suffix):
            title = title[:-len(suffix)].strip()

        description_html = _element_text(item, "description")
        description = clean_text(
            BeautifulSoup(description_html, "html.parser").get_text(" ", strip=True)
        )
        url = _element_text(item, "link")
        if not title or not url:
            continue

        articles.append(
            {
                "title": title,
                "summary": description[:500] or "Google News RSS 未提供新聞摘要。",
                "content": description,
                "source_name": source_name or "Unknown Source",
                "source_url": source_url,
                "url": url,
                "author": "",
                "published_at": _published_date(_element_text(item, "pubDate")),
                "keywords": ",".join(extract_keywords(f"{title} {description}")),
            }
        )

    return articles


def _source_base_url(article):
    if article["source_url"].startswith(("http://", "https://")):
        return article["source_url"]
    parsed = urlparse(article["url"])
    return f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else "https://news.google.com"


def _get_or_create_source(article):
    source = query_one(
        "SELECT id, credibility_weight FROM news_sources WHERE name = ?",
        (article["source_name"],),
    )
    if source:
        return source["id"], source["credibility_weight"]

    source_id = execute(
        """
        INSERT INTO news_sources (name, base_url, credibility_weight)
        VALUES (?, ?, ?)
        """,
        (article["source_name"], _source_base_url(article), 50),
    )
    return source_id, 50


def save_online_article(article):
    """儲存網路新聞；回傳 (article_id, 是否為本次新增)。"""
    existing = query_one("SELECT id FROM articles WHERE url = ?", (article["url"],))
    if existing:
        return existing["id"], False

    source_id, source_weight = _get_or_create_source(article)
    risk = calculate_risk_score(article, source_weight=source_weight)
    article_id = execute(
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
    return article_id, True


def _write_log(source_name, status, message, article_count):
    execute(
        """
        INSERT INTO crawl_logs (source_name, status, message, article_count)
        VALUES (?, ?, ?, ?)
        """,
        (source_name, status, message, article_count),
    )


def fetch_online_news(keyword=None, limit=NEWS_FETCH_LIMIT):
    """抓取熱門或關鍵字新聞，儲存後回傳真實新增與略過數。"""
    keyword = clean_text(keyword)
    source_name = f"Google News 搜尋：{keyword}" if keyword else HOT_NEWS_LOG_NAME
    url = NEWS_RSS_SEARCH_URL if keyword else NEWS_RSS_TOP_URL
    params = dict(NEWS_RSS_PARAMS)
    if keyword:
        params["q"] = keyword

    try:
        response = requests.get(
            url,
            params=params,
            headers={"User-Agent": USER_AGENT},
            timeout=NEWS_REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        articles = parse_google_news_rss(response.content, limit=limit)
        if not articles:
            raise ValueError("新聞來源沒有回傳可解析的新聞。")

        article_ids = []
        saved = 0
        for article in articles:
            article_id, created = save_online_article(article)
            article_ids.append(article_id)
            saved += int(created)

        result = {
            "status": "success",
            "keyword": keyword,
            "found": len(articles),
            "saved": saved,
            "skipped": len(articles) - saved,
            "article_ids": article_ids,
        }
        _write_log(
            source_name,
            "success",
            f"Found {result['found']}; saved {saved}; skipped {result['skipped']}.",
            result["found"],
        )
        return result
    except (requests.RequestException, ElementTree.ParseError, ValueError) as error:
        message = str(error)
        _write_log(source_name, "failed", message, 0)
        return {
            "status": "failed",
            "keyword": keyword,
            "message": message,
            "found": 0,
            "saved": 0,
            "skipped": 0,
            "article_ids": [],
        }


def refresh_hot_news_if_stale():
    """熱門新聞在快取時間內只使用資料庫，避免每次開首頁都連網。"""
    recent_log = query_one(
        """
        SELECT id FROM crawl_logs
        WHERE source_name = ? AND status = 'success'
          AND created_at >= datetime('now', ?)
        ORDER BY id DESC LIMIT 1
        """,
        (HOT_NEWS_LOG_NAME, f"-{NEWS_REFRESH_MINUTES} minutes"),
    )
    if recent_log:
        return {"status": "cached"}
    return fetch_online_news()
