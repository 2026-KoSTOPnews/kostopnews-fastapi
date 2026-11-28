def calculate_stock_metrics(stock: dict | None) -> dict:
    """
    주가 변동 지표 계산
    """

    if not stock:
        return {
            "daily_change_rate": None,
            "intraday_range_rate": None,
            "volume": None,
        }

    open_price = stock["open"]
    high_price = stock["high"]
    low_price = stock["low"]
    close_price = stock["close"]

    return {
        "daily_change_rate": (
            (close_price - open_price) / open_price * 100
            if open_price else None
        ),
        "intraday_range_rate": (
            (high_price - low_price) / open_price * 100
            if open_price else None
        ),
        "volume": stock["volume"],
    }

def calculate_daily_analysis_metrics(data: dict) -> dict:
    """
    뉴스 및 주가 종합 분석 지표 계산
    """

    stock_metrics = calculate_stock_metrics(data["stock"])

    sentiment = data["sentiment"]

    return {
        "company_id": data["company_id"],
        "company_name": data["company_name"],
        "ticker": data["ticker"],
        "analysis_date": data["analysis_date"],
        "stock": stock_metrics,
        "sentiment": sentiment,
        "news_count": data["news_count"],
        "news": data["news"],
    }