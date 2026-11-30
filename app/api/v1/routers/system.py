from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.services.health_service import is_database_ready

router = APIRouter(tags=["System"])


@router.get("/")
def root():
    return {
        "message": "TaskFlow API çalışıyor!",
        "version": settings.app_version,
    }


@router.get("/health")
def health_check():
    return {
        "status": "healthy",
    }

@router.get("/ready")
def readiness_check(
    db: Annotated[Session, Depends(get_db)],
):
    """Check whether the application can access its database."""

    if not is_database_ready(db):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable.",
        )

    return {"status": "ready"}
