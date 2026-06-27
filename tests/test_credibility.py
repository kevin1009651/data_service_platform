"""
tests/test_credibility.py
測試可信度風險分數。
"""

from app.credibility import calculate_risk_score


def test_high_risk_title_gets_score():
    article = {
        "title": "震驚！醫師不敢說的保證有效方法",
        "content": "內容很短",
        "url": "https://example.com/test",
        "author": "",
        "published_at": ""
    }

    result = calculate_risk_score(article, source_weight=30)

    assert result["risk_score"] > 50
    assert result["credibility_level"] in ["Medium Risk", "High Risk"]
