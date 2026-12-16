"""Testes da tela de produtividade “Minhas atividades” (módulo de processos)."""

import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

_TEST_DATA_DIR = tempfile.TemporaryDirectory(prefix="fluxo-agil-myact-tests-")
os.environ["FLUXO_AGIL_DB_PATH"] = str(Path(_TEST_DATA_DIR.name) / "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import close_workspace_engines  # noqa: E402
from app.main import app  # noqa: E402
from app.workspaces import WORKSPACE_HEADER  # noqa: E402

DIARIO = "diario-do-psique"
PSIQUEFLOW = "psiqueflow"


def client_for(workspace_id):
    return TestClient(app, headers={WORKSPACE_HEADER: workspace_id})


def _make_activity(client, name, owner, start, frequency="semanal"):
    body = {
        "process_id": PROCESS_ID,
        "name": name,
        "frequency": frequency,
        "start_date": start,
        "due_offset_days": 0,
        "owner": owner,
    }
    r = client.post("/api/activities", json=body)
    assert r.status_code == 201, r.text
    return r.json()


PROCESS_ID = None


def _ensure_setup(client):
    global PROCESS_ID
    if PROCESS_ID is None:
        _setup_process_and_activities(client)


def _setup_process_and_activities(client):
    global PROCESS_ID
    r = client.post(
        "/api/processes",
        json={
            "name": "Processo de teste de produtividade",
            "node_type": "processo",
            "process_class": "principal",
        },
    )
    assert r.status_code == 201, r.text
    PROCESS_ID = r.json()["id"]

    today = date.today()
    # atividade com ocorrência já vencida (atrasada)
    _make_activity(client, "Rotina atrasada", "Camilla",
                   (today - timedelta(days=14)).isoformat(), "diaria")
    # atividade com ocorrência vencendo hoje (em alerta)
    _make_activity(client, "Rotina em alerta", "Camilla",
                   today.isoformat(), "diaria")
    # atividade com ocorrência longe do prazo (no prazo)
    _make_activity(client, "Rotina no prazo", "Camilla",
                   (today + timedelta(days=30)).isoformat(), "mensal")


def _occurrences(client):
    r = client.get("/api/occurrences", params={"process_id": PROCESS_ID})
    assert r.status_code == 200, r.text
    return r.json()


def test_summary_buckets_partition_open_items():
    with client_for(PSIQUEFLOW) as client:
        _ensure_setup(client)
        r = client.get("/api/my-activities", params={"process_id": PROCESS_ID})
        assert r.status_code == 200, r.text
        data = r.json()
        s = data["summary"]
        assert s["total"] == s["on_time"] + s["in_alert"] + s["late"], s
        assert s["total"] > 0
        assert s["late"] >= 1
        assert s["in_alert"] >= 1
        assert s["on_time"] >= 1
        assert data["alert_days"] == 2

        # buckets são mutuamente exclusivos por item
        for item in data["items"]:
            flags = sum([item["on_time"], item["in_alert"], item["late"]])
            if item["open"]:
                assert flags == 1, item


def test_responsible_filter_and_responsibles_list():
    with client_for(PSIQUEFLOW) as client:
        _ensure_setup(client)
        r = client.get("/api/my-activities", params={"process_id": PROCESS_ID})
        assert r.status_code == 200, r.text
        data = r.json()
        assert "Camilla" in data["responsibles"]

        r = client.get("/api/my-activities",
                       params={"process_id": PROCESS_ID, "responsible": "Camilla"})
        camilla = r.json()
        assert all(i["responsible"] == "Camilla" for i in camilla["items"])
        assert camilla["summary"]["total"] > 0

        r = client.get("/api/my-activities",
                       params={"process_id": PROCESS_ID, "responsible": "Ninguém"})
        assert r.json()["summary"]["total"] == 0


def test_views_filter_items():
    with client_for(PSIQUEFLOW) as client:
        _ensure_setup(client)
        base = client.get("/api/my-activities",
                          params={"process_id": PROCESS_ID}).json()
        by_status = {}
        for item in base["items"]:
            by_status.setdefault(item["status"], []).append(item["id"])

        r = client.get("/api/my-activities",
                       params={"process_id": PROCESS_ID, "view": "atraso"})
        late_ids = {i["id"] for i in r.json()["items"]}
        assert late_ids == {i["id"] for i in base["items"] if i["late"]}

        r = client.get("/api/my-activities",
                       params={"process_id": PROCESS_ID, "view": "caixa"})
        for item in r.json()["items"]:
            assert item["status"] == "prevista"

        r = client.get("/api/my-activities",
                       params={"process_id": PROCESS_ID, "view": "concluidas"})
        for item in r.json()["items"]:
            assert item["status"] == "concluida"


def test_by_process_grouping():
    with client_for(PSIQUEFLOW) as client:
        _ensure_setup(client)
        r = client.get("/api/my-activities", params={"process_id": PROCESS_ID})
        data = r.json()
        rows = [p for p in data["by_process"] if p["process_id"] == PROCESS_ID]
        assert len(rows) == 1
        row = rows[0]
        assert row["total"] == row["on_time"] + row["in_alert"] + row["late"]
        assert row["process_name"] == "Processo de teste de produtividade"
        # o painel de navegação mantém os demais processos visíveis
        assert len(data["by_process"]) >= 1
        # lista para o seletor de processo (dropdown)
        assert any(p["process_id"] == PROCESS_ID for p in data["processes"])
        assert data["process_id"] == PROCESS_ID


def test_completing_moves_item_out_of_open_summary():
    with client_for(PSIQUEFLOW) as client:
        _ensure_setup(client)
        before = client.get("/api/my-activities",
                            params={"process_id": PROCESS_ID}).json()["summary"]
        target = next(
            i for i in client.get(
                "/api/my-activities", params={"process_id": PROCESS_ID}
            ).json()["items"] if i["status"] == "prevista"
        )
        r = client.post(f"/api/occurrences/{target['id']}/complete", json={})
        assert r.status_code == 200, r.text

        after = client.get("/api/my-activities",
                           params={"process_id": PROCESS_ID}).json()["summary"]
        assert after["total"] == before["total"] - 1
        assert after["completed"] == before["completed"] + 1


def test_process_filter_lists_only_that_process():
    with client_for(PSIQUEFLOW) as client:
        _ensure_setup(client)
        # segundo processo com uma atividade própria
        r = client.post(
            "/api/processes",
            json={"name": "Segundo processo", "node_type": "processo",
                  "process_class": "apoio"},
        )
        assert r.status_code == 201, r.text
        second_id = r.json()["id"]
        r = client.post(
            "/api/activities",
            json={"process_id": second_id, "name": "Rotina do segundo",
                  "frequency": "diaria", "start_date": date.today().isoformat()},
        )
        assert r.status_code == 201, r.text

        first = client.get("/api/my-activities",
                           params={"process_id": PROCESS_ID}).json()
        assert all(i["process_id"] == PROCESS_ID for i in first["items"])
        assert first["summary"]["total"] > 0

        second = client.get("/api/my-activities",
                            params={"process_id": second_id}).json()
        assert all(i["process_id"] == second_id for i in second["items"])
        assert second["summary"]["total"] >= 1
        # o painel segue listando os dois processos para troca rápida
        ids = {p["process_id"] for p in second["by_process"]}
        assert PROCESS_ID in ids and second_id in ids


def test_workspace_isolation():
    with client_for(PSIQUEFLOW) as psiqueflow, client_for(DIARIO) as diario:
        _ensure_setup(psiqueflow)
        data = psiqueflow.get("/api/my-activities",
                              params={"process_id": PROCESS_ID}).json()
        assert data["summary"]["total"] > 0

        other = diario.get("/api/my-activities").json()
        ids = {i["id"] for i in other["items"]}
        mine = {i["id"] for i in data["items"]}
        assert not ids & mine
        assert all(
            p["process_id"] != PROCESS_ID for p in other["by_process"]
        )


if __name__ == "__main__":
    tests = [
        test_summary_buckets_partition_open_items,
        test_responsible_filter_and_responsibles_list,
        test_views_filter_items,
        test_by_process_grouping,
        test_completing_moves_item_out_of_open_summary,
        test_process_filter_lists_only_that_process,
        test_workspace_isolation,
    ]
    try:
        for test in tests:
            test()
            print(f"PASS: {test.__name__}")
        print("\nTodos os testes de Minhas atividades passaram.")
    finally:
        close_workspace_engines()
        _TEST_DATA_DIR.cleanup()
