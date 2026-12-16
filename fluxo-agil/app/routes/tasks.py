from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Project, Sprint, Task, TaskImpact
from app.schemas import TaskCreate, TaskRead, TaskUpdate
from app.serializers import task_read
from app.utils import get_first_project, new_id, now

router = APIRouter(tags=["tasks"])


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


def _normalize_modules(modules) -> List[str]:
    if not modules:
        return []
    result: List[str] = []
    for item in modules:
        if not isinstance(item, str):
            continue
        name = item.strip()
        if name and name not in result:
            result.append(name)
    return result


@router.get("/api/tasks", response_model=List[TaskRead])
def list_tasks(
    db: Session = Depends(get_db),
    project_id: Optional[str] = None,
    status: Optional[str] = None,
    sprint_id: Optional[str] = None,
):
    query = select(Task)
    if project_id:
        query = query.where(Task.project_id == project_id)
    if status:
        query = query.where(Task.status == status)
    if sprint_id is not None:
        query = query.where(Task.sprint_id == (sprint_id or None))
    tasks = db.execute(query).scalars().all()
    return [task_read(t) for t in tasks]


@router.get("/api/tasks/{task_id}", response_model=TaskRead)
def get_task(task_id: str, db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada")
    return task_read(task)


@router.post("/api/tasks", status_code=201, response_model=TaskRead)
def create_task(payload: TaskCreate, db: Session = Depends(get_db)):
    project = _current_project(db)
    if payload.sprint_id and db.get(Sprint, payload.sprint_id) is None:
        raise HTTPException(status_code=404, detail="Sprint não encontrado")

    modules = _normalize_modules(payload.modules)
    timestamp = now()
    task = Task(
        id=new_id(),
        project_id=project.id,
        title=payload.title,
        description=_clean_description(payload.description),
        type=payload.type.value,
        priority=payload.priority.value,
        owner=_clean_optional(payload.owner),
        status=payload.status.value,
        sprint_id=payload.sprint_id or None,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(task)
    db.flush()
    for name in modules:
        db.add(
            TaskImpact(
                id=new_id(), task_id=task.id, impact_name=name, created_at=timestamp
            )
        )
    db.commit()
    db.refresh(task)
    return task_read(task)


def _clean_description(value):
    if not value:
        return None
    value = value.strip()
    return value or None


def _clean_optional(value):
    if not value:
        return None
    value = value.strip()
    return value or None


@router.put("/api/tasks/{task_id}", response_model=TaskRead)
def update_task(
    task_id: str, payload: TaskUpdate, db: Session = Depends(get_db)
):
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada")

    fields_set = payload.model_fields_set

    if "title" in fields_set and payload.title is not None:
        task.title = payload.title
    if "description" in fields_set:
        task.description = _clean_description(payload.description)
    if "type" in fields_set and payload.type is not None:
        task.type = payload.type.value
    if "priority" in fields_set and payload.priority is not None:
        task.priority = payload.priority.value
    if "owner" in fields_set:
        task.owner = _clean_optional(payload.owner)
    if "status" in fields_set and payload.status is not None:
        task.status = payload.status.value
    if "sprint_id" in fields_set:
        if payload.sprint_id and db.get(Sprint, payload.sprint_id) is None:
            raise HTTPException(status_code=404, detail="Sprint não encontrado")
        task.sprint_id = payload.sprint_id or None
    if "modules" in fields_set and payload.modules is not None:
        db.query(TaskImpact).filter(TaskImpact.task_id == task.id).delete(
            synchronize_session=False
        )
        for name in _normalize_modules(payload.modules):
            db.add(
                TaskImpact(
                    id=new_id(),
                    task_id=task.id,
                    impact_name=name,
                    created_at=now(),
                )
            )

    task.updated_at = now()
    db.commit()
    db.refresh(task)
    return task_read(task)


@router.delete("/api/tasks/{task_id}", status_code=204)
def delete_task(task_id: str, db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada")
    db.delete(task)
    db.commit()
