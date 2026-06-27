"""
app/credibility.py
新聞可信度風險分數計算。

注意：
本專案不直接判定新聞真假。
這裡只做「風險提示」，協助使用者知道哪些地方需要查證。
"""

import json
import re

from utils.regex_cleaner import detect_risk_words
from utils.validators import is_valid_url


def get_credibility_level(score):
    """
    依照風險分數轉成文字等級。
    分數越高，代表越需要查證。
    """
    if score <= 25:
        return "Low Risk"
    elif score <= 60:
        return "Medium Risk"
    else:
        return "High Risk"


def calculate_risk_score(article, source_weight=50, similar_source_count=1):
    """
    計算新聞風險分數。

    article: dict，包含 title、content、url、author、published_at 等欄位
    source_weight: 新聞來源權重，0 到 100，越高代表來源越穩定
    similar_source_count: 類似新聞出現在幾個來源，目前先保留參數，後面可擴充
    """

    score = 0
    reasons = []

    title = article.get("title", "") or ""
    content = article.get("content", "") or ""
    url = article.get("url", "") or ""
    author = article.get("author", "") or ""
    published_at = article.get("published_at", "") or ""

    # 只有單一來源，代表需要再查證
    if similar_source_count <= 1:
        score += 20
        reasons.append("Only one source found")

    # 沒有日期，不容易確認新聞時效
    if not published_at:
        score += 15
        reasons.append("Missing published date")

    # 沒有作者，不容易追蹤責任來源
    if not author:
        score += 15
        reasons.append("Missing author")

    # 標題中出現情緒性或煽動性詞彙
    risk_words = detect_risk_words(title)
    if risk_words:
        score += 15
        reasons.append(f"Title contains risk words: {', '.join(risk_words)}")

    # URL 格式異常
    if not is_valid_url(url):
        score += 10
        reasons.append("Invalid URL format")

    # 內容太短，資訊不足
    if len(content.strip()) < 80:
        score += 10
        reasons.append("Content is too short")

    # 來源權重較低
    if source_weight < 50:
        score += 10
        reasons.append("Source credibility weight is low")

    # 來源權重較高，降低風險
    if source_weight > 80:
        score -= 10
        reasons.append("Source credibility weight is high")

    # 確保分數在 0 到 100 之間
    score = max(0, min(100, score))

    return {
        "risk_score": score,
        "credibility_level": get_credibility_level(score),
        # 存入資料庫時使用 JSON 字串，方便之後再解析
        "risk_reasons": json.dumps(reasons, ensure_ascii=False)
    }
