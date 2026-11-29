from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from app.infrastructure.models.news_sentiment_aggregate import NewsSentimentAggregate
from app.repository.company_repository import CompanyRepository
from app.repository.news_sentiment_repository import NewsSentimentRepository
from app.service.kis.stock import get_daily_stock_prices


NON_TRADING_WEIGHT = 0.5

def calculate_adjusted_sentiment(
    sentiment_by_date: dict[date, dict],
    trading_dates: list[date],
    market_closed_dates: set[date] | None = None,
) -> dict[date, float | None]:

    trading_dates = sorted(set(trading_dates))
    market_closed_dates = market_closed_dates or set()

    if not trading_dates:
        return {}

    trading_date_set = set(trading_dates)

    sentiment_groups = {
        trading_date: []
        for trading_date in trading_dates
    }

    for news_date, sentiment in sentiment_by_date.items():
        score = sentiment["sentiment_score"]
        news_count = sentiment["news_count"]

        if score is None or not news_count:
            continue

        if news_date in trading_date_set:
            target_date = news_date
            weight = 1.0

        elif (
            news_date.weekday() >= 5
            or news_date in market_closed_dates
        ):
            target_date = next(
                (d for d in trading_dates if d > news_date),
                None,
            )
            weight = NON_TRADING_WEIGHT

        else:
            continue

        if target_date is None:
            continue

        sentiment_groups[target_date].append({
            "score": score,
            "count": news_count,
            "weight": weight,
        })

    adjusted_sentiments = {}

    for trading_date, items in sentiment_groups.items():
        total_weighted_score = sum(
            item["score"] * item["count"] * item["weight"]
            for item in items
        )

        total_weight = sum(
            item["count"] * item["weight"]
            for item in items
        )

        adjusted_sentiments[trading_date] = (
            total_weighted_score / total_weight
            if total_weight > 0
            else None
        )

    return adjusted_sentiments

def build_sentiment_by_date(
    aggregates: list[NewsSentimentAggregate],
) -> dict[date, dict]:
    """뉴스 감성 집계 데이터를 날짜별 딕셔너리로 변환"""

    sentiment_by_date = {}

    for aggregate in aggregates:
        if aggregate.period_start is None:
            continue

        target_date = aggregate.period_start.date()

        news_count = (
            (aggregate.positive_count or 0)
            + (aggregate.negative_count or 0)
            + (aggregate.neutral_count or 0)
        )

        sentiment_by_date[target_date] = {
            "sentiment_score": aggregate.sentiment_score,
            "news_count": news_count,
        }

    return sentiment_by_date


def build_graph_base_data(
    stock_prices: list[dict],
    sentiment_by_date: dict[date, dict],
    market_closed_dates: set[date] | None = None,
) -> list[dict]:
    """주가와 조정 감성 데이터를 거래일 기준으로 결합"""

    trading_dates = [
        datetime.strptime(item["date"], "%Y%m%d").date()
        for item in stock_prices
    ]

    adjusted_sentiments = calculate_adjusted_sentiment(
        sentiment_by_date=sentiment_by_date,
        trading_dates=trading_dates,
        market_closed_dates=market_closed_dates,
    )

    stock_by_date = {
        datetime.strptime(item["date"], "%Y%m%d").date(): item
        for item in stock_prices
    }

    graph_data = []

    for trading_date in sorted(trading_dates):
        stock = stock_by_date[trading_date]

        graph_data.append({
            "date": trading_date,
            "close": stock["close"],
            "volume": stock["volume"],
            "sentiment_score": adjusted_sentiments[trading_date],
        })

    return graph_data


def calculate_stock_returns(
    graph_data: list[dict],
) -> list[dict]:
    """전 거래일 대비 주가 등락률 계산"""

    sorted_data = sorted(
        graph_data,
        key=lambda item: item["date"],
    )

    result = []

    previous_close = None

    for item in sorted_data:
        current_close = item["close"]

        if previous_close is None or previous_close == 0:
            price_change = None
            price_change_rate = None
        else:
            price_change = current_close - previous_close
            price_change_rate = (
                price_change / previous_close
            ) * 100

        result.append({
            **item,
            "price_change": price_change,
            "price_change_rate": price_change_rate,
        })

        previous_close = current_close

    return result

def calculate_lagged_returns(
    graph_data: list[dict],
) -> list[dict]:
    """감성 점수와 이후 1~3거래일 주가 등락률 연결"""

    sorted_data = sorted(
        graph_data,
        key=lambda item: item["date"],
    )

    result = []

    for i, item in enumerate(sorted_data):
        row = {
            "date": item["date"],
            "sentiment_score": item["sentiment_score"],
        }

        for lag in range(1, 4):
            future_index = i + lag

            row[f"return_d{lag}"] = (
                sorted_data[future_index]["price_change_rate"]
                if future_index < len(sorted_data)
                else None
            )

        result.append(row)

    return result

def calculate_moving_average_sentiment(
    graph_data: list[dict],
    window: int = 3,
) -> list[dict]:
    """거래일 기준 감성 점수 이동평균 계산"""

    sorted_data = sorted(
        graph_data,
        key=lambda item: item["date"],
    )

    result = []

    for i, item in enumerate(sorted_data):
        if i < window - 1:
            moving_average = None
        else:
            scores = [
                sorted_data[j]["sentiment_score"]
                for j in range(i - window + 1, i + 1)
            ]

            moving_average = (
                sum(scores) / window
                if all(score is not None for score in scores)
                else None
            )

        result.append({
            "date": item["date"],
            "sentiment_score": item["sentiment_score"],
            "sentiment_ma3": moving_average,
        })

    return result

def get_company_graph_data(
    db: Session,
    company_id: int,
    start_date: date,
    end_date: date,
    market_closed_dates: set[date] | None = None,
) -> dict:
    """기업별 주가 및 뉴스 감성 그래프 데이터 조회"""

    # 1. 기업 조회
    company = CompanyRepository.get_company_by_id(
        db=db,
        company_id=company_id,
    )

    if company is None:
        raise ValueError(
            f"기업을 찾을 수 없습니다. company_id={company_id}"
        )

    if not company.ticker:
        raise ValueError(
            f"종목 코드가 없습니다. company_id={company_id}"
        )

    # 2. 조회 기간 확장
    # 이전 거래일 등락률 및 이동평균 계산을 위한 앞쪽 버퍼
    stock_start_date = start_date - timedelta(days=14)

    # D+3 등락률 계산을 위한 뒤쪽 버퍼
    stock_end_date = end_date + timedelta(days=14)

    sentiment_start_date = start_date - timedelta(days=14)

    # 3. 주가 데이터 조회
    stock_prices = get_daily_stock_prices(
        ticker=company.ticker,
        start_date=stock_start_date,
        end_date=stock_end_date,
    )

    if not stock_prices:
        raise ValueError("조회 기간의 주가 데이터가 없습니다.")

    # 4. 뉴스 감성 집계 데이터 조회
    aggregates = NewsSentimentRepository.get_daily_sentiments_by_period(
        db=db,
        company_id=company_id,
        start_date=sentiment_start_date,
        end_date=end_date,
    )

    # 5. 감성 데이터를 날짜별 딕셔너리로 변환
    sentiment_by_date = build_sentiment_by_date(aggregates)

    # 6. 주가와 감성 데이터 결합
    graph_base_data = build_graph_base_data(
        stock_prices=stock_prices,
        sentiment_by_date=sentiment_by_date,
        market_closed_dates=market_closed_dates,
    )

    # 7. 주가 등락률 계산
    graph_base_data = calculate_stock_returns(
        graph_data=graph_base_data,
    )

    # 8. 시차별 등락률 계산
    lagged_returns = calculate_lagged_returns(
        graph_data=graph_base_data,
    )

    # 9. 이동평균 감성 점수 계산
    moving_average = calculate_moving_average_sentiment(
        graph_data=graph_base_data,
    )

    # 10. 요청한 기간만 반환
    def is_in_requested_period(item: dict) -> bool:
        return start_date <= item["date"] <= end_date

    graph_base_data = list(
        filter(is_in_requested_period, graph_base_data)
    )

    lagged_returns = list(
        filter(is_in_requested_period, lagged_returns)
    )

    moving_average = list(
        filter(is_in_requested_period, moving_average)
    )

    return {
        "company_id": company.id,
        "company_name": company.name,
        "ticker": company.ticker,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "price_sentiment": graph_base_data,
        "lagged_returns": lagged_returns,
        "moving_average": moving_average,
    }