"""Identidade estratégica, cenários e Forças de Porter."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.strategy.models import PorterForce, StrategicScenario, StrategyProfile
from app.strategy.schemas import (
    PorterUpdate,
    ProfileUpdate,
    ScenarioCreate,
    ScenarioUpdate,
)
from app.strategy.serializers import porter_read, profile_read, scenario_read
from app.utils import new_id, now

router = APIRouter(tags=["strategy-context"])

PORTER_FORCES = [
    ("novos_entrantes", "Ameaça de novos entrantes"),
    ("fornecedores", "Poder de barganha dos fornecedores"),
    ("clientes", "Poder de barganha dos clientes"),
    ("substitutos", "Ameaça de produtos substitutos"),
    ("rivalidade", "Rivalidade entre concorrentes"),
]


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ------------------------------------------------------------------ perfil


@router.get("/api/strategy/profile")
def get_profile(db: Session = Depends(get_db)):
    profile = db.execute(select(StrategyProfile)).scalars().first()
    return profile_read(profile)


@router.put("/api/strategy/profile")
def update_profile(payload: ProfileUpdate, db: Session = Depends(get_db)):
    profile = db.execute(select(StrategyProfile)).scalars().first()
    if profile is None:
        profile = StrategyProfile(id=new_id(), created_at=now(), updated_at=now())
        db.add(profile)
    fields = payload.model_fields_set
    for field in (
        "mission", "vision", "values", "competitive_advantage", "scope",
        "ambition",
    ):
        if field in fields:
            setattr(profile, field, getattr(payload, field))
    profile.updated_at = now()
    db.commit()
    db.refresh(profile)
    return profile_read(profile)


# ---------------------------------------------------------------- cenários


@router.get("/api/strategy/scenarios")
def list_scenarios(
    db: Session = Depends(get_db), scenario_type: Optional[str] = None
):
    query = select(StrategicScenario).order_by(StrategicScenario.name)
    if scenario_type:
        query = query.where(StrategicScenario.scenario_type == scenario_type)
    return [scenario_read(s) for s in db.execute(query).scalars().all()]


@router.post("/api/strategy/scenarios", status_code=201)
def create_scenario(payload: ScenarioCreate, db: Session = Depends(get_db)):
    timestamp = now()
    scenario = StrategicScenario(
        id=new_id(),
        name=payload.name,
        scenario_type=payload.scenario_type,
        description=payload.description,
        trends=payload.trends,
        uncertainties=payload.uncertainties,
        assumptions=payload.assumptions,
        impact=payload.impact,
        probability=payload.probability,
        implications=payload.implications,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(scenario)
    db.commit()
    db.refresh(scenario)
    return scenario_read(scenario)


@router.get("/api/strategy/scenarios/{scenario_id}")
def get_scenario(scenario_id: str, db: Session = Depends(get_db)):
    scenario = db.get(StrategicScenario, scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="Cenário não encontrado")
    return scenario_read(scenario)


@router.put("/api/strategy/scenarios/{scenario_id}")
def update_scenario(
    scenario_id: str, payload: ScenarioUpdate, db: Session = Depends(get_db)
):
    scenario = db.get(StrategicScenario, scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="Cenário não encontrado")
    fields = payload.model_fields_set
    if "name" in fields and payload.name is not None:
        scenario.name = payload.name
    for field in (
        "scenario_type", "description", "trends", "uncertainties",
        "assumptions", "impact", "probability", "implications",
    ):
        if field in fields and getattr(payload, field) is not None:
            setattr(scenario, field, getattr(payload, field))
    scenario.updated_at = now()
    db.commit()
    db.refresh(scenario)
    return scenario_read(scenario)


@router.delete("/api/strategy/scenarios/{scenario_id}", status_code=204)
def delete_scenario(scenario_id: str, db: Session = Depends(get_db)):
    scenario = db.get(StrategicScenario, scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="Cenário não encontrado")
    db.delete(scenario)
    db.commit()


# ------------------------------------------------------------------ porter


def _ensure_porter(db: Session) -> List[PorterForce]:
    """Garante as cinco forças cadastradas (upsert idempotente)."""
    existing = {
        f.force_key: f
        for f in db.execute(select(PorterForce)).scalars().all()
    }
    timestamp = now()
    for key, name in PORTER_FORCES:
        if key not in existing:
            force = PorterForce(
                id=new_id(), force_key=key, name=name, intensity="media",
                score=3, created_at=timestamp, updated_at=timestamp,
            )
            db.add(force)
            existing[key] = force
    db.flush()
    return [existing[key] for key, _ in PORTER_FORCES]


@router.get("/api/strategy/porter")
def list_porter(db: Session = Depends(get_db)):
    forces = _ensure_porter(db)
    db.commit()
    return [porter_read(f) for f in forces]


@router.put("/api/strategy/porter/{force_id}")
def update_porter(
    force_id: str, payload: PorterUpdate, db: Session = Depends(get_db)
):
    force = db.get(PorterForce, force_id)
    if force is None:
        raise HTTPException(status_code=404, detail="Força não encontrada")
    fields = payload.model_fields_set
    for field in ("intensity", "description", "evidence", "implications"):
        if field in fields and getattr(payload, field) is not None:
            setattr(force, field, getattr(payload, field))
    if "score" in fields and payload.score is not None:
        force.score = payload.score
    force.updated_at = now()
    db.commit()
    db.refresh(force)
    return porter_read(force)
