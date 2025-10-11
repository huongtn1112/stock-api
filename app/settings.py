"""Application settings module."""
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    DATABASE_URL: str
    DEFAULT_YEARS: int = 5
    MAX_WORKERS: int = 3  # Giảm từ 8 → 3 cho free tier (1 CPU, 1GB RAM)
    CHUNK_DAYS: int = 365
    
    # Market hours (Vietnam timezone GMT+7)
    MARKET_OPEN_HOUR: int = 9   # 9:00 AM
    MARKET_CLOSE_HOUR: int = 15  # 3:00 PM (15:00)
    DATA_READY_HOUR: int = 16    # 4:00 PM (16:00) - data available 1 hour after close
    
    # Telegram notifications
    TELEGRAM_BOT_TOKEN: Optional[str] = None
    TELEGRAM_GROUP_CHAT_ID: Optional[str] = None
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True
    )


settings = Settings()
