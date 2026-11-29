from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.models.company import Company

class CompanyRepository:
    @staticmethod
    def get_companies(db: Session) -> list[Company]:
        result = db.execute(
            select(Company)
            .order_by(Company.id)
        )

        return list(result.scalars().all())

    @staticmethod
    def get_company_by_id(db: Session, company_id: int) -> Company | None:
        result = db.execute(
            select(Company).where(Company.id == company_id)
        )

        return result.scalar_one_or_none()