from datetime import date, timedelta, datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

from app.core.config import settings

from app.infrastructure.models.daily_insight import CompanyDailyInsight
from app.infrastructure.llm.llm_client import generate_daily_analysis
from app.infrastructure.models.company import Company
from app.service.kis.stock import get_daily_stock_prices
from app.service.news_service import get_daily_sentiment_for_analysis, get_news_for_daily_analysis

KST = ZoneInfo("Asia/Seoul")

async def run_daily_analysis(
    db: Session,
    company_id: int,
    target_date: date,
) -> str:
    # 1. 뉴스 및 주가 데이터 조회
    analysis_data = get_daily_analysis_data(
        db=db,
        company_id=company_id,
        target_date=target_date,
    )

    # 2. LLM 입력 데이터 구성
    analysis_input = build_llm_analysis_input(analysis_data)

    # 3. 종합 분석 생성
    analysis = await generate_daily_analysis(analysis_input)

    if not analysis:
        raise RuntimeError("종합 분석 결과가 생성되지 않았습니다.")

    # 4. 분석 결과 저장
    save_daily_analysis(
        db=db,
        company_id=company_id,
        target_date=target_date,
        analysis=analysis,
        model_version=settings.SOLAR_MODEL,
    )

    return analysis

def classify_news_market_session(pub_date: datetime | None) -> str:
    if pub_date is None:
        return "unknown"

    # timezone 정보가 있는 경우 한국 시간으로 변환
    if pub_date.tzinfo is not None:
        pub_date = pub_date.astimezone(KST)

    news_time = pub_date.time()

    if news_time < time(9, 0):
        return "pre_market"

    if news_time < time(15, 30):
        return "market_hours"

    return "after_market"

def get_daily_analysis_data(
    db: Session,
    company_id: int,
    target_date: date,
) -> dict:
    company = db.execute(
        select(Company).where(Company.id == company_id)
    ).scalar_one_or_none()

    if company is None:
        raise ValueError(f"기업을 찾을 수 없습니다. company_id={company_id}")

    if not company.ticker:
        raise ValueError(f"종목 코드가 없습니다. company_id={company_id}")

    # 당일 및 이전 거래일 주가 조회
    stock_prices = get_daily_stock_prices(
        ticker=company.ticker,
        start_date=target_date - timedelta(days=10),
        end_date=target_date,
    )

    # 날짜 내림차순 정렬
    stock_prices = sorted(
        stock_prices,
        key=lambda item: item["date"],
        reverse=True,
    )

    target_date_str = target_date.strftime("%Y%m%d")

    target_index = next(
        (
            index
            for index, item in enumerate(stock_prices)
            if item["date"] == target_date_str
        ),
        None,
    )

    target_stock = (
        stock_prices[target_index]
        if target_index is not None
        else None
    )

    previous_stock = (
        stock_prices[target_index + 1]
        if target_index is not None and target_index + 1 < len(stock_prices)
        else None
    )

    # 당일 뉴스 감성 및 뉴스 목록 조회
    sentiment = get_daily_sentiment_for_analysis(
        db=db,
        company_id=company_id,
        target_date=target_date,
    )

    news = get_news_for_daily_analysis(
        db=db,
        company_id=company_id,
        target_date=target_date,
    )

    # 뉴스별 주식시장 발표 시간대 분류
    news = [
        {
            **item,
            "market_session": classify_news_market_session(item["pub_date"]),
        }
        for item in news
    ]

    # 시간대별 뉴스 개수 집계
    news_session_counts = {
        "pre_market": 0,
        "market_hours": 0,
        "after_market": 0,
        "unknown": 0,
    }

    for item in news:
        news_session_counts[item["market_session"]] += 1

    stock_metrics = calculate_stock_metrics(
        stock=target_stock,
        previous_stock=previous_stock,
    )

    return {
        "company_id": company.id,
        "company_name": company.name,
        "ticker": company.ticker,
        "analysis_date": target_date.isoformat(),
        "stock": target_stock,
        "previous_stock": previous_stock,
        "stock_metrics": stock_metrics,
        "sentiment": sentiment,
        "news_count": len(news),
        "news_session_counts": news_session_counts,
        "news": news,
    }

def calculate_stock_metrics(
    stock: dict | None,
    previous_stock: dict | None,
) -> dict:
    if stock is None:
        return {
            "daily_change": None,
            "daily_change_rate": None,
            "intraday_range_rate": None,
            "volume": None,
            "volume_change_rate": None,
        }

    close = stock["close"]
    open_price = stock["open"]
    high = stock["high"]
    low = stock["low"]
    volume = stock["volume"]

    previous_close = previous_stock["close"] if previous_stock else None
    previous_volume = previous_stock["volume"] if previous_stock else None

    daily_change = (
        close - previous_close
        if previous_close is not None
        else None
    )

    daily_change_rate = (
        daily_change / previous_close * 100
        if previous_close
        else None
    )

    intraday_range_rate = (
        (high - low) / open_price * 100
        if open_price
        else None
    )

    volume_change_rate = (
        (volume - previous_volume) / previous_volume * 100
        if previous_volume
        else None
    )

    return {
        "daily_change": daily_change,
        "daily_change_rate": round(daily_change_rate, 2) if daily_change_rate is not None else None,
        "intraday_range_rate": round(intraday_range_rate, 2) if intraday_range_rate is not None else None,
        "volume": volume,
        "volume_change_rate": round(volume_change_rate, 2) if volume_change_rate is not None else None,
    }

def build_llm_analysis_input(analysis_data: dict) -> dict:
    stock = analysis_data["stock"]
    stock_metrics = analysis_data["stock_metrics"]
    sentiment = analysis_data["sentiment"]

    # 뉴스별 분석에 필요한 정보만 추출
    news_items = []

    for item in analysis_data["news"]:
        news_items.append({
            "title": item["title"],
            "summary": item["summary"],
            "published_at": (
                item["pub_date"].isoformat()
                if item["pub_date"]
                else None
            ),
            "market_session": item["market_session"],
            "sentiment": item["sentiment"],
            "sentiment_score": item["sentiment_score"],
            "keywords": item["keywords"],
        })

    return {
        "company": {
            "name": analysis_data["company_name"],
            "ticker": analysis_data["ticker"],
            "analysis_date": analysis_data["analysis_date"],
        },
        "stock": {
            "available": stock is not None,
            "open": stock["open"] if stock else None,
            "high": stock["high"] if stock else None,
            "low": stock["low"] if stock else None,
            "close": stock["close"] if stock else None,
            "volume": stock["volume"] if stock else None,
            "previous_close": (
                analysis_data["previous_stock"]["close"]
                if analysis_data["previous_stock"]
                else None
            ),
            **stock_metrics,
        },
        "news_sentiment": sentiment,
        "news_summary": {
            "total_count": analysis_data["news_count"],
            "session_counts": analysis_data["news_session_counts"],
        },
        "news": news_items,
    }

def save_daily_analysis(
    db: Session,
    company_id: int,
    target_date: date,
    analysis: str,
    model_version: str,
) -> None:
    stmt = insert(CompanyDailyInsight).values(
        company_id=company_id,
        analysis_date=target_date,
        integrated_analysis=analysis,
        model_version=model_version,
    )

    stmt = stmt.on_conflict_do_update(
        constraint="uq_company_daily_insights",
        set_={
            "integrated_analysis": stmt.excluded.integrated_analysis,
            "model_version": stmt.excluded.model_version,
            "updated_at": datetime.now(KST),
        },
    )

    db.execute(stmt)
    db.commit()