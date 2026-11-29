from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infrastructure.models import NewsSentimentAggregate
from app.infrastructure.models.news_analysis import NewsAnalysis
from app.infrastructure.models.news_article import NewsArticle

class NewsSentimentRepository:
    @staticmethod
    def get_daily_sentiment_counts(
        db: Session,
        company_id: int,
        target_date: date,
    ):
        start_datetime = datetime.combine(target_date, time.min)
        end_datetime = start_datetime + timedelta(days=1)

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
                NewsArticle.pub_date >= start_datetime,
                NewsArticle.pub_date < end_datetime,
                NewsAnalysis.sentiment.is_not(None),
            )
            .group_by(NewsAnalysis.sentiment)
        )

        return result.all()

    @staticmethod
    def get_daily_sentiment_aggregate(
        db: Session,
        company_id: int,
        target_date: date,
    ) -> NewsSentimentAggregate | None:
        period_start = datetime.combine(target_date, time.min)

        result = db.execute(
            select(NewsSentimentAggregate)
            .where(
                NewsSentimentAggregate.company_id == company_id,
                NewsSentimentAggregate.period_type == "DAILY",
                NewsSentimentAggregate.period_start == period_start,
            )
        )

        return result.scalar_one_or_none()

    @staticmethod
    def get_daily_sentiments_by_period(
            db: Session,
            company_id: int,
            start_date: date,
            end_date: date,
    ) -> list[NewsSentimentAggregate]:
        start_datetime = datetime.combine(start_date, time.min)
        end_datetime = datetime.combine(
            end_date + timedelta(days=1),
            time.min,
        )

        result = db.execute(
            select(NewsSentimentAggregate)
            .where(
                NewsSentimentAggregate.company_id == company_id,
                NewsSentimentAggregate.period_type == "DAILY",
                NewsSentimentAggregate.period_start >= start_datetime,
                NewsSentimentAggregate.period_start < end_datetime,
            )
            .order_by(NewsSentimentAggregate.period_start.asc())
        )

        return result.scalars().all()