from typing import List

from fastapi import APIRouter

from app.workspaces import list_workspaces, workspace_read

router = APIRouter(tags=["workspaces"])


@router.get("/api/workspaces", response_model=List[dict])
def list_available_workspaces():
    return [workspace_read(workspace) for workspace in list_workspaces()]


@router.get("/api/workspaces/current", response_model=dict)
def current_workspace():
    from app.workspaces import get_current_workspace

    return workspace_read(get_current_workspace())
