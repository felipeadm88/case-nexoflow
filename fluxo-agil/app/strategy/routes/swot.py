"""SWOT (FOFA): itens, cruzamento e geração de iniciativas estratégicas."""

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
from app.strategy.schemas import (
    CrossingCreate,
    CrossingInitiative,
    CrossingUpdate,
    SwotItemCreate,
    SwotItemUpdate,
)
from app.strategy.serializers import (
    crossing_read,
    initiative_read,
    swot_item_read,
)
from app.strategy.services import (
    CROSSING_LABELS,
    crossing_type_for,
    initiative_priority,
)
from app.utils import new_id, now

router = APIRouter(tags=["strategy-swot"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ------------------------------------------------------------- itens SWOT


@router.get("/api/strategy/swot")
def list_swot(db: Session = Depends(get_db), quadrant: Optional[str] = None):
    query = select(SwotItem).order_by(SwotItem.weight.desc(), SwotItem.title)
    if quadrant:
        query = query.where(SwotItem.quadrant == quadrant)
    return [swot_item_read(i) for i in db.execute(query).scalars().all()]


@router.post("/api/strategy/swot", status_code=201)
def create_swot(payload: SwotItemCreate, db: Session = Depends(get_db)):
    timestamp = now()
    item = SwotItem(
        id=new_id(),
        quadrant=payload.quadrant,
        title=payload.title,
        description=payload.description,
        source=payload.source,
        weight=payload.weight,
        scenario_id=payload.scenario_id or None,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return swot_item_read(item)


@router.put("/api/strategy/swot/{item_id}")
def update_swot(
    item_id: str, payload: SwotItemUpdate, db: Session = Depends(get_db)
):
    item = db.get(SwotItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item SWOT não encontrado")
    fields = payload.model_fields_set
    if "title" in fields and payload.title is not None:
        item.title = payload.title
    for field in ("quadrant", "description", "source"):
        if field in fields and getattr(payload, field) is not None:
            setattr(item, field, getattr(payload, field))
    if "weight" in fields and payload.weight is not None:
        item.weight = payload.weight
    if "scenario_id" in fields:
        item.scenario_id = payload.scenario_id or None
    item.updated_at = now()
    db.commit()
    db.refresh(item)
    return swot_item_read(item)


@router.delete("/api/strategy/swot/{item_id}", status_code=204)
def delete_swot(item_id: str, db: Session = Depends(get_db)):
    item = db.get(SwotItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item SWOT não encontrado")
    db.delete(item)
    db.commit()


# -------------------------------------------------------------- cruzamentos


@router.get("/api/strategy/crossings")
def list_crossings(db: Session = Depends(get_db)):
    items = {
        i.id: i for i in db.execute(select(SwotItem)).scalars().all()
    }
    result = []
    for c in db.execute(select(SwotCrossing)).scalars().all():
        data = crossing_read(c)
        a = items.get(c.item_a_id)
        b = items.get(c.item_b_id)
        data["item_a_title"] = a.title if a else "—"
        data["item_b_title"] = b.title if b else "—"
        data["strategy_label"] = CROSSING_LABELS.get(c.strategy_type, c.strategy_type)
        result.append(data)
    return result


@router.post("/api/strategy/crossings", status_code=201)
def create_crossing(payload: CrossingCreate, db: Session = Depends(get_db)):
    item_a = db.get(SwotItem, payload.item_a_id)
    item_b = db.get(SwotItem, payload.item_b_id)
    if item_a is None or item_b is None:
        raise HTTPException(status_code=404, detail="Item SWOT não encontrado")
    if item_a.id == item_b.id:
        raise HTTPException(
            status_code=422, detail="Um item não pode cruzar consigo mesmo"
        )
    strategy_type = crossing_type_for(item_a, item_b)
    if strategy_type is None:
        raise HTTPException(
            status_code=422,
            detail=(
                "Cruzamento inválido: use um item interno (força/fraqueza) "
                "com um item externo (oportunidade/ameaça)"
            ),
        )
    timestamp = now()
    crossing = SwotCrossing(
        id=new_id(),
        strategy_type=strategy_type,
        item_a_id=item_a.id,
        item_b_id=item_b.id,
        assessment=payload.assessment,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(crossing)
    db.commit()
    db.refresh(crossing)
    data = crossing_read(crossing)
    data["item_a_title"] = item_a.title
    data["item_b_title"] = item_b.title
    data["strategy_label"] = CROSSING_LABELS[strategy_type]
    return data


@router.put("/api/strategy/crossings/{crossing_id}")
def update_crossing(
    crossing_id: str, payload: CrossingUpdate, db: Session = Depends(get_db)
):
    crossing = db.get(SwotCrossing, crossing_id)
    if crossing is None:
        raise HTTPException(status_code=404, detail="Cruzamento não encontrado")
    if "assessment" in payload.model_fields_set:
        crossing.assessment = payload.assessment
    crossing.updated_at = now()
    db.commit()
    db.refresh(crossing)
    return crossing_read(crossing)


@router.delete("/api/strategy/crossings/{crossing_id}", status_code=204)
def delete_crossing(crossing_id: str, db: Session = Depends(get_db)):
    crossing = db.get(SwotCrossing, crossing_id)
    if crossing is None:
        raise HTTPException(status_code=404, detail="Cruzamento não encontrado")
    db.delete(crossing)
    db.commit()


@router.post(
    "/api/strategy/crossings/{crossing_id}/initiative", status_code=201
)
def create_initiative_from_crossing(
    crossing_id: str, payload: CrossingInitiative, db: Session = Depends(get_db)
):
    """Gera uma iniciativa estratégica a partir do cruzamento SWOT,
    vinculada aos dois itens e (opcionalmente) a um objetivo estratégico."""
    crossing = db.get(SwotCrossing, crossing_id)
    if crossing is None:
        raise HTTPException(status_code=404, detail="Cruzamento não encontrado")
    if payload.objective_id and db.get(
        StrategicObjective, payload.objective_id
    ) is None:
        raise HTTPException(
            status_code=404, detail="Objetivo estratégico não encontrado"
        )
    timestamp = now()
    initiative = StrategicInitiative(
        id=new_id(),
        title=payload.title,
        description=payload.description,
        origin="swot",
        crossing_id=crossing.id,
        objective_id=payload.objective_id or None,
        impact=payload.impact,
        effort=payload.effort,
        owner=payload.owner,
        status="planejada",
        progress=0,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(initiative)
    db.flush()
    for swot_item_id in (crossing.item_a_id, crossing.item_b_id):
        db.add(
            InitiativeSwotLink(
                id=new_id(),
                initiative_id=initiative.id,
                swot_item_id=swot_item_id,
                created_at=timestamp,
            )
        )
    db.commit()
    db.refresh(initiative)
    data = initiative_read(initiative)
    data.update(initiative_priority(initiative.impact, initiative.effort))
    return data
