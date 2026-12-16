"""Diagramas BPMN 2.0 dos processos (XML persistido)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.processes.models import ProcessDiagram, ProcessNode
from app.processes.schemas import BatchDelete, DiagramCreate, DiagramUpdate
from app.processes.serializers import diagram_read
from app.utils import new_id, now

router = APIRouter(tags=["diagrams"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/api/diagrams")
def list_diagrams(
    db: Session = Depends(get_db), process_id: Optional[str] = None
):
    query = select(ProcessDiagram).order_by(ProcessDiagram.updated_at.desc())
    if process_id:
        query = query.where(ProcessDiagram.process_id == process_id)
    diagrams = db.execute(query).scalars().all()
    return [
        {**diagram_read(d), "bpmn_xml": None}  # listagem sem o XML (peso)
        for d in diagrams
    ]


@router.post("/api/diagrams", status_code=201)
def create_diagram(payload: DiagramCreate, db: Session = Depends(get_db)):
    if db.get(ProcessNode, payload.process_id) is None:
        raise HTTPException(status_code=404, detail="Processo não encontrado")
    timestamp = now()
    diagram = ProcessDiagram(
        id=new_id(),
        process_id=payload.process_id,
        name=payload.name,
        bpmn_xml=payload.bpmn_xml,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(diagram)
    db.commit()
    db.refresh(diagram)
    return diagram_read(diagram)


@router.get("/api/diagrams/{diagram_id}")
def get_diagram(diagram_id: str, db: Session = Depends(get_db)):
    diagram = db.get(ProcessDiagram, diagram_id)
    if diagram is None:
        raise HTTPException(status_code=404, detail="Diagrama não encontrado")
    return diagram_read(diagram)


@router.put("/api/diagrams/{diagram_id}")
def update_diagram(
    diagram_id: str, payload: DiagramUpdate, db: Session = Depends(get_db)
):
    diagram = db.get(ProcessDiagram, diagram_id)
    if diagram is None:
        raise HTTPException(status_code=404, detail="Diagrama não encontrado")
    fields = payload.model_fields_set
    if "name" in fields and payload.name is not None:
        diagram.name = payload.name
    if "bpmn_xml" in fields and payload.bpmn_xml is not None:
        diagram.bpmn_xml = payload.bpmn_xml
    diagram.updated_at = now()
    db.commit()
    db.refresh(diagram)
    return diagram_read(diagram)


@router.post("/api/diagrams/batch-delete")
def batch_delete_diagrams(payload: BatchDelete, db: Session = Depends(get_db)):
    deleted = 0
    missing: List[str] = []
    for item_id in payload.ids:
        item = db.get(ProcessDiagram, item_id)
        if item is None:
            missing.append(item_id)
            continue
        db.delete(item)
        db.flush()
        deleted += 1
    db.commit()
    return {"deleted": deleted, "missing": missing}


@router.delete("/api/diagrams/{diagram_id}", status_code=204)
def delete_diagram(diagram_id: str, db: Session = Depends(get_db)):
    diagram = db.get(ProcessDiagram, diagram_id)
    if diagram is None:
        raise HTTPException(status_code=404, detail="Diagrama não encontrado")
    db.delete(diagram)
    db.commit()
