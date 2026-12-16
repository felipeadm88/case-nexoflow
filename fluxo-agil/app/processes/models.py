"""Modelos do módulo de Gestão por Processos e Operações.

Todos os registros são entidades próprias, separadas das tarefas de projeto
(``tasks``). Ocorrências operacionais nunca reutilizam o Kanban de projetos.

Convenções idênticas às do módulo de projetos: chaves String(36) UUID hex,
datas e timestamps em ISO string, FKs com ondelete explícito e índices em
``__table_args__``. As tabelas são criadas automaticamente no startup
(``Base.metadata.create_all``) — mudança estritamente aditiva no banco.
"""

from sqlalchemy import Column, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import relationship

from app.models import Base


class ProcessNode(Base):
    """Nó da arquitetura de processos (APQC-like).

    node_type: categoria | grupo | processo | subprocesso
    process_class: gestao | principal | apoio
    status: ativo | inativo | implantacao
    """

    __tablename__ = "process_nodes"

    id = Column(String(36), primary_key=True)
    code = Column(String(30), nullable=True)
    name = Column(String(200), nullable=False)
    node_type = Column(String(20), nullable=False, default="processo")
    parent_id = Column(
        String(36), ForeignKey("process_nodes.id", ondelete="CASCADE"), nullable=True
    )
    order_index = Column(Integer, nullable=False, default=0)
    process_class = Column(String(20), nullable=True)
    description = Column(Text, nullable=True)
    objective = Column(Text, nullable=True)
    purpose = Column(Text, nullable=True)
    customer = Column(String(200), nullable=True)
    needs_met = Column(Text, nullable=True)
    scope = Column(Text, nullable=True)
    boundaries = Column(Text, nullable=True)
    inputs_json = Column(Text, nullable=True)
    outputs_json = Column(Text, nullable=True)
    suppliers = Column(Text, nullable=True)
    internal_customers = Column(Text, nullable=True)
    owner = Column(String(100), nullable=True)
    participants = Column(Text, nullable=True)
    systems = Column(Text, nullable=True)
    tools = Column(Text, nullable=True)
    resources = Column(Text, nullable=True)
    monitoring_frequency = Column(String(50), nullable=True)
    status = Column(String(20), nullable=False, default="ativo")
    archived_at = Column(String(30), nullable=True)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)
    last_review_at = Column(String(30), nullable=True)

    activities = relationship(
        "Activity", back_populates="process", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_process_nodes_parent_id", "parent_id"),
        Index("ix_process_nodes_node_type", "node_type"),
        Index("ix_process_nodes_status", "status"),
    )


class ProjectProcessLink(Base):
    """Vínculo explícito projeto <-> processo (transformação vs. operação).

    Nunca mistura entidades: apenas relaciona um projeto temporário ao
    processo permanente que ele implantará/alterará.
    """

    __tablename__ = "project_process_links"

    id = Column(String(36), primary_key=True)
    project_id = Column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    process_id = Column(
        String(36), ForeignKey("process_nodes.id", ondelete="CASCADE"), nullable=False
    )
    note = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False)

    __table_args__ = (
        Index("ix_project_process_links_process_id", "process_id"),
        Index("ix_project_process_links_project_id", "project_id"),
    )


class Activity(Base):
    """Atividade operacional recorrente vinculada a um processo.

    frequency: diaria | semanal | quinzenal | mensal | bimestral | trimestral |
               semestral | anual | custom
    status: ativa | inativa
    """

    __tablename__ = "activities"

    id = Column(String(36), primary_key=True)
    process_id = Column(
        String(36), ForeignKey("process_nodes.id", ondelete="CASCADE"), nullable=False
    )
    code = Column(String(30), nullable=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    owner = Column(String(100), nullable=True)
    executors = Column(Text, nullable=True)
    order_index = Column(Integer, nullable=False, default=0)
    frequency = Column(String(20), nullable=False, default="semanal")
    custom_interval_days = Column(Integer, nullable=True)
    start_date = Column(String(10), nullable=False)
    end_date = Column(String(10), nullable=True)
    due_offset_days = Column(Integer, nullable=False, default=0)
    estimated_duration = Column(String(50), nullable=True)
    resources = Column(Text, nullable=True)
    instructions = Column(Text, nullable=True)
    checklist_json = Column(Text, nullable=True)
    completion_criteria = Column(Text, nullable=True)
    evidence_required = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="ativa")
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    process = relationship("ProcessNode", back_populates="activities")
    tasks = relationship(
        "ActivityTask", back_populates="activity", cascade="all, delete-orphan"
    )
    occurrences = relationship(
        "OperationalOccurrence", back_populates="activity", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_activities_process_id", "process_id"),
        Index("ix_activities_status", "status"),
    )


class ActivityTask(Base):
    """Tarefa operacional (item de rotina) subordinado a uma atividade."""

    __tablename__ = "activity_tasks"

    id = Column(String(36), primary_key=True)
    activity_id = Column(
        String(36), ForeignKey("activities.id", ondelete="CASCADE"), nullable=False
    )
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    order_index = Column(Integer, nullable=False, default=0)
    created_at = Column(String(30), nullable=False)

    activity = relationship("Activity", back_populates="tasks")

    __table_args__ = (Index("ix_activity_tasks_activity_id", "activity_id"),)


class OperationalOccurrence(Base):
    """Ocorrência individual de execução de uma atividade recorrente.

    Cada ocorrência é um registro próprio e imutável no histórico: concluir
    nunca reabre nem reaproveita ocorrência anterior — a próxima execução é
    gerada como NOVA ocorrência. status: prevista | em_execucao | concluida |
    cancelada (``atrasada`` é derivada na leitura: prazo vencido e não
    concluída/cancelada).
    """

    __tablename__ = "operational_occurrences"

    id = Column(String(36), primary_key=True)
    activity_id = Column(
        String(36), ForeignKey("activities.id", ondelete="CASCADE"), nullable=False
    )
    reference_date = Column(String(10), nullable=False)
    due_date = Column(String(10), nullable=False)
    responsible = Column(String(100), nullable=True)
    status = Column(String(20), nullable=False, default="prevista")
    executed_at = Column(String(30), nullable=True)
    result = Column(Text, nullable=True)
    evidence = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    checklist_result_json = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    activity = relationship("Activity", back_populates="occurrences")

    __table_args__ = (
        Index("ix_occurrences_activity_id", "activity_id"),
        Index("ix_occurrences_status", "status"),
        Index("ix_occurrences_due_date", "due_date"),
    )


class ProcessDiagram(Base):
    """Diagrama BPMN 2.0 (XML) associado a um processo."""

    __tablename__ = "process_diagrams"

    id = Column(String(36), primary_key=True)
    process_id = Column(
        String(36), ForeignKey("process_nodes.id", ondelete="CASCADE"), nullable=False
    )
    name = Column(String(200), nullable=False)
    bpmn_xml = Column(Text, nullable=False)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    __table_args__ = (Index("ix_process_diagrams_process_id", "process_id"),)


class Indicator(Base):
    """Indicador de desempenho (KPI) vinculado a um processo.

    polarity: maior_melhor | menor_melhor
    """

    __tablename__ = "indicators"

    id = Column(String(36), primary_key=True)
    process_id = Column(
        String(36), ForeignKey("process_nodes.id", ondelete="CASCADE"), nullable=True
    )
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    objective = Column(Text, nullable=True)
    formula = Column(Text, nullable=True)
    unit = Column(String(50), nullable=True)
    polarity = Column(String(20), nullable=False, default="maior_melhor")
    target_value = Column(String(30), nullable=True)
    frequency = Column(String(20), nullable=False, default="mensal")
    owner = Column(String(100), nullable=True)
    data_source = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="ativo")
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    results = relationship(
        "IndicatorResult", back_populates="indicator", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_indicators_process_id", "process_id"),
        Index("ix_indicators_status", "status"),
    )


class IndicatorResult(Base):
    """Resultado apurado de um indicador — histórico somado, nunca reescrito."""

    __tablename__ = "indicator_results"

    id = Column(String(36), primary_key=True)
    indicator_id = Column(
        String(36), ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False
    )
    reference_date = Column(String(10), nullable=False)
    reference_period = Column(String(20), nullable=True)
    value = Column(String(30), nullable=False)
    notes = Column(Text, nullable=True)
    recorded_at = Column(String(30), nullable=False)
    created_at = Column(String(30), nullable=False)

    indicator = relationship("Indicator", back_populates="results")

    __table_args__ = (
        Index("ix_indicator_results_indicator_id", "indicator_id"),
        Index("ix_indicator_results_reference_date", "reference_date"),
    )


class ImprovementCycle(Base):
    """Ciclo PDCA (melhoria) ou SDCA (manutenção de padrão).

    cycle_type: pdca | sdca
    status: planejamento | execucao | verificacao | agir | encerrado
    """

    __tablename__ = "improvement_cycles"

    id = Column(String(36), primary_key=True)
    process_id = Column(
        String(36), ForeignKey("process_nodes.id", ondelete="CASCADE"), nullable=False
    )
    cycle_type = Column(String(10), nullable=False, default="pdca")
    title = Column(String(200), nullable=False)
    problem = Column(Text, nullable=True)
    opportunity = Column(Text, nullable=True)
    current_situation = Column(Text, nullable=True)
    causes = Column(Text, nullable=True)
    goal_text = Column(Text, nullable=True)
    indicator_ids_json = Column(Text, nullable=True)
    plan_notes = Column(Text, nullable=True)
    do_notes = Column(Text, nullable=True)
    check_notes = Column(Text, nullable=True)
    check_conclusion = Column(Text, nullable=True)
    act_notes = Column(Text, nullable=True)
    standard_description = Column(Text, nullable=True)
    quality_criteria = Column(Text, nullable=True)
    responsible = Column(String(100), nullable=True)
    status = Column(String(20), nullable=False, default="planejamento")
    opened_at = Column(String(30), nullable=False)
    due_date = Column(String(10), nullable=True)
    closed_at = Column(String(30), nullable=True)
    final_result = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    actions = relationship(
        "CycleAction", back_populates="cycle", cascade="all, delete-orphan"
    )
    logs = relationship(
        "CycleLog", back_populates="cycle", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_improvement_cycles_process_id", "process_id"),
        Index("ix_improvement_cycles_cycle_type", "cycle_type"),
        Index("ix_improvement_cycles_status", "status"),
    )


class CycleAction(Base):
    """Ação de um ciclo PDCA/SDCA (fases plan/do/check/act)."""

    __tablename__ = "cycle_actions"

    id = Column(String(36), primary_key=True)
    cycle_id = Column(
        String(36), ForeignKey("improvement_cycles.id", ondelete="CASCADE"),
        nullable=False,
    )
    phase = Column(String(10), nullable=False, default="plan")
    description = Column(Text, nullable=False)
    responsible = Column(String(100), nullable=True)
    due_date = Column(String(10), nullable=True)
    status = Column(String(20), nullable=False, default="pendente")
    done_at = Column(String(30), nullable=True)
    evidence = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    cycle = relationship("ImprovementCycle", back_populates="actions")

    __table_args__ = (Index("ix_cycle_actions_cycle_id", "cycle_id"),)


class CycleLog(Base):
    """Histórico de alterações de um ciclo PDCA/SDCA (imutável)."""

    __tablename__ = "cycle_logs"

    id = Column(String(36), primary_key=True)
    cycle_id = Column(
        String(36), ForeignKey("improvement_cycles.id", ondelete="CASCADE"),
        nullable=False,
    )
    description = Column(Text, nullable=False)
    author = Column(String(100), nullable=True)
    created_at = Column(String(30), nullable=False)

    cycle = relationship("ImprovementCycle", back_populates="logs")

    __table_args__ = (Index("ix_cycle_logs_cycle_id", "cycle_id"),)


class Pop(Base):
    """Procedimento Operacional Padrão (POP)."""

    __tablename__ = "pops"

    id = Column(String(36), primary_key=True)
    code = Column(String(30), nullable=True)
    title = Column(String(200), nullable=False)
    process_id = Column(
        String(36), ForeignKey("process_nodes.id", ondelete="CASCADE"), nullable=True
    )
    objective = Column(Text, nullable=True)
    scope = Column(Text, nullable=True)
    owner = Column(String(100), nullable=True)
    materials = Column(Text, nullable=True)
    steps_json = Column(Text, nullable=True)
    execution_criteria = Column(Text, nullable=True)
    quality_criteria = Column(Text, nullable=True)
    records = Column(Text, nullable=True)
    elaboration_date = Column(String(10), nullable=True)
    review_date = Column(String(10), nullable=True)
    version = Column(String(20), nullable=False, default="1.0")
    approval_status = Column(String(20), nullable=False, default="rascunho")
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    __table_args__ = (
        Index("ix_pops_process_id", "process_id"),
        Index("ix_pops_approval_status", "approval_status"),
    )


class Checklist(Base):
    """Modelo de checklist vinculado a processo/atividade."""

    __tablename__ = "checklists"

    id = Column(String(36), primary_key=True)
    name = Column(String(200), nullable=False)
    process_id = Column(
        String(36), ForeignKey("process_nodes.id", ondelete="CASCADE"), nullable=True
    )
    activity_id = Column(
        String(36), ForeignKey("activities.id", ondelete="SET NULL"), nullable=True
    )
    items_json = Column(Text, nullable=True)
    owner = Column(String(100), nullable=True)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    executions = relationship(
        "ChecklistExecution", back_populates="checklist", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_checklists_process_id", "process_id"),
        Index("ix_checklists_activity_id", "activity_id"),
    )


class ChecklistExecution(Base):
    """Execução de checklist — registro histórico, nunca reescrito."""

    __tablename__ = "checklist_executions"

    id = Column(String(36), primary_key=True)
    checklist_id = Column(
        String(36), ForeignKey("checklists.id", ondelete="CASCADE"), nullable=False
    )
    occurrence_id = Column(
        String(36), ForeignKey("operational_occurrences.id", ondelete="SET NULL"),
        nullable=True,
    )
    activity_id = Column(
        String(36), ForeignKey("activities.id", ondelete="SET NULL"), nullable=True
    )
    items_json = Column(Text, nullable=True)
    verified_by = Column(String(100), nullable=True)
    completed_at = Column(String(30), nullable=True)
    notes = Column(Text, nullable=True)
    evidence = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False)

    checklist = relationship("Checklist", back_populates="executions")

    __table_args__ = (
        Index("ix_checklist_executions_checklist_id", "checklist_id"),
        Index("ix_checklist_executions_occurrence_id", "occurrence_id"),
    )


class Risk(Base):
    """Risco, falha operacional, não conformidade ou ocorrência de processo."""

    __tablename__ = "risks"

    id = Column(String(36), primary_key=True)
    process_id = Column(
        String(36), ForeignKey("process_nodes.id", ondelete="CASCADE"), nullable=False
    )
    activity_id = Column(
        String(36), ForeignKey("activities.id", ondelete="SET NULL"), nullable=True
    )
    indicator_id = Column(
        String(36), ForeignKey("indicators.id", ondelete="SET NULL"), nullable=True
    )
    cycle_id = Column(
        String(36), ForeignKey("improvement_cycles.id", ondelete="SET NULL"),
        nullable=True,
    )
    title = Column(String(200), nullable=False)
    risk_type = Column(String(30), nullable=False, default="nao_conformidade")
    description = Column(Text, nullable=True)
    cause = Column(Text, nullable=True)
    impact = Column(Text, nullable=True)
    probability = Column(String(10), nullable=True)
    severity = Column(String(10), nullable=True)
    detected_at = Column(String(30), nullable=False)
    responsible = Column(String(100), nullable=True)
    corrective_action = Column(Text, nullable=True)
    preventive_action = Column(Text, nullable=True)
    due_date = Column(String(10), nullable=True)
    status = Column(String(20), nullable=False, default="aberta")
    resolution_notes = Column(Text, nullable=True)
    resolved_at = Column(String(30), nullable=True)
    evidence = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    __table_args__ = (
        Index("ix_risks_process_id", "process_id"),
        Index("ix_risks_status", "status"),
        Index("ix_risks_risk_type", "risk_type"),
    )
