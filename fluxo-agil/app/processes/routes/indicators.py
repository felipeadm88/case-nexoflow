"""Indicadores de desempenho (KPIs) e seus resultados históricos."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.processes.models import Indicator, IndicatorResult, ProcessNode
from app.processes.schemas import (
    BatchDelete,
    IndicatorCreate,
    IndicatorResultCreate,
    IndicatorUpdate,
)
from app.processes.serializers import indicator_result_read
from app.processes.services import indicator_payload, indicators_payload
from app.utils import new_id, now

router = APIRouter(tags=["indicators"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _get_indicator(db: Session, indicator_id: str) -> Indicator:
    indicator = db.get(Indicator, indicator_id)
    if indicator is None:
        raise HTTPException(status_code=404, detail="Indicador não encontrado")
    return indicator


@router.get("/api/indicators")
def list_indicators(
    db: Session = Depends(get_db),
    process_id: Optional[str] = None,
    status: Optional[str] = None,
):
    query = select(Indicator).order_by(Indicator.name)
    if process_id:
        query = query.where(Indicator.process_id == process_id)
    if status:
        query = query.where(Indicator.status == status)
    indicators = db.execute(query).scalars().all()
    return [indicator_payload(db, i) for i in indicators]


@router.post("/api/indicators", status_code=201)
def create_indicator(payload: IndicatorCreate, db: Session = Depends(get_db)):
    if payload.process_id and db.get(ProcessNode, payload.process_id) is None:
        raise HTTPException(status_code=404, detail="Processo não encontrado")
    timestamp = now()
    indicator = Indicator(
        id=new_id(),
        process_id=payload.process_id or None,
        name=payload.name,
        description=payload.description,
        objective=payload.objective,
        formula=payload.formula,
        unit=payload.unit,
        polarity=payload.polarity,
        target_value=payload.target_value,
        frequency=payload.frequency,
        owner=payload.owner,
        data_source=payload.data_source,
        status=payload.status,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(indicator)
    db.commit()
    db.refresh(indicator)
    return indicator_payload(db, indicator)


@router.get("/api/indicators/{indicator_id}")
def get_indicator(indicator_id: str, db: Session = Depends(get_db)):
    return indicator_payload(db, _get_indicator(db, indicator_id))


@router.put("/api/indicators/{indicator_id}")
def update_indicator(
    indicator_id: str, payload: IndicatorUpdate, db: Session = Depends(get_db)
):
    indicator = _get_indicator(db, indicator_id)
    fields = payload.model_fields_set
    if "name" in fields and payload.name is not None:
        indicator.name = payload.name
    for field in (
        "description",
        "objective",
        "formula",
        "unit",
        "target_value",
        "owner",
        "data_source",
    ):
        if field in fields:
            setattr(indicator, field, getattr(payload, field))
    if "polarity" in fields and payload.polarity is not None:
        indicator.polarity = payload.polarity
    if "frequency" in fields and payload.frequency is not None:
        indicator.frequency = payload.frequency
    if "status" in fields and payload.status is not None:
        indicator.status = payload.status
    if "process_id" in fields:
        if payload.process_id and db.get(ProcessNode, payload.process_id) is None:
            raise HTTPException(status_code=404, detail="Processo não encontrado")
        indicator.process_id = payload.process_id or None
    indicator.updated_at = now()
    db.commit()
    db.refresh(indicator)
    return indicator_payload(db, indicator)


@router.post("/api/indicators/batch-delete")
def batch_delete_indicators(payload: BatchDelete, db: Session = Depends(get_db)):
    deleted = 0
    missing: List[str] = []
    for item_id in payload.ids:
        item = db.get(Indicator, item_id)
        if item is None:
            missing.append(item_id)
            continue
        db.delete(item)
        db.flush()
        deleted += 1
    db.commit()
    return {"deleted": deleted, "missing": missing}


@router.delete("/api/indicators/{indicator_id}", status_code=204)
def delete_indicator(indicator_id: str, db: Session = Depends(get_db)):
    indicator = _get_indicator(db, indicator_id)
    db.delete(indicator)
    db.commit()


@router.get("/api/indicators/{indicator_id}/results")
def list_results(indicator_id: str, db: Session = Depends(get_db)):
    indicator = _get_indicator(db, indicator_id)
    results = db.execute(
        select(IndicatorResult)
        .where(IndicatorResult.indicator_id == indicator.id)
        .order_by(IndicatorResult.reference_date)
    ).scalars().all()
    return [indicator_result_read(r) for r in results]


@router.post("/api/indicators/{indicator_id}/results", status_code=201)
def create_result(
    indicator_id: str, payload: IndicatorResultCreate, db: Session = Depends(get_db)
):
    indicator = _get_indicator(db, indicator_id)
    timestamp = now()
    result = IndicatorResult(
        id=new_id(),
        indicator_id=indicator.id,
        reference_date=payload.reference_date.isoformat(),
        reference_period=payload.reference_period,
        value=payload.value,
        notes=payload.notes,
        recorded_at=timestamp,
        created_at=timestamp,
    )
    db.add(result)
    db.commit()
    db.refresh(result)
    return indicator_result_read(result)


@router.delete("/api/indicator-results/{result_id}", status_code=204)
def delete_result(result_id: str, db: Session = Depends(get_db)):
    result = db.get(IndicatorResult, result_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Resultado não encontrado")
    db.delete(result)
    db.commit()
