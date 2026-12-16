"""Workspace (empresa) context and available workspaces.

Each workspace maps explicitly to its own SQLite database. The workspace id is
never inferred from repository name, folder name, user name or other incidental
metadata: callers select it through the X-Workspace-Id API header or through the
frontend workspace selector persisted in localStorage.
"""

from contextvars import ContextVar
from dataclasses import dataclass
from typing import List, Optional


DEFAULT_WORKSPACE_ID = "psiqueflow"
WORKSPACE_HEADER = "X-Workspace-Id"
WORKSPACE_QUERY_PARAM = "workspace_id"


@dataclass(frozen=True)
class WorkspaceDefinition:
    id: str
    slug: str
    display_name: str
    initials: str
    accent_color: str
    description: str
    default_project_name: str


WORKSPACES: List[WorkspaceDefinition] = [
    WorkspaceDefinition(
        id="diario-do-psique",
        slug="diario-do-psique",
        display_name="Diário do Psique",
        initials="DP",
        accent_color="#6d5bd0",
        description="Workspace isolado para Diário do Psique.",
        default_project_name="Diário do Psique",
    ),
    WorkspaceDefinition(
        id="psiqueflow",
        slug="psiqueflow",
        display_name="PsiqueFlow",
        initials="PF",
        accent_color="#6256c8",
        description="Workspace isolado para PsiqueFlow.",
        default_project_name="PsiqueFlow",
    ),
    WorkspaceDefinition(
        id="agencia-cria",
        slug="agencia-cria",
        display_name="Agência Cria",
        initials="AC",
        accent_color="#0f766e",
        description="Workspace isolado para Agência Cria.",
        default_project_name="Agência Cria",
    ),
]


_WORKSPACE_BY_ID = {workspace.id: workspace for workspace in WORKSPACES}


current_workspace_id: ContextVar[str] = ContextVar(
    "current_workspace_id", default=DEFAULT_WORKSPACE_ID
)


def list_workspaces() -> List[WorkspaceDefinition]:
    return list(WORKSPACES)


def get_workspace(workspace_id: Optional[str]) -> Optional[WorkspaceDefinition]:
    if not workspace_id:
        return None
    return _WORKSPACE_BY_ID.get(workspace_id)


def get_current_workspace() -> WorkspaceDefinition:
    workspace = get_workspace(current_workspace_id.get())
    if workspace is None:
        raise ValueError(f"Workspace inválido: {current_workspace_id.get()}")
    return workspace


def workspace_read(workspace: WorkspaceDefinition) -> dict:
    return {
        "id": workspace.id,
        "slug": workspace.slug,
        "display_name": workspace.display_name,
        "initials": workspace.initials,
        "accent_color": workspace.accent_color,
        "description": workspace.description,
        "default_project_name": workspace.default_project_name,
        "selected": workspace.id == current_workspace_id.get(),
    }
