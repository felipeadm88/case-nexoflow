"""Serialização das respostas JSON do módulo de Gestão Estratégica."""

from typing import List, Optional

from app.strategy.models import (
    ActionPlan,
    ActionPlanItem,
    InitiativeSwotLink,
    ObjectiveLink,
    ObjectiveProcessLink,
    PorterForce,
    StrategicInitiative,
    StrategicObjective,
    StrategicScenario,
    StrategicTheme,
    StrategyIndicator,
    StrategyIndicatorResult,
    StrategyProfile,
    SwotCrossing,
    SwotItem,
)


def profile_read(profile: Optional[StrategyProfile]) -> dict:
    if profile is None:
        return {
            "mission": None, "vision": None, "values": None,
            "competitive_advantage": None, "scope": None, "ambition": None,
            "updated_at": None,
        }
    return {
        "mission": profile.mission,
        "vision": profile.vision,
        "values": profile.values,
        "competitive_advantage": profile.competitive_advantage,
        "scope": profile.scope,
        "ambition": profile.ambition,
        "updated_at": profile.updated_at,
    }


def scenario_read(s: StrategicScenario) -> dict:
    return {
        "id": s.id, "name": s.name, "scenario_type": s.scenario_type,
        "description": s.description, "trends": s.trends,
        "uncertainties": s.uncertainties, "assumptions": s.assumptions,
        "impact": s.impact, "probability": s.probability,
        "implications": s.implications,
        "created_at": s.created_at, "updated_at": s.updated_at,
    }


def porter_read(f: PorterForce) -> dict:
    return {
        "id": f.id, "force_key": f.force_key, "name": f.name,
        "intensity": f.intensity, "score": f.score,
        "description": f.description, "evidence": f.evidence,
        "implications": f.implications,
        "created_at": f.created_at, "updated_at": f.updated_at,
    }


def swot_item_read(i: SwotItem) -> dict:
    return {
        "id": i.id, "quadrant": i.quadrant, "title": i.title,
        "description": i.description, "source": i.source, "weight": i.weight,
        "scenario_id": i.scenario_id,
        "created_at": i.created_at, "updated_at": i.updated_at,
    }


def crossing_read(c: SwotCrossing) -> dict:
    return {
        "id": c.id, "strategy_type": c.strategy_type,
        "item_a_id": c.item_a_id, "item_b_id": c.item_b_id,
        "assessment": c.assessment,
        "created_at": c.created_at, "updated_at": c.updated_at,
    }


def theme_read(t: StrategicTheme) -> dict:
    return {
        "id": t.id, "name": t.name, "description": t.description,
        "order_index": t.order_index,
        "created_at": t.created_at, "updated_at": t.updated_at,
    }


def objective_read(o: StrategicObjective) -> dict:
    return {
        "id": o.id, "code": o.code, "title": o.title,
        "description": o.description, "perspective": o.perspective,
        "theme_id": o.theme_id, "horizon": o.horizon, "owner": o.owner,
        "status": o.status,
        "created_at": o.created_at, "updated_at": o.updated_at,
    }


def objective_link_read(l: ObjectiveLink) -> dict:
    return {
        "id": l.id, "from_objective_id": l.from_objective_id,
        "to_objective_id": l.to_objective_id, "note": l.note,
        "created_at": l.created_at,
    }


def objective_process_link_read(l: ObjectiveProcessLink) -> dict:
    return {
        "id": l.id, "objective_id": l.objective_id,
        "process_id": l.process_id, "note": l.note, "created_at": l.created_at,
    }


def initiative_read(i: StrategicInitiative) -> dict:
    return {
        "id": i.id, "code": i.code, "title": i.title,
        "description": i.description, "origin": i.origin,
        "crossing_id": i.crossing_id, "objective_id": i.objective_id,
        "impact": i.impact, "effort": i.effort, "owner": i.owner,
        "start_date": i.start_date, "due_date": i.due_date,
        "status": i.status, "expected_result": i.expected_result,
        "progress": i.progress,
        "swot_item_ids": [l.swot_item_id for l in i.swot_links],
        "created_at": i.created_at, "updated_at": i.updated_at,
    }


def plan_item_read(i: ActionPlanItem) -> dict:
    return {
        "id": i.id, "action_plan_id": i.action_plan_id,
        "description": i.description, "responsible": i.responsible,
        "due_date": i.due_date, "status": i.status, "done_at": i.done_at,
        "notes": i.notes, "order_index": i.order_index,
        "created_at": i.created_at, "updated_at": i.updated_at,
    }


def plan_read(p: ActionPlan) -> dict:
    return {
        "id": p.id, "code": p.code, "title": p.title,
        "description": p.description, "objective_id": p.objective_id,
        "initiative_id": p.initiative_id, "owner": p.owner,
        "start_date": p.start_date, "due_date": p.due_date,
        "priority": p.priority, "status": p.status,
        "items": [plan_item_read(i) for i in sorted(
            p.items, key=lambda i: (i.order_index, i.created_at)
        )],
        "created_at": p.created_at, "updated_at": p.updated_at,
    }


def strategy_indicator_read(i: StrategyIndicator) -> dict:
    return {
        "id": i.id, "objective_id": i.objective_id, "name": i.name,
        "description": i.description, "formula": i.formula, "unit": i.unit,
        "polarity": i.polarity, "target_value": i.target_value,
        "baseline_value": i.baseline_value, "frequency": i.frequency,
        "owner": i.owner, "data_source": i.data_source, "status": i.status,
        "created_at": i.created_at, "updated_at": i.updated_at,
    }


def strategy_result_read(r: StrategyIndicatorResult) -> dict:
    return {
        "id": r.id, "indicator_id": r.indicator_id,
        "reference_date": r.reference_date,
        "reference_period": r.reference_period, "value": r.value,
        "notes": r.notes, "recorded_at": r.recorded_at,
        "created_at": r.created_at,
    }
