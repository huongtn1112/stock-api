"""Main FastAPI application."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.routers import health, sync, admin, intraday, missing_days, indicators, indicators_v2
from app.services.telegram_notifier import init_telegram_notifier
from app.settings import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='{"time": "%(asctime)s", "level": "%(levelname)s", "message": "%(message)s"}',
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup/shutdown events."""
    logger.info("Starting VN Stock Sync API")
    
    # Initialize Telegram notifier if configured
    if settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_GROUP_CHAT_ID:
        init_telegram_notifier(settings.TELEGRAM_BOT_TOKEN, settings.TELEGRAM_GROUP_CHAT_ID)
        logger.info("✅ Telegram notifications enabled")
    else:
        logger.warning("⚠️ Telegram notifications not configured (missing bot token or chat ID)")
    
    yield
    logger.info("Shutting down VN Stock Sync API")


# Create FastAPI app
app = FastAPI(
    title="VN Stock Sync API",
    description="API for synchronizing Vietnamese stock market data",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc)
        }
    )


# Include routers
app.include_router(health.router)
app.include_router(sync.router)
app.include_router(admin.router)
app.include_router(intraday.router)
app.include_router(missing_days.router)
app.include_router(indicators.router)
app.include_router(indicators_v2.router)  # V2 Optimized endpoints


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "VN Stock Sync API",
        "version": "1.0.0",
        "status": "running"
    }
