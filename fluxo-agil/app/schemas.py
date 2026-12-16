from datetime import date
from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class TaskType(str, Enum):
    BUG = "Bug"
    FEATURE = "Feature"
    MELHORIA = "Melhoria"
    REFATORACAO = "Refatoração"


class TaskStatus(str, Enum):
    BACKLOG = "backlog"
    DOING = "doing"
    REVIEW = "review"
    DONE = "done"


class Priority(str, Enum):
    ALTA = "Alta"
    MEDIA = "Média"
    BAIXA = "Baixa"


SprintStatus = Literal["planned", "active", "closed"]

DECISION_CHOICES = Literal[
    "Executar em sequência",
    "Permitir execução paralela",
    "Aguardar outra implementação",
    "Revisar antes da integração",
    "Outro",
]


def _clean_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = value.strip()
    return value or None


class TaskCore(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    type: TaskType = TaskType.BUG
    priority: Priority = Priority.MEDIA
    owner: Optional[str] = None
    status: TaskStatus = TaskStatus.BACKLOG

    @field_validator("title", mode="after")
    @classmethod
    def _title_not_empty(cls, value):
        cleaned = _clean_text(value)
        if not cleaned:
            raise ValueError("Título não pode ser vazio")
        return cleaned


class TaskCreate(TaskCore):
    sprint_id: Optional[str] = None
    modules: Optional[List[str]] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    type: Optional[TaskType] = None
    priority: Optional[Priority] = None
    owner: Optional[str] = None
    status: Optional[TaskStatus] = None
    sprint_id: Optional[str] = None
    modules: Optional[List[str]] = None

    @field_validator("title", mode="after")
    @classmethod
    def _title_not_empty(cls, value):
        cleaned = _clean_text(value)
        if cleaned is None:
            return None
        if not cleaned:
            raise ValueError("Título não pode ser vazio")
        return cleaned


class TaskRead(TaskCore):
    id: str
    project_id: str
    sprint_id: Optional[str] = None
    created_at: str
    updated_at: str
    modules: List[str] = Field(default_factory=list)


class SprintBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    goal: Optional[str] = None
    owner: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: SprintStatus = "active"

    @field_validator("name", mode="after")
    @classmethod
    def _name_not_empty(cls, value):
        cleaned = _clean_text(value)
        if not cleaned:
            raise ValueError("Nome da Sprint não pode ser vazio")
        return cleaned


class SprintCreate(SprintBase):
    pass


class SprintUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    goal: Optional[str] = None
    owner: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[SprintStatus] = None

    @field_validator("name", mode="after")
    @classmethod
    def _name_not_empty(cls, value):
        if value is None:
            return None
        cleaned = _clean_text(value)
        if cleaned is None:
            return None
        if not cleaned:
            raise ValueError("Nome da Sprint não pode ser vazio")
        return cleaned


class SprintRead(BaseModel):
    id: str
    project_id: str
    name: str
    goal: Optional[str] = None
    owner: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: str
    created_at: str
    updated_at: str
    task_ids: List[str] = Field(default_factory=list)


class DecisionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    choice: DECISION_CHOICES
    reason: Optional[str] = None

    @field_validator("title", mode="after")
    @classmethod
    def _title_not_empty(cls, value):
        cleaned = _clean_text(value)
        if not cleaned:
            raise ValueError("Título da decisão não pode ser vazio")
        return cleaned


class DecisionRead(BaseModel):
    id: str
    project_id: str
    title: str
    choice: str
    reason: Optional[str] = None
    created_at: str


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None

    @field_validator("name", mode="after")
    @classmethod
    def _name_not_empty(cls, value):
        cleaned = _clean_text(value)
        if not cleaned:
            raise ValueError("Nome do projeto não pode ser vazio")
        return cleaned


class ProjectRead(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    created_at: str
