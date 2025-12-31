from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    APP_NAME: str = "KRX Screener"
    ENV: str = "local"
    SECRET_KEY: str = "DUMMY_SECRET"

    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str = ""
    DB_NAME: str = "krx_screener"

    @property
    def BASE_DIR(self) -> Path:
        return Path(__file__).resolve().parents[2]

    @property
    def TEMPLATE_DIR(self) -> Path:
        return self.BASE_DIR / "app" / "templates"

    @property
    def STATIC_DIR(self) -> Path:
        return self.BASE_DIR / "app" / "static"

    @property
    def DATABASE_URL(self) -> str:
        # 비동기 MySQL (asyncmy)
        return (
            f"mysql+asyncmy://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}?charset=utf8mb4"
        )


settings = Settings()