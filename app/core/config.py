"""
Central application configuration.

All runtime configuration is loaded from environment variables (see
`.env.example`). Nothing here should contain secrets — only defaults.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- App ---
    app_name: str = "Professional Telegram Userbot Framework"
    environment: str = Field(default="development")  # development | production
    debug: bool = Field(default=False)
    secret_key: str = Field(..., description="Used for JWT signing and misc HMACs")

    # --- Telegram / MTProto ---
    telegram_api_id: int = Field(..., description="From https://my.telegram.org")
    telegram_api_hash: str = Field(...)
    telegram_device_model: str = Field(default="Userbot Framework")
    telegram_flood_sleep_threshold: int = Field(default=60)

    # --- Session encryption ---
    session_encryption_key: str = Field(
        ..., description="Fernet key used to encrypt session strings at rest"
    )

    # --- Database ---
    database_url: str = Field(
        default="postgresql+asyncpg://userbot:userbot@localhost:5432/userbot"
    )

    # --- Redis ---
    redis_url: str = Field(default="redis://localhost:6379/0")

    # --- Rate limiting (internal, applied on top of Telegram's own limits) ---
    rate_limit_messages_per_minute: int = Field(default=20)
    rate_limit_actions_per_minute: int = Field(default=30)

    # --- API / Dashboard ---
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)
    access_token_expire_minutes: int = Field(default=60 * 12)
    jwt_algorithm: str = Field(default="HS256")

    # --- Payments ---
    payment_currency: str = Field(default="USD")
    diamond_unit_price: float = Field(default=0.10, description="Price per diamond")

    # --- Logging ---
    log_level: str = Field(default="INFO")
    log_dir: Path = Field(default=BASE_DIR / "logs")


@lru_cache
def get_settings() -> Settings:
    """Cached settings accessor — import and call this, never instantiate Settings() directly."""
    return Settings()
