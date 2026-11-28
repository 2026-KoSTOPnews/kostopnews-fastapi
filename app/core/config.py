from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

class Settings(BaseSettings):
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash-lite"

    UPSTAGE_API_KEY: str = ""
    SOLAR_MODEL: str = "solar-pro4"

    MAX_RETRY: int = 3
    RETRY_DELAY: int = 2

    POSTGRES_HOST: str
    POSTGRES_PORT: int
    POSTGRES_DB: str
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str

    # Korea Investment & Securities
    KIS_APP_KEY: str
    KIS_APP_SECRET: str
    KIS_BASE_URL: str = "https://openapi.koreainvestment.com:9443"

    # Airflow API Authentication
    AIRFLOW_API_KEY: str

    @property
    def DATABASE_URL(self) -> URL:
        return URL.create(
            drivername="postgresql+psycopg2",
            username=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD,
            host=self.POSTGRES_HOST,
            port=self.POSTGRES_PORT,
            database=self.POSTGRES_DB,
        )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

settings = Settings()