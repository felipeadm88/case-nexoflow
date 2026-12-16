"""Planos de ação (para OEs e iniciativas) e suas etapas."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.strategy.models import (
    ActionPlan,
    ActionPlanItem,
    StrategicInitiative,
    StrategicObjective,
)
from app.strategy.schemas import PlanCreate, PlanItemUpdate, PlanUpdate
from app.strategy.serializers import plan_item_read, plan_read
from app.strategy.services import plan_progress
from app.utils import new_id, now

router = APIRouter(tags=["strategy-plans"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _get_plan(db: Session, plan_id: str) -> ActionPlan:
    plan = db.get(ActionPlan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plano não encontrado")
    return plan


def _with_progress(data: dict, plan: ActionPlan) -> dict:
    data.update(plan_progress(plan))
    return data


def _replace_items(db: Session, plan: ActionPlan, items) -> None:
    for item in list(plan.items):
        db.delete(item)
    db.flush()
    timestamp = now()
    for index, entry in enumerate(items or []):
        db.add(
            ActionPlanItem(
                id=new_id(),
                action_plan_id=plan.id,
                description=entry.description,
                responsible=entry.responsible,
                due_date=(
                    entry.due_date.isoformat() if entry.due_date else None
                ),
                notes=entry.notes,
                order_index=index,
                created_at=timestamp,
                updated_at=timestamp,
            )
        )


@router.get("/api/strategy/plans")
def list_plans(
    db: Session = Depends(get_db),
    status: Optional[str] = None,
    objective_id: Optional[str] = None,
    initiative_id: Optional[str] = None,
):
    query = select(ActionPlan).order_by(ActionPlan.created_at.desc())
    if status:
        query = query.where(ActionPlan.status == status)
    if objective_id:
        query = query.where(ActionPlan.objective_id == objective_id)
    if initiative_id:
        query = query.where(ActionPlan.initiative_id == initiative_id)
    plans = db.execute(query).scalars().all()
    return [_with_progress(plan_read(p), p) for p in plans]


@router.post("/api/strategy/plans", status_code=201)
def create_plan(payload: PlanCreate, db: Session = Depends(get_db)):
    if payload.objective_id and db.get(
        StrategicObjective, payload.objective_id
    ) is None:
        raise HTTPException(
            status_code=404, detail="Objetivo estratégico não encontrado"
        )
    if payload.initiative_id and db.get(
        StrategicInitiative, payload.initiative_id
    ) is None:
        raise HTTPException(status_code=404, detail="Iniciativa não encontrada")
    timestamp = now()
    plan = ActionPlan(
        id=new_id(),
        code=payload.code,
        title=payload.title,
        description=payload.description,
        objective_id=payload.objective_id or None,
        initiative_id=payload.initiative_id or None,
        owner=payload.owner,
        start_date=payload.start_date.isoformat() if payload.start_date else None,
        due_date=payload.due_date.isoformat() if payload.due_date else None,
        priority=payload.priority,
        status=payload.status,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(plan)
    db.flush()
    _replace_items(db, plan, payload.items)
    db.commit()
    db.refresh(plan)
    return _with_progress(plan_read(plan), plan)


@router.get("/api/strategy/plans/{plan_id}")
def get_plan(plan_id: str, db: Session = Depends(get_db)):
    plan = _get_plan(db, plan_id)
    return _with_progress(plan_read(plan), plan)


@router.put("/api/strategy/plans/{plan_id}")
def update_plan(
    plan_id: str, payload: PlanUpdate, db: Session = Depends(get_db)
):
    plan = _get_plan(db, plan_id)
    fields = payload.model_fields_set
    if "title" in fields and payload.title is not None:
        plan.title = payload.title
    for field in ("code", "description", "owner", "priority", "status"):
        if field in fields and getattr(payload, field) is not None:
            setattr(plan, field, getattr(payload, field))
    if "objective_id" in fields:
        if payload.objective_id and db.get(
            StrategicObjective, payload.objective_id
        ) is None:
            raise HTTPException(
                status_code=404, detail="Objetivo estratégico não encontrado"
            )
        plan.objective_id = payload.objective_id or None
    if "initiative_id" in fields:
        if payload.initiative_id and db.get(
            StrategicInitiative, payload.initiative_id
        ) is None:
            raise HTTPException(status_code=404, detail="Iniciativa não encontrada")
        plan.initiative_id = payload.initiative_id or None
    if "start_date" in fields:
        plan.start_date = (
            payload.start_date.isoformat() if payload.start_date else None
        )
    if "due_date" in fields:
        plan.due_date = payload.due_date.isoformat() if payload.due_date else None
    if "items" in fields and payload.items is not None:
        _replace_items(db, plan, payload.items)
    plan.updated_at = now()
    db.commit()
    db.refresh(plan)
    return _with_progress(plan_read(plan), plan)


@router.delete("/api/strategy/plans/{plan_id}", status_code=204)
def delete_plan(plan_id: str, db: Session = Depends(get_db)):
    plan = _get_plan(db, plan_id)
    db.delete(plan)
    db.commit()


# ------------------------------------------------------------- etapas


@router.get("/api/strategy/plan-items/{item_id}")
def get_item(item_id: str, db: Session = Depends(get_db)):
    item = db.get(ActionPlanItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Etapa não encontrada")
    return plan_item_read(item)


@router.put("/api/strategy/plan-items/{item_id}")
def update_item(
    item_id: str, payload: PlanItemUpdate, db: Session = Depends(get_db)
):
    item = db.get(ActionPlanItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Etapa não encontrada")
    fields = payload.model_fields_set
    for field in ("description", "responsible", "notes"):
        if field in fields and getattr(payload, field) is not None:
            setattr(item, field, getattr(payload, field))
    if "due_date" in fields:
        item.due_date = payload.due_date.isoformat() if payload.due_date else None
    if "status" in fields and payload.status is not None:
        item.status = payload.status
        item.done_at = now() if payload.status == "concluida" else None
    item.updated_at = now()
    db.commit()
    db.refresh(item)
    return plan_item_read(item)


@router.delete("/api/strategy/plan-items/{item_id}", status_code=204)
def delete_item(item_id: str, db: Session = Depends(get_db)):
    item = db.get(ActionPlanItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Etapa não encontrada")
    db.delete(item)
    db.commit()
