from datetime import date

from pydantic import BaseModel

class PriceSentimentPoint(BaseModel):
    date: date
    close: int
    volume: int
    sentiment_score: float | None
    price_change: int | None
    price_change_rate: float | None

class LaggedReturnsPoint(BaseModel):
    date: date
    sentiment_score: float | None
    return_d1: float | None
    return_d2: float | None
    return_d3: float | None

class MovingAveragePoint(BaseModel):
    date: date
    sentiment_score: float | None
    sentiment_ma3: float | None

class CompanyGraphResponse(BaseModel):
    company_id: int
    company_name: str
    ticker: str
    start_date: str
    end_date: str
    price_sentiment: list[PriceSentimentPoint]
    lagged_returns: list[LaggedReturnsPoint]
    moving_average: list[MovingAveragePoint]