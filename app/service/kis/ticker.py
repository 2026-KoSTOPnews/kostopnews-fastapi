def normalize_kis_ticker(ticker: str) -> str:
    return ticker.replace(".KS", "").replace(".KQ", "")