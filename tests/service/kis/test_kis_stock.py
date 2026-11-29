import pytest

from datetime import date

from app.infrastructure.database import create_db_engine, create_session_factory
from app.repository.company_repository import CompanyRepository
from app.service.kis.stock import get_daily_stock_prices_for_companies


@pytest.mark.integration
def test_get_multiple_companies_stock_prices():
    engine = create_db_engine()
    SessionLocal = create_session_factory(engine)

    try:
        with SessionLocal() as db:
            companies = CompanyRepository.get_companies(db)

            companies = [
                company for company in companies
                if company.ticker is not None
            ]

            results = get_daily_stock_prices_for_companies(
                companies=companies,
                start_date=date(2026, 11, 20),
                end_date=date(2026, 11, 27),
            )

        assert len(results) == 10

        for result in results:
            print(
                result["company_name"],
                len(result["prices"]),
            )

    finally:
        engine.dispose()