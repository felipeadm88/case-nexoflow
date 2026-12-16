"""Cadastro, hierarquia e fichas de processos."""

import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Project
from app.processes.models import (
    Activity,
    Checklist,
    ImprovementCycle,
    Indicator,
    OperationalOccurrence,
    Pop,
    ProcessDiagram,
    ProcessNode,
    ProjectProcessLink,
    Risk,
)
from app.processes.schemas import (
    BatchDelete,
    ProcessCreate,
    ProcessReorder,
    ProcessUpdate,
    ProjectLinkCreate,
)
from app.processes.serializers import process_read, project_link_read
from app.utils import new_id, now

router = APIRouter(tags=["processes"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _json_dumps(values: Optional[List[str]]) -> Optional[str]:
    if values is None:
        return None
    cleaned = [v.strip() for v in values if isinstance(v, str) and v.strip()]
    return json.dumps(cleaned, ensure_ascii=False)


def _get_node(db: Session, node_id: str) -> ProcessNode:
    node = db.get(ProcessNode, node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="Processo não encontrado")
    return node


def _counts(db: Session, node_id: str) -> dict:
    activity_ids = [
        a.id
        for a in db.execute(
            select(Activity).where(Activity.process_id == node_id)
        ).scalars().all()
    ]
    occurrences = 0
    if activity_ids:
        occurrences = len(
            db.execute(
                select(OperationalOccurrence).where(
                    OperationalOccurrence.activity_id.in_(activity_ids)
                )
            ).scalars().all()
        )
    return {
        "children": len(
            db.execute(
                select(ProcessNode).where(ProcessNode.parent_id == node_id)
            ).scalars().all()
        ),
        "activities": len(activity_ids),
        "occurrences": occurrences,
        "diagrams": len(
            db.execute(
                select(ProcessDiagram).where(ProcessDiagram.process_id == node_id)
            ).scalars().all()
        ),
        "indicators": len(
            db.execute(
                select(Indicator).where(Indicator.process_id == node_id)
            ).scalars().all()
        ),
        "cycles": len(
            db.execute(
                select(ImprovementCycle).where(
                    ImprovementCycle.process_id == node_id
                )
            ).scalars().all()
        ),
        "pops": len(
            db.execute(
                select(Pop).where(Pop.process_id == node_id)
            ).scalars().all()
        ),
        "checklists": len(
            db.execute(
                select(Checklist).where(Checklist.process_id == node_id)
            ).scalars().all()
        ),
        "risks": len(
            db.execute(
                select(Risk).where(Risk.process_id == node_id)
            ).scalars().all()
        ),
    }


@router.get("/api/processes")
def list_processes(
    db: Session = Depends(get_db),
    q: Optional[str] = None,
    node_type: Optional[str] = None,
    process_class: Optional[str] = None,
    status: Optional[str] = None,
    parent_id: Optional[str] = None,
    include_archived: bool = False,
):
    query = select(ProcessNode)
    if not include_archived:
        query = query.where(ProcessNode.archived_at.is_(None))
    if node_type:
        query = query.where(ProcessNode.node_type == node_type)
    if process_class:
        query = query.where(ProcessNode.process_class == process_class)
    if status:
        query = query.where(ProcessNode.status == status)
    if parent_id is not None:
        query = query.where(ProcessNode.parent_id == (parent_id or None))
    nodes = db.execute(
        query.order_by(
            ProcessNode.parent_id,
            ProcessNode.order_index,
            ProcessNode.code,
            ProcessNode.name,
        )
    ).scalars().all()
    if q:
        term = q.strip().lower()
        nodes = [
            n
            for n in nodes
            if term in (n.name or "").lower()
            or term in (n.code or "").lower()
            or term in (n.description or "").lower()
        ]
    return [{**process_read(n), "counts": _counts(db, n.id)} for n in nodes]


@router.get("/api/processes/tree")
def process_tree(db: Session = Depends(get_db), include_archived: bool = False):
    query = select(ProcessNode)
    if not include_archived:
        query = query.where(ProcessNode.archived_at.is_(None))
    nodes = db.execute(
        query.order_by(
            ProcessNode.parent_id,
            ProcessNode.order_index,
            ProcessNode.code,
            ProcessNode.name,
        )
    ).scalars().all()
    activities = db.execute(
        select(Activity).order_by(Activity.order_index, Activity.name)
    ).scalars().all()

    by_parent: dict = {}
    for node in nodes:
        by_parent.setdefault(node.parent_id, []).append(node)

    acts_by_process: dict = {}
    for activity in activities:
        acts_by_process.setdefault(activity.process_id, []).append(activity)

    def serialize(node: ProcessNode) -> dict:
        data = process_read(node)
        data["children"] = [serialize(child) for child in by_parent.get(node.id, [])]
        data["activities"] = [
            {
                "id": a.id,
                "name": a.name,
                "frequency": a.frequency,
                "status": a.status,
                "order_index": a.order_index,
                "task_count": len(a.tasks),
            }
            for a in acts_by_process.get(node.id, [])
        ]
        return data

    return [serialize(node) for node in by_parent.get(None, [])]


@router.post("/api/processes/reorder")
def reorder_processes(payload: ProcessReorder, db: Session = Depends(get_db)):
    if payload.parent_id and db.get(ProcessNode, payload.parent_id) is None:
        raise HTTPException(status_code=404, detail="Processo superior não encontrado")

    siblings = db.execute(
        select(ProcessNode)
        .where(
            ProcessNode.parent_id == payload.parent_id,
            ProcessNode.archived_at.is_(None),
        )
        .order_by(
            ProcessNode.order_index,
            ProcessNode.code,
            ProcessNode.name,
        )
    ).scalars().all()
    sibling_ids = {node.id for node in siblings}
    requested_ids = payload.ordered_ids
    if len(requested_ids) != len(set(requested_ids)) or set(requested_ids) != sibling_ids:
        raise HTTPException(
            status_code=422,
            detail="A ordem deve incluir cada processo ativo deste nível exatamente uma vez",
        )

    by_id = {node.id: node for node in siblings}
    timestamp = now()
    for index, node_id in enumerate(requested_ids):
        by_id[node_id].order_index = index
        by_id[node_id].updated_at = timestamp
    db.commit()
    return {
        "parent_id": payload.parent_id,
        "ordered_ids": requested_ids,
        "updated": len(requested_ids),
    }


def _descendant_ids(db: Session, root_ids: List[str]) -> set:
    """Todos os nós sob as raízes pedidas (incluindo as próprias raízes)."""
    if not root_ids:
        return set()
    parent_map = {
        row_id: parent_id
        for row_id, parent_id in db.execute(
            select(ProcessNode.id, ProcessNode.parent_id)
        ).all()
    }
    children: dict = {}
    for node_id, parent_id in parent_map.items():
        children.setdefault(parent_id, []).append(node_id)
    found: set = set()
    stack = list(root_ids)
    while stack:
        current = stack.pop()
        if current in found:
            continue
        found.add(current)
        stack.extend(children.get(current, []))
    return found


def _root_ids(db: Session, requested_ids: List[str]) -> List[str]:
    """Raízes da seleção: ancestre já selecionado dispensa os descendentes."""
    requested = set(requested_ids)
    parent_map = {
        row_id: parent_id
        for row_id, parent_id in db.execute(
            select(ProcessNode.id, ProcessNode.parent_id)
        ).all()
    }
    roots: List[str] = []
    for node_id in requested_ids:
        if node_id not in parent_map:
            continue
        cursor = parent_map.get(node_id)
        covered = False
        while cursor:
            if cursor in requested:
                covered = True
                break
            cursor = parent_map.get(cursor)
        if not covered:
            roots.append(node_id)
    return roots


@router.post("/api/processes/batch-archive")
def batch_archive_processes(payload: BatchDelete, db: Session = Depends(get_db)):
    """Arquiva vários processos de uma vez (histórico preservado)."""
    timestamp = now()
    archived = 0
    missing: List[str] = []
    for node_id in payload.ids:
        node = db.get(ProcessNode, node_id)
        if node is None:
            missing.append(node_id)
            continue
        if node.archived_at is None:
            node.archived_at = timestamp
            node.status = "inativo"
            node.updated_at = timestamp
            archived += 1
    db.commit()
    return {"archived": archived, "missing": missing}


@router.post("/api/processes/batch-delete")
def batch_delete_processes(payload: BatchDelete, db: Session = Depends(get_db)):
    """Exclusão em lote com a mesma proteção do DELETE individual.

    Sem ``cascade=true``, retorna 409 se qualquer nó selecionado tiver
    registros relacionados (inclusive filhos). Com ``cascade=true`` (após
    confirmação explícita na UI), apaga as raízes selecionadas — filhos e
    registros dependentes são removidos pelas FKs em cascata do banco.
    """
    existing = [
        node_id
        for node_id in payload.ids
        if db.get(ProcessNode, node_id) is not None
    ]
    missing = [node_id for node_id in payload.ids if node_id not in set(existing)]
    if not existing:
        return {"deleted": 0, "roots_deleted": 0, "missing": missing, "cascade": bool(payload.cascade)}

    if not payload.cascade:
        blocking: dict = {}
        for node_id in existing:
            for key, value in _counts(db, node_id).items():
                if value > 0:
                    blocking[key] = blocking.get(key, 0) + value
        if blocking:
            raise HTTPException(
                status_code=409,
                detail=(
                    "A seleção possui registros relacionados ("
                    + ", ".join(f"{k}={v}" for k, v in sorted(blocking.items()))
                    + "). Confirme a exclusão em cascata para tratá-los."
                ),
            )

    roots = _root_ids(db, existing)
    affected = _descendant_ids(db, roots)
    for node_id in roots:
        node = db.get(ProcessNode, node_id)
        if node is not None:
            db.delete(node)
            db.flush()
    db.commit()
    return {
        "deleted": len(affected),
        "roots_deleted": len(roots),
        "missing": missing,
        "cascade": bool(payload.cascade),
    }


@router.post("/api/processes", status_code=201)
def create_process(payload: ProcessCreate, db: Session = Depends(get_db)):
    if payload.parent_id and db.get(ProcessNode, payload.parent_id) is None:
        raise HTTPException(status_code=404, detail="Processo superior não encontrado")
    timestamp = now()
    last_sibling = db.execute(
        select(ProcessNode)
        .where(ProcessNode.parent_id == (payload.parent_id or None))
        .order_by(ProcessNode.order_index.desc())
        .limit(1)
    ).scalars().first()
    node = ProcessNode(
        id=new_id(),
        code=payload.code,
        name=payload.name,
        node_type=payload.node_type,
        parent_id=payload.parent_id or None,
        order_index=(last_sibling.order_index + 1) if last_sibling else 0,
        process_class=payload.process_class,
        description=payload.description,
        objective=payload.objective,
        purpose=payload.purpose,
        customer=payload.customer,
        needs_met=payload.needs_met,
        scope=payload.scope,
        boundaries=payload.boundaries,
        inputs_json=_json_dumps(payload.inputs),
        outputs_json=_json_dumps(payload.outputs),
        suppliers=payload.suppliers,
        internal_customers=payload.internal_customers,
        owner=payload.owner,
        participants=payload.participants,
        systems=payload.systems,
        tools=payload.tools,
        resources=payload.resources,
        monitoring_frequency=payload.monitoring_frequency,
        status=payload.status,
        created_at=timestamp,
        updated_at=timestamp,
    )
    db.add(node)
    db.commit()
    db.refresh(node)
    return {**process_read(node), "counts": _counts(db, node.id)}


@router.get("/api/processes/{node_id}")
def get_process(node_id: str, db: Session = Depends(get_db)):
    node = _get_node(db, node_id)
    data = {**process_read(node), "counts": _counts(db, node.id)}
    data["parent"] = (
        process_read(db.get(ProcessNode, node.parent_id)) if node.parent_id else None
    )
    data["children"] = [
        process_read(c)
        for c in db.execute(
            select(ProcessNode)
            .where(ProcessNode.parent_id == node_id)
            .order_by(
                ProcessNode.order_index,
                ProcessNode.code,
                ProcessNode.name,
            )
        ).scalars().all()
    ]
    data["project_links"] = [
        project_link_read(l)
        for l in db.execute(
            select(ProjectProcessLink).where(
                ProjectProcessLink.process_id == node_id
            )
        ).scalars().all()
    ]
    return data


@router.put("/api/processes/{node_id}")
def update_process(
    node_id: str, payload: ProcessUpdate, db: Session = Depends(get_db)
):
    node = _get_node(db, node_id)
    fields = payload.model_fields_set

    if "name" in fields and payload.name is not None:
        node.name = payload.name
    for field in (
        "code",
        "process_class",
        "description",
        "objective",
        "purpose",
        "customer",
        "needs_met",
        "scope",
        "boundaries",
        "suppliers",
        "internal_customers",
        "owner",
        "participants",
        "systems",
        "tools",
        "resources",
        "monitoring_frequency",
    ):
        if field in fields:
            setattr(node, field, getattr(payload, field))
    if "node_type" in fields and payload.node_type is not None:
        node.node_type = payload.node_type
    if "status" in fields and payload.status is not None:
        node.status = payload.status
    if "inputs" in fields and payload.inputs is not None:
        node.inputs_json = _json_dumps(payload.inputs)
    if "outputs" in fields and payload.outputs is not None:
        node.outputs_json = _json_dumps(payload.outputs)
    if "parent_id" in fields:
        parent_id = payload.parent_id or None
        if parent_id == node.id:
            raise HTTPException(
                status_code=422, detail="Processo não pode ser superior a si mesmo"
            )
        if parent_id:
            parent = db.get(ProcessNode, parent_id)
            if parent is None:
                raise HTTPException(
                    status_code=404, detail="Processo superior não encontrado"
                )
            # impede ciclos na hierarquia
            cursor = parent
            while cursor is not None:
                if cursor.id == node.id:
                    raise HTTPException(
                        status_code=422,
                        detail="Ciclo detectado na hierarquia de processos",
                    )
                cursor = (
                    db.get(ProcessNode, cursor.parent_id)
                    if cursor.parent_id
                    else None
                )
        if parent_id != node.parent_id:
            last_sibling = db.execute(
                select(ProcessNode)
                .where(
                    ProcessNode.parent_id == parent_id,
                    ProcessNode.id != node.id,
                )
                .order_by(ProcessNode.order_index.desc())
                .limit(1)
            ).scalars().first()
            node.order_index = (last_sibling.order_index + 1) if last_sibling else 0
        node.parent_id = parent_id

    node.updated_at = now()
    db.commit()
    db.refresh(node)
    return {**process_read(node), "counts": _counts(db, node.id)}


@router.post("/api/processes/{node_id}/archive")
def archive_process(node_id: str, db: Session = Depends(get_db)):
    node = _get_node(db, node_id)
    node.archived_at = now()
    node.status = "inativo"
    node.updated_at = now()
    db.commit()
    return {**process_read(node), "counts": _counts(db, node.id)}


@router.post("/api/processes/{node_id}/unarchive")
def unarchive_process(node_id: str, db: Session = Depends(get_db)):
    node = _get_node(db, node_id)
    node.archived_at = None
    node.updated_at = now()
    db.commit()
    return {**process_read(node), "counts": _counts(db, node.id)}


@router.delete("/api/processes/{node_id}")
def delete_process(
    node_id: str, cascade: bool = Query(False), db: Session = Depends(get_db)
):
    """Exclusão protegida: registros relacionados exigem confirmação explícita.

    Sem ``cascade=true`` retorna 409 descrevendo o que será afetado. Com
    ``cascade=true`` (confirmação do usuário) o sistema trata os registros
    relacionados de forma consistente via exclusão em cascata.
    """
    node = _get_node(db, node_id)
    counts = _counts(db, node_id)
    blocking = {k: v for k, v in counts.items() if v > 0}
    if blocking and not cascade:
        raise HTTPException(
            status_code=409,
            detail=(
                "Processo possui registros relacionados: "
                + ", ".join(f"{k}={v}" for k, v in blocking.items())
                + ". Confirme a exclusão em cascata para tratá-los."
            ),
        )
    db.delete(node)
    db.commit()
    return {"deleted": node_id, "cascade": bool(cascade)}


# --------------------------------------------------- vínculos projeto x processo


@router.get("/api/project-links")
def list_project_links(
    db: Session = Depends(get_db),
    project_id: Optional[str] = None,
    process_id: Optional[str] = None,
):
    query = select(ProjectProcessLink)
    if project_id:
        query = query.where(ProjectProcessLink.project_id == project_id)
    if process_id:
        query = query.where(ProjectProcessLink.process_id == process_id)
    links = db.execute(query).scalars().all()
    return [project_link_read(l) for l in links]


@router.post("/api/processes/{node_id}/project-links", status_code=201)
def create_project_link(
    node_id: str, payload: ProjectLinkCreate, db: Session = Depends(get_db)
):
    _get_node(db, node_id)
    if db.get(Project, payload.project_id) is None:
        raise HTTPException(status_code=404, detail="Projeto não encontrado")
    exists = db.execute(
        select(ProjectProcessLink).where(
            ProjectProcessLink.project_id == payload.project_id,
            ProjectProcessLink.process_id == node_id,
        )
    ).scalars().first()
    if exists is not None:
        raise HTTPException(
            status_code=409, detail="Vínculo entre projeto e processo já existe"
        )
    link = ProjectProcessLink(
        id=new_id(),
        project_id=payload.project_id,
        process_id=node_id,
        note=payload.note,
        created_at=now(),
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return project_link_read(link)


@router.delete("/api/project-links/{link_id}", status_code=204)
def delete_project_link(link_id: str, db: Session = Depends(get_db)):
    link = db.get(ProjectProcessLink, link_id)
    if link is None:
        raise HTTPException(status_code=404, detail="Vínculo não encontrado")
    db.delete(link)
    db.commit()
