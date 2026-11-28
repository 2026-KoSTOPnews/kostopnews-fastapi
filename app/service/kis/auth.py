import time
from threading import Lock

import httpx

from app.core.config import settings

_token: str | None = None
_token_expires_at: float = 0
_token_lock = Lock()

def get_access_token() -> str:
    """
    KIS 접근 토큰을 발급받거나 기존 토큰을 재사용한다.
    """

    global _token, _token_expires_at

    with _token_lock:
        # 만료 5분 전까지 기존 토큰 재사용
        if _token and time.monotonic() < _token_expires_at:
            return _token

        url = f"{settings.KIS_BASE_URL}/oauth2/tokenP"

        payload = {
            "grant_type": "client_credentials",
            "appkey": settings.KIS_APP_KEY,
            "appsecret": settings.KIS_APP_SECRET,
        }

        headers = {
            "Content-Type": "application/json; charset=utf-8",
        }

        try:
            response = httpx.post(
                url,
                json=payload,
                headers=headers,
                timeout=10.0,
            )
            response.raise_for_status()

            data = response.json()

            access_token = data.get("access_token")
            expires_in = data.get("expires_in")

            if not access_token or not expires_in:
                raise ValueError("KIS 접근 토큰 응답이 올바르지 않습니다.")

            _token = access_token
            _token_expires_at = (
                time.monotonic() + int(expires_in) - 300
            )

            return _token

        except httpx.HTTPStatusError as e:
            raise RuntimeError(
                f"KIS 토큰 발급 실패: HTTP {e.response.status_code} "
                f"{e.response.text}"
            ) from e

        except httpx.RequestError as e:
            raise RuntimeError(
                f"KIS 서버 연결 실패: {e}"
            ) from e