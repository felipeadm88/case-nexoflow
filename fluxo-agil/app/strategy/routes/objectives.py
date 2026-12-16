"""Temas estratégicos, objetivos (OEs) e vínculos do mapa estratégico."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.processes.models import ProcessNode
from app.strategy.models import (
    ObjectiveLink,
    ObjectiveProcessLink,
    StrategicObjective,
    StrategicTheme,
    StrategyIndicator,
)
from app.strategy.schemas import (
    ObjectiveCreate,
    ObjectiveLinkCreate,
    ObjectiveProcessLinkCreate,
    ObjectiveUpdate,
    ThemeCreate,
    ThemeUpdate,
)
from app.strategy.serializers import (
    objective_link_read,
    objective_process_link_read,
    objective_read,
    theme_read,
)
from app.utils import new_id, now

router = APIRouter(tags=["strategy-objectives"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _get_objective(db: Session, objective_id: str) -> StrategicObjective:
    objective = db.get(StrategicObjective, objective_id)
    if objective is None:
        raise HTTPException(
            status_code=404, detail="Objetivo estratégico não encontrado"
        )
    return objective


# ------------------------------------------------------------------ temas


@router.get("/api/strategy/themes")
def list_themes(db: Session = Depends(get_db)):
    themes = db.execute(
        select(StrategicTheme).order_by(StrategicTheme.order_index)
    ).scalars().all()
    return [theme_read(t) for t in themes]


@router.post("/api/strategy/themes", status_code=201)
def create_theme(payload: ThemeCreate, db: Session = Depends(get_db)):
    timestamp = now()
    theme = StrategicTheme(
        id=new_id(),
        name=payload.name,
        description=payload.description,
        order_index=payload.order_index,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(theme)
    db.commit()
    db.refresh(theme)
    return theme_read(theme)


@router.put("/api/strategy/themes/{theme_id}")
def update_theme(
    theme_id: str, payload: ThemeUpdate, db: Session = Depends(get_db)
):
    theme = db.get(StrategicTheme, theme_id)
    if theme is None:
        raise HTTPException(status_code=404, detail="Tema não encontrado")
    fields = payload.model_fields_set
    if "name" in fields and payload.name is not None:
        theme.name = payload.name
    if "description" in fields:
        theme.description = payload.description
    if "order_index" in fields and payload.order_index is not None:
        theme.order_index = payload.order_index
    theme.updated_at = now()
    db.commit()
    db.refresh(theme)
    return theme_read(theme)


@router.delete("/api/strategy/themes/{theme_id}", status_code=204)
def delete_theme(theme_id: str, db: Session = Depends(get_db)):
    theme = db.get(StrategicTheme, theme_id)
    if theme is None:
        raise HTTPException(status_code=404, detail="Tema não encontrado")
    db.delete(theme)
    db.commit()


# ------------------------------------------------------------- objetivos


@router.get("/api/strategy/objectives")
def list_objectives(
    db: Session = Depends(get_db),
    perspective: Optional[str] = None,
    status: Optional[str] = None,
):
    query = select(StrategicObjective).order_by(
        StrategicObjective.perspective, StrategicObjective.code,
        StrategicObjective.title,
    )
    if perspective:
        query = query.where(StrategicObjective.perspective == perspective)
    if status:
        query = query.where(StrategicObjective.status == status)
    return [objective_read(o) for o in db.execute(query).scalars().all()]


@router.post("/api/strategy/objectives", status_code=201)
def create_objective(payload: ObjectiveCreate, db: Session = Depends(get_db)):
    if payload.theme_id and db.get(StrategicTheme, payload.theme_id) is None:
        raise HTTPException(status_code=404, detail="Tema não encontrado")
    timestamp = now()
    objective = StrategicObjective(
        id=new_id(),
        code=payload.code,
        title=payload.title,
        description=payload.description,
        perspective=payload.perspective,
        theme_id=payload.theme_id or None,
        horizon=payload.horizon.isoformat() if payload.horizon else None,
        owner=payload.owner,
        status=payload.status,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(objective)
    db.commit()
    db.refresh(objective)
    return objective_read(objective)


@router.get("/api/strategy/objectives/{objective_id}")
def get_objective(objective_id: str, db: Session = Depends(get_db)):
    objective = _get_objective(db, objective_id)
    data = objective_read(objective)
    data["links_from"] = [
        objective_link_read(l)
        for l in db.execute(
            select(ObjectiveLink).where(
                ObjectiveLink.from_objective_id == objective_id
            )
        ).scalars().all()
    ]
    data["links_to"] = [
        objective_link_read(l)
        for l in db.execute(
            select(ObjectiveLink).where(
                ObjectiveLink.to_objective_id == objective_id
            )
        ).scalars().all()
    ]
    data["process_links"] = [
        objective_process_link_read(l)
        for l in db.execute(
            select(ObjectiveProcessLink).where(
                ObjectiveProcessLink.objective_id == objective_id
            )
        ).scalars().all()
    ]
    data["indicator_count"] = len(
        db.execute(
            select(StrategyIndicator).where(
                StrategyIndicator.objective_id == objective_id
            )
        ).scalars().all()
    )
    return data


@router.put("/api/strategy/objectives/{objective_id}")
def update_objective(
    objective_id: str, payload: ObjectiveUpdate, db: Session = Depends(get_db)
):
    objective = _get_objective(db, objective_id)
    fields = payload.model_fields_set
    if "title" in fields and payload.title is not None:
        objective.title = payload.title
    for field in ("code", "description", "owner"):
        if field in fields:
            setattr(objective, field, getattr(payload, field))
    if "perspective" in fields and payload.perspective is not None:
        objective.perspective = payload.perspective
    if "status" in fields and payload.status is not None:
        objective.status = payload.status
    if "theme_id" in fields:
        if payload.theme_id and db.get(StrategicTheme, payload.theme_id) is None:
            raise HTTPException(status_code=404, detail="Tema não encontrado")
        objective.theme_id = payload.theme_id or None
    if "horizon" in fields:
        objective.horizon = (
            payload.horizon.isoformat() if payload.horizon else None
        )
    objective.updated_at = now()
    db.commit()
    db.refresh(objective)
    return objective_read(objective)


@router.delete("/api/strategy/objectives/{objective_id}", status_code=204)
def delete_objective(objective_id: str, db: Session = Depends(get_db)):
    objective = _get_objective(db, objective_id)
    db.delete(objective)
    db.commit()


# ------------------------------------------------------ links (mapa/BSC)


@router.get("/api/strategy/objective-links")
def list_links(db: Session = Depends(get_db)):
    return [
        objective_link_read(l)
        for l in db.execute(select(ObjectiveLink)).scalars().all()
    ]


@router.post("/api/strategy/objective-links", status_code=201)
def create_link(payload: ObjectiveLinkCreate, db: Session = Depends(get_db)):
    if payload.from_objective_id == payload.to_objective_id:
        raise HTTPException(
            status_code=422, detail="Um objetivo não pode depender de si mesmo"
        )
    _get_objective(db, payload.from_objective_id)
    _get_objective(db, payload.to_objective_id)
    exists = db.execute(
        select(ObjectiveLink).where(
            ObjectiveLink.from_objective_id == payload.from_objective_id,
            ObjectiveLink.to_objective_id == payload.to_objective_id,
        )
    ).scalars().first()
    if exists is not None:
        raise HTTPException(status_code=409, detail="Vínculo já existe")
    link = ObjectiveLink(
        id=new_id(),
        from_objective_id=payload.from_objective_id,
        to_objective_id=payload.to_objective_id,
        note=payload.note,
        created_at=now(),
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return objective_link_read(link)


@router.delete("/api/strategy/objective-links/{link_id}", status_code=204)
def delete_link(link_id: str, db: Session = Depends(get_db)):
    link = db.get(ObjectiveLink, link_id)
    if link is None:
        raise HTTPException(status_code=404, detail="Vínculo não encontrado")
    db.delete(link)
    db.commit()


@router.get("/api/strategy/objective-process-links")
def list_process_links(
    db: Session = Depends(get_db), objective_id: Optional[str] = None
):
    query = select(ObjectiveProcessLink)
    if objective_id:
        query = query.where(
            ObjectiveProcessLink.objective_id == objective_id
        )
    return [
        objective_process_link_read(l) for l in db.execute(query).scalars().all()
    ]


@router.post(
    "/api/strategy/objectives/{objective_id}/process-links", status_code=201
)
def create_process_link(
    objective_id: str,
    payload: ObjectiveProcessLinkCreate,
    db: Session = Depends(get_db),
):
    _get_objective(db, objective_id)
    if db.get(ProcessNode, payload.process_id) is None:
        raise HTTPException(status_code=404, detail="Processo não encontrado")
    exists = db.execute(
        select(ObjectiveProcessLink).where(
            ObjectiveProcessLink.objective_id == objective_id,
            ObjectiveProcessLink.process_id == payload.process_id,
        )
    ).scalars().first()
    if exists is not None:
        raise HTTPException(status_code=409, detail="Vínculo já existe")
    link = ObjectiveProcessLink(
        id=new_id(),
        objective_id=objective_id,
        process_id=payload.process_id,
        note=payload.note,
        created_at=now(),
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return objective_process_link_read(link)


@router.delete(
    "/api/strategy/objective-process-links/{link_id}", status_code=204
)
def delete_process_link(link_id: str, db: Session = Depends(get_db)):
    link = db.get(ObjectiveProcessLink, link_id)
    if link is None:
        raise HTTPException(status_code=404, detail="Vínculo não encontrado")
    db.delete(link)
    db.commit()
