"""Iniciativas estratégicas (IEs) e seus vínculos SWOT/OE."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.strategy.models import (
    InitiativeSwotLink,
    StrategicInitiative,
    StrategicObjective,
    SwotCrossing,
    SwotItem,
)
from app.strategy.schemas import InitiativeCreate, InitiativeUpdate
from app.strategy.serializers import initiative_read
from app.strategy.services import initiative_priority
from app.utils import new_id, now

router = APIRouter(tags=["strategy-initiatives"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _get_initiative(db: Session, initiative_id: str) -> StrategicInitiative:
    initiative = db.get(StrategicInitiative, initiative_id)
    if initiative is None:
        raise HTTPException(status_code=404, detail="Iniciativa não encontrada")
    return initiative


def _with_priority(data: dict, initiative: StrategicInitiative) -> dict:
    data.update(initiative_priority(initiative.impact, initiative.effort))
    return data


def _replace_swot_links(db: Session, initiative: StrategicInitiative, ids) -> None:
    for link in list(initiative.swot_links):
        db.delete(link)
    db.flush()
    timestamp = now()
    for swot_item_id in ids or []:
        if db.get(SwotItem, swot_item_id) is None:
            raise HTTPException(
                status_code=404, detail="Item SWOT não encontrado"
            )
        db.add(
            InitiativeSwotLink(
                id=new_id(),
                initiative_id=initiative.id,
                swot_item_id=swot_item_id,
                created_at=timestamp,
            )
        )


@router.get("/api/strategy/initiatives")
def list_initiatives(
    db: Session = Depends(get_db),
    status: Optional[str] = None,
    objective_id: Optional[str] = None,
    origin: Optional[str] = None,
):
    query = select(StrategicInitiative).order_by(
        StrategicInitiative.created_at.desc()
    )
    if status:
        query = query.where(StrategicInitiative.status == status)
    if objective_id:
        query = query.where(StrategicInitiative.objective_id == objective_id)
    if origin:
        query = query.where(StrategicInitiative.origin == origin)
    initiatives = db.execute(query).scalars().all()
    return [
        _with_priority(initiative_read(i), i) for i in initiatives
    ]


@router.post("/api/strategy/initiatives", status_code=201)
def create_initiative(payload: InitiativeCreate, db: Session = Depends(get_db)):
    if payload.objective_id and db.get(
        StrategicObjective, payload.objective_id
    ) is None:
        raise HTTPException(
            status_code=404, detail="Objetivo estratégico não encontrado"
        )
    if payload.crossing_id and db.get(SwotCrossing, payload.crossing_id) is None:
        raise HTTPException(status_code=404, detail="Cruzamento não encontrado")
    timestamp = now()
    initiative = StrategicInitiative(
        id=new_id(),
        code=payload.code,
        title=payload.title,
        description=payload.description,
        origin=payload.origin,
        crossing_id=payload.crossing_id or None,
        objective_id=payload.objective_id or None,
        impact=payload.impact,
        effort=payload.effort,
        owner=payload.owner,
        start_date=payload.start_date.isoformat() if payload.start_date else None,
        due_date=payload.due_date.isoformat() if payload.due_date else None,
        status=payload.status,
        expected_result=payload.expected_result,
        progress=payload.progress,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(initiative)
    db.flush()
    _replace_swot_links(db, initiative, payload.swot_item_ids)
    db.commit()
    db.refresh(initiative)
    return _with_priority(initiative_read(initiative), initiative)


@router.get("/api/strategy/initiatives/{initiative_id}")
def get_initiative(initiative_id: str, db: Session = Depends(get_db)):
    initiative = _get_initiative(db, initiative_id)
    return _with_priority(initiative_read(initiative), initiative)


@router.put("/api/strategy/initiatives/{initiative_id}")
def update_initiative(
    initiative_id: str, payload: InitiativeUpdate, db: Session = Depends(get_db)
):
    initiative = _get_initiative(db, initiative_id)
    fields = payload.model_fields_set
    if "title" in fields and payload.title is not None:
        initiative.title = payload.title
    for field in (
        "code", "description", "origin", "owner", "expected_result",
    ):
        if field in fields and getattr(payload, field) is not None:
            setattr(initiative, field, getattr(payload, field))
    for field in ("impact", "effort", "progress", "status"):
        if field in fields and getattr(payload, field) is not None:
            setattr(initiative, field, getattr(payload, field))
    if "objective_id" in fields:
        if payload.objective_id and db.get(
            StrategicObjective, payload.objective_id
        ) is None:
            raise HTTPException(
                status_code=404, detail="Objetivo estratégico não encontrado"
            )
        initiative.objective_id = payload.objective_id or None
    if "crossing_id" in fields:
        initiative.crossing_id = payload.crossing_id or None
    if "start_date" in fields:
        initiative.start_date = (
            payload.start_date.isoformat() if payload.start_date else None
        )
    if "due_date" in fields:
        initiative.due_date = (
            payload.due_date.isoformat() if payload.due_date else None
        )
    if "swot_item_ids" in fields and payload.swot_item_ids is not None:
        _replace_swot_links(db, initiative, payload.swot_item_ids)
    initiative.updated_at = now()
    db.commit()
    db.refresh(initiative)
    return _with_priority(initiative_read(initiative), initiative)


@router.delete("/api/strategy/initiatives/{initiative_id}", status_code=204)
def delete_initiative(initiative_id: str, db: Session = Depends(get_db)):
    initiative = _get_initiative(db, initiative_id)
    db.delete(initiative)
    db.commit()
