"""Schemas Pydantic do módulo de Gestão por Processos e Operações.

Mesmo estilo do módulo de projetos: validação de textos vazios, enums como
str-Enum e datas no padrão ``YYYY-MM-DD``.
"""

from datetime import date
from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


NodeType = Literal["categoria", "grupo", "processo", "subprocesso"]
ProcessClass = Literal["gestao", "principal", "apoio"]
ProcessStatus = Literal["ativo", "inativo", "implantacao"]
ActivityStatus = Literal["ativa", "inativa"]
OccurrenceStatus = Literal["prevista", "em_execucao", "concluida", "cancelada"]
Frequency = Literal[
    "diaria",
    "semanal",
    "quinzenal",
    "mensal",
    "bimestral",
    "trimestral",
    "semestral",
    "anual",
    "custom",
]
CycleType = Literal["pdca", "sdca"]
CyclePhase = Literal["planejamento", "execucao", "verificacao", "agir", "encerrado"]
ActionPhase = Literal["plan", "do", "check", "act"]
ActionStatus = Literal["pendente", "em_andamento", "concluida", "cancelada"]
Polarity = Literal["maior_melhor", "menor_melhor"]
ApprovalStatus = Literal["rascunho", "em_revisao", "aprovado", "obsoleto"]
RiskType = Literal["risco", "falha_operacional", "nao_conformidade", "ocorrencia"]
RiskStatus = Literal["aberta", "em_tratamento", "resolvida", "cancelada"]
Level = Literal["baixa", "media", "alta", "critica"]


def _clean_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = value.strip()
    return value or None


def _require_text(value: str, label: str) -> str:
    cleaned = _clean_text(value)
    if not cleaned:
        raise ValueError(f"{label} não pode ser vazio")
    return cleaned


# ---------------------------------------------------------------- processos


class ProcessCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=30)
    node_type: NodeType = "processo"
    parent_id: Optional[str] = None
    process_class: Optional[ProcessClass] = None
    description: Optional[str] = None
    objective: Optional[str] = None
    purpose: Optional[str] = None
    customer: Optional[str] = Field(None, max_length=200)
    needs_met: Optional[str] = None
    scope: Optional[str] = None
    boundaries: Optional[str] = None
    inputs: Optional[List[str]] = None
    outputs: Optional[List[str]] = None
    suppliers: Optional[str] = None
    internal_customers: Optional[str] = None
    owner: Optional[str] = Field(None, max_length=100)
    participants: Optional[str] = None
    systems: Optional[str] = None
    tools: Optional[str] = None
    resources: Optional[str] = None
    monitoring_frequency: Optional[str] = Field(None, max_length=50)
    status: ProcessStatus = "ativo"

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        return _require_text(value, "Nome do processo")

    @field_validator(
        "code", "customer", "owner", "monitoring_frequency", mode="after"
    )
    @classmethod
    def _clean_short(cls, value):
        return _clean_text(value)

    @field_validator(
        "description",
        "objective",
        "purpose",
        "needs_met",
        "scope",
        "boundaries",
        "suppliers",
        "internal_customers",
        "participants",
        "systems",
        "tools",
        "resources",
        mode="after",
    )
    @classmethod
    def _clean_long(cls, value):
        return _clean_text(value)


class ProcessUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=30)
    node_type: Optional[NodeType] = None
    parent_id: Optional[str] = None
    process_class: Optional[ProcessClass] = None
    description: Optional[str] = None
    objective: Optional[str] = None
    purpose: Optional[str] = None
    customer: Optional[str] = Field(None, max_length=200)
    needs_met: Optional[str] = None
    scope: Optional[str] = None
    boundaries: Optional[str] = None
    inputs: Optional[List[str]] = None
    outputs: Optional[List[str]] = None
    suppliers: Optional[str] = None
    internal_customers: Optional[str] = None
    owner: Optional[str] = Field(None, max_length=100)
    participants: Optional[str] = None
    systems: Optional[str] = None
    tools: Optional[str] = None
    resources: Optional[str] = None
    monitoring_frequency: Optional[str] = Field(None, max_length=50)
    status: Optional[ProcessStatus] = None

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Nome do processo")

    @field_validator(
        "code", "customer", "owner", "monitoring_frequency", mode="after"
    )
    @classmethod
    def _clean_short(cls, value):
        return _clean_text(value)

    @field_validator(
        "description",
        "objective",
        "purpose",
        "needs_met",
        "scope",
        "boundaries",
        "suppliers",
        "internal_customers",
        "participants",
        "systems",
        "tools",
        "resources",
        mode="after",
    )
    @classmethod
    def _clean_long(cls, value):
        return _clean_text(value)


class ProcessReorder(BaseModel):
    parent_id: Optional[str] = None
    ordered_ids: List[str] = Field(min_length=1)


# --------------------------------------------------------------- atividades


class ChecklistItemResult(BaseModel):
    label: str
    required: bool = False
    checked: bool = False
    note: Optional[str] = None


class ActivityTaskIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        return _require_text(value, "Nome da tarefa operacional")

    @field_validator("description", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class ChecklistItemIn(BaseModel):
    label: str = Field(min_length=1, max_length=200)
    required: bool = True

    @field_validator("label", mode="after")
    @classmethod
    def _label_ok(cls, value):
        return _require_text(value, "Item do checklist")


class ActivityCreate(BaseModel):
    process_id: str
    name: str = Field(min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=30)
    description: Optional[str] = None
    owner: Optional[str] = Field(None, max_length=100)
    executors: Optional[str] = None
    order_index: int = 0
    frequency: Frequency = "semanal"
    custom_interval_days: Optional[int] = Field(None, ge=1, le=365)
    start_date: date
    end_date: Optional[date] = None
    due_offset_days: int = Field(0, ge=0, le=365)
    estimated_duration: Optional[str] = Field(None, max_length=50)
    resources: Optional[str] = None
    instructions: Optional[str] = None
    checklist: Optional[List[ChecklistItemIn]] = None
    completion_criteria: Optional[str] = None
    evidence_required: Optional[str] = None
    tasks: Optional[List[ActivityTaskIn]] = None
    status: ActivityStatus = "ativa"

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        return _require_text(value, "Nome da atividade")

    @field_validator(
        "code",
        "owner",
        "estimated_duration",
        "description",
        "executors",
        "resources",
        "instructions",
        "completion_criteria",
        "evidence_required",
        mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class ActivityUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=30)
    description: Optional[str] = None
    owner: Optional[str] = Field(None, max_length=100)
    executors: Optional[str] = None
    order_index: Optional[int] = None
    frequency: Optional[Frequency] = None
    custom_interval_days: Optional[int] = Field(None, ge=1, le=365)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    due_offset_days: Optional[int] = Field(None, ge=0, le=365)
    estimated_duration: Optional[str] = Field(None, max_length=50)
    resources: Optional[str] = None
    instructions: Optional[str] = None
    checklist: Optional[List[ChecklistItemIn]] = None
    completion_criteria: Optional[str] = None
    evidence_required: Optional[str] = None
    tasks: Optional[List[ActivityTaskIn]] = None
    status: Optional[ActivityStatus] = None

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Nome da atividade")

    @field_validator(
        "code",
        "owner",
        "estimated_duration",
        "description",
        "executors",
        "resources",
        "instructions",
        "completion_criteria",
        "evidence_required",
        mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


# ------------------------------------------------------------- ocorrências


class OccurrenceCreate(BaseModel):
    activity_id: str
    reference_date: date
    due_date: date
    responsible: Optional[str] = Field(None, max_length=100)
    notes: Optional[str] = None


class OccurrenceUpdate(BaseModel):
    due_date: Optional[date] = None
    responsible: Optional[str] = Field(None, max_length=100)
    status: Optional[OccurrenceStatus] = None
    result: Optional[str] = None
    evidence: Optional[str] = None
    notes: Optional[str] = None

    @field_validator("responsible", "result", "evidence", "notes", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class OccurrenceComplete(BaseModel):
    result: Optional[str] = None
    evidence: Optional[str] = None
    notes: Optional[str] = None
    executed_at: Optional[str] = None
    checklist_items: Optional[List[ChecklistItemResult]] = None

    @field_validator("result", "evidence", "notes", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


# --------------------------------------------------------------- diagramas


class DiagramCreate(BaseModel):
    process_id: str
    name: str = Field(min_length=1, max_length=200)
    bpmn_xml: str = Field(min_length=1)

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        return _require_text(value, "Nome do diagrama")

    @field_validator("bpmn_xml", mode="after")
    @classmethod
    def _xml_ok(cls, value):
        return _require_text(value, "XML do diagrama")


class DiagramUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    bpmn_xml: Optional[str] = Field(None, min_length=1)

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Nome do diagrama")


# ------------------------------------------------------------- indicadores


class IndicatorCreate(BaseModel):
    process_id: Optional[str] = None
    name: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    objective: Optional[str] = None
    formula: Optional[str] = None
    unit: Optional[str] = Field(None, max_length=50)
    polarity: Polarity = "maior_melhor"
    target_value: Optional[str] = Field(None, max_length=30)
    frequency: Frequency = "mensal"
    owner: Optional[str] = Field(None, max_length=100)
    data_source: Optional[str] = None
    status: Literal["ativo", "inativo"] = "ativo"

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        return _require_text(value, "Nome do indicador")

    @field_validator(
        "description",
        "objective",
        "formula",
        "unit",
        "target_value",
        "owner",
        "data_source",
        mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class IndicatorUpdate(BaseModel):
    process_id: Optional[str] = None
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    objective: Optional[str] = None
    formula: Optional[str] = None
    unit: Optional[str] = Field(None, max_length=50)
    polarity: Optional[Polarity] = None
    target_value: Optional[str] = Field(None, max_length=30)
    frequency: Optional[Frequency] = None
    owner: Optional[str] = Field(None, max_length=100)
    data_source: Optional[str] = None
    status: Optional[Literal["ativo", "inativo"]] = None

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Nome do indicador")

    @field_validator(
        "description",
        "objective",
        "formula",
        "unit",
        "target_value",
        "owner",
        "data_source",
        mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class IndicatorResultCreate(BaseModel):
    reference_date: date
    value: str = Field(min_length=1, max_length=30)
    reference_period: Optional[str] = Field(None, max_length=20)
    notes: Optional[str] = None

    @field_validator("value", mode="after")
    @classmethod
    def _value_ok(cls, value):
        return _require_text(value, "Resultado do indicador")

    @field_validator("notes", "reference_period", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


# ------------------------------------------------------------------- ciclos


class CycleCreate(BaseModel):
    process_id: str
    cycle_type: CycleType = "pdca"
    title: str = Field(min_length=1, max_length=200)
    problem: Optional[str] = None
    opportunity: Optional[str] = None
    current_situation: Optional[str] = None
    causes: Optional[str] = None
    goal_text: Optional[str] = None
    indicator_ids: Optional[List[str]] = None
    plan_notes: Optional[str] = None
    standard_description: Optional[str] = None
    quality_criteria: Optional[str] = None
    responsible: Optional[str] = Field(None, max_length=100)
    due_date: Optional[date] = None

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        return _require_text(value, "Título do ciclo")

    @field_validator(
        "problem",
        "opportunity",
        "current_situation",
        "causes",
        "goal_text",
        "plan_notes",
        "standard_description",
        "quality_criteria",
        "responsible",
        mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class CycleUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    problem: Optional[str] = None
    opportunity: Optional[str] = None
    current_situation: Optional[str] = None
    causes: Optional[str] = None
    goal_text: Optional[str] = None
    indicator_ids: Optional[List[str]] = None
    plan_notes: Optional[str] = None
    do_notes: Optional[str] = None
    check_notes: Optional[str] = None
    check_conclusion: Optional[str] = None
    act_notes: Optional[str] = None
    standard_description: Optional[str] = None
    quality_criteria: Optional[str] = None
    responsible: Optional[str] = Field(None, max_length=100)
    status: Optional[CyclePhase] = None
    due_date: Optional[date] = None
    final_result: Optional[str] = None

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Título do ciclo")

    @field_validator(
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
        mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class CyclePhaseUpdate(BaseModel):
    status: CyclePhase
    note: Optional[str] = None

    @field_validator("note", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class CycleActionCreate(BaseModel):
    phase: ActionPhase = "plan"
    description: str = Field(min_length=1)
    responsible: Optional[str] = Field(None, max_length=100)
    due_date: Optional[date] = None
    notes: Optional[str] = None

    @field_validator("description", mode="after")
    @classmethod
    def _desc_ok(cls, value):
        return _require_text(value, "Descrição da ação")

    @field_validator("responsible", "notes", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class CycleActionUpdate(BaseModel):
    phase: Optional[ActionPhase] = None
    description: Optional[str] = Field(None, min_length=1)
    responsible: Optional[str] = Field(None, max_length=100)
    due_date: Optional[date] = None
    status: Optional[ActionStatus] = None
    evidence: Optional[str] = None
    notes: Optional[str] = None

    @field_validator("description", "responsible", "evidence", "notes", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


# ------------------------------------------------------ POPs e checklists


class PopCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=30)
    process_id: Optional[str] = None
    objective: Optional[str] = None
    scope: Optional[str] = None
    owner: Optional[str] = Field(None, max_length=100)
    materials: Optional[str] = None
    steps: Optional[List[str]] = None
    execution_criteria: Optional[str] = None
    quality_criteria: Optional[str] = None
    records: Optional[str] = None
    elaboration_date: Optional[date] = None
    review_date: Optional[date] = None
    version: str = Field("1.0", max_length=20)
    approval_status: ApprovalStatus = "rascunho"

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        return _require_text(value, "Título do POP")

    @field_validator(
        "code",
        "objective",
        "scope",
        "owner",
        "materials",
        "execution_criteria",
        "quality_criteria",
        "records",
        "version",
        mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class PopUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=30)
    process_id: Optional[str] = None
    objective: Optional[str] = None
    scope: Optional[str] = None
    owner: Optional[str] = Field(None, max_length=100)
    materials: Optional[str] = None
    steps: Optional[List[str]] = None
    execution_criteria: Optional[str] = None
    quality_criteria: Optional[str] = None
    records: Optional[str] = None
    elaboration_date: Optional[date] = None
    review_date: Optional[date] = None
    version: Optional[str] = Field(None, max_length=20)
    approval_status: Optional[ApprovalStatus] = None

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Título do POP")

    @field_validator(
        "code",
        "objective",
        "scope",
        "owner",
        "materials",
        "execution_criteria",
        "quality_criteria",
        "records",
        "version",
        mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class ChecklistCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    process_id: Optional[str] = None
    activity_id: Optional[str] = None
    items: Optional[List[ChecklistItemIn]] = None
    owner: Optional[str] = Field(None, max_length=100)

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        return _require_text(value, "Nome do checklist")

    @field_validator("owner", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class ChecklistUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    process_id: Optional[str] = None
    activity_id: Optional[str] = None
    items: Optional[List[ChecklistItemIn]] = None
    owner: Optional[str] = Field(None, max_length=100)

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Nome do checklist")

    @field_validator("owner", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class ChecklistExecutionCreate(BaseModel):
    checklist_id: str
    occurrence_id: Optional[str] = None
    activity_id: Optional[str] = None
    items: Optional[List[ChecklistItemResult]] = None
    verified_by: Optional[str] = Field(None, max_length=100)
    notes: Optional[str] = None
    evidence: Optional[str] = None

    @field_validator("verified_by", "notes", "evidence", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


# ------------------------------------------------------------------- riscos


class RiskCreate(BaseModel):
    process_id: str
    title: str = Field(min_length=1, max_length=200)
    risk_type: RiskType = "nao_conformidade"
    activity_id: Optional[str] = None
    indicator_id: Optional[str] = None
    cycle_id: Optional[str] = None
    description: Optional[str] = None
    cause: Optional[str] = None
    impact: Optional[str] = None
    probability: Optional[Level] = None
    severity: Optional[Level] = None
    responsible: Optional[str] = Field(None, max_length=100)
    corrective_action: Optional[str] = None
    preventive_action: Optional[str] = None
    due_date: Optional[date] = None
    evidence: Optional[str] = None

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        return _require_text(value, "Título da ocorrência")

    @field_validator(
        "description",
        "cause",
        "impact",
        "responsible",
        "corrective_action",
        "preventive_action",
        "evidence",
        mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class RiskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    risk_type: Optional[RiskType] = None
    activity_id: Optional[str] = None
    indicator_id: Optional[str] = None
    cycle_id: Optional[str] = None
    description: Optional[str] = None
    cause: Optional[str] = None
    impact: Optional[str] = None
    probability: Optional[Level] = None
    severity: Optional[Level] = None
    responsible: Optional[str] = Field(None, max_length=100)
    corrective_action: Optional[str] = None
    preventive_action: Optional[str] = None
    due_date: Optional[date] = None
    status: Optional[RiskStatus] = None
    resolution_notes: Optional[str] = None
    evidence: Optional[str] = None

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Título da ocorrência")

    @field_validator(
        "description",
        "cause",
        "impact",
        "responsible",
        "corrective_action",
        "preventive_action",
        "resolution_notes",
        "evidence",
        mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


# ------------------------------------------------------------- vínculos


class ProjectLinkCreate(BaseModel):
    project_id: str
    note: Optional[str] = None

    @field_validator("note", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


# --------------------------------------------------------- operações em lote


def _clean_ids(values: List[str]) -> List[str]:
    cleaned: List[str] = []
    seen = set()
    for raw in values or []:
        if not isinstance(raw, str):
            continue
        value = raw.strip()
        if value and value not in seen:
            seen.add(value)
            cleaned.append(value)
    if not cleaned:
        raise ValueError("Informe ao menos um item para a operação em lote")
    return cleaned


class BatchDelete(BaseModel):
    """Exclusão/arquivamento em lote (manutenção): ids deduplicados."""

    ids: List[str] = Field(min_length=1, max_length=1000)
    cascade: bool = False

    @field_validator("ids", mode="after")
    @classmethod
    def _ids_ok(cls, value):
        return _clean_ids(value)


class ActivityBatchStatus(BaseModel):
    ids: List[str] = Field(min_length=1, max_length=1000)
    status: ActivityStatus

    @field_validator("ids", mode="after")
    @classmethod
    def _ids_ok(cls, value):
        return _clean_ids(value)


class OccurrenceBatchAction(BaseModel):
    ids: List[str] = Field(min_length=1, max_length=1000)
    action: Literal["cancelar", "excluir", "iniciar", "concluir"]

    @field_validator("ids", mode="after")
    @classmethod
    def _ids_ok(cls, value):
        return _clean_ids(value)
