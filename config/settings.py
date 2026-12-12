"""Application configuration loaded from environment variables / .env."""
from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(PROJECT_ROOT / ".env"), extra="ignore")

    # AI
    gemini_api_key: str = ""
    gemini_model: str = "gemini-1.5-flash"

    # Providers
    serpapi_api_key: str = ""
    ebay_app_id: str = ""
    ebay_cert_id: str = ""
    ebay_oauth_token: str = ""

    # Currency
    open_exchange_rates_app_id: str = ""

    # Behaviour
    data_dir: str = str(PROJECT_ROOT / "data")
    log_dir: str = str(PROJECT_ROOT / "logs")
    db_url: str = f"sqlite:///{PROJECT_ROOT / 'data' / 'pricewise.db'}"
    request_timeout_seconds: int = 15
    max_retries: int = 2
    tracking_interval_minutes: int = 60
    base_currency: str = "INR"

    @property
    def has_ai(self) -> bool:
        return bool(self.gemini_api_key)

    @property
    def has_serpapi(self) -> bool:
        return bool(self.serpapi_api_key)

    @property
    def has_ebay(self) -> bool:
        return bool(self.ebay_oauth_token or (self.ebay_app_id and self.ebay_cert_id))


settings = Settings()
