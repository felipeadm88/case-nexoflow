"""Serialização das respostas JSON do módulo de Processos e Operações."""

import json
from datetime import date, datetime
from typing import List, Optional

from app.processes.models import (
    Activity,
    ActivityTask,
    Checklist,
    ChecklistExecution,
    CycleAction,
    CycleLog,
    ImprovementCycle,
    Indicator,
    IndicatorResult,
    OperationalOccurrence,
    Pop,
    ProcessDiagram,
    ProcessNode,
    ProjectProcessLink,
    Risk,
)


def _json_list(raw: Optional[str]) -> List:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return []
    return data if isinstance(data, list) else []


def _today() -> date:
    return date.today()


def parse_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    try:
        return datetime.strptime(value[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def occurrence_late(occ: OperationalOccurrence, today: Optional[date] = None) -> bool:
    """Atraso é derivado: prazo vencido e não concluída/cancelada.

    O status persistido nunca é reescrito por esse cálculo — o histórico
    preserva o que de fato aconteceu.
    """
    if occ.status in ("concluida", "cancelada"):
        return False
    due = parse_date(occ.due_date)
    if due is None:
        return False
    return due < (today or _today())


def process_read(node: ProcessNode) -> dict:
    return {
        "id": node.id,
        "code": node.code,
        "name": node.name,
        "node_type": node.node_type,
        "parent_id": node.parent_id,
        "order_index": node.order_index,
        "process_class": node.process_class,
        "description": node.description,
        "objective": node.objective,
        "purpose": node.purpose,
        "customer": node.customer,
        "needs_met": node.needs_met,
        "scope": node.scope,
        "boundaries": node.boundaries,
        "inputs": _json_list(node.inputs_json),
        "outputs": _json_list(node.outputs_json),
        "suppliers": node.suppliers,
        "internal_customers": node.internal_customers,
        "owner": node.owner,
        "participants": node.participants,
        "systems": node.systems,
        "tools": node.tools,
        "resources": node.resources,
        "monitoring_frequency": node.monitoring_frequency,
        "status": node.status,
        "archived_at": node.archived_at,
        "created_at": node.created_at,
        "updated_at": node.updated_at,
        "last_review_at": node.last_review_at,
    }


def activity_task_read(task: ActivityTask) -> dict:
    return {
        "id": task.id,
        "activity_id": task.activity_id,
        "name": task.name,
        "description": task.description,
        "order_index": task.order_index,
        "created_at": task.created_at,
    }


def occurrence_read(occ: OperationalOccurrence) -> dict:
    return {
        "id": occ.id,
        "activity_id": occ.activity_id,
        "reference_date": occ.reference_date,
        "due_date": occ.due_date,
        "responsible": occ.responsible,
        "status": occ.status,
        "executed_at": occ.executed_at,
        "result": occ.result,
        "evidence": occ.evidence,
        "notes": occ.notes,
        "checklist_result": _json_list(occ.checklist_result_json),
        "created_at": occ.created_at,
        "updated_at": occ.updated_at,
        "late": occurrence_late(occ),
    }


def activity_read(activity: Activity) -> dict:
    return {
        "id": activity.id,
        "process_id": activity.process_id,
        "code": activity.code,
        "name": activity.name,
        "description": activity.description,
        "owner": activity.owner,
        "executors": activity.executors,
        "order_index": activity.order_index,
        "frequency": activity.frequency,
        "custom_interval_days": activity.custom_interval_days,
        "start_date": activity.start_date,
        "end_date": activity.end_date,
        "due_offset_days": activity.due_offset_days,
        "estimated_duration": activity.estimated_duration,
        "resources": activity.resources,
        "instructions": activity.instructions,
        "checklist": _json_list(activity.checklist_json),
        "completion_criteria": activity.completion_criteria,
        "evidence_required": activity.evidence_required,
        "status": activity.status,
        "created_at": activity.created_at,
        "updated_at": activity.updated_at,
        "tasks": [activity_task_read(t) for t in sorted(
            activity.tasks, key=lambda t: (t.order_index, t.created_at)
        )],
    }


def diagram_read(diagram: ProcessDiagram) -> dict:
    return {
        "id": diagram.id,
        "process_id": diagram.process_id,
        "name": diagram.name,
        "bpmn_xml": diagram.bpmn_xml,
        "created_at": diagram.created_at,
        "updated_at": diagram.updated_at,
    }


def indicator_result_read(result: IndicatorResult) -> dict:
    return {
        "id": result.id,
        "indicator_id": result.indicator_id,
        "reference_date": result.reference_date,
        "reference_period": result.reference_period,
        "value": result.value,
        "notes": result.notes,
        "recorded_at": result.recorded_at,
        "created_at": result.created_at,
    }


def indicator_read(indicator: Indicator) -> dict:
    return {
        "id": indicator.id,
        "process_id": indicator.process_id,
        "name": indicator.name,
        "description": indicator.description,
        "objective": indicator.objective,
        "formula": indicator.formula,
        "unit": indicator.unit,
        "polarity": indicator.polarity,
        "target_value": indicator.target_value,
        "frequency": indicator.frequency,
        "owner": indicator.owner,
        "data_source": indicator.data_source,
        "status": indicator.status,
        "created_at": indicator.created_at,
        "updated_at": indicator.updated_at,
    }


def cycle_action_read(action: CycleAction) -> dict:
    return {
        "id": action.id,
        "cycle_id": action.cycle_id,
        "phase": action.phase,
        "description": action.description,
        "responsible": action.responsible,
        "due_date": action.due_date,
        "status": action.status,
        "done_at": action.done_at,
        "evidence": action.evidence,
        "notes": action.notes,
        "created_at": action.created_at,
        "updated_at": action.updated_at,
    }


def cycle_log_read(log: CycleLog) -> dict:
    return {
        "id": log.id,
        "cycle_id": log.cycle_id,
        "description": log.description,
        "author": log.author,
        "created_at": log.created_at,
    }


def cycle_read(cycle: ImprovementCycle) -> dict:
    return {
        "id": cycle.id,
        "process_id": cycle.process_id,
        "cycle_type": cycle.cycle_type,
        "title": cycle.title,
        "problem": cycle.problem,
        "opportunity": cycle.opportunity,
        "current_situation": cycle.current_situation,
        "causes": cycle.causes,
        "goal_text": cycle.goal_text,
        "indicator_ids": _json_list(cycle.indicator_ids_json),
        "plan_notes": cycle.plan_notes,
        "do_notes": cycle.do_notes,
        "check_notes": cycle.check_notes,
        "check_conclusion": cycle.check_conclusion,
        "act_notes": cycle.act_notes,
        "standard_description": cycle.standard_description,
        "quality_criteria": cycle.quality_criteria,
        "responsible": cycle.responsible,
        "status": cycle.status,
        "opened_at": cycle.opened_at,
        "due_date": cycle.due_date,
        "closed_at": cycle.closed_at,
        "final_result": cycle.final_result,
        "created_at": cycle.created_at,
        "updated_at": cycle.updated_at,
        "actions": [cycle_action_read(a) for a in sorted(
            cycle.actions, key=lambda a: (a.phase, a.created_at)
        )],
    }


def pop_read(pop: Pop) -> dict:
    return {
        "id": pop.id,
        "code": pop.code,
        "title": pop.title,
        "process_id": pop.process_id,
        "objective": pop.objective,
        "scope": pop.scope,
        "owner": pop.owner,
        "materials": pop.materials,
        "steps": _json_list(pop.steps_json),
        "execution_criteria": pop.execution_criteria,
        "quality_criteria": pop.quality_criteria,
        "records": pop.records,
        "elaboration_date": pop.elaboration_date,
        "review_date": pop.review_date,
        "version": pop.version,
        "approval_status": pop.approval_status,
        "created_at": pop.created_at,
        "updated_at": pop.updated_at,
    }


def checklist_read(checklist: Checklist) -> dict:
    return {
        "id": checklist.id,
        "name": checklist.name,
        "process_id": checklist.process_id,
        "activity_id": checklist.activity_id,
        "items": _json_list(checklist.items_json),
        "owner": checklist.owner,
        "created_at": checklist.created_at,
        "updated_at": checklist.updated_at,
    }


def checklist_execution_read(execution: ChecklistExecution) -> dict:
    return {
        "id": execution.id,
        "checklist_id": execution.checklist_id,
        "occurrence_id": execution.occurrence_id,
        "activity_id": execution.activity_id,
        "items": _json_list(execution.items_json),
        "verified_by": execution.verified_by,
        "completed_at": execution.completed_at,
        "notes": execution.notes,
        "evidence": execution.evidence,
        "created_at": execution.created_at,
    }


def risk_read(risk: Risk) -> dict:
    return {
        "id": risk.id,
        "process_id": risk.process_id,
        "activity_id": risk.activity_id,
        "indicator_id": risk.indicator_id,
        "cycle_id": risk.cycle_id,
        "title": risk.title,
        "risk_type": risk.risk_type,
        "description": risk.description,
        "cause": risk.cause,
        "impact": risk.impact,
        "probability": risk.probability,
        "severity": risk.severity,
        "detected_at": risk.detected_at,
        "responsible": risk.responsible,
        "corrective_action": risk.corrective_action,
        "preventive_action": risk.preventive_action,
        "due_date": risk.due_date,
        "status": risk.status,
        "resolution_notes": risk.resolution_notes,
        "resolved_at": risk.resolved_at,
        "evidence": risk.evidence,
        "created_at": risk.created_at,
        "updated_at": risk.updated_at,
    }


def project_link_read(link: ProjectProcessLink) -> dict:
    return {
        "id": link.id,
        "project_id": link.project_id,
        "process_id": link.process_id,
        "note": link.note,
        "created_at": link.created_at,
    }
