"""Serviços do módulo de Processos e Operações.

Dois núcleos:

1. ``generate_occurrences`` — motor de recorrências. Cada execução é uma
   ocorrência NOVA (tabela ``operational_occurrences`` com unicidade por
   ``activity_id + reference_date``). Concluir uma ocorrência nunca a reabre
   nem reutiliza: o histórico é preservado e a próxima ocorrência é gerada
   como um registro próprio.

2. ``dashboard_payload`` / ``indicator_payload`` — cálculos agregados SEMPRE
   a partir dos registros reais (nada de valores fictícios).
"""

import json
from calendar import monthrange
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.processes.models import (
    Activity,
    ImprovementCycle,
    Indicator,
    IndicatorResult,
    OperationalOccurrence,
    ProcessDiagram,
    ProcessNode,
    Risk,
)
from app.processes.serializers import parse_date
from app.utils import new_id, now
from app.workspaces import DEFAULT_WORKSPACE_ID

HORIZON_DAYS_DEFAULT = 62

FREQUENCY_LABELS = {
    "diaria": "Diária",
    "semanal": "Semanal",
    "quinzenal": "Quinzenal",
    "mensal": "Mensal",
    "bimestral": "Bimestral",
    "trimestral": "Trimestral",
    "semestral": "Semestral",
    "anual": "Anual",
    "custom": "Personalizada",
}

_MONTH_STEP = {
    "mensal": 1,
    "bimestral": 2,
    "trimestral": 3,
    "semestral": 6,
    "anual": 12,
}

_DAY_STEP = {
    "diaria": 1,
    "semanal": 7,
    "quinzenal": 14,
}


def add_months(base: date, months: int) -> date:
    total = base.month - 1 + months
    year = base.year + total // 12
    month = total % 12 + 1
    day = min(base.day, monthrange(year, month)[1])
    return date(year, month, day)


def next_reference(current: date, frequency: str,
                   custom_interval_days: Optional[int] = None) -> date:
    if frequency in _DAY_STEP:
        return current + timedelta(days=_DAY_STEP[frequency])
    if frequency in _MONTH_STEP:
        return add_months(current, _MONTH_STEP[frequency])
    if frequency == "custom":
        return current + timedelta(days=custom_interval_days or 1)
    raise ValueError(f"Frequência inválida: {frequency}")


def occurrence_due(activity: Activity, reference: date) -> date:
    return reference + timedelta(days=activity.due_offset_days or 0)


def generate_occurrences(
    db: Session,
    activity: Activity,
    horizon_days: int = HORIZON_DAYS_DEFAULT,
    up_to: Optional[date] = None,
) -> List[OperationalOccurrence]:
    """Gera ocorrências futuras que ainda não existem (idempotente).

    Regras:
    - nunca altera nem apaga ocorrências existentes (histórico é imutável);
    - ``reference_date`` é único por atividade — duplicidade é impossível;
    - a geração parte da última referência já gerada (ou de ``start_date``),
      cobrindo janelas em que o sistema ficou parado (ocorrências vencidas
      aparecem como atrasadas — nunca são reabertas);
    - respeita ``end_date`` opcional e a mudança de frequência.
    """
    if activity.status != "ativa":
        return []

    today = date.today()
    limit = up_to or (today + timedelta(days=horizon_days))
    end = parse_date(activity.end_date)
    if end is not None and end < limit:
        limit = end

    start = parse_date(activity.start_date) or today
    if limit < start:
        return []

    existing = db.execute(
        select(OperationalOccurrence.reference_date).where(
            OperationalOccurrence.activity_id == activity.id
        )
    ).scalars().all()
    existing_set = set(existing)

    if existing_set:
        last = max(existing_set)
        cursor = parse_date(last) or start
    else:
        cursor = start
        # primeira ocorrência é sempre a data inicial, mesmo retroativa
        if start not in existing_set and start <= limit:
            db.add(_build_occurrence(activity, start))
            existing_set.add(start.isoformat())

    created: List[OperationalOccurrence] = []
    guard = 0
    while cursor <= limit and guard < 4000:
        guard += 1
        try:
            cursor = next_reference(
                cursor, activity.frequency, activity.custom_interval_days
            )
        except ValueError:
            break
        if cursor > limit:
            break
        key = cursor.isoformat()
        if key in existing_set:
            continue
        occ = _build_occurrence(activity, cursor)
        db.add(occ)
        created.append(occ)
        existing_set.add(key)

    if created:
        db.flush()
    return created


def _build_occurrence(activity: Activity, reference: date) -> OperationalOccurrence:
    timestamp = now()
    return OperationalOccurrence(
        id=new_id(),
        activity_id=activity.id,
        reference_date=reference.isoformat(),
        due_date=occurrence_due(activity, reference).isoformat(),
        responsible=activity.owner,
        status="prevista",
        created_at=timestamp,
        updated_at=timestamp,
    )


def ensure_occurrences(
    db: Session, horizon_days: int = HORIZON_DAYS_DEFAULT
) -> int:
    """Ponterlagem: garante ocorrências em dia para todas as atividades ativas.

    Executada nas leituras de operação e no startup. Somente ADICIONA
    registros que faltam; nada é reescrito.
    """
    activities = db.execute(
        select(Activity).where(Activity.status == "ativa")
    ).scalars().all()
    total = 0
    for activity in activities:
        total += len(generate_occurrences(db, activity, horizon_days))
    if total:
        db.commit()
    return total


def complete_occurrence(
    db: Session,
    occurrence: OperationalOccurrence,
    result: Optional[str] = None,
    evidence: Optional[str] = None,
    notes: Optional[str] = None,
    executed_at: Optional[str] = None,
    checklist_items: Optional[List[dict]] = None,
) -> OperationalOccurrence:
    """Conclui a ocorrência (preservando-a) e gera a próxima da recorrência."""
    occurrence.status = "concluida"
    occurrence.executed_at = executed_at or now()
    occurrence.result = result
    occurrence.evidence = evidence
    occurrence.notes = notes
    if checklist_items is not None:
        occurrence.checklist_result_json = json.dumps(
            checklist_items, ensure_ascii=False
        )
    occurrence.updated_at = now()
    db.flush()
    activity = db.get(Activity, occurrence.activity_id)
    if activity is not None:
        generate_occurrences(db, activity)
    return occurrence


# --------------------------------------------------------------- schema


def ensure_schema(workspace_id: str = DEFAULT_WORKSPACE_ID) -> None:
    """Migrações aditivas por workspace (sem tocar nas tabelas de projetos)."""
    from sqlalchemy import inspect, text

    from app.database import get_workspace_engine

    workspace_engine = get_workspace_engine(workspace_id)
    inspector = inspect(workspace_engine)
    tables = set(inspector.get_table_names())
    if "process_nodes" in tables:
        process_columns = {
            col["name"] for col in inspector.get_columns("process_nodes")
        }
        if "order_index" not in process_columns:
            with workspace_engine.begin() as conn:
                conn.execute(
                    text(
                        "ALTER TABLE process_nodes "
                        "ADD COLUMN order_index INTEGER NOT NULL DEFAULT 0"
                    )
                )

    if "operational_occurrences" not in tables:
        return
    occurrence_columns = {
        col["name"] for col in inspector.get_columns("operational_occurrences")
    }
    if "checklist_result_json" not in occurrence_columns:
        with workspace_engine.begin() as conn:
            conn.execute(
                text(
                    "ALTER TABLE operational_occurrences "
                    "ADD COLUMN checklist_result_json TEXT"
                )
            )


# ------------------------------------------------------------- indicadores


def parse_target(raw: Optional[str]) -> Optional[float]:
    if raw is None:
        return None
    cleaned = (
        raw.strip()
        .replace("R$", "")
        .replace("%", "")
        .replace(" ", "")
        .replace(",", ".")
    )
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_value(raw: Optional[str]) -> Optional[float]:
    return parse_target(raw)


def performance_status(
    polarity: str, value: Optional[float], target: Optional[float]
) -> str:
    """Sem meta ou sem resultado não há julgamento — nunca inventar."""
    if value is None or target is None:
        return "sem_dados"
    if polarity == "menor_melhor":
        if value <= target:
            return "na_meta"
        if value <= target * 1.1:
            return "atencao"
        return "fora_da_meta"
    if value >= target:
        return "na_meta"
    if value >= target * 0.9:
        return "atencao"
    return "fora_da_meta"


def indicator_payload(db: Session, indicator: Indicator) -> dict:
    from app.processes.serializers import indicator_read, indicator_result_read

    data = indicator_read(indicator)
    results = db.execute(
        select(IndicatorResult)
        .where(IndicatorResult.indicator_id == indicator.id)
        .order_by(IndicatorResult.reference_date, IndicatorResult.recorded_at)
    ).scalars().all()
    series = [indicator_result_read(r) for r in results]
    latest = series[-1] if series else None
    latest_value = parse_value(latest["value"]) if latest else None
    target = parse_target(indicator.target_value)
    data.update(
        {
            "results": series,
            "latest": latest,
            "latest_value": latest_value,
            "target_numeric": target,
            "performance": performance_status(
                indicator.polarity, latest_value, target
            ),
        }
    )
    return data


# --------------------------------------------------------------- dashboard


def _count(db: Session, model, *where) -> int:
    query = select(model)
    for clause in where:
        query = query.where(clause)
    return len(db.execute(query).scalars().all())


ALERT_DAYS = 2


def my_activities_payload(
    db: Session,
    responsible: Optional[str] = None,
    view: Optional[str] = None,
    process_id: Optional[str] = None,
    alert_days: int = ALERT_DAYS,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> dict:
    """Visão de produtividade por responsável: o que fazer agora.

    Tudo derivado de registros reais (ocorrências + atividades + processos):
    - ``late``: prazo vencido e não concluída/cancelada (derivado, nunca
      reescrito no status persistido);
    - ``in_alert``: aberta, não atrasada e com prazo vencendo em até
      ``alert_days`` dias;
    - ``on_time``: aberta, fora das duas anteriores.

    Os três buckets são mutuamente exclusivos e somam ``summary.total``.
    """
    from app.processes.serializers import occurrence_read

    ensure_occurrences(db)
    today = date.today()
    alert_limit = today + timedelta(days=alert_days)

    activities = {
        a.id: a for a in db.execute(select(Activity)).scalars().all()
    }
    processes = {
        p.id: p for p in db.execute(select(ProcessNode)).scalars().all()
    }
    occurrences = db.execute(
        select(OperationalOccurrence).order_by(
            OperationalOccurrence.due_date,
            OperationalOccurrence.reference_date,
        )
    ).scalars().all()

    items: List[Dict] = []
    for occ in occurrences:
        activity = activities.get(occ.activity_id)
        if activity is None:
            continue
        process = processes.get(activity.process_id)
        read = occurrence_read(occ)
        due = parse_date(occ.due_date)
        is_open = occ.status in ("prevista", "em_execucao")
        late = bool(read["late"])
        in_alert = bool(
            is_open and not late and due is not None and due <= alert_limit
        )
        on_time = bool(is_open and not late and not in_alert)
        effective_responsible = (
            occ.responsible or activity.owner or ""
        ).strip()
        items.append(
            {
                "id": occ.id,
                "activity_id": activity.id,
                "activity_name": activity.name,
                "activity_code": activity.code,
                "frequency": activity.frequency,
                "process_id": activity.process_id,
                "process_name": process.name if process else None,
                "process_code": process.code if process else None,
                "responsible": effective_responsible,
                "reference_date": occ.reference_date,
                "due_date": occ.due_date,
                "status": occ.status,
                "executed_at": occ.executed_at,
                "result": occ.result,
                "late": late,
                "in_alert": in_alert,
                "on_time": on_time,
                "open": is_open,
            }
        )

    all_responsibles = sorted(
        {i["responsible"] for i in items if i["responsible"]},
        key=str.lower,
    )

    # Filtro de período (mês atual por padrão na tela): vale para KPIs,
    # "por processo" e lista — sem ele, rotinas diárias viram lista infinita.
    if date_from:
        items = [i for i in items if (i["reference_date"] or "") >= date_from]
    if date_to:
        items = [i for i in items if (i["reference_date"] or "") <= date_to]

    if responsible and responsible.strip().lower() not in ("", "todos"):
        wanted = responsible.strip().lower()
        items = [
            i for i in items if i["responsible"].strip().lower() == wanted
        ]

    process_options: Dict[str, Dict] = {}
    for i in items:
        if i["process_id"] and i["process_id"] not in process_options:
            process_options[i["process_id"]] = {
                "process_id": i["process_id"],
                "process_name": i["process_name"],
                "process_code": i["process_code"],
            }

    # “Por processo” é painel de navegação: sempre mostra todos os processos
    # (com contagens próprias), mesmo com filtro de processo ativo — assim o
    # usuário troca de processo com um clique.
    open_all = [i for i in items if i["open"]]
    by_process: Dict[str, Dict] = {}
    for item in open_all:
        key = item["process_id"] or "sem-processo"
        entry = by_process.setdefault(
            key,
            {
                "process_id": item["process_id"],
                "process_name": item["process_name"],
                "process_code": item["process_code"],
                "total": 0,
                "on_time": 0,
                "in_alert": 0,
                "late": 0,
            },
        )
        entry["total"] += 1
        if item["on_time"]:
            entry["on_time"] += 1
        if item["in_alert"]:
            entry["in_alert"] += 1
        if item["late"]:
            entry["late"] += 1

    if process_id:
        items = [i for i in items if i["process_id"] == process_id]

    open_items = [i for i in items if i["open"]]
    summary = {
        "total": len(open_items),
        "on_time": len([i for i in open_items if i["on_time"]]),
        "in_alert": len([i for i in open_items if i["in_alert"]]),
        "late": len([i for i in open_items if i["late"]]),
        "completed": len([i for i in items if i["status"] == "concluida"]),
        "cancelled": len([i for i in items if i["status"] == "cancelada"]),
    }

    def bucket_rank(item: Dict) -> tuple:
        return (
            0 if item["late"] else 1 if item["in_alert"] else 2,
            item["due_date"] or "",
        )

    selected_view = (view or "todas").strip().lower()
    if selected_view == "concluidas":
        visible = [i for i in items if i["status"] == "concluida"]
        visible.sort(key=lambda i: i["executed_at"] or "", reverse=True)
    else:
        view_filters = {
            "todas": lambda i: i["open"],
            "caixa": lambda i: i["status"] == "prevista",
            "execucao": lambda i: i["status"] == "em_execucao",
            "prazo": lambda i: i["open"] and i["on_time"],
            "alerta": lambda i: i["open"] and i["in_alert"],
            "atraso": lambda i: i["open"] and i["late"],
        }
        keep = view_filters.get(selected_view, view_filters["todas"])
        visible = [i for i in items if keep(i)]
        visible.sort(key=bucket_rank)

    return {
        "responsible": responsible or None,
        "view": selected_view,
        "process_id": process_id or None,
        "date_from": date_from or None,
        "date_to": date_to or None,
        "alert_days": alert_days,
        "summary": summary,
        "by_process": sorted(
            by_process.values(),
            key=lambda e: (-e["late"], -e["in_alert"], e["process_name"] or ""),
        ),
        "processes": sorted(
            process_options.values(),
            key=lambda e: e["process_name"] or "",
        ),
        "items": visible,
        "responsibles": all_responsibles,
    }


def dashboard_payload(db: Session) -> dict:
    """Todos os números vêm de registros reais — zero dados ilustrativos."""
    from app.processes.serializers import (
        cycle_read,
        occurrence_read,
        process_read,
        risk_read,
    )

    today = date.today()
    nodes = db.execute(select(ProcessNode)).scalars().all()
    active = [n for n in nodes if n.status == "ativo" and not n.archived_at]
    implant = [n for n in nodes if n.status == "implantacao" and not n.archived_at]

    occurrences = db.execute(select(OperationalOccurrence)).scalars().all()
    occ_reads = [occurrence_read(o) for o in occurrences]
    late = [o for o in occ_reads if o["late"]]
    pending = [o for o in occ_reads if o["status"] == "prevista"]
    running = [o for o in occ_reads if o["status"] == "em_execucao"]
    done = [o for o in occ_reads if o["status"] == "concluida"]
    cancelled = [o for o in occ_reads if o["status"] == "cancelada"]

    due = [
        o
        for o in occ_reads
        if o["status"] == "concluida"
        or (o["status"] != "cancelada" and parse_date(o["due_date"]) < today)
    ]
    on_time = [
        o
        for o in done
        if parse_date(o["executed_at"]) is not None
        and parse_date(o["due_date"]) is not None
        and parse_date(o["executed_at"]) <= parse_date(o["due_date"])
    ]
    conformity = round(len(on_time) / len(due) * 100) if due else None

    cycles = db.execute(select(ImprovementCycle)).scalars().all()
    cycles_active = [c for c in cycles if c.status != "encerrado"]
    cycles_done = [c for c in cycles if c.status == "encerrado"]

    risks = db.execute(select(Risk)).scalars().all()
    risks_open = [r for r in risks if r.status in ("aberta", "em_tratamento")]

    indicators = db.execute(select(Indicator)).scalars().all()
    off_target = []
    for indicator in indicators:
        payload = indicator_payload(db, indicator)
        if payload["performance"] in ("fora_da_meta", "atencao"):
            off_target.append(payload)

    activities = db.execute(select(Activity)).scalars().all()
    upcoming = sorted(
        [o for o in occ_reads if o["status"] in ("prevista", "em_execucao")],
        key=lambda o: o["due_date"],
    )[:8]

    class_buckets: Dict[str, List[ProcessNode]] = {
        "gestao": [],
        "principal": [],
        "apoio": [],
    }
    for node in nodes:
        if node.archived_at:
            continue
        if node.node_type in ("processo", "subprocesso") and node.process_class:
            class_buckets.setdefault(node.process_class, []).append(node)

    return {
        "kpis": {
            "processes_active": len(active),
            "processes_implantacao": len(implant),
            "activities_planned": len(pending) + len(running),
            "activities_late": len(late),
            "conformity": conformity,
            "cycles_active": len(cycles_active),
        },
        "process_map": {
            key: [
                {
                    **process_read(n),
                    "activity_count": _count(
                        db, Activity, Activity.process_id == n.id
                    ),
                    "indicator_count": _count(
                        db, Indicator, Indicator.process_id == n.id
                    ),
                }
                for n in sorted(items, key=lambda n: (n.code or "", n.name))
            ]
            for key, items in class_buckets.items()
        },
        "cycles_summary": {
            "pdca_active": len(
                [c for c in cycles_active if c.cycle_type == "pdca"]
            ),
            "sdca_active": len(
                [c for c in cycles_active if c.cycle_type == "sdca"]
            ),
            "concluded": len(cycles_done),
            "open_risks": len(risks_open),
            "recent": [
                cycle_read(c)
                for c in sorted(
                    cycles_active, key=lambda c: c.updated_at, reverse=True
                )[:5]
            ],
        },
        "operational": {
            "pending": len(pending),
            "running": len(running),
            "late": len(late),
            "done": len(done),
            "cancelled": len(cancelled),
            "upcoming": upcoming,
        },
        "indicators_off_target": off_target,
        "risks": {
            "open": len(risks_open),
            "by_severity": {
                level: len([r for r in risks_open if r.severity == level])
                for level in ("baixa", "media", "alta", "critica")
            },
            "recent": [
                risk_read(r)
                for r in sorted(
                    risks_open, key=lambda r: r.detected_at, reverse=True
                )[:5]
            ],
        },
    }


def indicators_payload(db: Session, process_id: Optional[str] = None) -> List[dict]:
    query = select(Indicator).order_by(Indicator.name)
    if process_id:
        query = query.where(Indicator.process_id == process_id)
    indicators = db.execute(query).scalars().all()
    return [indicator_payload(db, ind) for ind in indicators]
