from sqlalchemy import Column, ForeignKey, Index, String, Text
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"

    id = Column(String(36), primary_key=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False)


class Sprint(Base):
    __tablename__ = "sprints"

    id = Column(String(36), primary_key=True)
    project_id = Column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    name = Column(String(200), nullable=False)
    goal = Column(Text, nullable=True)
    owner = Column(String(100), nullable=True)
    start_date = Column(String(10), nullable=True)
    end_date = Column(String(10), nullable=True)
    status = Column(String(20), nullable=False, default="active")
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    tasks = relationship("Task", back_populates="sprint")

    __table_args__ = (Index("ix_sprints_project_id", "project_id"),)


class Task(Base):
    __tablename__ = "tasks"

    id = Column(String(36), primary_key=True)
    project_id = Column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    type = Column(String(20), nullable=False, default="Bug")
    priority = Column(String(20), nullable=False, default="Média")
    owner = Column(String(100), nullable=True)
    status = Column(String(20), nullable=False, default="backlog")
    sprint_id = Column(
        String(36), ForeignKey("sprints.id", ondelete="SET NULL"), nullable=True
    )
    created_at = Column(String(30), nullable=False)
    updated_at = Column(String(30), nullable=False)

    impacts = relationship("TaskImpact", back_populates="task", cascade="all, delete-orphan")
    sprint = relationship("Sprint", back_populates="tasks")

    __table_args__ = (
        Index("ix_tasks_project_id", "project_id"),
        Index("ix_tasks_status", "status"),
    )


class TaskImpact(Base):
    __tablename__ = "task_impacts"

    id = Column(String(36), primary_key=True)
    task_id = Column(
        String(36), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False
    )
    impact_name = Column(String(200), nullable=False)
    created_at = Column(String(30), nullable=False)

    task = relationship("Task", back_populates="impacts")

    __table_args__ = (Index("ix_task_impacts_task_id", "task_id"),)


class Decision(Base):
    __tablename__ = "decisions"

    id = Column(String(36), primary_key=True)
    project_id = Column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    title = Column(String(200), nullable=False)
    choice = Column(String(100), nullable=False)
    reason = Column(Text, nullable=True)
    created_at = Column(String(30), nullable=False)

    __table_args__ = (Index("ix_decisions_project_id", "project_id"),)
