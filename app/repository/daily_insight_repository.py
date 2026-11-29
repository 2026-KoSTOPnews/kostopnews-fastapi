from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.infrastructure.models.daily_insight import CompanyDailyInsight
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")

class DailyInsightRepository:
    @staticmethod
    def get_company_daily_insight(
            db: Session,
            company_id: int,
            target_date: date,
    ) -> CompanyDailyInsight | None:
        stmt = select(CompanyDailyInsight).where(
            CompanyDailyInsight.company_id == company_id,
            CompanyDailyInsight.analysis_date == target_date,
        )

        return db.execute(stmt).scalar_one_or_none()

    @staticmethod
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