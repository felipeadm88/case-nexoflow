"""Dashboards do módulo — sempre calculados de registros reais."""

from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.processes.services import dashboard_payload, indicators_payload

router = APIRouter(tags=["dashboard"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/api/process-dashboard")
def process_dashboard(db: Session = Depends(get_db)):
    return dashboard_payload(db)


@router.get("/api/indicators-dashboard")
def indicators_dashboard(
    db: Session = Depends(get_db), process_id: Optional[str] = None
):
    return indicators_payload(db, process_id)
