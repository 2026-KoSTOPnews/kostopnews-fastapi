from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.models.news_sentiment_aggregate import NewsSentimentAggregate

class SentimentRepository:
    @staticmethod
    def get_company_sentiment_aggregates(
        db: Session,
        company_id: int,
        period_type: str,
        target_date: date,
        limit: int,
    ) -> list[NewsSentimentAggregate]:
        result = db.execute(
            select(NewsSentimentAggregate)
            .where(
                NewsSentimentAggregate.company_id == company_id,
                NewsSentimentAggregate.period_type == period_type,
                NewsSentimentAggregate.period_start <= target_date,
            )
            .order_by(
                NewsSentimentAggregate.period_start.desc()
            )
            .limit(limit)
        )

        return list(reversed(result.scalars().all()))