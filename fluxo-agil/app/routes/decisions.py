from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Decision, Project
from app.schemas import DecisionCreate, DecisionRead
from app.serializers import decision_read
from app.utils import get_first_project, new_id, now

router = APIRouter(tags=["decisions"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _current_project(db: Session) -> Project:
    project = get_first_project(db)
    if project is None:
        raise HTTPException(status_code=404, detail="Nenhum projeto disponível")
    return project


@router.get("/api/decisions", response_model=List[DecisionRead])
def list_decisions(
    db: Session = Depends(get_db), project_id: Optional[str] = None
):
    query = select(Decision)
    if project_id:
        query = query.where(Decision.project_id == project_id)
    query = query.order_by(Decision.created_at.desc())
    return [decision_read(d) for d in db.execute(query).scalars().all()]


@router.post("/api/decisions", status_code=201, response_model=DecisionRead)
def create_decision(payload: DecisionCreate, db: Session = Depends(get_db)):
    project = _current_project(db)
    decision = Decision(
        id=new_id(),
        project_id=project.id,
        title=payload.title,
        choice=payload.choice,
        reason=payload.reason.strip() if payload.reason else None,
        created_at=now(),
    )
    db.add(decision)
    db.commit()
    return decision_read(decision)
