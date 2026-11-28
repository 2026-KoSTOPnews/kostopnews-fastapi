from datetime import date, datetime, time, timedelta

from sqlalchemy import and_, exists, select, func
from sqlalchemy.orm import Session

from app.infrastructure.models import NewsSentimentAggregate
from app.infrastructure.models.news_analysis import NewsAnalysis
from app.infrastructure.models.news_article import NewsArticle
from app.infrastructure.models.news_keywords import NewsKeyword
from app.infrastructure.models.news_mention import NewsMention

from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")

def get_news_by_date(db: Session, company_id: int, target_date: date, page: int = 1, size: int = 5) -> dict:
    start_datetime = datetime.combine(target_date, datetime.min.time())
    end_datetime = start_datetime + timedelta(days=1)

    result = db.execute(
        select(
            NewsArticle.id,
            NewsArticle.title,
            NewsArticle.link,
            NewsArticle.pub_date,
            NewsAnalysis.summary,
            NewsAnalysis.sentiment,
            NewsAnalysis.sentiment_score,
        )
        .outerjoin(
            NewsAnalysis,
            (NewsAnalysis.article_id == NewsArticle.id)
            & (NewsAnalysis.company_id == company_id),
        )
        .where(
            NewsArticle.pub_date >= start_datetime,
            NewsArticle.pub_date < end_datetime,
            select(NewsMention.article_id)
            .where(
                NewsMention.article_id == NewsArticle.id,
                NewsMention.company_id == company_id,
            )
            .exists(),
        )
        .order_by(NewsArticle.pub_date.desc())
        .offset((page - 1) * size)
        .limit(size + 1)
    )

    articles = result.all()
    has_next = len(articles) > size
    articles = articles[:size]

    article_ids = [article.id for article in articles]
    keywords_by_article = {article_id: [] for article_id in article_ids}

    if article_ids:
        keyword_result = db.execute(
            select(
                NewsKeyword.article_id,
                NewsKeyword.keyword,
            )
            .where(NewsKeyword.article_id.in_(article_ids))
            .order_by(NewsKeyword.article_id, NewsKeyword.id)
        )

        for article_id, keyword in keyword_result.all():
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
    """
    종합 분석을 위한 기업별 당일 뉴스 전체 조회
    """

    start_datetime = datetime.combine(target_date, time.min)
    end_datetime = start_datetime + timedelta(days=1)

    result = db.execute(
        select(
            NewsArticle.id,
            NewsArticle.title,
            NewsArticle.pub_date,
            NewsAnalysis.summary,
            NewsAnalysis.sentiment,
            NewsAnalysis.sentiment_score,
        )
        .outerjoin(
            NewsAnalysis,
            and_(
                NewsAnalysis.article_id == NewsArticle.id,
                NewsAnalysis.company_id == company_id,
            ),
        )
        .where(
            NewsArticle.pub_date >= start_datetime,
            NewsArticle.pub_date < end_datetime,
            exists().where(
                and_(
                    NewsMention.article_id == NewsArticle.id,
                    NewsMention.company_id == company_id,
                )
            ),
        )
        .order_by(NewsArticle.pub_date.asc())
    )

    rows = result.all()

    if not rows:
        return []

    article_ids = [row.id for row in rows]

    keyword_result = db.execute(
        select(
            NewsKeyword.article_id,
            NewsKeyword.keyword,
        )
        .where(NewsKeyword.article_id.in_(article_ids))
    )

    keywords_by_article = {}

    for article_id, keyword in keyword_result.all():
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
        result = db.execute(
            select(
                NewsAnalysis.sentiment,
                func.count(NewsAnalysis.id),
                func.avg(NewsAnalysis.sentiment_score),
            )
            .join(
                NewsArticle,
                NewsArticle.id == NewsAnalysis.article_id,
            )
            .where(
                NewsAnalysis.company_id == company_id,
                NewsArticle.pub_date >= datetime.combine(
                    target_date, time.min
                ),
                NewsArticle.pub_date < datetime.combine(
                    target_date + timedelta(days=1), time.min
                ),
                NewsAnalysis.sentiment.is_not(None),
            )
            .group_by(NewsAnalysis.sentiment)
        )

        counts = {
            "positive": 0,
            "negative": 0,
            "neutral": 0,
        }

        score_sum = 0.0
        total_count = 0

        for sentiment, count, avg_score in result.all():
            if sentiment in counts:
                counts[sentiment] = count
                score_sum += (avg_score or 0) * count
                total_count += count

        positive = counts["positive"]
        negative = counts["negative"]
        neutral = counts["neutral"]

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
    period_start = datetime.combine(target_date, time.min)

    aggregate = db.execute(
        select(NewsSentimentAggregate)
        .where(
            NewsSentimentAggregate.company_id == company_id,
            NewsSentimentAggregate.period_type == "DAILY",
            NewsSentimentAggregate.period_start == period_start,
        )
    ).scalar_one_or_none()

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