"""Validações obrigatórias do Fluxo Ágil (Fluxo Ágil, Scrumban) com SQLite.

Execução: python tests/test_api.py
"""

import sqlite3
import sys
import os
import tempfile
import uuid
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

# Keep API tests isolated from the application's real database. The temporary
# directory is removed automatically when this test process exits.
_TEST_DATA_DIR = tempfile.TemporaryDirectory(prefix="fluxo-agil-tests-")
os.environ["FLUXO_AGIL_DB_PATH"] = str(Path(_TEST_DATA_DIR.name) / "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import DB_PATH, engine  # noqa: E402
from app.main import app  # noqa: E402

created_task_ids = []


def _unique(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def test_projects(client):
    r = client.get("/api/projects")
    assert r.status_code == 200
    names = [p["name"] for p in r.json()]
    assert "PsiqueFlow" in names, f"Projeto PsiqueFlow não encontrado: {names}"

    r = client.post(
        "/api/projects", json={"name": _unique("Projeto-Teste"), "description": "ok"}
    )
    assert r.status_code == 201
    assert r.json()["name"].startswith("Projeto-Teste")


def test_task_create(client):
    title = _unique("Tarefa-Criada")
    r = client.post(
        "/api/tasks",
        json={
            "title": title,
            "description": "descrição da tarefa",
            "type": "Bug",
            "priority": "Alta",
            "owner": "Camilla",
            "status": "doing",
            "modules": ["Módulo Alpha", "modulo alpha"],
        },
    )
    assert r.status_code == 201, r.text
    task = r.json()
    assert task["title"] == title
    assert task["type"] == "Bug"
    assert task["priority"] == "Alta"
    assert task["status"] == "doing"
    assert task["owner"] == "Camilla"
    assert sorted(task["modules"]) == ["Módulo Alpha", "modulo alpha"]

    conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute(
            "SELECT impact_name FROM task_impacts WHERE task_id = ?", (task["id"],)
        ).fetchall()
    finally:
        conn.close()
    assert len(rows) == 2, f"Impacts esperados: 2, recebidos: {rows}"

    r = client.get("/api/tasks", params={"status": "doing"})
    assert r.status_code == 200
    assert any(t["id"] == task["id"] for t in r.json())
    return task


def test_task_edit(client):
    r = client.post("/api/tasks", json={"title": _unique("Tarefa-Edicao")})
    assert r.status_code == 201
    task = r.json()

    r = client.put(
        f"/api/tasks/{task['id']}",
        json={
            "title": "Título editado",
            "description": "nova descrição",
            "type": "Feature",
            "priority": "Baixa",
            "owner": "Agente",
            "status": "review",
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["title"] == "Título editado"
    assert body["description"] == "nova descrição"
    assert body["type"] == "Feature"
    assert body["priority"] == "Baixa"
    assert body["status"] == "review"

    r = client.get(f"/api/tasks/{task['id']}")
    assert r.status_code == 200
    assert r.json()["title"] == "Título editado"


def test_task_delete(client):
    r = client.post(
        "/api/tasks",
        json={"title": _unique("Tarefa-Excluir"), "status": "backlog"},
    )
    assert r.status_code == 201
    task = r.json()
    task_id = task["id"]

    conn = sqlite3.connect(DB_PATH)
    try:
        assert conn.execute(
            "SELECT COUNT(*) FROM task_impacts WHERE task_id = ?", (task_id,)
        ).fetchone()[0] >= 0
    finally:
        conn.close()

    r = client.delete(f"/api/tasks/{task_id}")
    assert r.status_code == 204, r.text

    r = client.get(f"/api/tasks/{task_id}")
    assert r.status_code == 404

    conn = sqlite3.connect(DB_PATH)
    try:
        count = conn.execute(
            "SELECT COUNT(*) FROM task_impacts WHERE task_id = ?", (task_id,)
        ).fetchone()[0]
        total = conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()[0]
    finally:
        conn.close()
    assert count == 0, "task_impacts devem ser removidos na exclusão da tarefa"
    assert total == 0


def test_status_change(client):
    r = client.post("/api/tasks", json={"title": _unique("Tarefa-Status")})
    assert r.status_code == 201
    task = r.json()

    r = client.put(f"/api/tasks/{task['id']}", json={"status": "doing"})
    assert r.status_code == 200
    assert r.json()["status"] == "doing"

    r = client.put(f"/api/tasks/{task['id']}", json={"status": "review"})
    assert r.status_code == 200
    assert r.json()["status"] == "review"

    r = client.get("/api/tasks", params={"status": "review"})
    assert any(t["id"] == task["id"] for t in r.json())


def test_persistence_across_client_restart(client):
    r = client.post("/api/tasks", json={"title": _unique("Tarefa-Persist")})
    assert r.status_code == 201
    task = r.json()
    created_task_ids.append(task["id"])

    with TestClient(app) as second_client:
        r = second_client.get(f"/api/tasks/{task['id']}")
        assert r.status_code == 200
        assert r.json()["title"] == task["title"]


def test_sprint_create_edit(client):
    r = client.post(
        "/api/sprints",
        json={
            "name": _unique("Sprint-Criada"),
            "goal": "Estabilizar",
            "owner": "Camilla",
            "start_date": "2026-11-24",
            "end_date": "2026-12-05",
        },
    )
    assert r.status_code == 201, r.text
    sprint = r.json()
    assert sprint["name"].startswith("Sprint-Criada")
    assert sprint["goal"] == "Estabilizar"
    assert sprint["owner"] == "Camilla"
    assert sprint["start_date"] == "2026-11-24"
    assert sprint["end_date"] == "2026-12-05"

    r = client.put(
        f"/api/sprints/{sprint['id']}",
        json={"name": "Sprint editada", "owner": "Agente executor", "status": "closed"},
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Sprint editada"
    assert r.json()["owner"] == "Agente executor"
    assert r.json()["status"] == "closed"

    r = client.get("/api/sprints")
    persisted = next(item for item in r.json() if item["id"] == sprint["id"])
    assert persisted["owner"] == "Agente executor"


def test_sprint_planned_status(client):
    r = client.post(
        "/api/sprints",
        json={"name": _unique("Sprint-Planejada"), "status": "planned"},
    )
    assert r.status_code == 201, r.text
    sprint = r.json()
    assert sprint["status"] == "planned"

    r = client.get("/api/sprints")
    assert r.status_code == 200
    found = next(s for s in r.json() if s["id"] == sprint["id"])
    assert found["status"] == "planned"

    r = client.put(f"/api/sprints/{sprint['id']}", json={"status": "active"})
    assert r.status_code == 200
    assert r.json()["status"] == "active"


def test_sprint_task_association(client):
    r = client.post("/api/sprints", json={"name": _unique("Sprint-Assoc")})
    assert r.status_code == 201
    sprint = r.json()

    t1 = client.post("/api/tasks", json={"title": _unique("Tarefa-Assoc-1")}).json()
    t2 = client.post("/api/tasks", json={"title": _unique("Tarefa-Assoc-2")}).json()

    r = client.put(f"/api/tasks/{t1['id']}", json={"sprint_id": sprint["id"]})
    assert r.status_code == 200
    assert r.json()["sprint_id"] == sprint["id"]

    r = client.get("/api/tasks", params={"sprint_id": sprint["id"]})
    assert any(t["id"] == t1["id"] for t in r.json())

    r = client.put(f"/api/tasks/{t1['id']}", json={"status": "done"})
    assert r.status_code == 200
    assert r.json()["sprint_id"] == sprint["id"]

    # Concluir uma tarefa não deve removê-la da Sprint.
    r = client.get("/api/sprints")
    associated_sprint = next(item for item in r.json() if item["id"] == sprint["id"])
    assert t1["id"] in associated_sprint["task_ids"]

    r = client.put(f"/api/tasks/{t1['id']}", json={"sprint_id": None})
    assert r.status_code == 200
    assert r.json()["sprint_id"] is None
    r = client.get("/api/tasks", params={"sprint_id": sprint["id"]})
    assert not any(t["id"] == t1["id"] for t in r.json())


def test_decisions(client):
    r = client.post(
        "/api/decisions",
        json={
            "title": _unique("Decisão-Teste"),
            "choice": "Executar em sequência",
            "reason": "Diagnóstico primeiro.",
        },
    )
    assert r.status_code == 201, r.text
    decision = r.json()
    assert decision["title"].startswith("Decisão-Teste")
    assert decision["choice"] == "Executar em sequência"
    assert decision["reason"] == "Diagnóstico primeiro."

    r = client.get("/api/decisions")
    assert r.status_code == 200
    ids = [d["id"] for d in r.json()]
    assert decision["id"] in ids


def test_conflicts_detection(client):
    marker = _unique("Modulo")
    r = client.post(
        "/api/tasks",
        json={"title": _unique("Conf-T1"), "status": "doing", "modules": [f"{marker} de memória"]},
    )
    t1 = r.json()
    r = client.post(
        "/api/tasks",
        json={"title": _unique("Conf-T2"), "status": "doing", "modules": [f"{marker.lower()} de MEMÓRIA"]},
    )
    t2 = r.json()
    client.post(
        "/api/tasks",
        json={"title": _unique("Conf-T3"), "status": "backlog", "modules": [f"{marker} de memória"]},
    )
    r = client.post(
        "/api/tasks",
        json={"title": _unique("Conf-T4"), "status": "doing", "modules": [_unique("Dashboard")]},
    )
    t4 = r.json()

    r = client.get("/api/conflicts")
    assert r.status_code == 200
    conflicts = r.json()
    pairs = [{c["a"]["id"], c["b"]["id"]} for c in conflicts]
    assert any({t1["id"], t2["id"]} == p for p in pairs), f"Conflito esperado: {conflicts}"
    pair = next(c for c in conflicts if {t1["id"], t2["id"]} == {c["a"]["id"], c["b"]["id"]})
    assert any(m.lower() == f"{marker.lower()} de memória" for m in pair["shared"]), pair["shared"]
    assert not any({t4["id"]} == p for p in pairs), f"Conflito inesperado com t4: {conflicts}"


def test_error_handling(client):
    r = client.post("/api/tasks", json={"title": ""})
    assert r.status_code == 422

    r = client.post("/api/tasks", json={"title": "   "})
    assert r.status_code == 422

    r = client.post("/api/tasks", json={"title": "X", "type": "InvalidType"})
    assert r.status_code == 422

    r = client.post("/api/tasks", json={"title": "X", "sprint_id": "nao-existe"})
    assert r.status_code == 404

    r = client.put("/api/tasks/nao-existe", json={"title": "X"})
    assert r.status_code == 404

    r = client.delete("/api/tasks/nao-existe")
    assert r.status_code == 404

    r = client.get("/api/tasks/nao-existe")
    assert r.status_code == 404

    r = client.post("/api/sprints", json={"name": "   "})
    assert r.status_code == 422

    r = client.put("/api/sprints/nao-existe", json={"name": "X"})
    assert r.status_code == 404

    r = client.post("/api/decisions", json={"title": "X", "choice": "Invlida"})
    assert r.status_code == 422


def main():
    with TestClient(app) as client:
        tests = [
            test_projects,
            test_task_create,
            test_task_edit,
            test_task_delete,
            test_status_change,
            test_persistence_across_client_restart,
            test_sprint_create_edit,
            test_sprint_planned_status,
            test_sprint_task_association,
            test_decisions,
            test_conflicts_detection,
            test_error_handling,
        ]
        for test in tests:
            test(client)
            print(f"PASS: {test.__name__}")
    print("\nTodos os testes passaram.")


if __name__ == "__main__":
    try:
        main()
    finally:
        engine.dispose()
        _TEST_DATA_DIR.cleanup()
