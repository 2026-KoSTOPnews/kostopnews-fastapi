from datetime import date

from fastapi import Depends, APIRouter, HTTPException, Query

from sqlalchemy.orm import Session

from app.core.date import get_today_kst
from app.infrastructure.database import get_db
from app.core.security import verify_airflow_api_key
from app.schema.daily_insight import DailyInsightResponse
from app.service.daily_analysis_service import run_daily_analysis
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Insight"])

@router.post("/insight/{company_id}", dependencies=[Depends(verify_airflow_api_key)], response_model=DailyInsightResponse)
async def run_company_daily_analysis(company_id: int, target_date: date = Query(default_factory=get_today_kst), db: Session = Depends(get_db)):
    try:
        await run_daily_analysis(
            db=db,
            company_id=company_id,
            target_date=target_date,
        )

        return {
            "message": "일일 종합 분석이 성공적으로 저장되었습니다.",
            "status": "completed",
        }

    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(
            "종합 분석 실패: company_id=%s, target_date=%s",
            company_id,
            target_date,
        )
        raise HTTPException(
            status_code=500,
            detail=f"종합 분석 실패: {str(e)}",
        )