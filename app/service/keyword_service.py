from fastapi import Request

from datetime import date, timedelta
from dateutil.relativedelta import relativedelta

import asyncio
import json
import logging

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.keywords import COMPANY_KEYWORDS
from app.infrastructure.llm.llm_client import call_llm, llm_semaphore
from app.infrastructure.llm.prompts import keyword_prompt
from app.repository.keyword_repository import KeywordRepository
from app.schema.keyword import KeywordsRequest, KeywordsResponse

logger = logging.getLogger(__name__)

def get_company_keywords(db: Session, company_id: int, target_date: date) -> dict:
    def get_aggregates(period_type: str):
        # 현재 기간 계산
        if period_type == "DAILY":
            period_start = target_date
        elif period_type == "WEEKLY":
            period_start = target_date - timedelta(days=target_date.weekday())
        elif period_type == "MONTHLY":
            period_start = target_date.replace(day=1)
        else:
            return {
                "period_start": None,
                "previous_period_start": None,
                "keywords": [],
            }

        # 이전 기간 계산
        if period_type == "DAILY":
            previous_period_start = period_start - timedelta(days=1)
        elif period_type == "WEEKLY":
            previous_period_start = period_start - timedelta(weeks=1)
        elif period_type == "MONTHLY":
            previous_period_start = period_start - relativedelta(months=1)

        # 현재 기간 조회
        current_rows = KeywordRepository.get_keyword_aggregates(
            db, company_id, period_type, period_start
        )

        # 이전 기간 조회
        previous_rows = KeywordRepository.get_keyword_aggregates(
            db, company_id, period_type, previous_period_start
        )

        # 현재 기간 키워드 집계 결과
        current_counts = {
            row.keyword: row.count
            for row in current_rows
        }

        # 이전 기간 키워드 집계 결과
        previous_counts = {
            row.keyword: row.count
            for row in previous_rows
        }

        # 기업별 주요 키워드 후보 전체 조회
        candidate_keywords = COMPANY_KEYWORDS.get(company_id, [])

        # 영어 알파벳순 → 한글 가나다순 → 기타
        def sort_key(keyword: str):
            if keyword[0].isascii() and keyword[0].isalpha():
                return (0, keyword.lower())
            elif "가" <= keyword[0] <= "힣":
                return (1, keyword)
            else:
                return (2, keyword.lower())

        candidate_keywords = sorted(candidate_keywords, key=sort_key)

        keywords = []

        for keyword in candidate_keywords:
            current_count = current_counts.get(keyword, 0)
            previous_count = previous_counts.get(keyword, 0)

            keywords.append({
                "keyword": keyword,
                "count": current_count,
                "previous_count": previous_count,
                "change": current_count - previous_count,
            })

        return {
            "period_start": period_start,
            "previous_period_start": previous_period_start,
            "keywords": keywords,
        }

    return {
        "daily": get_aggregates("DAILY"),
        "weekly": get_aggregates("WEEKLY"),
        "monthly": get_aggregates("MONTHLY"),
    }

async def extract_keywords_batch_service(reqs: list[KeywordsRequest], request: Request) -> list[KeywordsResponse]:
    async def extract_with_limit(req: KeywordsRequest) -> KeywordsResponse | None:
        async with llm_semaphore:
            return await extract_keywords_service(req, request)

    results = await asyncio.gather(*(extract_with_limit(req) for req in reqs))

    return [result for result in results if result is not None]

async def extract_keywords_service(req: KeywordsRequest, request: Request) -> KeywordsResponse | None:
    client = request.app.state.llm_client
    prompt = keyword_prompt(req.title, req.content)

    for attempt in range(settings.MAX_RETRY):
        try:
            result = await call_llm(client, prompt)
            parsed = json.loads(result)

            return KeywordsResponse(
                article_id=req.article_id,
                keywords=parsed["keywords"],
            )

        except Exception as e:
            logger.warning(
                "Keyword extraction failed | article_id=%s | retry=%d/%d | error=%s",
                req.article_id,
                attempt + 1,
                settings.MAX_RETRY,
                e,
            )

            if attempt < settings.MAX_RETRY - 1:
                await asyncio.sleep(settings.RETRY_DELAY * (2 ** attempt))

    return None