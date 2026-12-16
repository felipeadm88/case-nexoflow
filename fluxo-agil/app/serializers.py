from app.models import Decision, Project, Sprint, Task


def task_read(task: Task) -> dict:
    return {
        "id": task.id,
        "project_id": task.project_id,
        "title": task.title,
        "description": task.description,
        "type": task.type,
        "priority": task.priority,
        "owner": task.owner,
        "status": task.status,
        "sprint_id": task.sprint_id,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
        "modules": [i.impact_name for i in task.impacts],
    }


def sprint_read(sprint: Sprint) -> dict:
    return {
        "id": sprint.id,
        "project_id": sprint.project_id,
        "name": sprint.name,
        "goal": sprint.goal,
        "owner": sprint.owner,
        "start_date": sprint.start_date,
        "end_date": sprint.end_date,
        "status": sprint.status,
        "created_at": sprint.created_at,
        "updated_at": sprint.updated_at,
        "task_ids": [t.id for t in sprint.tasks],
    }


def decision_read(decision: Decision) -> dict:
    return {
        "id": decision.id,
        "project_id": decision.project_id,
        "title": decision.title,
        "choice": decision.choice,
        "reason": decision.reason,
        "created_at": decision.created_at,
    }


def project_read(project: Project) -> dict:
    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "created_at": project.created_at,
    }
