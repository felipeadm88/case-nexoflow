"""Dashboard executivo do módulo de Estratégia — dados reais."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.strategy.services import dashboard_payload

router = APIRouter(tags=["strategy-dashboard"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/api/strategy-dashboard")
def strategy_dashboard(db: Session = Depends(get_db)):
    return dashboard_payload(db)
