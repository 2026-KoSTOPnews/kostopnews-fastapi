from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session

from app.core.cache import cache
from app.core.date import get_today_kst

from app.infrastructure.database import get_db
from app.schema.graph import CompanyGraphResponse
from app.schema.daily_insight import CompanyDailyInsightResponse
from app.schema.keyword import CompanyKeywordResponse
from app.schema.news import NewsPageResponse
from app.schema.sentiment import CompanySentimentResponse
from app.service.graph_analysis_service import get_company_graph_data
from app.service.daily_insight_service import get_company_daily_insight
from app.service.keyword_service import get_company_keywords
from app.service.news_service import get_news_by_date
from app.service.sentiment_service import get_company_sentiment

router = APIRouter(prefix="/api/companies", tags=["Main"])

@router.get("/{company_id}/daily-insights", response_model=CompanyDailyInsightResponse)
def read_company_daily_insight(
    company_id: int,
    target_date: date = Query(default_factory=get_today_kst),
    db: Session = Depends(get_db),
):
    yesterday = get_today_kst() - timedelta(days=1)
    cache_key = ("daily_insights", company_id, target_date)

    if target_date == yesterday:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    result = get_company_daily_insight(db, company_id, target_date)

    if result is None:
        raise HTTPException(status_code=404, detail="분석 결과를 찾을 수 없습니다.")

    if target_date == yesterday:
        cache.set(cache_key, result, ttl=3600)

    return result

@router.get("/{company_id}/sentiment", response_model=CompanySentimentResponse)
def read_company_sentiment(
    company_id: int,
    target_date: date = Query(default_factory=get_today_kst),
    db: Session = Depends(get_db),
):
    cache_key = ("sentiment", company_id, target_date)
    yesterday = get_today_kst() - timedelta(days=1)

    if target_date == yesterday:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    result = get_company_sentiment(db, company_id, target_date)

    if target_date == yesterday:
        cache.set(cache_key, result, ttl=3600)

    return result

@router.get("/{company_id}/keywords", response_model=CompanyKeywordResponse)
def read_company_keywords(
    company_id: int,
    target_date: date = Query(default_factory=get_today_kst),
    db: Session = Depends(get_db),
):
    cache_key = ("keywords", company_id, target_date)
    yesterday = get_today_kst() - timedelta(days=1)

    if target_date == yesterday:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    result = get_company_keywords(db, company_id, target_date)

    if target_date == yesterday:
        cache.set(cache_key, result, ttl=3600)

    return result

@router.get("/{company_id}/news", response_model=NewsPageResponse)
def read_company_news(
    company_id: int,
    target_date: date = Query(default_factory=get_today_kst),
    page: int = Query(1, ge=1),
    size: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
):
    today = get_today_kst()
    yesterday = today - timedelta(days=1)

    cache_key = ("news", company_id, target_date, page, size)
    cache_enabled = target_date in (today, yesterday)

    if cache_enabled:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    result = get_news_by_date(db, company_id, target_date, page, size)

    if cache_enabled:
        cache.set(cache_key, result, ttl=600)

    return result

@router.get("/{company_id}/graph", response_model=CompanyGraphResponse)
def read_company_graph(
    company_id: int,
    start_date: date = Query(...),
    end_date: date = Query(...),
    db: Session = Depends(get_db),
):
    # 조회 기간 검증
    if start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="시작일은 종료일보다 늦을 수 없습니다.",
        )

    cache_key = ("graph", company_id, start_date, end_date)

    # 캐시 조회
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        result = get_company_graph_data(
            db=db,
            company_id=company_id,
            start_date=start_date,
            end_date=end_date,
        )

    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e),
        )

    # 캐시 저장
    cache.set(cache_key, result, ttl=600)

    return result