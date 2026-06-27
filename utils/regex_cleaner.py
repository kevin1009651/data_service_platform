"""
utils/regex_cleaner.py
正規表示式與文字清洗工具。

對應課程內容：
1. Regular Expression
2. 資料清洗
3. 風險詞偵測
"""

import re


RISK_WORDS = [
    "震驚",
    "獨家",
    "不看會後悔",
    "網友全怒了",
    "醫師不敢說",
    "政府隱瞞",
    "保證有效",
    "立即轉發",
    "爆料",
]


def clean_text(text):
    """
    清理文字中的多餘空白、換行與 tab。
    """
    if text is None:
        return ""

    # 將多個空白字元壓成一個空白
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def detect_risk_words(text):
    """
    偵測文字中是否包含風險詞。
    回傳找到的風險詞列表。
    """
    if not text:
        return []

    found_words = []
    for word in RISK_WORDS:
        if word in text:
            found_words.append(word)

    return found_words


def extract_date(text):
    """
    從文字中擷取日期。
    支援格式範例：
    2026-06-27
    2026/06/27
    """
    if not text:
        return ""

    match = re.search(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}", text)
    return match.group(0) if match else ""


def extract_url(text):
    """
    從文字中擷取 URL。
    """
    if not text:
        return ""

    match = re.search(r"https?://[^\s]+", text)
    return match.group(0) if match else ""


def extract_keywords(text):
    """
    簡單擷取關鍵字。

    目前做法：
    1. 移除標點符號
    2. 取長度 >= 2 的詞
    3. 最多回傳前 8 個

    這不是完整 NLP，只是期末專案可展示的簡化版本。
    """
    if not text:
        return []

    text = clean_text(text)
    text = re.sub(r"[，。！？、,.!?;:()\[\]{}]", " ", text)

    words = [w for w in text.split(" ") if len(w.strip()) >= 2]

    # 去除重複，保留順序
    unique_words = []
    for word in words:
        if word not in unique_words:
            unique_words.append(word)

    return unique_words[:8]
