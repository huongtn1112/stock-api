"""Missing days router for managing special closure dates."""
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.crud import (
    get_missing_days,
    add_missing_day,
    remove_missing_day,
    is_date_missing
)

router = APIRouter(prefix="/v1/missing-days", tags=["missing-days"])


class MissingDayRequest(BaseModel):
    """Request model for adding a missing day."""
    date: str = Field(..., description="Date in YYYY-MM-DD format")
    reason: str = Field(..., description="Reason for the missing day")


class MissingDayResponse(BaseModel):
    """Response model for missing day information."""
    date: str
    reason: str
    created_at: Optional[str] = None


@router.get("/", response_model=List[MissingDayResponse])
async def list_missing_days(
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Get all missing days within a date range.
    
    Args:
        from_date: Optional start date (YYYY-MM-DD)
        to_date: Optional end date (YYYY-MM-DD)
        db: Database session
        
    Returns:
        List of missing days
    """
    try:
        # Parse dates
        from_dt = date.fromisoformat(from_date) if from_date else None
        to_dt = date.fromisoformat(to_date) if to_date else None
        
        missing_days = await get_missing_days(db, from_dt, to_dt)
        
        return [
            MissingDayResponse(
                date=day.date.isoformat(),
                reason=day.reason,
                created_at=day.created_at.isoformat() if day.created_at else None
            )
            for day in missing_days
        ]
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid date format: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/", response_model=MissingDayResponse)
async def create_missing_day(
    request: MissingDayRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Add a new missing day.
    
    Args:
        request: Missing day details
        db: Database session
        
    Returns:
        Created missing day
    """
    try:
        # Parse date
        missing_date = date.fromisoformat(request.date)
        
        # Check if date already exists
        exists = await is_date_missing(db, missing_date)
        if exists:
            raise HTTPException(
                status_code=400, 
                detail=f"Date {request.date} is already marked as missing"
            )
        
        # Add missing day
        missing_day = await add_missing_day(db, missing_date, request.reason)
        
        return MissingDayResponse(
            date=missing_day.date.isoformat(),
            reason=missing_day.reason,
            created_at=missing_day.created_at.isoformat() if missing_day.created_at else None
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid date format: {e}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{date_str}")
async def delete_missing_day(
    date_str: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Remove a missing day.
    
    Args:
        date_str: Date in YYYY-MM-DD format
        db: Database session
        
    Returns:
        Success message
    """
    try:
        # Parse date
        missing_date = date.fromisoformat(date_str)
        
        # Check if date exists
        exists = await is_date_missing(db, missing_date)
        if not exists:
            raise HTTPException(
                status_code=404, 
                detail=f"Date {date_str} is not marked as missing"
            )
        
        # Remove missing day
        await remove_missing_day(db, missing_date)
        
        return {
            "status": "success",
            "message": f"Missing day {date_str} removed successfully"
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid date format: {e}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/check/{date_str}")
async def check_missing_day(
    date_str: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Check if a date is marked as missing.
    
    Args:
        date_str: Date in YYYY-MM-DD format
        db: Database session
        
    Returns:
        Missing status and details
    """
    try:
        # Parse date
        check_date = date.fromisoformat(date_str)
        
        is_missing = await is_date_missing(db, check_date)
        
        if is_missing:
            missing_days = await get_missing_days(db, check_date, check_date)
            if missing_days:
                day = missing_days[0]
                return {
                    "is_missing": True,
                    "date": date_str,
                    "reason": day.reason,
                    "created_at": day.created_at.isoformat() if day.created_at else None
                }
        
        return {
            "is_missing": False,
            "date": date_str
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid date format: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))