import secrets

from fastapi import Header, HTTPException, status

from app.core.config import settings

async def verify_airflow_api_key(
    x_api_key: str = Header(..., alias="X-API-Key"),
):
    if not secrets.compare_digest(
        x_api_key,
        settings.AIRFLOW_API_KEY,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API Key",
        )