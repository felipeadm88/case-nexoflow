"""Ciclos PDCA (melhoria) e SDCA (manutenção de padrão)."""

import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.processes.models import CycleAction, CycleLog, ImprovementCycle, ProcessNode
from app.processes.schemas import (
    BatchDelete,
    CycleActionCreate,
    CycleActionUpdate,
    CycleCreate,
    CyclePhaseUpdate,
    CycleUpdate,
)
from app.processes.serializers import cycle_action_read, cycle_log_read, cycle_read
from app.utils import new_id, now

router = APIRouter(tags=["cycles"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _get_cycle(db: Session, cycle_id: str) -> ImprovementCycle:
    cycle = db.get(ImprovementCycle, cycle_id)
    if cycle is None:
        raise HTTPException(status_code=404, detail="Ciclo não encontrado")
    return cycle


def _log(db: Session, cycle_id: str, description: str, author=None) -> None:
    db.add(
        CycleLog(
            id=new_id(),
            cycle_id=cycle_id,
            description=description,
            author=author,
            created_at=now(),
        )
    )


FIELD_LABELS = {
    "title": "título",
    "problem": "problema/oportunidade",
    "opportunity": "oportunidade",
    "current_situation": "situação atual",
    "causes": "causas",
    "goal_text": "meta pretendida",
    "plan_notes": "plano (PLAN)",
    "do_notes": "execução (DO)",
    "check_notes": "verificação (CHECK)",
    "check_conclusion": "conclusão do CHECK",
    "act_notes": "ação (ACT)",
    "standard_description": "padrão (STANDARD)",
    "quality_criteria": "critérios de qualidade",
    "responsible": "responsável",
    "final_result": "resultado final",
    "indicator_ids": "indicadores",
    "due_date": "prazo",
    "status": "fase",
}


def _indicator_json(values: Optional[List[str]]) -> Optional[str]:
    if values is None:
        return None
    cleaned = [v.strip() for v in values if isinstance(v, str) and v.strip()]
    return json.dumps(cleaned, ensure_ascii=False)


@router.get("/api/cycles")
def list_cycles(
    db: Session = Depends(get_db),
    process_id: Optional[str] = None,
    cycle_type: Optional[str] = None,
    status: Optional[str] = None,
):
    query = select(ImprovementCycle).order_by(ImprovementCycle.updated_at.desc())
    if process_id:
        query = query.where(ImprovementCycle.process_id == process_id)
    if cycle_type:
        query = query.where(ImprovementCycle.cycle_type == cycle_type)
    if status:
        query = query.where(ImprovementCycle.status == status)
    cycles = db.execute(query).scalars().all()
    return [cycle_read(c) for c in cycles]


@router.post("/api/cycles", status_code=201)
def create_cycle(payload: CycleCreate, db: Session = Depends(get_db)):
    if db.get(ProcessNode, payload.process_id) is None:
        raise HTTPException(status_code=404, detail="Processo não encontrado")
    timestamp = now()
    cycle = ImprovementCycle(
        id=new_id(),
        process_id=payload.process_id,
        cycle_type=payload.cycle_type,
        title=payload.title,
        problem=payload.problem,
        opportunity=payload.opportunity,
        current_situation=payload.current_situation,
        causes=payload.causes,
        goal_text=payload.goal_text,
        indicator_ids_json=_indicator_json(payload.indicator_ids),
        plan_notes=payload.plan_notes,
        standard_description=payload.standard_description,
        quality_criteria=payload.quality_criteria,
        responsible=payload.responsible,
        status="planejamento",
        opened_at=timestamp,
        due_date=payload.due_date.isoformat() if payload.due_date else None,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(cycle)
    db.flush()
    _log(db, cycle.id, f"Ciclo {payload.cycle_type.upper()} aberto")
    db.commit()
    db.refresh(cycle)
    return cycle_read(cycle)


@router.get("/api/cycles/{cycle_id}")
def get_cycle(cycle_id: str, db: Session = Depends(get_db)):
    cycle = _get_cycle(db, cycle_id)
    data = cycle_read(cycle)
    data["logs"] = [
        cycle_log_read(l)
        for l in db.execute(
            select(CycleLog)
            .where(CycleLog.cycle_id == cycle_id)
            .order_by(CycleLog.created_at)
        ).scalars().all()
    ]
    return data


@router.put("/api/cycles/{cycle_id}")
def update_cycle(
    cycle_id: str, payload: CycleUpdate, db: Session = Depends(get_db)
):
    cycle = _get_cycle(db, cycle_id)
    fields = payload.model_fields_set
    changed: List[str] = []

    if "title" in fields and payload.title is not None:
        cycle.title = payload.title
        changed.append("título")
    for field in (
        "problem",
        "opportunity",
        "current_situation",
        "causes",
        "goal_text",
        "plan_notes",
        "do_notes",
        "check_notes",
        "check_conclusion",
        "act_notes",
        "standard_description",
        "quality_criteria",
        "responsible",
        "final_result",
    ):
        if field in fields:
            setattr(cycle, field, getattr(payload, field))
            changed.append(field)
    if "indicator_ids" in fields and payload.indicator_ids is not None:
        cycle.indicator_ids_json = _indicator_json(payload.indicator_ids)
        changed.append("indicadores")
    if "due_date" in fields:
        cycle.due_date = payload.due_date.isoformat() if payload.due_date else None
        changed.append("prazo")
    if "status" in fields and payload.status is not None:
        cycle.status = payload.status
        if payload.status == "encerrado":
            cycle.closed_at = now()
        changed.append(f"fase={payload.status}")

    cycle.updated_at = now()
    if changed:
        _log(db, cycle.id, "Atualização: " + ", ".join(
            FIELD_LABELS.get(name, name) for name in changed
        ))
    db.commit()
    db.refresh(cycle)
    return cycle_read(cycle)


@router.post("/api/cycles/{cycle_id}/phase")
def set_phase(
    cycle_id: str, payload: CyclePhaseUpdate, db: Session = Depends(get_db)
):
    cycle = _get_cycle(db, cycle_id)
    cycle.status = payload.status
    cycle.updated_at = now()
    if payload.status == "encerrado":
        cycle.closed_at = now()
    _log(
        db,
        cycle.id,
        f"Fase alterada para {payload.status}"
        + (f": {payload.note}" if payload.note else ""),
    )
    db.commit()
    db.refresh(cycle)
    return cycle_read(cycle)


@router.post("/api/cycles/batch-delete")
def batch_delete_cycles(payload: BatchDelete, db: Session = Depends(get_db)):
    deleted = 0
    missing: List[str] = []
    for item_id in payload.ids:
        item = db.get(ImprovementCycle, item_id)
        if item is None:
            missing.append(item_id)
            continue
        db.delete(item)
        db.flush()
        deleted += 1
    db.commit()
    return {"deleted": deleted, "missing": missing}


@router.delete("/api/cycles/{cycle_id}", status_code=204)
def delete_cycle(cycle_id: str, db: Session = Depends(get_db)):
    cycle = _get_cycle(db, cycle_id)
    db.delete(cycle)
    db.commit()


@router.post("/api/cycles/{cycle_id}/actions", status_code=201)
def create_action(
    cycle_id: str, payload: CycleActionCreate, db: Session = Depends(get_db)
):
    cycle = _get_cycle(db, cycle_id)
    timestamp = now()
    action = CycleAction(
        id=new_id(),
        cycle_id=cycle.id,
        phase=payload.phase,
        description=payload.description,
        responsible=payload.responsible,
        due_date=payload.due_date.isoformat() if payload.due_date else None,
        notes=payload.notes,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(action)
    _log(db, cycle.id, f"Ação ({payload.phase}) criada: {payload.description[:80]}")
    db.commit()
    db.refresh(action)
    return cycle_action_read(action)


@router.put("/api/cycle-actions/{action_id}")
def update_action(
    action_id: str, payload: CycleActionUpdate, db: Session = Depends(get_db)
):
    action = db.get(CycleAction, action_id)
    if action is None:
        raise HTTPException(status_code=404, detail="Ação não encontrada")
    fields = payload.model_fields_set
    if "description" in fields and payload.description is not None:
        action.description = payload.description
    if "phase" in fields and payload.phase is not None:
        action.phase = payload.phase
    if "responsible" in fields:
        action.responsible = payload.responsible
    if "due_date" in fields:
        action.due_date = payload.due_date.isoformat() if payload.due_date else None
    if "status" in fields and payload.status is not None:
        action.status = payload.status
        if payload.status == "concluida":
            action.done_at = now()
    if "evidence" in fields:
        action.evidence = payload.evidence
    if "notes" in fields:
        action.notes = payload.notes
    action.updated_at = now()
    _log(db, action.cycle_id, f"Ação atualizada: {action.description[:80]}")
    db.commit()
    db.refresh(action)
    return cycle_action_read(action)


@router.delete("/api/cycle-actions/{action_id}", status_code=204)
def delete_action(action_id: str, db: Session = Depends(get_db)):
    action = db.get(CycleAction, action_id)
    if action is None:
        raise HTTPException(status_code=404, detail="Ação não encontrada")
    cycle_id = action.cycle_id
    db.delete(action)
    _log(db, cycle_id, "Ação removida")
    db.commit()
