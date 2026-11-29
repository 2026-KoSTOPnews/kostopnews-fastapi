import pytest

from datetime import date, datetime
from types import SimpleNamespace

from app.service import graph_analysis_service
from app.service.graph_analysis_service import build_sentiment_by_date
from app.service.graph_analysis_service import calculate_adjusted_sentiment
from app.service.graph_analysis_service import build_graph_base_data
from app.service.graph_analysis_service import calculate_stock_returns
from app.service.graph_analysis_service import calculate_lagged_returns
from app.service.graph_analysis_service import calculate_moving_average_sentiment


def test_get_company_graph_data(monkeypatch):
    company = SimpleNamespace(
        id=1,
        name="삼성전자",
        ticker="005930",
    )

    monkeypatch.setattr(
        graph_analysis_service.CompanyRepository,
        "get_company_by_id",
        lambda db, company_id: company,
    )

    monkeypatch.setattr(
        graph_analysis_service,
        "get_daily_stock_prices",
        lambda **kwargs: [
            {
                "date": "20261127",
                "close": 100000,
                "volume": 1000,
            },
            {
                "date": "20261130",
                "close": 105000,
                "volume": 1200,
            },
            {
                "date": "20261201",
                "close": 102000,
                "volume": 1100,
            },
            {
                "date": "20261202",
                "close": 103000,
                "volume": 1300,
            },
        ],
    )

    monkeypatch.setattr(
        graph_analysis_service.NewsSentimentRepository,
        "get_daily_sentiments_by_period",
        lambda **kwargs: [],
    )

    result = graph_analysis_service.get_company_graph_data(
        db=None,
        company_id=1,
        start_date=date(2026, 11, 30),
        end_date=date(2026, 12, 1),
    )

    assert result["company_id"] == 1
    assert result["company_name"] == "삼성전자"
    assert result["ticker"] == "005930"

    assert len(result["price_sentiment"]) == 2
    assert len(result["lagged_returns"]) == 2
    assert len(result["moving_average"]) == 2

    assert result["price_sentiment"][0]["date"] == date(2026, 11, 30)
    assert result["price_sentiment"][0]["price_change_rate"] == 5.0


def test_calculate_adjusted_sentiment_weekend():
    """주말 감성이 다음 거래일에 반영되는지 확인"""

    sentiment_by_date = {
        date(2026, 11, 27): {
            "sentiment_score": 0.6,
            "news_count": 10,
        },
        date(2026, 11, 28): {
            "sentiment_score": 0.8,
            "news_count": 5,
        },
        date(2026, 11, 29): {
            "sentiment_score": -0.2,
            "news_count": 5,
        },
    }

    trading_dates = [
        date(2026, 11, 27),
        date(2026, 11, 30),
    ]

    result = calculate_adjusted_sentiment(
        sentiment_by_date,
        trading_dates,
    )

    expected = (
        (0.8 * 5 * 0.5) + (-0.2 * 5 * 0.5)
    ) / (
        (5 * 0.5) + (5 * 0.5)
    )

    assert result[date(2026, 11, 27)] == pytest.approx(0.6)
    assert result[date(2026, 11, 30)] == pytest.approx(expected)


def test_calculate_adjusted_sentiment_holiday():
    """평일 공휴일 감성에 0.5 가중치가 적용되는지 확인"""

    sentiment_by_date = {
        date(2026, 11, 30): {
            "sentiment_score": 0.6,
            "news_count": 10,
        },
        date(2026, 12, 1): {
            "sentiment_score": -0.8,
            "news_count": 5,
        },
    }

    trading_dates = [
        date(2026, 11, 30),
        date(2026, 12, 2),
    ]

    result = calculate_adjusted_sentiment(
        sentiment_by_date,
        trading_dates,
        market_closed_dates={
            date(2026, 12, 1),
        },
    )

    # 12월 1일 뉴스만 12월 2일에 반영
    expected = -0.8

    assert result[date(2026, 11, 30)] == pytest.approx(0.6)
    assert result[date(2026, 12, 2)] == pytest.approx(expected)


def test_calculate_adjusted_sentiment_no_news():
    """뉴스가 없는 거래일은 None으로 반환"""

    trading_dates = [
        date(2026, 11, 27),
        date(2026, 11, 30),
    ]

    result = calculate_adjusted_sentiment(
        {},
        trading_dates,
    )

    assert result == {
        date(2026, 11, 27): None,
        date(2026, 11, 30): None,
    }


def test_calculate_adjusted_sentiment_empty_trading_dates():
    """거래일이 없으면 빈 딕셔너리 반환"""

    result = calculate_adjusted_sentiment(
        {},
        [],
    )

    assert result == {}


def test_calculate_adjusted_sentiment_multiple_holidays():
    """주말 및 평일 휴장일 감성이 다음 거래일에 함께 반영되는지 확인"""

    sentiment_by_date = {
        date(2026, 12, 24): {
            "sentiment_score": 0.5,
            "news_count": 10,
        },
        date(2026, 12, 25): {
            "sentiment_score": -0.5,
            "news_count": 10,
        },
        date(2026, 12, 28): {
            "sentiment_score": 0.8,
            "news_count": 10,
        },
    }

    trading_dates = [
        date(2026, 12, 24),
        date(2026, 12, 28),
    ]

    result = calculate_adjusted_sentiment(
        sentiment_by_date,
        trading_dates,
        market_closed_dates={
            date(2026, 12, 25),
        },
    )

    expected = (
        (-0.5 * 10 * 0.5) + (0.8 * 10)
    ) / (
        (10 * 0.5) + 10
    )

    assert result[date(2026, 12, 24)] == pytest.approx(0.5)
    assert result[date(2026, 12, 28)] == pytest.approx(expected)


def test_build_sentiment_by_date():
    """DB 감성 집계 데이터를 날짜별 딕셔너리로 변환"""

    aggregates = [
        SimpleNamespace(
            period_start=datetime(2026, 11, 27),
            sentiment_score=0.6,
            positive_count=6,
            negative_count=2,
            neutral_count=2,
        ),
        SimpleNamespace(
            period_start=datetime(2026, 11, 28),
            sentiment_score=0.8,
            positive_count=8,
            negative_count=1,
            neutral_count=1,
        ),
    ]

    result = build_sentiment_by_date(aggregates)

    assert result == {
        date(2026, 11, 27): {
            "sentiment_score": 0.6,
            "news_count": 10,
        },
        date(2026, 11, 28): {
            "sentiment_score": 0.8,
            "news_count": 10,
        },
    }


def test_build_graph_base_data():
    """주가 데이터와 조정 감성 데이터를 거래일 기준으로 결합"""

    stock_prices = [
        {
            "date": "20261130",
            "close": 105000,
            "volume": 200000,
        },
        {
            "date": "20261127",
            "close": 100000,
            "volume": 150000,
        },
    ]

    sentiment_by_date = {
        date(2026, 11, 27): {
            "sentiment_score": 0.6,
            "news_count": 10,
        },
        date(2026, 11, 28): {
            "sentiment_score": 0.8,
            "news_count": 5,
        },
        date(2026, 11, 29): {
            "sentiment_score": -0.2,
            "news_count": 5,
        },
    }

    result = build_graph_base_data(
        stock_prices=stock_prices,
        sentiment_by_date=sentiment_by_date,
    )

    assert result == [
        {
            "date": date(2026, 11, 27),
            "close": 100000,
            "volume": 150000,
            "sentiment_score": 0.6,
        },
        {
            "date": date(2026, 11, 30),
            "close": 105000,
            "volume": 200000,
            "sentiment_score": 0.3,
        },
    ]


def test_calculate_stock_returns():
    """전 거래일 대비 주가 등락률 계산"""

    graph_data = [
        {
            "date": date(2026, 11, 30),
            "close": 105000,
            "volume": 200000,
            "sentiment_score": 0.3,
        },
        {
            "date": date(2026, 11, 27),
            "close": 100000,
            "volume": 150000,
            "sentiment_score": 0.6,
        },
        {
            "date": date(2026, 12, 1),
            "close": 102000,
            "volume": 180000,
            "sentiment_score": -0.2,
        },
    ]

    result = calculate_stock_returns(graph_data)

    assert result[0]["price_change"] is None
    assert result[0]["price_change_rate"] is None

    assert result[1]["price_change"] == 5000
    assert result[1]["price_change_rate"] == pytest.approx(5.0)

    assert result[2]["price_change"] == -3000
    assert result[2]["price_change_rate"] == pytest.approx(-2.857142857)


def test_calculate_lagged_returns():
    graph_data = [
        {
            "date": date(2026, 11, 27),
            "sentiment_score": 0.6,
            "price_change_rate": None,
        },
        {
            "date": date(2026, 11, 30),
            "sentiment_score": 0.3,
            "price_change_rate": 5.0,
        },
        {
            "date": date(2026, 12, 1),
            "sentiment_score": -0.2,
            "price_change_rate": -2.0,
        },
        {
            "date": date(2026, 12, 2),
            "sentiment_score": 0.8,
            "price_change_rate": 1.5,
        },
        {
            "date": date(2026, 12, 3),
            "sentiment_score": 0.4,
            "price_change_rate": 0.8,
        },
    ]

    result = calculate_lagged_returns(graph_data)

    assert len(result) == 5

    # 11/27 감성 → 이후 거래일 등락률
    assert result[0]["return_d1"] == 5.0
    assert result[0]["return_d2"] == -2.0
    assert result[0]["return_d3"] == 1.5

    # 마지막 날짜는 미래 거래일이 없음
    assert result[-1]["return_d1"] is None
    assert result[-1]["return_d2"] is None
    assert result[-1]["return_d3"] is None


def test_calculate_moving_average_sentiment():
    graph_data = [
        {"date": date(2026, 11, 27), "sentiment_score": 0.6},
        {"date": date(2026, 11, 30), "sentiment_score": 0.3},
        {"date": date(2026, 12, 1), "sentiment_score": -0.2},
        {"date": date(2026, 12, 2), "sentiment_score": 0.8},
        {"date": date(2026, 12, 3), "sentiment_score": None},
    ]

    result = calculate_moving_average_sentiment(graph_data)

    assert result[0]["sentiment_ma3"] is None
    assert result[1]["sentiment_ma3"] is None

    assert result[2]["sentiment_ma3"] == pytest.approx(
        (0.6 + 0.3 - 0.2) / 3
    )

    assert result[3]["sentiment_ma3"] == pytest.approx(
        (0.3 - 0.2 + 0.8) / 3
    )

    # 최근 3거래일 중 감성 데이터가 없는 날이 있음
    assert result[4]["sentiment_ma3"] is None