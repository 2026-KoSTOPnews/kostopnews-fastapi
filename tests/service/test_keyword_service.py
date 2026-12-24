from datetime import date

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.core.config import settings
from app.service.keyword_service import extract_keywords_service, extract_keywords_batch_service, get_company_keywords


def test_get_company_keywords_returns_all_candidates_with_zero_counts():
    """DB에 없는 후보 키워드도 0으로 반환한다."""

    candidate_keywords = ["NAND", "AI", "DRAM", "가전", "갤럭시"]

    current_rows = [
        SimpleNamespace(keyword="AI", count=5),
    ]

    previous_rows = [
        SimpleNamespace(keyword="AI", count=2),
        SimpleNamespace(keyword="NAND", count=3),
    ]

    with (
        patch(
            "app.service.keyword_service.COMPANY_KEYWORDS",
            {1: candidate_keywords},
        ),
        patch(
            "app.service.keyword_service.KeywordRepository.get_keyword_aggregates",
            side_effect=[
                current_rows,   # DAILY 현재
                previous_rows,  # DAILY 이전
                [],             # WEEKLY 현재
                [],             # WEEKLY 이전
                [],             # MONTHLY 현재
                [],             # MONTHLY 이전
            ],
        ),
    ):
        result = get_company_keywords(
            db=SimpleNamespace(),
            company_id=1,
            target_date=date(2026, 12, 23),
        )

    daily_keywords = result["daily"]["keywords"]

    assert len(daily_keywords) == len(candidate_keywords)

    keyword_map = {
        item["keyword"]: item
        for item in daily_keywords
    }

    assert keyword_map["AI"]["count"] == 5
    assert keyword_map["AI"]["previous_count"] == 2
    assert keyword_map["AI"]["change"] == 3

    assert keyword_map["NAND"]["count"] == 0
    assert keyword_map["NAND"]["previous_count"] == 3
    assert keyword_map["NAND"]["change"] == -3

    assert keyword_map["DRAM"]["count"] == 0
    assert keyword_map["DRAM"]["previous_count"] == 0
    assert keyword_map["DRAM"]["change"] == 0

    assert keyword_map["가전"]["count"] == 0
    assert keyword_map["갤럭시"]["count"] == 0


def test_get_company_keywords_returns_candidates_when_current_data_is_empty():
    """현재 기간에 집계 데이터가 없어도 후보 키워드를 반환한다."""

    candidate_keywords = ["NAND", "AI", "DRAM"]

    with (
        patch(
            "app.service.keyword_service.COMPANY_KEYWORDS",
            {1: candidate_keywords},
        ),
        patch(
            "app.service.keyword_service.KeywordRepository.get_keyword_aggregates",
            return_value=[],
        ),
    ):
        result = get_company_keywords(
            db=SimpleNamespace(),
            company_id=1,
            target_date=date(2026, 12, 23),
        )

    daily_keywords = result["daily"]["keywords"]

    assert len(daily_keywords) == 3

    assert all(item["count"] == 0 for item in daily_keywords)
    assert all(item["previous_count"] == 0 for item in daily_keywords)
    assert all(item["change"] == 0 for item in daily_keywords)


@pytest.mark.asyncio
async def test_extract_keywords_service_success(mock_request, keyword_request):
    """키워드 추출 결과를 정상적으로 반환한다."""

    with patch(
        "app.service.keyword_service.call_llm",
        new_callable=AsyncMock,
        return_value='{"keywords": ["AI", "반도체"]}',
    ) as mock_call:
        result = await extract_keywords_service(keyword_request, mock_request)

    assert result.article_id == 1
    assert result.keywords == ["AI", "반도체"]
    mock_call.assert_awaited_once()


@pytest.mark.asyncio
async def test_extract_keywords_service_retries_on_failure(mock_request, keyword_request, monkeypatch):
    """키워드 추출 실패 시 재시도한다."""

    monkeypatch.setattr(settings, "MAX_RETRY", 3)

    with (
        patch(
            "app.service.keyword_service.call_llm",
            new_callable=AsyncMock,
            side_effect=[
                Exception("API error"),
                '{"keywords": ["AI"]}',
            ],
        ) as mock_call,
        patch(
            "app.service.keyword_service.asyncio.sleep",
            new_callable=AsyncMock,
        ) as mock_sleep,
    ):
        result = await extract_keywords_service(keyword_request, mock_request)

    assert result.keywords == ["AI"]
    assert mock_call.await_count == 2
    mock_sleep.assert_awaited_once()


@pytest.mark.asyncio
async def test_extract_keywords_service_returns_none_after_retries(mock_request, keyword_request, monkeypatch):
    """최대 재시도 횟수를 초과하면 None을 반환한다."""

    monkeypatch.setattr(settings, "MAX_RETRY", 3)

    with (
        patch(
            "app.service.keyword_service.call_llm",
            new_callable=AsyncMock,
            side_effect=Exception("API error"),
        ) as mock_call,
        patch(
            "app.service.keyword_service.asyncio.sleep",
            new_callable=AsyncMock,
        ),
    ):
        result = await extract_keywords_service(keyword_request, mock_request)

    assert result is None
    assert mock_call.await_count == 3


@pytest.mark.asyncio
async def test_extract_keywords_service_retries_on_invalid_json(mock_request, keyword_request, monkeypatch):
    """잘못된 JSON 응답이면 재시도한다."""

    monkeypatch.setattr(settings, "MAX_RETRY", 3)

    with (
        patch(
            "app.service.keyword_service.call_llm",
            new_callable=AsyncMock,
            side_effect=[
                "invalid json",
                '{"keywords": ["AI"]}',
            ],
        ) as mock_call,
        patch(
            "app.service.keyword_service.asyncio.sleep",
            new_callable=AsyncMock,
        ),
    ):
        result = await extract_keywords_service(keyword_request, mock_request)

    assert result.keywords == ["AI"]
    assert mock_call.await_count == 2


@pytest.mark.asyncio
async def test_extract_keywords_batch_service_filters_failed_results(mock_request, keyword_request):
    """배치 처리 결과에서 실패한 항목을 제외한다."""

    second_request = SimpleNamespace(
        article_id=2,
        title="두 번째 기사",
        content="두 번째 기사 내용",
    )

    with patch(
        "app.service.keyword_service.extract_keywords_service",
        new_callable=AsyncMock,
        side_effect=[
            SimpleNamespace(article_id=1, keywords=["AI"]),
            None,
        ],
    ):
        results = await extract_keywords_batch_service([keyword_request, second_request], mock_request)

    assert len(results) == 1
    assert results[0].article_id == 1


@pytest.mark.asyncio
async def test_analyze_sentiment_batch_service_limits_concurrency(mock_request, monkeypatch):
    """공용 세마포어로 감성 분석 동시 실행 개수를 제한한다."""

    import app.infrastructure.llm.llm_client as llm_client
    import app.service.sentiment_service as service

    semaphore = asyncio.Semaphore(2)
    monkeypatch.setattr(llm_client, "llm_semaphore", semaphore)
    monkeypatch.setattr(service, "llm_semaphore", semaphore)

    reqs = [
        SimpleNamespace(
            article_id=i,
            company_id=i,
            company_name=f"기업 {i}",
            title=f"기사 {i}",
            content="내용",
        )
        for i in range(5)
    ]

    active = 0
    max_active = 0

    async def mock_analyze(req, _request):
        nonlocal active, max_active

        active += 1
        max_active = max(max_active, active)

        try:
            await asyncio.sleep(0.01)
            return SimpleNamespace(
                article_id=req.article_id,
                company_id=req.company_id,
            )
        finally:
            active -= 1

    with patch.object(
        service,
        "analyze_sentiment_service",
        side_effect=mock_analyze,
    ):
        results = await service.analyze_sentiment_batch_service(
            reqs, mock_request
        )

    assert len(results) == 5
    assert max_active == 2