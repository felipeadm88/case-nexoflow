"""Tests for workspace isolation per company."""

import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

_TEST_DATA_DIR = tempfile.TemporaryDirectory(prefix="fluxo-agil-workspace-tests-")
os.environ["FLUXO_AGIL_DB_PATH"] = str(Path(_TEST_DATA_DIR.name) / "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import close_workspace_engines  # noqa: E402
from app.main import app  # noqa: E402
from app.workspaces import WORKSPACE_HEADER  # noqa: E402

DIARIO = "diario-do-psique"
PSIQUEFLOW = "psiqueflow"
AGENCIA = "agencia-cria"

EXPECTED_WORKSPACES = {DIARIO, PSIQUEFLOW, AGENCIA}


def client_for(workspace_id):
    return TestClient(app, headers={WORKSPACE_HEADER: workspace_id})


def test_workspaces_list():
    with client_for(PSIQUEFLOW) as client:
        r = client.get("/api/workspaces")
        assert r.status_code == 200, r.text
        workspaces = r.json()
        ids = {w["id"] for w in workspaces}
        assert EXPECTED_WORKSPACES <= ids
        names = {w["display_name"] for w in workspaces}
        assert {"Diário do Psique", "PsiqueFlow", "Agência Cria"} <= names

        current = client.get("/api/workspaces/current")
        assert current.status_code == 200, current.text
        assert current.json()["id"] == PSIQUEFLOW


def test_invalid_workspace_rejected():
    with client_for("empresa-invalida") as client:
        r = client.get("/api/tasks")
        assert r.status_code == 400
        assert "Workspace inválido" in r.json()["detail"]

    with TestClient(app) as client:
        r = client.get("/api/tasks?workspace_id=")
        assert r.status_code == 400
        assert "Workspace inválido" in r.json()["detail"]


def test_projects_tasks_sprints_decisions_are_isolated():
    title = "Tarefa que existe só no Diário do Psique"
    with client_for(DIARIO) as diario, client_for(PSIQUEFLOW) as psiqueflow:
        r = diario.post("/api/tasks", json={"title": title, "modules": ["Prontuário"]})
        assert r.status_code == 201, r.text
        task = r.json()

        assert any(t["id"] == task["id"] for t in diario.get("/api/tasks").json())
        assert not any(t["id"] == task["id"] for t in psiqueflow.get("/api/tasks").json())
        assert psiqueflow.get(f"/api/tasks/{task['id']}").status_code == 404
        assert psiqueflow.put(f"/api/tasks/{task['id']}", json={"status": "done"}).status_code == 404
        assert psiqueflow.delete(f"/api/tasks/{task['id']}").status_code == 404

        same_name = psiqueflow.post("/api/projects", json={"name": "Projeto compartilhado"})
        assert same_name.status_code == 201, same_name.text
        duplicate_in_other_workspace = diario.post(
            "/api/projects", json={"name": "Projeto compartilhado"}
        )
        assert duplicate_in_other_workspace.status_code == 201, duplicate_in_other_workspace.text

        sprint_diario = diario.post("/api/sprints", json={"name": "Sprint Diário"})
        assert sprint_diario.status_code == 201, sprint_diario.text
        sprint = sprint_diario.json()
        assert any(s["id"] == sprint["id"] for s in diario.get("/api/sprints").json())
        assert not any(s["id"] == sprint["id"] for s in psiqueflow.get("/api/sprints").json())

        decision = diario.post(
            "/api/decisions",
            json={"title": "Decisão Diário", "choice": "Outro", "reason": "teste"},
        )
        assert decision.status_code == 201, decision.text
        assert any(d["title"] == "Decisão Diário" for d in diario.get("/api/decisions").json())
        assert not any(d["title"] == "Decisão Diário" for d in psiqueflow.get("/api/decisions").json())


def test_processes_are_isolated():
    name = "Processo só da Agência Cria"
    with client_for(AGENCIA) as agencia, client_for(PSIQUEFLOW) as psiqueflow:
        r = agencia.post(
            "/api/processes",
            json={"name": name, "node_type": "processo", "process_class": "principal"},
        )
        assert r.status_code == 201, r.text
        process = r.json()

        assert any(p["id"] == process["id"] for p in agencia.get("/api/processes").json())
        assert not any(p["id"] == process["id"] for p in psiqueflow.get("/api/processes").json())
        assert psiqueflow.get(f"/api/processes/{process['id']}").status_code == 404

        activity = agencia.post(
            "/api/activities",
            json={
                "process_id": process["id"],
                "name": "Rotina Agência",
                "frequency": "diaria",
                "start_date": "2026-12-10",
            },
        )
        assert activity.status_code == 201, activity.text
        activity_id = activity.json()["id"]
        assert any(a["id"] == activity_id for a in agencia.get("/api/activities").json())
        assert not any(a["id"] == activity_id for a in psiqueflow.get("/api/activities").json())


def test_strategy_is_isolated():
    scenario_name = "Cenário só da Agência Cria"
    with client_for(AGENCIA) as agencia, client_for(DIARIO) as diario:
        r = agencia.put("/api/strategy/profile", json={"mission": "Missão Agência Cria"})
        assert r.status_code == 200, r.text
        assert agencia.get("/api/strategy/profile").json()["mission"] == "Missão Agência Cria"
        assert diario.get("/api/strategy/profile").json()["mission"] != "Missão Agência Cria"

        scenario = agencia.post("/api/strategy/scenarios", json={"name": scenario_name})
        assert scenario.status_code == 201, scenario.text
        scenario_id = scenario.json()["id"]
        assert any(s["name"] == scenario_name for s in agencia.get("/api/strategy/scenarios").json())
        assert not any(s["name"] == scenario_name for s in diario.get("/api/strategy/scenarios").json())
        assert diario.get(f"/api/strategy/scenarios/{scenario_id}").status_code == 404

        indicator = agencia.post(
            "/api/strategy/indicators",
            json={"name": "Indicador Agência", "target_value": "10"},
        )
        assert indicator.status_code == 201, indicator.text
        indicator_id = indicator.json()["id"]
        assert not any(i["id"] == indicator_id for i in diario.get("/api/strategy/indicators").json())


def test_query_param_workspace_alias():
    with TestClient(app) as client:
        r = client.post(f"/api/tasks?workspace_id={DIARIO}", json={"title": "Query workspace"})
        assert r.status_code == 201, r.text
        task_id = r.json()["id"]
        assert any(t["id"] == task_id for t in client.get(f"/api/tasks?workspace_id={DIARIO}").json())
        assert not any(t["id"] == task_id for t in client.get(f"/api/tasks?workspace_id={PSIQUEFLOW}").json())


if __name__ == "__main__":
    tests = [
        test_workspaces_list,
        test_invalid_workspace_rejected,
        test_projects_tasks_sprints_decisions_are_isolated,
        test_processes_are_isolated,
        test_strategy_is_isolated,
        test_query_param_workspace_alias,
    ]
    try:
        for test in tests:
            test()
            print(f"PASS: {test.__name__}")
        print("\nTodos os testes de workspace passaram.")
    finally:
        close_workspace_engines()
        _TEST_DATA_DIR.cleanup()
