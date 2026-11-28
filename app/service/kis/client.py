import httpx

from app.core.config import settings  # 실제 Settings 파일 위치에 맞게 수정
from app.service.kis.auth import get_access_token

def kis_request(
    method: str,
    path: str,
    tr_id: str,
    params: dict | None = None,
    body: dict | None = None,
) -> dict:
    """
    KIS REST API 공통 요청 함수
    """

    url = f"{settings.KIS_BASE_URL}{path}"

    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "authorization": f"Bearer {get_access_token()}",
        "appkey": settings.KIS_APP_KEY,
        "appsecret": settings.KIS_APP_SECRET,
        "tr_id": tr_id,
        "custtype": "P",
    }

    try:
        response = httpx.request(
            method=method.upper(),
            url=url,
            headers=headers,
            params=params,
            json=body,
            timeout=10.0,
        )

        response.raise_for_status()

        data = response.json()

        # KIS API 자체 오류 확인
        if data.get("rt_cd") != "0":
            raise RuntimeError(
                f"KIS API 오류: "
                f"{data.get('msg_cd')} - {data.get('msg1')}"
            )

        return data

    except httpx.HTTPStatusError as e:
        raise RuntimeError(
            f"KIS HTTP 오류: "
            f"{e.response.status_code} - {e.response.text}"
        ) from e

    except httpx.RequestError as e:
        raise RuntimeError(
            f"KIS 서버 연결 실패: {e}"
        ) from e