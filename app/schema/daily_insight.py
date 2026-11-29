from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

class DailyInsightResponse(BaseModel):
    message: str
    status: str

class CompanyDailyInsightResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    company_id: int
    analysis_date: date
    integrated_analysis: str
    model_version: str | None
    created_at: datetime
    updated_at: datetime