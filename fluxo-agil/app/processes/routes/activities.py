"""Atividades operacionais e tarefas de rotina (independentes do Kanban)."""

import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.processes.models import Activity, ActivityTask, OperationalOccurrence, ProcessNode
from app.processes.schemas import ActivityBatchStatus, ActivityCreate, ActivityUpdate, BatchDelete
from app.processes.serializers import activity_read, occurrence_read
from app.processes.services import ensure_occurrences, generate_occurrences
from app.utils import new_id, now

router = APIRouter(tags=["activities"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _get_activity(db: Session, activity_id: str) -> Activity:
    activity = db.get(Activity, activity_id)
    if activity is None:
        raise HTTPException(status_code=404, detail="Atividade não encontrada")
    return activity


def _checklist_json(items) -> Optional[str]:
    if items is None:
        return None
    return json.dumps(
        [
            {"label": i.label, "required": bool(i.required)}
            for i in items
        ],
        ensure_ascii=False,
    )


def _replace_tasks(db: Session, activity: Activity, items) -> None:
    for task in list(activity.tasks):
        db.delete(task)
    db.flush()
    for index, item in enumerate(items or []):
        db.add(
            ActivityTask(
                id=new_id(),
                activity_id=activity.id,
                name=item.name,
                description=item.description,
                order_index=index,
                created_at=now(),
            )
        )


def _occurrence_stats(db: Session, activity_id: str) -> dict:
    occurrences = db.execute(
        select(OperationalOccurrence).where(
            OperationalOccurrence.activity_id == activity_id
        )
    ).scalars().all()
    reads = [occurrence_read(o) for o in occurrences]
    done = [o for o in reads if o["status"] == "concluida"]
    late = [o for o in reads if o["late"]]
    upcoming = sorted(
        [o for o in reads if o["status"] in ("prevista", "em_execucao")],
        key=lambda o: o["reference_date"],
    )
    return {
        "total": len(reads),
        "done": len(done),
        "late": len(late),
        "pending": len([o for o in reads if o["status"] == "prevista"]),
        "next": upcoming[0] if upcoming else None,
    }


@router.get("/api/activities")
def list_activities(
    db: Session = Depends(get_db),
    process_id: Optional[str] = None,
    status: Optional[str] = None,
    q: Optional[str] = None,
):
    query = select(Activity).order_by(Activity.order_index, Activity.name)
    if process_id:
        query = query.where(Activity.process_id == process_id)
    if status:
        query = query.where(Activity.status == status)
    ensure_occurrences(db)  # mantém as ocorrências em dia sem tocar o histórico
    activities = db.execute(query).scalars().all()
    if q:
        term = q.strip().lower()
        activities = [
            a
            for a in activities
            if term in (a.name or "").lower()
            or term in (a.description or "").lower()
        ]
    return [
        {**activity_read(a), "stats": _occurrence_stats(db, a.id)}
        for a in activities
    ]


@router.post("/api/activities", status_code=201)
def create_activity(payload: ActivityCreate, db: Session = Depends(get_db)):
    if db.get(ProcessNode, payload.process_id) is None:
        raise HTTPException(status_code=404, detail="Processo não encontrado")
    if payload.end_date and payload.end_date < payload.start_date:
        raise HTTPException(
            status_code=422, detail="Data final não pode ser anterior à inicial"
        )
    timestamp = now()
    activity = Activity(
        id=new_id(),
        process_id=payload.process_id,
        code=payload.code,
        name=payload.name,
        description=payload.description,
        owner=payload.owner,
        executors=payload.executors,
        order_index=payload.order_index,
        frequency=payload.frequency,
        custom_interval_days=(
            payload.custom_interval_days
            if payload.frequency == "custom"
            else None
        ),
        start_date=payload.start_date.isoformat(),
        end_date=payload.end_date.isoformat() if payload.end_date else None,
        due_offset_days=payload.due_offset_days,
        estimated_duration=payload.estimated_duration,
        resources=payload.resources,
        instructions=payload.instructions,
        checklist_json=_checklist_json(payload.checklist),
        completion_criteria=payload.completion_criteria,
        evidence_required=payload.evidence_required,
        status=payload.status,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(activity)
    db.flush()
    _replace_tasks(db, activity, payload.tasks)
    generate_occurrences(db, activity)
    db.commit()
    db.refresh(activity)
    return {**activity_read(activity), "stats": _occurrence_stats(db, activity.id)}


@router.post("/api/activities/batch-delete")
def batch_delete_activities(payload: BatchDelete, db: Session = Depends(get_db)):
    """Exclui várias rotinas de uma vez (tarefas e ocorrências em cascata)."""
    deleted = 0
    missing: List[str] = []
    for activity_id in payload.ids:
        activity = db.get(Activity, activity_id)
        if activity is None:
            missing.append(activity_id)
            continue
        db.delete(activity)
        db.flush()
        deleted += 1
    db.commit()
    return {"deleted": deleted, "missing": missing}


@router.post("/api/activities/batch-status")
def batch_update_activity_status(
    payload: ActivityBatchStatus, db: Session = Depends(get_db)
):
    """Ativa/inativa várias rotinas de uma vez."""
    timestamp = now()
    updated = 0
    missing: List[str] = []
    for activity_id in payload.ids:
        activity = db.get(Activity, activity_id)
        if activity is None:
            missing.append(activity_id)
            continue
        activity.status = payload.status
        activity.updated_at = timestamp
        updated += 1
    db.commit()
    return {"updated": updated, "missing": missing}


@router.get("/api/activities/{activity_id}")
def get_activity(activity_id: str, db: Session = Depends(get_db)):
    activity = _get_activity(db, activity_id)
    generate_occurrences(db, activity)
    db.commit()
    occurrences = [
        occurrence_read(o)
        for o in db.execute(
            select(OperationalOccurrence)
            .where(OperationalOccurrence.activity_id == activity_id)
            .order_by(OperationalOccurrence.reference_date)
        ).scalars().all()
    ]
    return {
        **activity_read(activity),
        "stats": _occurrence_stats(db, activity_id),
        "occurrences": occurrences,
    }


@router.put("/api/activities/{activity_id}")
def update_activity(
    activity_id: str, payload: ActivityUpdate, db: Session = Depends(get_db)
):
    activity = _get_activity(db, activity_id)
    fields = payload.model_fields_set

    if "name" in fields and payload.name is not None:
        activity.name = payload.name
    for field in (
        "code",
        "description",
        "owner",
        "executors",
        "estimated_duration",
        "resources",
        "instructions",
        "completion_criteria",
        "evidence_required",
    ):
        if field in fields:
            setattr(activity, field, getattr(payload, field))
    if "order_index" in fields and payload.order_index is not None:
        activity.order_index = payload.order_index
    if "frequency" in fields and payload.frequency is not None:
        activity.frequency = payload.frequency
        activity.custom_interval_days = (
            payload.custom_interval_days
            if payload.frequency == "custom"
            else None
        )
    elif "custom_interval_days" in fields and payload.custom_interval_days is not None:
        activity.custom_interval_days = payload.custom_interval_days
    if "start_date" in fields and payload.start_date is not None:
        activity.start_date = payload.start_date.isoformat()
    if "end_date" in fields:
        activity.end_date = (
            payload.end_date.isoformat() if payload.end_date else None
        )
    if "due_offset_days" in fields and payload.due_offset_days is not None:
        activity.due_offset_days = payload.due_offset_days
    if "checklist" in fields and payload.checklist is not None:
        activity.checklist_json = _checklist_json(payload.checklist)
    if "status" in fields and payload.status is not None:
        activity.status = payload.status
    if "tasks" in fields and payload.tasks is not None:
        _replace_tasks(db, activity, payload.tasks)

    activity.updated_at = now()
    # histórico nunca é reescrito: apenas ocorrências faltantes são criadas
    generate_occurrences(db, activity)
    db.commit()
    db.refresh(activity)
    return {**activity_read(activity), "stats": _occurrence_stats(db, activity.id)}


@router.delete("/api/activities/{activity_id}", status_code=204)
def delete_activity(activity_id: str, db: Session = Depends(get_db)):
    activity = _get_activity(db, activity_id)
    db.delete(activity)
    db.commit()


@router.post("/api/activities/{activity_id}/generate-occurrences")
def regenerate(activity_id: str, db: Session = Depends(get_db)):
    activity = _get_activity(db, activity_id)
    created = generate_occurrences(db, activity)
    db.commit()
    return {
        "created": len(created),
        "occurrences": [occurrence_read(o) for o in created],
    }
