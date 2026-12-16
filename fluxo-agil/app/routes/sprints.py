from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Project, Sprint
from app.schemas import SprintCreate, SprintRead, SprintUpdate
from app.serializers import sprint_read
from app.utils import get_first_project, new_id, now

router = APIRouter(tags=["sprints"])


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


def _deactivate_other_active_sprints(db: Session, project_id: str, current_id: str):
    others = db.execute(
        select(Sprint)
        .where(
            Sprint.project_id == project_id,
            Sprint.status == "active",
            Sprint.id != current_id,
        )
    ).scalars().all()
    for sprint in others:
        sprint.status = "closed"
        sprint.updated_at = now()
    if others:
        db.commit()


@router.get("/api/sprints", response_model=List[SprintRead])
def list_sprints(
    db: Session = Depends(get_db), project_id: Optional[str] = None
):
    query = select(Sprint)
    if project_id:
        query = query.where(Sprint.project_id == project_id)
    query = query.order_by(Sprint.created_at)
    return [sprint_read(s) for s in db.execute(query).scalars().all()]


@router.post("/api/sprints", status_code=201, response_model=SprintRead)
def create_sprint(payload: SprintCreate, db: Session = Depends(get_db)):
    project = _current_project(db)
    timestamp = now()
    sprint = Sprint(
        id=new_id(),
        project_id=project.id,
        name=payload.name,
        goal=payload.goal,
        owner=payload.owner.strip() if payload.owner else None,
        start_date=payload.start_date.isoformat() if payload.start_date else None,
        end_date=payload.end_date.isoformat() if payload.end_date else None,
        status=payload.status,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(sprint)
    db.commit()
    if sprint.status == "active":
        _deactivate_other_active_sprints(db, project.id, sprint.id)
    return sprint_read(sprint)


@router.put("/api/sprints/{sprint_id}", response_model=SprintRead)
def update_sprint(
    sprint_id: str, payload: SprintUpdate, db: Session = Depends(get_db)
):
    sprint = db.get(Sprint, sprint_id)
    if sprint is None:
        raise HTTPException(status_code=404, detail="Sprint não encontrada")

    fields_set = payload.model_fields_set

    if "name" in fields_set and payload.name is not None:
        sprint.name = payload.name
    if "goal" in fields_set:
        sprint.goal = payload.goal.strip() if payload.goal else None
    if "owner" in fields_set:
        sprint.owner = payload.owner.strip() if payload.owner else None
    if "start_date" in fields_set:
        sprint.start_date = payload.start_date.isoformat() if payload.start_date else None
    if "end_date" in fields_set:
        sprint.end_date = payload.end_date.isoformat() if payload.end_date else None
    if "status" in fields_set and payload.status is not None:
        sprint.status = payload.status

    sprint.updated_at = now()
    db.commit()

    if sprint.status == "active":
        _deactivate_other_active_sprints(db, sprint.project_id, sprint.id)

    return sprint_read(sprint)
