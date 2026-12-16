"""Riscos, falhas operacionais, não conformidades e ocorrências."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.processes.models import (
    Activity,
    ImprovementCycle,
    Indicator,
    ProcessNode,
    Risk,
)
from app.processes.schemas import BatchDelete, RiskCreate, RiskUpdate
from app.processes.serializers import risk_read
from app.utils import new_id, now

router = APIRouter(tags=["risks"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _get_risk(db: Session, risk_id: str) -> Risk:
    risk = db.get(Risk, risk_id)
    if risk is None:
        raise HTTPException(status_code=404, detail="Ocorrência não encontrada")
    return risk


@router.get("/api/risks")
def list_risks(
    db: Session = Depends(get_db),
    process_id: Optional[str] = None,
    risk_type: Optional[str] = None,
    status: Optional[str] = None,
):
    query = select(Risk).order_by(Risk.detected_at.desc())
    if process_id:
        query = query.where(Risk.process_id == process_id)
    if risk_type:
        query = query.where(Risk.risk_type == risk_type)
    if status:
        query = query.where(Risk.status == status)
    return [risk_read(r) for r in db.execute(query).scalars().all()]


@router.post("/api/risks", status_code=201)
def create_risk(payload: RiskCreate, db: Session = Depends(get_db)):
    if db.get(ProcessNode, payload.process_id) is None:
        raise HTTPException(status_code=404, detail="Processo não encontrado")
    if payload.activity_id and db.get(Activity, payload.activity_id) is None:
        raise HTTPException(status_code=404, detail="Atividade não encontrada")
    if payload.indicator_id and db.get(Indicator, payload.indicator_id) is None:
        raise HTTPException(status_code=404, detail="Indicador não encontrado")
    if payload.cycle_id and db.get(ImprovementCycle, payload.cycle_id) is None:
        raise HTTPException(status_code=404, detail="Ciclo não encontrado")
    timestamp = now()
    risk = Risk(
        id=new_id(),
        process_id=payload.process_id,
        activity_id=payload.activity_id or None,
        indicator_id=payload.indicator_id or None,
        cycle_id=payload.cycle_id or None,
        title=payload.title,
        risk_type=payload.risk_type,
        description=payload.description,
        cause=payload.cause,
        impact=payload.impact,
        probability=payload.probability,
        severity=payload.severity,
        detected_at=timestamp,
        responsible=payload.responsible,
        corrective_action=payload.corrective_action,
        preventive_action=payload.preventive_action,
        due_date=payload.due_date.isoformat() if payload.due_date else None,
        evidence=payload.evidence,
        status="aberta",
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(risk)
    db.commit()
    db.refresh(risk)
    return risk_read(risk)


@router.get("/api/risks/{risk_id}")
def get_risk(risk_id: str, db: Session = Depends(get_db)):
    return risk_read(_get_risk(db, risk_id))


@router.put("/api/risks/{risk_id}")
def update_risk(risk_id: str, payload: RiskUpdate, db: Session = Depends(get_db)):
    risk = _get_risk(db, risk_id)
    fields = payload.model_fields_set
    if "title" in fields and payload.title is not None:
        risk.title = payload.title
    for field in (
        "risk_type",
        "description",
        "cause",
        "impact",
        "probability",
        "severity",
        "responsible",
        "corrective_action",
        "preventive_action",
        "resolution_notes",
        "evidence",
    ):
        if field in fields and getattr(payload, field) is not None:
            setattr(risk, field, getattr(payload, field))
    if "due_date" in fields:
        risk.due_date = payload.due_date.isoformat() if payload.due_date else None
    if "status" in fields and payload.status is not None:
        risk.status = payload.status
        if payload.status == "resolvida":
            risk.resolved_at = now()
    if "activity_id" in fields:
        risk.activity_id = payload.activity_id or None
    if "indicator_id" in fields:
        risk.indicator_id = payload.indicator_id or None
    if "cycle_id" in fields:
        risk.cycle_id = payload.cycle_id or None
    risk.updated_at = now()
    db.commit()
    db.refresh(risk)
    return risk_read(risk)


@router.post("/api/risks/batch-delete")
def batch_delete_risks(payload: BatchDelete, db: Session = Depends(get_db)):
    deleted = 0
    missing: List[str] = []
    for item_id in payload.ids:
        item = db.get(Risk, item_id)
        if item is None:
            missing.append(item_id)
            continue
        db.delete(item)
        db.flush()
        deleted += 1
    db.commit()
    return {"deleted": deleted, "missing": missing}


@router.delete("/api/risks/{risk_id}", status_code=204)
def delete_risk(risk_id: str, db: Session = Depends(get_db)):
    risk = _get_risk(db, risk_id)
    db.delete(risk)
    db.commit()


@router.post("/api/risks/{risk_id}/to-pdca", status_code=201)
def open_pdca_from_risk(risk_id: str, db: Session = Depends(get_db)):
    """Uma ocorrência pode originar um ciclo PDCA (seção 11 da especificação)."""
    risk = _get_risk(db, risk_id)
    timestamp = now()
    cycle = ImprovementCycle(
        id=new_id(),
        process_id=risk.process_id,
        cycle_type="pdca",
        title=f"PDCA — {risk.title}"[:200],
        problem=risk.description or risk.title,
        current_situation=risk.impact,
        causes=risk.cause,
        responsible=risk.responsible,
        status="planejamento",
        opened_at=timestamp,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(cycle)
    db.flush()
    risk.cycle_id = cycle.id
    risk.updated_at = timestamp
    db.commit()
    db.refresh(cycle)
    from app.processes.serializers import cycle_read

    return cycle_read(cycle)
