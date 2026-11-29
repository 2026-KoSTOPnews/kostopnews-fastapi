from datetime import date, datetime
from sqlalchemy.orm import Session

from zoneinfo import ZoneInfo

from app.repository.news_repository import NewsRepository
from app.repository.news_sentiment_repository import NewsSentimentRepository

KST = ZoneInfo("Asia/Seoul")

def get_news_by_date(
    db: Session,
    company_id: int,
    target_date: date,
    page: int = 1,
    size: int = 5,
) -> dict:
    articles = NewsRepository.get_news_by_date(
        db, company_id, target_date, page, size
    )

    has_next = len(articles) > size
    articles = articles[:size]

    article_ids = [article.id for article in articles]
    keywords_by_article = {article_id: [] for article_id in article_ids}

    keyword_rows = NewsRepository.get_keywords_by_article_ids(
        db, article_ids
    )

    for article_id, keyword in keyword_rows:
        keywords_by_article[article_id].append(keyword)

    response = [
        {
            "id": article.id,
            "title": article.title,
            "link": article.link,
            "pub_date": article.pub_date,
            "summary": article.summary,
            "sentiment": article.sentiment,
            "sentiment_score": article.sentiment_score,
            "keywords": keywords_by_article[article.id],
        }
        for article in articles
    ]

    return {
        "items": response,
        "has_next": has_next,
    }

def get_news_for_daily_analysis(
    db: Session,
    company_id: int,
    target_date: date,
) -> list[dict]:
    rows = NewsRepository.get_news_for_daily_analysis(
        db, company_id, target_date
    )

    if not rows:
        return []

    article_ids = [row.id for row in rows]

    keyword_rows = NewsRepository.get_keywords_by_article_ids(
        db, article_ids
    )

    keywords_by_article = {}

    for article_id, keyword in keyword_rows:
        keywords_by_article.setdefault(article_id, []).append(keyword)

    return [
        {
            "id": row.id,
            "title": row.title,
            "pub_date": row.pub_date,
            "summary": row.summary,
            "sentiment": row.sentiment,
            "sentiment_score": row.sentiment_score,
            "keywords": keywords_by_article.get(row.id, []),
        }
        for row in rows
    ]

def get_daily_sentiment_for_analysis(
    db: Session,
    company_id: int,
    target_date: date,
) -> dict:
    if target_date == datetime.now(KST).date():
        # 오늘: 기사별 감성 분석 결과 집계
        rows = NewsSentimentRepository.get_daily_sentiment_counts(
            db, company_id, target_date
        )

        counts = {
            "positive": 0,
            "negative": 0,
            "neutral": 0,
        }

        for sentiment, count, avg_score in rows:
            if sentiment in counts:
                counts[sentiment] = count

        positive = counts["positive"]
        negative = counts["negative"]
        neutral = counts["neutral"]

        total_count = positive + negative + neutral

        return {
            "positive_count": positive,
            "negative_count": negative,
            "neutral_count": neutral,
            "total_count": total_count,
            "sentiment_score": (
                (positive - negative) / total_count
                if total_count else 0
            ),
            "positive_ratio": positive / total_count * 100
            if total_count else 0,
            "negative_ratio": negative / total_count * 100
            if total_count else 0,
            "neutral_ratio": neutral / total_count * 100
            if total_count else 0,
        }

    # 과거: 기존 일간 집계 데이터 조회
    aggregate = NewsSentimentRepository.get_daily_sentiment_aggregate(db, company_id, target_date)

    if aggregate is None:
        return {
            "positive_count": 0,
            "negative_count": 0,
            "neutral_count": 0,
            "total_count": 0,
            "sentiment_score": 0,
            "positive_ratio": 0,
            "negative_ratio": 0,
            "neutral_ratio": 0,
        }

    positive = aggregate.positive_count or 0
    negative = aggregate.negative_count or 0
    neutral = aggregate.neutral_count or 0

    total = positive + negative + neutral

    return {
        "positive_count": positive,
        "negative_count": negative,
        "neutral_count": neutral,
        "total_count": total,
        "sentiment_score": aggregate.sentiment_score or 0,
        "positive_ratio": positive / total * 100 if total else 0,
        "negative_ratio": negative / total * 100 if total else 0,
        "neutral_ratio": neutral / total * 100 if total else 0,
    }