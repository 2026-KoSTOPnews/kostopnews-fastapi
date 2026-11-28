from pydantic import BaseModel

class DailyInsightResponse(BaseModel):
    message: str
    status: str