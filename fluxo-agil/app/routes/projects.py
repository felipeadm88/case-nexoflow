from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Project
from app.schemas import ProjectCreate, ProjectRead
from app.serializers import project_read
from app.utils import new_id, now

router = APIRouter(tags=["projects"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/api/projects", response_model=List[ProjectRead])
def list_projects(db: Session = Depends(get_db)):
    projects = db.execute(select(Project).order_by(Project.name)).scalars().all()
    return [project_read(p) for p in projects]


@router.post("/api/projects", status_code=201, response_model=ProjectRead)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)):
    name = payload.name.strip()
    if db.execute(
        select(Project).where(Project.name == name)
    ).scalars().first():
        raise HTTPException(status_code=400, detail="Projeto com este nome já existe")
    project = Project(
        id=new_id(),
        name=name,
        description=payload.description.strip() if payload.description else None,
        created_at=now(),
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project_read(project)
