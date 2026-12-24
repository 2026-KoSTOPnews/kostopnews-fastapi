from datetime import date

from sqlalchemy import select, case, func
from sqlalchemy.orm import Session

from app.infrastructure.models.news_keyword_aggregate import NewsKeywordAggregate

class KeywordRepository:
    @staticmethod
    def get_keyword_aggregates(
        db: Session,
        company_id: int,
        period_type: str,
        period_start: date,
    ) -> list[NewsKeywordAggregate]:
        result = db.execute(
            select(NewsKeywordAggregate)
            .where(
                NewsKeywordAggregate.company_id == company_id,
                NewsKeywordAggregate.period_type == period_type,
                NewsKeywordAggregate.period_start == period_start,
            )
            .order_by(
                case(
                    (NewsKeywordAggregate.keyword.op("~")(r"^[A-Za-z]"), 0),
                    (NewsKeywordAggregate.keyword.op("~")(r"^[가-힣]"), 1),
                    else_=2,
                ),
                func.lower(NewsKeywordAggregate.keyword).asc(),
            )
        )

        return list(result.scalars().all())