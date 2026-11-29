from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infrastructure.models.news_word_aggregate import NewsWordAggregate

class WordCloudRepository:
    @staticmethod
    def get_company_word_cloud(
        db: Session,
        company_id: int,
        text_type: str,
        start_date: date,
        end_date: date,
        limit: int,
    ):
        query = (
            select(
                NewsWordAggregate.word,
                func.sum(NewsWordAggregate.count).label("count"),
            )
            .where(
                NewsWordAggregate.company_id == company_id,
                NewsWordAggregate.text_type == text_type,
                NewsWordAggregate.period_start >= start_date,
                NewsWordAggregate.period_start < end_date,
            )
            .group_by(NewsWordAggregate.word)
            .order_by(func.sum(NewsWordAggregate.count).desc())
            .limit(limit)
        )

        return db.execute(query).all()