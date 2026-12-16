"""Schemas Pydantic do módulo de Gestão Estratégica."""

from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


ScenarioType = Literal[
    "interno", "externo", "base", "otimista", "pessimista", "custom"
]
Impact = Literal["baixo", "medio", "alto"]
Probability = Literal["baixa", "media", "alta"]
Intensity = Literal["baixa", "media", "alta"]
SwotQuadrant = Literal["forca", "fraqueza", "oportunidade", "ameaca"]
CrossingType = Literal["ofensiva", "retencao", "superacao", "defensiva"]
Perspective = Literal["financeira", "clientes", "processos", "aprendizado"]
ObjectiveStatus = Literal["ativo", "suspenso", "concluido"]
InitiativeOrigin = Literal["swot", "manual", "cenario", "porter"]
InitiativeStatus = Literal[
    "planejada", "em_andamento", "concluida", "suspensa", "cancelada"
]
PlanPriority = Literal["alta", "media", "baixa"]
PlanStatus = Literal[
    "planejado", "em_andamento", "concluido", "atrasado", "cancelado"
]
ItemStatus = Literal["pendente", "em_andamento", "concluida", "cancelada"]
Polarity = Literal["maior_melhor", "menor_melhor"]
IndicatorStatus = Literal["ativo", "inativo"]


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


# ------------------------------------------------------------------ perfil


class ProfileUpdate(BaseModel):
    mission: Optional[str] = None
    vision: Optional[str] = None
    values: Optional[str] = None
    competitive_advantage: Optional[str] = None
    scope: Optional[str] = None
    ambition: Optional[str] = None

    @field_validator(
        "mission", "vision", "values", "competitive_advantage", "scope",
        "ambition", mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


# --------------------------------------------------------------- cenários


class ScenarioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    scenario_type: ScenarioType = "externo"
    description: Optional[str] = None
    trends: Optional[str] = None
    uncertainties: Optional[str] = None
    assumptions: Optional[str] = None
    impact: Optional[Impact] = None
    probability: Optional[Probability] = None
    implications: Optional[str] = None

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        return _require_text(value, "Nome do cenário")

    @field_validator(
        "description", "trends", "uncertainties", "assumptions",
        "implications", mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class ScenarioUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    scenario_type: Optional[ScenarioType] = None
    description: Optional[str] = None
    trends: Optional[str] = None
    uncertainties: Optional[str] = None
    assumptions: Optional[str] = None
    impact: Optional[Impact] = None
    probability: Optional[Probability] = None
    implications: Optional[str] = None

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Nome do cenário")

    @field_validator(
        "description", "trends", "uncertainties", "assumptions",
        "implications", mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


# ----------------------------------------------------------------- porter


class PorterUpdate(BaseModel):
    intensity: Optional[Intensity] = None
    score: Optional[int] = Field(None, ge=1, le=5)
    description: Optional[str] = None
    evidence: Optional[str] = None
    implications: Optional[str] = None

    @field_validator("description", "evidence", "implications", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


# ------------------------------------------------------------------- swot


class SwotItemCreate(BaseModel):
    quadrant: SwotQuadrant
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    source: Optional[str] = Field(None, max_length=200)
    weight: int = Field(3, ge=1, le=5)
    scenario_id: Optional[str] = None

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        return _require_text(value, "Título do item SWOT")

    @field_validator("description", "source", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class SwotItemUpdate(BaseModel):
    quadrant: Optional[SwotQuadrant] = None
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    source: Optional[str] = Field(None, max_length=200)
    weight: Optional[int] = Field(None, ge=1, le=5)
    scenario_id: Optional[str] = None

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Título do item SWOT")

    @field_validator("description", "source", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class CrossingCreate(BaseModel):
    item_a_id: str
    item_b_id: str
    assessment: Optional[str] = None

    @field_validator("assessment", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class CrossingUpdate(BaseModel):
    assessment: Optional[str] = None

    @field_validator("assessment", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class CrossingInitiative(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    objective_id: Optional[str] = None
    owner: Optional[str] = Field(None, max_length=100)
    impact: int = Field(3, ge=1, le=5)
    effort: int = Field(3, ge=1, le=5)

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        return _require_text(value, "Título da iniciativa")

    @field_validator("description", "owner", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


# -------------------------------------------------------- temas/OEs/links


class ThemeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    order_index: int = 0

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        return _require_text(value, "Nome do tema")

    @field_validator("description", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class ThemeUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    order_index: Optional[int] = None

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Nome do tema")

    @field_validator("description", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class ObjectiveCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=30)
    description: Optional[str] = None
    perspective: Perspective = "financeira"
    theme_id: Optional[str] = None
    horizon: Optional[date] = None
    owner: Optional[str] = Field(None, max_length=100)
    status: ObjectiveStatus = "ativo"

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        return _require_text(value, "Título do objetivo")

    @field_validator("code", "description", "owner", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class ObjectiveUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=30)
    description: Optional[str] = None
    perspective: Optional[Perspective] = None
    theme_id: Optional[str] = None
    horizon: Optional[date] = None
    owner: Optional[str] = Field(None, max_length=100)
    status: Optional[ObjectiveStatus] = None

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Título do objetivo")

    @field_validator("code", "description", "owner", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class ObjectiveLinkCreate(BaseModel):
    from_objective_id: str
    to_objective_id: str
    note: Optional[str] = None

    @field_validator("note", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class ObjectiveProcessLinkCreate(BaseModel):
    process_id: str
    note: Optional[str] = None

    @field_validator("note", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


# ------------------------------------------------------------- iniciativas


class InitiativeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=30)
    description: Optional[str] = None
    origin: InitiativeOrigin = "manual"
    crossing_id: Optional[str] = None
    objective_id: Optional[str] = None
    impact: int = Field(3, ge=1, le=5)
    effort: int = Field(3, ge=1, le=5)
    owner: Optional[str] = Field(None, max_length=100)
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    status: InitiativeStatus = "planejada"
    expected_result: Optional[str] = None
    progress: int = Field(0, ge=0, le=100)
    swot_item_ids: Optional[List[str]] = None

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        return _require_text(value, "Título da iniciativa")

    @field_validator("code", "description", "owner", "expected_result", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class InitiativeUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=30)
    description: Optional[str] = None
    origin: Optional[InitiativeOrigin] = None
    crossing_id: Optional[str] = None
    objective_id: Optional[str] = None
    impact: Optional[int] = Field(None, ge=1, le=5)
    effort: Optional[int] = Field(None, ge=1, le=5)
    owner: Optional[str] = Field(None, max_length=100)
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    status: Optional[InitiativeStatus] = None
    expected_result: Optional[str] = None
    progress: Optional[int] = Field(None, ge=0, le=100)
    swot_item_ids: Optional[List[str]] = None

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Título da iniciativa")

    @field_validator("code", "description", "owner", "expected_result", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


# ----------------------------------------------------------- planos de ação


class PlanCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=30)
    description: Optional[str] = None
    objective_id: Optional[str] = None
    initiative_id: Optional[str] = None
    owner: Optional[str] = Field(None, max_length=100)
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    priority: PlanPriority = "media"
    status: PlanStatus = "planejado"
    items: Optional[List["PlanItemIn"]] = None

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        return _require_text(value, "Título do plano")

    @field_validator("code", "description", "owner", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class PlanUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=30)
    description: Optional[str] = None
    objective_id: Optional[str] = None
    initiative_id: Optional[str] = None
    owner: Optional[str] = Field(None, max_length=100)
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    priority: Optional[PlanPriority] = None
    status: Optional[PlanStatus] = None
    items: Optional[List["PlanItemIn"]] = None

    @field_validator("title", mode="after")
    @classmethod
    def _title_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Título do plano")

    @field_validator("code", "description", "owner", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class PlanItemIn(BaseModel):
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


class PlanItemUpdate(BaseModel):
    description: Optional[str] = Field(None, min_length=1)
    responsible: Optional[str] = Field(None, max_length=100)
    due_date: Optional[date] = None
    status: Optional[ItemStatus] = None
    notes: Optional[str] = None

    @field_validator("description", "responsible", "notes", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


PlanCreate.model_rebuild()
PlanUpdate.model_rebuild()


# ------------------------------------------------------------- indicadores


class StrategyIndicatorCreate(BaseModel):
    objective_id: Optional[str] = None
    name: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    formula: Optional[str] = None
    unit: Optional[str] = Field(None, max_length=50)
    polarity: Polarity = "maior_melhor"
    target_value: Optional[str] = Field(None, max_length=30)
    baseline_value: Optional[str] = Field(None, max_length=30)
    frequency: Literal[
        "diaria", "semanal", "quinzenal", "mensal", "bimestral", "trimestral",
        "semestral", "anual",
    ] = "mensal"
    owner: Optional[str] = Field(None, max_length=100)
    data_source: Optional[str] = None
    status: IndicatorStatus = "ativo"

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        return _require_text(value, "Nome do indicador")

    @field_validator(
        "description", "formula", "unit", "target_value", "baseline_value",
        "owner", "data_source", mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class StrategyIndicatorUpdate(BaseModel):
    objective_id: Optional[str] = None
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    formula: Optional[str] = None
    unit: Optional[str] = Field(None, max_length=50)
    polarity: Optional[Polarity] = None
    target_value: Optional[str] = Field(None, max_length=30)
    baseline_value: Optional[str] = Field(None, max_length=30)
    frequency: Optional[str] = None
    owner: Optional[str] = Field(None, max_length=100)
    data_source: Optional[str] = None
    status: Optional[IndicatorStatus] = None

    @field_validator("name", mode="after")
    @classmethod
    def _name_ok(cls, value):
        if value is None:
            return None
        return _require_text(value, "Nome do indicador")

    @field_validator(
        "description", "formula", "unit", "target_value", "baseline_value",
        "owner", "data_source", mode="after",
    )
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)


class StrategyResultCreate(BaseModel):
    reference_date: date
    value: str = Field(min_length=1, max_length=30)
    reference_period: Optional[str] = Field(None, max_length=20)
    notes: Optional[str] = None

    @field_validator("value", mode="after")
    @classmethod
    def _value_ok(cls, value):
        return _require_text(value, "Resultado do indicador")

    @field_validator("reference_period", "notes", mode="after")
    @classmethod
    def _clean(cls, value):
        return _clean_text(value)
