import time
from datetime import date

from app.core.cache import cache
from app.service.kis.client import kis_request
from app.service.kis.ticker import normalize_kis_ticker

CACHE_TTL_TODAY = 30 * 60       # 30분
CACHE_TTL_PAST = 24 * 60 * 60   # 24시간

def get_stock_cache_ttl(end_date: date) -> int:
    if end_date >= date.today():
        return CACHE_TTL_TODAY

    return CACHE_TTL_PAST

def get_daily_stock_prices(
    ticker: str,
    start_date: date,
    end_date: date,
) -> list[dict]:
    """
    국내주식 일별 시세 조회
    """

    stock_code = normalize_kis_ticker(ticker)

    cache_key = (
        "stock",
        stock_code,
        start_date,
        end_date,
    )

    # 캐시 조회
    cached = cache.get(cache_key)

    if cached is not None:
        return cached

    params = {
        "fid_cond_mrkt_div_code": "J",
        "fid_input_iscd": stock_code,
        "fid_input_date_1": start_date.strftime("%Y%m%d"),
        "fid_input_date_2": end_date.strftime("%Y%m%d"),
        "fid_period_div_code": "D",
        "fid_org_adj_prc": "0",
    }

    response = kis_request(
        method="GET",
        path="/uapi/domestic-stock/v1/quotations/inquire-daily-itemchartprice",
        tr_id="FHKST03010100",
        params=params,
    )

    prices = [
        {
            "date": item["stck_bsop_date"],
            "open": int(item["stck_oprc"]),
            "high": int(item["stck_hgpr"]),
            "low": int(item["stck_lwpr"]),
            "close": int(item["stck_clpr"]),
            "volume": int(item["acml_vol"]),
        }
        for item in response.get("output2", [])
    ]

    # 캐시 저장
    cache.set(
        key=cache_key,
        value=prices,
        ttl=get_stock_cache_ttl(end_date),
    )

    return prices

def get_daily_stock_prices_for_companies(
    companies: list,
    start_date: date,
    end_date: date,
) -> list[dict]:
    """
    여러 기업의 일별 주가를 조회한다.
    """

    results = []

    for index, company in enumerate(companies):
        if not company.ticker:
            continue

        # API 요청 간격 확보
        if index > 0:
            time.sleep(1.1)

        prices = get_daily_stock_prices(
            ticker=company.ticker,
            start_date=start_date,
            end_date=end_date,
        )

        results.append({
            "company_id": company.id,
            "company_name": company.name,
            "ticker": company.ticker,
            "prices": prices,
        })

    return results