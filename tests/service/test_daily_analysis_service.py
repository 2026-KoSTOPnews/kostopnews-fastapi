from datetime import datetime

import pytest

from app.service.daily_analysis_service import build_llm_analysis_input
from app.service.daily_analysis_service import classify_news_market_session
from app.service.daily_analysis_service import calculate_stock_metrics


def test_calculate_stock_metrics():
    stock = {
        "date": "20261127",
        "open": 100000,
        "high": 105000,
        "low": 98000,
        "close": 103000,
        "volume": 1000000,
    }

    previous_stock = {
        "date": "20261126",
        "open": 98000,
        "high": 102000,
        "low": 97000,
        "close": 100000,
        "volume": 800000,
    }

    result = calculate_stock_metrics(stock, previous_stock)

    assert result["daily_change"] == 3000
    assert result["daily_change_rate"] == 3.0
    assert result["intraday_range_rate"] == 7.0
    assert result["volume"] == 1000000
    assert result["volume_change_rate"] == 25.0


def test_calculate_stock_metrics_without_previous_stock():
    stock = {
        "date": "20261127",
        "open": 100000,
        "high": 105000,
        "low": 98000,
        "close": 103000,
        "volume": 1000000,
    }

    result = calculate_stock_metrics(stock, None)

    assert result["daily_change"] is None
    assert result["daily_change_rate"] is None
    assert result["intraday_range_rate"] == 7.0
    assert result["volume"] == 1000000
    assert result["volume_change_rate"] is None


def test_calculate_stock_metrics_without_stock():
    result = calculate_stock_metrics(None, None)

    assert result == {
        "daily_change": None,
        "daily_change_rate": None,
        "intraday_range_rate": None,
        "volume": None,
        "volume_change_rate": None,
    }


@pytest.mark.parametrize(
    ("pub_date", "expected"),
    [
        (datetime(2026, 11, 27, 8, 30), "pre_market"),
        (datetime(2026, 11, 27, 9, 0), "market_hours"),
        (datetime(2026, 11, 27, 12, 0), "market_hours"),
        (datetime(2026, 11, 27, 15, 29), "market_hours"),
        (datetime(2026, 11, 27, 15, 30), "after_market"),
        (datetime(2026, 11, 27, 18, 0), "after_market"),
        (None, "unknown"),
    ],
)
def test_classify_news_market_session(pub_date, expected):
    assert classify_news_market_session(pub_date) == expected


def test_build_llm_analysis_input():
    analysis_data = {
        "company_id": 1,
        "company_name": "삼성전자",
        "ticker": "005930.KS",
        "analysis_date": "2026-11-27",
        "stock": {
            "open": 100000,
            "high": 105000,
            "low": 98000,
            "close": 103000,
            "volume": 1000000,
        },
        "previous_stock": {
            "close": 100000,
            "volume": 800000,
        },
        "stock_metrics": {
            "daily_change": 3000,
            "daily_change_rate": 3.0,
            "intraday_range_rate": 7.0,
            "volume": 1000000,
            "volume_change_rate": 25.0,
        },
        "sentiment": {
            "positive_count": 5,
            "negative_count": 2,
            "neutral_count": 3,
            "total_count": 10,
            "sentiment_score": 0.3,
            "positive_ratio": 0.5,
            "negative_ratio": 0.2,
            "neutral_ratio": 0.3,
        },
        "news_count": 1,
        "news_session_counts": {
            "pre_market": 0,
            "market_hours": 1,
            "after_market": 0,
            "unknown": 0,
        },
        "news": [
            {
                "id": 1,
                "title": "삼성전자 실적 개선 기대",
                "pub_date": datetime(2026, 11, 27, 10, 30),
                "summary": "삼성전자의 실적 개선이 기대된다는 내용",
                "sentiment": "positive",
                "sentiment_score": 0.8,
                "keywords": ["삼성전자", "실적"],
                "market_session": "market_hours",
            }
        ],
    }

    result = build_llm_analysis_input(analysis_data)

    assert result["company"]["name"] == "삼성전자"
    assert result["stock"]["daily_change_rate"] == 3.0
    assert result["news_sentiment"]["positive_count"] == 5
    assert result["news_summary"]["total_count"] == 1
    assert result["news"][0]["market_session"] == "market_hours"
    assert result["news"][0]["published_at"] == "2026-11-27T10:30:00"
    assert "id" not in result["news"][0]