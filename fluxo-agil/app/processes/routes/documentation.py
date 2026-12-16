"""POPs (procedimentos), checklists e execuções de verificação."""

import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.processes.models import (
    Activity,
    Checklist,
    ChecklistExecution,
    Pop,
    ProcessNode,
)
from app.processes.schemas import (
    BatchDelete,
    ChecklistCreate,
    ChecklistExecutionCreate,
    ChecklistUpdate,
    PopCreate,
    PopUpdate,
)
from app.processes.serializers import (
    checklist_execution_read,
    checklist_read,
    pop_read,
)
from app.utils import new_id, now

router = APIRouter(tags=["documentation"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _steps_json(values: Optional[List[str]]) -> Optional[str]:
    if values is None:
        return None
    cleaned = [v.strip() for v in values if isinstance(v, str) and v.strip()]
    return json.dumps(cleaned, ensure_ascii=False)


def _items_json(items) -> Optional[str]:
    if items is None:
        return None
    return json.dumps(
        [{"label": i.label, "required": bool(i.required)} for i in items],
        ensure_ascii=False,
    )


# ------------------------------------------------------------------- POPs


@router.get("/api/pops")
def list_pops(
    db: Session = Depends(get_db),
    process_id: Optional[str] = None,
    approval_status: Optional[str] = None,
):
    query = select(Pop).order_by(Pop.code, Pop.title)
    if process_id:
        query = query.where(Pop.process_id == process_id)
    if approval_status:
        query = query.where(Pop.approval_status == approval_status)
    return [pop_read(p) for p in db.execute(query).scalars().all()]


@router.post("/api/pops", status_code=201)
def create_pop(payload: PopCreate, db: Session = Depends(get_db)):
    if payload.process_id and db.get(ProcessNode, payload.process_id) is None:
        raise HTTPException(status_code=404, detail="Processo não encontrado")
    timestamp = now()
    pop = Pop(
        id=new_id(),
        code=payload.code,
        title=payload.title,
        process_id=payload.process_id or None,
        objective=payload.objective,
        scope=payload.scope,
        owner=payload.owner,
        materials=payload.materials,
        steps_json=_steps_json(payload.steps),
        execution_criteria=payload.execution_criteria,
        quality_criteria=payload.quality_criteria,
        records=payload.records,
        elaboration_date=(
            payload.elaboration_date.isoformat() if payload.elaboration_date else None
        ),
        review_date=(
            payload.review_date.isoformat() if payload.review_date else None
        ),
        version=payload.version or "1.0",
        approval_status=payload.approval_status,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(pop)
    db.commit()
    db.refresh(pop)
    return pop_read(pop)


@router.get("/api/pops/{pop_id}")
def get_pop(pop_id: str, db: Session = Depends(get_db)):
    pop = db.get(Pop, pop_id)
    if pop is None:
        raise HTTPException(status_code=404, detail="POP não encontrado")
    return pop_read(pop)


@router.put("/api/pops/{pop_id}")
def update_pop(pop_id: str, payload: PopUpdate, db: Session = Depends(get_db)):
    pop = db.get(Pop, pop_id)
    if pop is None:
        raise HTTPException(status_code=404, detail="POP não encontrado")
    fields = payload.model_fields_set
    if "title" in fields and payload.title is not None:
        pop.title = payload.title
    for field in (
        "code",
        "objective",
        "scope",
        "owner",
        "materials",
        "execution_criteria",
        "quality_criteria",
        "records",
        "version",
    ):
        if field in fields:
            setattr(pop, field, getattr(payload, field))
    if "steps" in fields and payload.steps is not None:
        pop.steps_json = _steps_json(payload.steps)
    if "elaboration_date" in fields:
        pop.elaboration_date = (
            payload.elaboration_date.isoformat()
            if payload.elaboration_date
            else None
        )
    if "review_date" in fields:
        pop.review_date = (
            payload.review_date.isoformat() if payload.review_date else None
        )
    if "approval_status" in fields and payload.approval_status is not None:
        pop.approval_status = payload.approval_status
    if "process_id" in fields:
        if payload.process_id and db.get(ProcessNode, payload.process_id) is None:
            raise HTTPException(status_code=404, detail="Processo não encontrado")
        pop.process_id = payload.process_id or None
    pop.updated_at = now()
    db.commit()
    db.refresh(pop)
    return pop_read(pop)


@router.post("/api/pops/batch-delete")
def batch_delete_pops(payload: BatchDelete, db: Session = Depends(get_db)):
    deleted = 0
    missing: List[str] = []
    for item_id in payload.ids:
        item = db.get(Pop, item_id)
        if item is None:
            missing.append(item_id)
            continue
        db.delete(item)
        db.flush()
        deleted += 1
    db.commit()
    return {"deleted": deleted, "missing": missing}


@router.delete("/api/pops/{pop_id}", status_code=204)
def delete_pop(pop_id: str, db: Session = Depends(get_db)):
    pop = db.get(Pop, pop_id)
    if pop is None:
        raise HTTPException(status_code=404, detail="POP não encontrado")
    db.delete(pop)
    db.commit()


# -------------------------------------------------------------- checklists


@router.get("/api/checklists")
def list_checklists(
    db: Session = Depends(get_db),
    process_id: Optional[str] = None,
    activity_id: Optional[str] = None,
):
    query = select(Checklist).order_by(Checklist.name)
    if process_id:
        query = query.where(Checklist.process_id == process_id)
    if activity_id:
        query = query.where(Checklist.activity_id == activity_id)
    return [checklist_read(c) for c in db.execute(query).scalars().all()]


@router.post("/api/checklists", status_code=201)
def create_checklist(payload: ChecklistCreate, db: Session = Depends(get_db)):
    if payload.process_id and db.get(ProcessNode, payload.process_id) is None:
        raise HTTPException(status_code=404, detail="Processo não encontrado")
    if payload.activity_id and db.get(Activity, payload.activity_id) is None:
        raise HTTPException(status_code=404, detail="Atividade não encontrada")
    timestamp = now()
    checklist = Checklist(
        id=new_id(),
        name=payload.name,
        process_id=payload.process_id or None,
        activity_id=payload.activity_id or None,
        items_json=_items_json(payload.items),
        owner=payload.owner,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(checklist)
    db.commit()
    db.refresh(checklist)
    return checklist_read(checklist)


@router.get("/api/checklists/{checklist_id}")
def get_checklist(checklist_id: str, db: Session = Depends(get_db)):
    checklist = db.get(Checklist, checklist_id)
    if checklist is None:
        raise HTTPException(status_code=404, detail="Checklist não encontrado")
    data = checklist_read(checklist)
    data["executions"] = [
        checklist_execution_read(e)
        for e in db.execute(
            select(ChecklistExecution)
            .where(ChecklistExecution.checklist_id == checklist_id)
            .order_by(ChecklistExecution.created_at.desc())
        ).scalars().all()
    ]
    return data


@router.put("/api/checklists/{checklist_id}")
def update_checklist(
    checklist_id: str, payload: ChecklistUpdate, db: Session = Depends(get_db)
):
    checklist = db.get(Checklist, checklist_id)
    if checklist is None:
        raise HTTPException(status_code=404, detail="Checklist não encontrado")
    fields = payload.model_fields_set
    if "name" in fields and payload.name is not None:
        checklist.name = payload.name
    if "owner" in fields:
        checklist.owner = payload.owner
    if "items" in fields and payload.items is not None:
        checklist.items_json = _items_json(payload.items)
    if "process_id" in fields:
        if payload.process_id and db.get(ProcessNode, payload.process_id) is None:
            raise HTTPException(status_code=404, detail="Processo não encontrado")
        checklist.process_id = payload.process_id or None
    if "activity_id" in fields:
        if payload.activity_id and db.get(Activity, payload.activity_id) is None:
            raise HTTPException(status_code=404, detail="Atividade não encontrada")
        checklist.activity_id = payload.activity_id or None
    checklist.updated_at = now()
    db.commit()
    db.refresh(checklist)
    return checklist_read(checklist)


@router.post("/api/checklists/batch-delete")
def batch_delete_checklists(payload: BatchDelete, db: Session = Depends(get_db)):
    deleted = 0
    missing: List[str] = []
    for item_id in payload.ids:
        item = db.get(Checklist, item_id)
        if item is None:
            missing.append(item_id)
            continue
        db.delete(item)
        db.flush()
        deleted += 1
    db.commit()
    return {"deleted": deleted, "missing": missing}


@router.delete("/api/checklists/{checklist_id}", status_code=204)
def delete_checklist(checklist_id: str, db: Session = Depends(get_db)):
    checklist = db.get(Checklist, checklist_id)
    if checklist is None:
        raise HTTPException(status_code=404, detail="Checklist não encontrado")
    db.delete(checklist)
    db.commit()


@router.get("/api/checklist-executions")
def list_executions(
    db: Session = Depends(get_db),
    checklist_id: Optional[str] = None,
    occurrence_id: Optional[str] = None,
):
    query = select(ChecklistExecution).order_by(
        ChecklistExecution.created_at.desc()
    )
    if checklist_id:
        query = query.where(ChecklistExecution.checklist_id == checklist_id)
    if occurrence_id:
        query = query.where(ChecklistExecution.occurrence_id == occurrence_id)
    return [
        checklist_execution_read(e) for e in db.execute(query).scalars().all()
    ]


@router.post("/api/checklist-executions", status_code=201)
def create_execution(
    payload: ChecklistExecutionCreate, db: Session = Depends(get_db)
):
    checklist = db.get(Checklist, payload.checklist_id)
    if checklist is None:
        raise HTTPException(status_code=404, detail="Checklist não encontrado")
    execution = ChecklistExecution(
        id=new_id(),
        checklist_id=checklist.id,
        occurrence_id=payload.occurrence_id or None,
        activity_id=payload.activity_id or None,
        items_json=(
            json.dumps(
                [i.model_dump() for i in payload.items], ensure_ascii=False
            )
            if payload.items is not None
            else None
        ),
        verified_by=payload.verified_by,
        completed_at=now(),
        notes=payload.notes,
        evidence=payload.evidence,
        created_at=now(),
    )
    db.add(execution)
    db.commit()
    db.refresh(execution)
    return checklist_execution_read(execution)
