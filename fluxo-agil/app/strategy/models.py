"""Modelos do módulo de Gestão Estratégica.

Cobertura metodológica: identidade organizacional (missão/visão/valores),
avaliação de cenários internos e externos, Forças de Porter, SWOT (FOFA) com
cruzamento gerando iniciativas, BSC (4 perspectivas) com mapa estratégico,
objetivos estratégicos (OEs), iniciativas estratégicas (IEs), planos de ação,
indicadores estratégicos com metas e vínculo explícito com os processos.

Convenções idênticas aos demais módulos: chaves String(36) UUID hex, datas em
ISO string, FKs com ondelete explícito e índices em ``__table_args__``.
"""

from sqlalchemy import Column, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import relationship

from app.models import Base


class StrategyProfile(Base):
    """Identidade estratégica (registro único)."""

    __tablename__ = "strategy_profile"

    id = Column(String(36), primary_key=True)
    mission = Column(Text, nullable=True)
    vision = Column(Text, nullable=True)
    values = Column(Text, nullable=True)
    competitive_advantage = Column(Text, nullable=True)
    scope = Column(Text, nullable=True)
    ambition = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)


class StrategicScenario(Base):
    """Cenário estratégico (interno/externo ou base/otimista/pessimista).

    scenario_type: interno | externo | base | otimista | pessimista | custom
    impact/probability: baixo|medio|alto / baixa|media|alta
    """

    __tablename__ = "strategic_scenarios"

    id = Column(String(36), primary_key=True)
    name = Column(String(200), nullable=False)
    scenario_type = Column(String(20), nullable=False, default="externo")
    description = Column(Text, nullable=True)
    trends = Column(Text, nullable=True)
    uncertainties = Column(Text, nullable=True)
    assumptions = Column(Text, nullable=True)
    impact = Column(String(10), nullable=True)
    probability = Column(String(10), nullable=True)
    implications = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    __table_args__ = (Index("ix_strategic_scenarios_type", "scenario_type"),)


class PorterForce(Base):
    """Uma das cinco forças competitivas de Porter.

    force_key: novos_entrantes | fornecedores | clientes | substitutos |
               rivalidade
    """

    __tablename__ = "porter_forces"

    id = Column(String(36), primary_key=True)
    force_key = Column(String(30), nullable=False, unique=True)
    name = Column(String(120), nullable=False)
    intensity = Column(String(10), nullable=False, default="media")
    score = Column(Integer, nullable=False, default=3)
    description = Column(Text, nullable=True)
    evidence = Column(Text, nullable=True)
    implications = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)


class SwotItem(Base):
    """Item da matriz SWOT/FOFA.

    quadrant: forca | fraqueza | oportunidade | ameaca
    """

    __tablename__ = "swot_items"

    id = Column(String(36), primary_key=True)
    quadrant = Column(String(20), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    source = Column(String(200), nullable=True)
    weight = Column(Integer, nullable=False, default=3)
    scenario_id = Column(
        String(36), ForeignKey("strategic_scenarios.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    __table_args__ = (
        Index("ix_swot_items_quadrant", "quadrant"),
        Index("ix_swot_items_scenario_id", "scenario_id"),
    )


class SwotCrossing(Base):
    """Cruzamento SWOT: par de itens que gera uma estratégia.

    strategy_type: ofensiva (força x oportunidade) | retencao (força x
    ameaça) | superacao (fraqueza x oportunidade) | defensiva (fraqueza x
    ameaça).
    """

    __tablename__ = "swot_crossings"

    id = Column(String(36), primary_key=True)
    strategy_type = Column(String(20), nullable=False)
    item_a_id = Column(
        String(36), ForeignKey("swot_items.id", ondelete="CASCADE"), nullable=False
    )
    item_b_id = Column(
        String(36), ForeignKey("swot_items.id", ondelete="CASCADE"), nullable=False
    )
    assessment = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    __table_args__ = (Index("ix_swot_crossings_type", "strategy_type"),)


class StrategicTheme(Base):
    """Tema estratégico (pilar) que agrupa objetivos no mapa."""

    __tablename__ = "strategic_themes"

    id = Column(String(36), primary_key=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    order_index = Column(Integer, nullable=False, default=0)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)


class StrategicObjective(Base):
    """Objetivo estratégico (OE) do Balanced Scorecard.

    perspective: financeira | clientes | processos | aprendizado
    """

    __tablename__ = "strategic_objectives"

    id = Column(String(36), primary_key=True)
    code = Column(String(30), nullable=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    perspective = Column(String(20), nullable=False, default="financeira")
    theme_id = Column(
        String(36), ForeignKey("strategic_themes.id", ondelete="SET NULL"),
        nullable=True,
    )
    horizon = Column(String(10), nullable=True)
    owner = Column(String(100), nullable=True)
    status = Column(String(20), nullable=False, default="ativo")
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    theme = relationship("StrategicTheme")
    indicators = relationship(
        "StrategyIndicator", back_populates="objective",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_strategic_objectives_perspective", "perspective"),
        Index("ix_strategic_objectives_status", "status"),
    )


class ObjectiveLink(Base):
    """Relação causa-efeito entre objetivos (mapa estratégico)."""

    __tablename__ = "objective_links"

    id = Column(String(36), primary_key=True)
    from_objective_id = Column(
        String(36), ForeignKey("strategic_objectives.id", ondelete="CASCADE"),
        nullable=False,
    )
    to_objective_id = Column(
        String(36), ForeignKey("strategic_objectives.id", ondelete="CASCADE"),
        nullable=False,
    )
    note = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False)

    __table_args__ = (
        Index("ix_objective_links_from", "from_objective_id"),
        Index("ix_objective_links_to", "to_objective_id"),
    )


class ObjectiveProcessLink(Base):
    """Vínculo explícito objetivo estratégico <-> processo da operação."""

    __tablename__ = "objective_process_links"

    id = Column(String(36), primary_key=True)
    objective_id = Column(
        String(36), ForeignKey("strategic_objectives.id", ondelete="CASCADE"),
        nullable=False,
    )
    process_id = Column(
        String(36), ForeignKey("process_nodes.id", ondelete="CASCADE"),
        nullable=False,
    )
    note = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False)

    __table_args__ = (
        Index("ix_objective_process_links_obj", "objective_id"),
        Index("ix_objective_process_links_proc", "process_id"),
    )


class StrategicInitiative(Base):
    """Iniciativa estratégica (IE), originada do cruzamento SWOT ou manual.

    origin: swot | manual | cenario | porter
    """

    __tablename__ = "strategic_initiatives"

    id = Column(String(36), primary_key=True)
    code = Column(String(30), nullable=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    origin = Column(String(20), nullable=False, default="manual")
    crossing_id = Column(
        String(36), ForeignKey("swot_crossings.id", ondelete="SET NULL"),
        nullable=True,
    )
    objective_id = Column(
        String(36), ForeignKey("strategic_objectives.id", ondelete="SET NULL"),
        nullable=True,
    )
    impact = Column(Integer, nullable=False, default=3)
    effort = Column(Integer, nullable=False, default=3)
    owner = Column(String(100), nullable=True)
    start_date = Column(String(10), nullable=True)
    due_date = Column(String(10), nullable=True)
    status = Column(String(20), nullable=False, default="planejada")
    expected_result = Column(Text, nullable=True)
    progress = Column(Integer, nullable=False, default=0)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    objective = relationship("StrategicObjective")
    swot_links = relationship(
        "InitiativeSwotLink", back_populates="initiative",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_strategic_initiatives_status", "status"),
        Index("ix_strategic_initiatives_objective_id", "objective_id"),
    )


class InitiativeSwotLink(Base):
    """Vínculo iniciativa <-> item SWOT (rastreio da origem)."""

    __tablename__ = "initiative_swot_links"

    id = Column(String(36), primary_key=True)
    initiative_id = Column(
        String(36), ForeignKey("strategic_initiatives.id", ondelete="CASCADE"),
        nullable=False,
    )
    swot_item_id = Column(
        String(36), ForeignKey("swot_items.id", ondelete="CASCADE"), nullable=False
    )
    created_at = Column(String(30), nullable=False)

    initiative = relationship("StrategicInitiative", back_populates="swot_links")

    __table_args__ = (Index("ix_initiative_swot_links_init", "initiative_id"),)


class ActionPlan(Base):
    """Plano de ação vinculado a um OE e/ou a uma iniciativa."""

    __tablename__ = "action_plans"

    id = Column(String(36), primary_key=True)
    code = Column(String(30), nullable=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    objective_id = Column(
        String(36), ForeignKey("strategic_objectives.id", ondelete="SET NULL"),
        nullable=True,
    )
    initiative_id = Column(
        String(36), ForeignKey("strategic_initiatives.id", ondelete="SET NULL"),
        nullable=True,
    )
    owner = Column(String(100), nullable=True)
    start_date = Column(String(10), nullable=True)
    due_date = Column(String(10), nullable=True)
    priority = Column(String(10), nullable=False, default="media")
    status = Column(String(20), nullable=False, default="planejado")
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    objective = relationship("StrategicObjective")
    initiative = relationship("StrategicInitiative")
    items = relationship(
        "ActionPlanItem", back_populates="plan", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_action_plans_objective_id", "objective_id"),
        Index("ix_action_plans_initiative_id", "initiative_id"),
        Index("ix_action_plans_status", "status"),
    )


class ActionPlanItem(Base):
    """Etapa/ação dentro de um plano de ação."""

    __tablename__ = "action_plan_items"

    id = Column(String(36), primary_key=True)
    action_plan_id = Column(
        String(36), ForeignKey("action_plans.id", ondelete="CASCADE"),
        nullable=False,
    )
    description = Column(Text, nullable=False)
    responsible = Column(String(100), nullable=True)
    due_date = Column(String(10), nullable=True)
    status = Column(String(20), nullable=False, default="pendente")
    done_at = Column(String(30), nullable=True)
    notes = Column(Text, nullable=True)
    order_index = Column(Integer, nullable=False, default=0)
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    plan = relationship("ActionPlan", back_populates="items")

    __table_args__ = (Index("ix_action_plan_items_plan_id", "action_plan_id"),)


class StrategyIndicator(Base):
    """Indicador estratégico com meta, vinculado a um OE."""

    __tablename__ = "strategy_indicators"

    id = Column(String(36), primary_key=True)
    objective_id = Column(
        String(36), ForeignKey("strategic_objectives.id", ondelete="CASCADE"),
        nullable=True,
    )
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    formula = Column(Text, nullable=True)
    unit = Column(String(50), nullable=True)
    polarity = Column(String(20), nullable=False, default="maior_melhor")
    target_value = Column(String(30), nullable=True)
    baseline_value = Column(String(30), nullable=True)
    frequency = Column(String(20), nullable=False, default="mensal")
    owner = Column(String(100), nullable=True)
    data_source = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="ativo")
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    objective = relationship("StrategicObjective", back_populates="indicators")
    results = relationship(
        "StrategyIndicatorResult", back_populates="indicator",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_strategy_indicators_objective_id", "objective_id"),
    )


class StrategyIndicatorResult(Base):
    """Resultado histórico de indicador estratégico (append-only)."""

    __tablename__ = "strategy_indicator_results"

    id = Column(String(36), primary_key=True)
    indicator_id = Column(
        String(36), ForeignKey("strategy_indicators.id", ondelete="CASCADE"),
        nullable=False,
    )
    reference_date = Column(String(10), nullable=False)
    reference_period = Column(String(20), nullable=True)
    value = Column(String(30), nullable=False)
    notes = Column(Text, nullable=True)
    recorded_at = Column(String(30), nullable=False)
    created_at = Column(String(30), nullable=False)

    indicator = relationship("StrategyIndicator", back_populates="results")

    __table_args__ = (
        Index("ix_strategy_indicator_results_ind", "indicator_id"),
    )
