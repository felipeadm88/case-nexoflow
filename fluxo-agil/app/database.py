from pathlib import Path
import os

from sqlalchemy import create_engine, event, select, text
from sqlalchemy.orm import sessionmaker

from app.models import Base, Project
from app.utils import new_id, now
from app.workspaces import (
    DEFAULT_WORKSPACE_ID,
    current_workspace_id,
    get_workspace,
    list_workspaces,
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = Path(os.environ.get("FLUXO_AGIL_DB_PATH", DATA_DIR / "fluxo_agil.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
DATABASE_URL = f"sqlite:///{DB_PATH}"

SEED_PROJECT_NAME = "PsiqueFlow"
SEED_PROJECT_DESCRIPTION = (
    "Projeto de desenvolvimento do PsiqueFlow (Fluxo Ágil, Scrumban)."
)


def _create_engine(db_path: Path):
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db_engine = create_engine(
        f"sqlite:///{path}", connect_args={"check_same_thread": False}
    )

    @event.listens_for(db_engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return db_engine


def _workspace_db_path(workspace_id: str) -> Path:
    if workspace_id == DEFAULT_WORKSPACE_ID:
        return DB_PATH
    workspace_dir = DB_PATH.parent / "workspaces"
    return workspace_dir / f"{workspace_id}.db"


# Backwards-compatible engine for the default workspace. New workspace engines
# are created lazily or eagerly and cached per explicit workspace id.
engine = _create_engine(DB_PATH)

_workspace_engines = {DEFAULT_WORKSPACE_ID: engine}
_workspace_session_factories = {
    DEFAULT_WORKSPACE_ID: sessionmaker(bind=engine, expire_on_commit=False)
}


def get_workspace_engine(workspace_id: str = DEFAULT_WORKSPACE_ID):
    if get_workspace(workspace_id) is None:
        raise ValueError(f"Workspace inválido: {workspace_id}")
    if workspace_id not in _workspace_engines:
        workspace_engine = _create_engine(_workspace_db_path(workspace_id))
        _workspace_engines[workspace_id] = workspace_engine
        _workspace_session_factories[workspace_id] = sessionmaker(
            bind=workspace_engine, expire_on_commit=False
        )
    return _workspace_engines[workspace_id]


def SessionLocal():
    """Return a Session bound to the currently selected workspace."""
    workspace_id = current_workspace_id.get()
    get_workspace_engine(workspace_id)
    return _workspace_session_factories[workspace_id]()


def _migrate(db_engine) -> None:
    with db_engine.begin() as conn:
        cols = [
            row[1]
            for row in conn.execute(text("PRAGMA table_info(sprints)")).fetchall()
        ]
        if cols and "owner" not in cols:
            conn.execute(text("ALTER TABLE sprints ADD COLUMN owner VARCHAR(100)"))


def _seed_project(workspace_id: str) -> None:
    workspace = get_workspace(workspace_id)
    project_name = workspace.default_project_name if workspace else SEED_PROJECT_NAME
    if workspace_id == DEFAULT_WORKSPACE_ID:
        description = SEED_PROJECT_DESCRIPTION
    else:
        description = f"Projeto principal da empresa {project_name}."

    get_workspace_engine(workspace_id)
    db = _workspace_session_factories[workspace_id]()
    try:
        exists = db.execute(
            select(Project).where(Project.name == project_name)
        ).scalars().first()
        if exists is None:
            db.add(
                Project(
                    id=new_id(),
                    name=project_name,
                    description=description,
                    created_at=now(),
                )
            )
            db.commit()
    finally:
        db.close()


def init_db(workspace_id: str = DEFAULT_WORKSPACE_ID) -> None:
    if get_workspace(workspace_id) is None:
        raise ValueError(f"Workspace inválido: {workspace_id}")

    db_path = _workspace_db_path(workspace_id)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    db_engine = get_workspace_engine(workspace_id)
    Base.metadata.create_all(bind=db_engine)
    _migrate(db_engine)
    _seed_project(workspace_id)


def init_all_workspaces() -> None:
    for workspace in list_workspaces():
        init_db(workspace.id)


def close_workspace_engines() -> None:
    for db_engine in _workspace_engines.values():
        db_engine.dispose()
