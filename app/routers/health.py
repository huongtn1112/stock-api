"""Health check router."""
from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "ok"}


@router.get("/test")
def test_endpoint():
    """Test endpoint without database."""
    return {"message": "Test endpoint working", "timestamp": "2025-10-11"}
