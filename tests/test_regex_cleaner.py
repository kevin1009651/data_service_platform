"""
tests/test_regex_cleaner.py
測試 Regex 清洗與風險詞偵測。
"""

from utils.regex_cleaner import clean_text, detect_risk_words, extract_date


def test_clean_text():
    assert clean_text(" hello   world \n ") == "hello world"


def test_detect_risk_words():
    words = detect_risk_words("震驚！這是獨家消息")
    assert "震驚" in words
    assert "獨家" in words


def test_extract_date():
    assert extract_date("發布日期：2026-06-27") == "2026-06-27"
