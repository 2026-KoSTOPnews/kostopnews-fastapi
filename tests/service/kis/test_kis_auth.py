import pytest

from app.service.kis.auth import get_access_token


@pytest.mark.integration
def test_kis_access_token():
    token = get_access_token()

    assert isinstance(token, str)
    assert len(token) > 0

    print("KIS 접근 토큰 발급 성공!")
    print(f"토큰 길이: {len(token)}")