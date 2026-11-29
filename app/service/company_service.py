from sqlalchemy.orm import Session

from app.infrastructure.models.company import Company
from app.repository.company_repository import CompanyRepository

def get_companies(db: Session) -> list[Company]:
    return CompanyRepository.get_companies(db)