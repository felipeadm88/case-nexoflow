"""Tela de produtividade “Minhas atividades” (por responsável).

Retorna somente números derivados de registros reais de ocorrências — nunca
valores fabricados. Ver ``app.processes.services.my_activities_payload``.
"""

from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.processes.services import my_activities_payload

router = APIRouter(tags=["my-activities"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/api/my-activities")
def my_activities(
    db: Session = Depends(get_db),
    responsible: Optional[str] = None,
    view: Optional[str] = None,
    process_id: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
):
    return my_activities_payload(
        db,
        responsible=responsible,
        view=view,
        process_id=process_id,
        date_from=date_from,
        date_to=date_to,
    )
