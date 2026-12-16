"""Serviços do módulo de Gestão Estratégica.

Cálculos derivados (prioridade de iniciativas, progresso de planos,
classificação do cruzamento SWOT, desempenho de indicadores e dashboard
executivo) — sempre a partir dos registros reais.
"""

from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.processes.services import parse_target, performance_status
from app.strategy.models import (
    ActionPlan,
    ActionPlanItem,
    PorterForce,
    StrategicInitiative,
    StrategicObjective,
    StrategicScenario,
    SwotCrossing,
    SwotItem,
    StrategyIndicator,
    StrategyIndicatorResult,
)
from app.strategy.serializers import (
    strategy_indicator_read,
    strategy_result_read,
)

# tipo de estratégia por par de quadrantes do cruzamento SWOT
CROSSING_TYPES = {
    ("forca", "oportunidade"): "ofensiva",
    ("oportunidade", "forca"): "ofensiva",
    ("forca", "ameaca"): "retencao",
    ("ameaca", "forca"): "retencao",
    ("fraqueza", "oportunidade"): "superacao",
    ("oportunidade", "fraqueza"): "superacao",
    ("fraqueza", "ameaca"): "defensiva",
    ("ameaca", "fraqueza"): "defensiva",
}

CROSSING_LABELS = {
    "ofensiva": "Estratégia ofensiva (força × oportunidade)",
    "retencao": "Estratégia de retenção (força × ameaça)",
    "superacao": "Estratégia de superação (fraqueza × oportunidade)",
    "defensiva": "Estratégia defensiva (fraqueza × ameaça)",
}

PERSPECTIVE_LABELS = {
    "financeira": "Financeira",
    "clientes": "Clientes",
    "processos": "Processos internos",
    "aprendizado": "Aprendizado e crescimento",
}


def crossing_type_for(item_a: SwotItem, item_b: SwotItem) -> Optional[str]:
    return CROSSING_TYPES.get((item_a.quadrant, item_b.quadrant))


def initiative_priority(impact: int, effort: int) -> dict:
    """Priorização derivada de impacto × esforço (escala 1–5)."""
    score = impact * 20 - effort * 5
    if score >= 60:
        label = "alta"
    elif score >= 30:
        label = "media"
    else:
        label = "baixa"
    return {"score": score, "priority": label}


def plan_progress(plan: ActionPlan) -> dict:
    items: List[ActionPlanItem] = list(plan.items)
    if not items:
        return {"total": 0, "done": 0, "progress": 0}
    done = len([i for i in items if i.status == "concluida"])
    return {
        "total": len(items),
        "done": done,
        "progress": round(done / len(items) * 100),
    }


def strategy_indicator_payload(db: Session, indicator: StrategyIndicator) -> dict:
    data = strategy_indicator_read(indicator)
    results = db.execute(
        select(StrategyIndicatorResult)
        .where(StrategyIndicatorResult.indicator_id == indicator.id)
        .order_by(
            StrategyIndicatorResult.reference_date,
            StrategyIndicatorResult.recorded_at,
        )
    ).scalars().all()
    series = [strategy_result_read(r) for r in results]
    latest = series[-1] if series else None
    latest_value = parse_target(latest["value"]) if latest else None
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


def dashboard_payload(db: Session) -> dict:
    """Dashboard executivo — todos os números vêm de registros reais."""
    objectives = db.execute(select(StrategicObjective)).scalars().all()
    initiatives = db.execute(select(StrategicInitiative)).scalars().all()
    plans = db.execute(select(ActionPlan)).scalars().all()
    indicators = db.execute(select(StrategyIndicator)).scalars().all()
    swot = db.execute(select(SwotItem)).scalars().all()
    crossings = db.execute(select(SwotCrossing)).scalars().all()
    scenarios = db.execute(select(StrategicScenario)).scalars().all()
    porter = db.execute(select(PorterForce)).scalars().all()

    def count(list_, **conds):
        total = 0
        for item in list_:
            if all(getattr(item, k) == v for k, v in conds.items()):
                total += 1
        return total

    off_target = []
    on_target = 0
    for indicator in indicators:
        payload = strategy_indicator_payload(db, indicator)
        if payload["performance"] in ("fora_da_meta", "atencao"):
            off_target.append(payload)
        elif payload["performance"] == "na_meta":
            on_target += 1

    plan_stats = {"total": len(plans), "progress_sum": 0}
    for plan in plans:
        plan_stats["progress_sum"] += plan_progress(plan)["progress"]

    return {
        "kpis": {
            "objectives_active": count(objectives, status="ativo"),
            "initiatives_active": len(
                [i for i in initiatives if i.status in ("planejada", "em_andamento")]
            ),
            "plans_open": len(
                [p for p in plans if p.status in ("planejado", "em_andamento")]
            ),
            "indicators_on_target": on_target,
            "indicators_off_target": len(off_target),
            "swot_items": len(swot),
            "scenarios": len(scenarios),
            "crossings": len(crossings),
        },
        "bsc": {
            perspective: {
                "label": PERSPECTIVE_LABELS[perspective],
                "objectives": [
                    {
                        "id": o.id,
                        "code": o.code,
                        "title": o.title,
                        "owner": o.owner,
                        "status": o.status,
                        "indicator_count": count(
                            indicators, objective_id=o.id
                        ),
                    }
                    for o in objectives if o.perspective == perspective
                ],
            }
            for perspective in PERSPECTIVE_LABELS
        },
        "swot": {
            quadrant: len([i for i in swot if i.quadrant == quadrant])
            for quadrant in ("forca", "fraqueza", "oportunidade", "ameaca")
        },
        "porter": [
            {
                "force_key": f.force_key, "name": f.name,
                "intensity": f.intensity, "score": f.score,
            }
            for f in porter
        ],
        "initiatives": {
            "by_status": {
                status: count(initiatives, status=status)
                for status in (
                    "planejada", "em_andamento", "concluida", "suspensa",
                    "cancelada",
                )
            },
            "avg_progress": (
                round(sum(i.progress for i in initiatives) / len(initiatives))
                if initiatives else 0
            ),
        },
        "plans": {
            "by_status": {
                status: count(plans, status=status)
                for status in (
                    "planejado", "em_andamento", "concluido", "atrasado",
                    "cancelado",
                )
            },
            "avg_progress": (
                round(plan_stats["progress_sum"] / len(plans)) if plans else 0
            ),
        },
        "indicators_off_target": off_target,
    }
