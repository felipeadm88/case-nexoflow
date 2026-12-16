"""Ocorrências operacionais — execuções individuais de rotinas recorrentes.

Cada ocorrência é um registro próprio e permanente. Concluir uma ocorrência
nunca a reabre: o registro é preservado no histórico e a próxima execução é
criada como uma NOVA ocorrência pela recorrência da atividade.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.processes.models import Activity, OperationalOccurrence
from app.processes.schemas import (
    OccurrenceBatchAction,
    OccurrenceComplete,
    OccurrenceCreate,
    OccurrenceUpdate,
)
from app.processes.serializers import occurrence_read, parse_date
from app.processes.services import complete_occurrence, ensure_occurrences
from app.utils import new_id, now

router = APIRouter(tags=["occurrences"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _get_occurrence(db: Session, occurrence_id: str) -> OperationalOccurrence:
    occ = db.get(OperationalOccurrence, occurrence_id)
    if occ is None:
        raise HTTPException(status_code=404, detail="Ocorrência não encontrada")
    return occ


@router.get("/api/occurrences")
def list_occurrences(
    db: Session = Depends(get_db),
    activity_id: Optional[str] = None,
    process_id: Optional[str] = None,
    status: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
):
    # ponterlagem: sempre emite ocorrências que faltam, sem tocar o histórico
    ensure_occurrences(db)

    query = select(OperationalOccurrence).order_by(
        OperationalOccurrence.reference_date
    )
    if activity_id:
        query = query.where(OperationalOccurrence.activity_id == activity_id)
    if process_id:
        activity_ids = [
            a.id
            for a in db.execute(
                select(Activity).where(Activity.process_id == process_id)
            ).scalars().all()
        ]
        query = query.where(OperationalOccurrence.activity_id.in_(activity_ids))
    occurrences = db.execute(query).scalars().all()
    reads = [occurrence_read(o) for o in occurrences]

    if status == "atrasada":
        reads = [o for o in reads if o["late"]]
    elif status:
        reads = [o for o in reads if o["status"] == status]
    else:
        reads = [o for o in reads if o["status"] != "cancelada" or o["late"]]

    if date_from:
        reads = [o for o in reads if o["reference_date"] >= date_from]
    if date_to:
        reads = [o for o in reads if o["reference_date"] <= date_to]
    return reads


@router.post("/api/occurrences", status_code=201)
def create_occurrence(payload: OccurrenceCreate, db: Session = Depends(get_db)):
    activity = db.get(Activity, payload.activity_id)
    if activity is None:
        raise HTTPException(status_code=404, detail="Atividade não encontrada")
    reference = payload.reference_date.isoformat()
    exists = db.execute(
        select(OperationalOccurrence).where(
            OperationalOccurrence.activity_id == payload.activity_id,
            OperationalOccurrence.reference_date == reference,
        )
    ).scalars().first()
    if exists is not None:
        raise HTTPException(
            status_code=409,
            detail="Já existe ocorrência para esta atividade nesta data",
        )
    timestamp = now()
    occ = OperationalOccurrence(
        id=new_id(),
        activity_id=payload.activity_id,
        reference_date=reference,
        due_date=payload.due_date.isoformat(),
        responsible=payload.responsible or activity.owner,
        status="prevista",
        notes=payload.notes,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(occ)
    db.commit()
    db.refresh(occ)
    return occurrence_read(occ)


@router.get("/api/occurrences/{occurrence_id}")
def get_occurrence(occurrence_id: str, db: Session = Depends(get_db)):
    return occurrence_read(_get_occurrence(db, occurrence_id))


@router.put("/api/occurrences/{occurrence_id}")
def update_occurrence(
    occurrence_id: str, payload: OccurrenceUpdate, db: Session = Depends(get_db)
):
    occ = _get_occurrence(db, occurrence_id)
    if occ.status == "concluida":
        raise HTTPException(
            status_code=409,
            detail=(
                "Ocorrência concluída faz parte do histórico e não é reaberta. "
                "Gere uma nova ocorrência para a próxima execução."
            ),
        )
    fields = payload.model_fields_set
    if "due_date" in fields and payload.due_date is not None:
        occ.due_date = payload.due_date.isoformat()
    if "responsible" in fields:
        occ.responsible = payload.responsible
    if "status" in fields and payload.status is not None:
        if payload.status == "concluida":
            return complete_occurrence(
                db, occ, result=payload.result, evidence=payload.evidence,
                notes=payload.notes,
            )
        occ.status = payload.status
    if "result" in fields:
        occ.result = payload.result
    if "evidence" in fields:
        occ.evidence = payload.evidence
    if "notes" in fields:
        occ.notes = payload.notes
    occ.updated_at = now()
    db.commit()
    db.refresh(occ)
    return occurrence_read(occ)


@router.post("/api/occurrences/{occurrence_id}/complete")
def complete(
    occurrence_id: str,
    payload: OccurrenceComplete,
    db: Session = Depends(get_db),
):
    occ = _get_occurrence(db, occurrence_id)
    if occ.status == "concluida":
        raise HTTPException(
            status_code=409,
            detail="Ocorrência já concluída — o histórico é preservado.",
        )
    complete_occurrence(
        db,
        occ,
        result=payload.result,
        evidence=payload.evidence,
        notes=payload.notes,
        executed_at=payload.executed_at,
        checklist_items=(
            [i.model_dump() for i in payload.checklist_items]
            if payload.checklist_items is not None
            else None
        ),
    )
    db.commit()
    db.refresh(occ)
    return occurrence_read(occ)


@router.post("/api/occurrences/batch-action")
def batch_occurrence_action(
    payload: OccurrenceBatchAction, db: Session = Depends(get_db)
):
    """Ação em lote sobre ocorrências (manutenção da agenda/histórico).

    concluir preserva o histórico e gera a próxima ocorrência de cada rotina;
    excluir nunca remove ocorrências concluídas (vão para ``skipped``) —
    cancelar é a saída segura para pendentes.
    """
    updated = 0
    deleted = 0
    skipped: List[str] = []
    missing: List[str] = []
    timestamp = now()
    for occ_id in payload.ids:
        occ = db.get(OperationalOccurrence, occ_id)
        if occ is None:
            missing.append(occ_id)
            continue
        if payload.action == "excluir":
            if occ.status == "concluida":
                skipped.append(occ_id)
                continue
            db.delete(occ)
            db.flush()
            deleted += 1
        elif payload.action == "concluir":
            if occ.status in ("concluida", "cancelada"):
                skipped.append(occ_id)
                continue
            complete_occurrence(db, occ)
            updated += 1
        elif payload.action == "cancelar":
            if occ.status in ("concluida", "cancelada"):
                skipped.append(occ_id)
                continue
            occ.status = "cancelada"
            occ.updated_at = timestamp
            updated += 1
        elif payload.action == "iniciar":
            if occ.status != "prevista":
                skipped.append(occ_id)
                continue
            occ.status = "em_execucao"
            occ.updated_at = timestamp
            updated += 1
    db.commit()
    return {
        "action": payload.action,
        "updated": updated,
        "deleted": deleted,
        "skipped": skipped,
        "missing": missing,
    }


@router.delete("/api/occurrences/{occurrence_id}", status_code=204)
def delete_occurrence(occurrence_id: str, db: Session = Depends(get_db)):
    """Remoção manual (com confirmação na UI). Registro concluído não deveria
    ser removido — a UI bloqueia; aqui tratamos como exceção consciente."""
    occ = _get_occurrence(db, occurrence_id)
    db.delete(occ)
    db.commit()
