"""Application settings module."""
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    DATABASE_URL: str
    DEFAULT_YEARS: int = 5
    MAX_WORKERS: int = 3  # Giảm từ 8 → 3 cho free tier (1 CPU, 1GB RAM)
    CHUNK_DAYS: int = 365
    
    # Telegram notifications
    TELEGRAM_BOT_TOKEN: Optional[str] = None
    TELEGRAM_GROUP_CHAT_ID: Optional[str] = None
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True
    )


settings = Settings()
