from datetime import date

from sqlalchemy.orm import Session

from app.repository.daily_insight_repository import DailyInsightRepository
from app.schema.daily_insight import CompanyDailyInsightResponse

def get_company_daily_insight(
    db: Session,
    company_id: int,
    target_date: date,
) -> CompanyDailyInsightResponse | None:
    insight = DailyInsightRepository.get_company_daily_insight(
        db,
        company_id,
        target_date,
    )

    if insight is None:
        return None

    return CompanyDailyInsightResponse.model_validate(insight)