"""Indicadores estratégicos com metas e histórico de resultados."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.strategy.models import (
    StrategicObjective,
    StrategyIndicator,
    StrategyIndicatorResult,
)
from app.strategy.schemas import (
    StrategyIndicatorCreate,
    StrategyIndicatorUpdate,
    StrategyResultCreate,
)
from app.strategy.serializers import strategy_result_read
from app.strategy.services import strategy_indicator_payload
from app.utils import new_id, now

router = APIRouter(tags=["strategy-indicators"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _get_indicator(db: Session, indicator_id: str) -> StrategyIndicator:
    indicator = db.get(StrategyIndicator, indicator_id)
    if indicator is None:
        raise HTTPException(status_code=404, detail="Indicador não encontrado")
    return indicator


@router.get("/api/strategy/indicators")
def list_indicators(
    db: Session = Depends(get_db),
    objective_id: Optional[str] = None,
    status: Optional[str] = None,
):
    query = select(StrategyIndicator).order_by(StrategyIndicator.name)
    if objective_id:
        query = query.where(StrategyIndicator.objective_id == objective_id)
    if status:
        query = query.where(StrategyIndicator.status == status)
    return [
        strategy_indicator_payload(db, i)
        for i in db.execute(query).scalars().all()
    ]


@router.post("/api/strategy/indicators", status_code=201)
def create_indicator(
    payload: StrategyIndicatorCreate, db: Session = Depends(get_db)
):
    if payload.objective_id and db.get(
        StrategicObjective, payload.objective_id
    ) is None:
        raise HTTPException(
            status_code=404, detail="Objetivo estratégico não encontrado"
        )
    timestamp = now()
    indicator = StrategyIndicator(
        id=new_id(),
        objective_id=payload.objective_id or None,
        name=payload.name,
        description=payload.description,
        formula=payload.formula,
        unit=payload.unit,
        polarity=payload.polarity,
        target_value=payload.target_value,
        baseline_value=payload.baseline_value,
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
    return strategy_indicator_payload(db, indicator)


@router.get("/api/strategy/indicators/{indicator_id}")
def get_indicator(indicator_id: str, db: Session = Depends(get_db)):
    return strategy_indicator_payload(db, _get_indicator(db, indicator_id))


@router.put("/api/strategy/indicators/{indicator_id}")
def update_indicator(
    indicator_id: str,
    payload: StrategyIndicatorUpdate,
    db: Session = Depends(get_db),
):
    indicator = _get_indicator(db, indicator_id)
    fields = payload.model_fields_set
    if "name" in fields and payload.name is not None:
        indicator.name = payload.name
    for field in (
        "description", "formula", "unit", "target_value", "baseline_value",
        "owner", "data_source", "polarity", "frequency", "status",
    ):
        if field in fields and getattr(payload, field) is not None:
            setattr(indicator, field, getattr(payload, field))
    if "objective_id" in fields:
        if payload.objective_id and db.get(
            StrategicObjective, payload.objective_id
        ) is None:
            raise HTTPException(
                status_code=404, detail="Objetivo estratégico não encontrado"
            )
        indicator.objective_id = payload.objective_id or None
    indicator.updated_at = now()
    db.commit()
    db.refresh(indicator)
    return strategy_indicator_payload(db, indicator)


@router.delete("/api/strategy/indicators/{indicator_id}", status_code=204)
def delete_indicator(indicator_id: str, db: Session = Depends(get_db)):
    indicator = _get_indicator(db, indicator_id)
    db.delete(indicator)
    db.commit()


@router.get("/api/strategy/indicators/{indicator_id}/results")
def list_results(indicator_id: str, db: Session = Depends(get_db)):
    indicator = _get_indicator(db, indicator_id)
    results = db.execute(
        select(StrategyIndicatorResult)
        .where(StrategyIndicatorResult.indicator_id == indicator.id)
        .order_by(StrategyIndicatorResult.reference_date)
    ).scalars().all()
    return [strategy_result_read(r) for r in results]


@router.post("/api/strategy/indicators/{indicator_id}/results", status_code=201)
def create_result(
    indicator_id: str,
    payload: StrategyResultCreate,
    db: Session = Depends(get_db),
):
    indicator = _get_indicator(db, indicator_id)
    timestamp = now()
    result = StrategyIndicatorResult(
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
    return strategy_result_read(result)


@router.delete("/api/strategy/indicator-results/{result_id}", status_code=204)
def delete_result(result_id: str, db: Session = Depends(get_db)):
    result = db.get(StrategyIndicatorResult, result_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Resultado não encontrado")
    db.delete(result)
    db.commit()
