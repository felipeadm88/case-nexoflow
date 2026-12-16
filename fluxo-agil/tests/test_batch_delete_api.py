"""Testes das operações em lote (selecionar/excluir em massa).

Execução: python tests/test_batch_delete_api.py
"""

import sys
import tempfile
import uuid
from pathlib import Path
import os

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

_TEST_DATA_DIR = tempfile.TemporaryDirectory(prefix="fluxo-agil-batch-tests-")
os.environ["FLUXO_AGIL_DB_PATH"] = str(Path(_TEST_DATA_DIR.name) / "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

MINIMAL_BPMN = """<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL"
  xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI"
  xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" id="Defs_1" targetNamespace="http://test">
  <bpmn:process id="Process_1" isExecutable="false"><bpmn:startEvent id="StartEvent_1" /></bpmn:process>
  <bpmndi:BPMNDiagram id="Diagram_1"><bpmndi:BPMNPlane id="Plane_1" bpmnElement="Process_1">
    <dc:Bounds x="0" y="0" width="100" height="100" /></bpmndi:BPMNPlane></bpmndi:BPMNDiagram>
</bpmn:definitions>"""

CHECKS = 0


def ok(cond, msg):
    global CHECKS
    CHECKS += 1
    assert cond, msg


def _unique(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _process(client, name=None, node_type="processo", parent_id=None):
    r = client.post("/api/processes", json={
        "name": name or _unique("Processo"), "node_type": node_type, "parent_id": parent_id,
    })
    assert r.status_code == 201, r.text
    return r.json()


def _activity(client, process_id):
    r = client.post("/api/activities", json={
        "process_id": process_id, "name": _unique("Atividade"),
        "frequency": "semanal", "start_date": "2026-12-01",
    })
    assert r.status_code == 201, r.text
    return r.json()


def main():
    with TestClient(app) as client:
        # --- processos: proteção sem cascade, cascata com poda de descendentes
        cat = _process(client, node_type="categoria")
        grp = _process(client, node_type="grupo", parent_id=cat["id"])
        proc = _process(client, parent_id=grp["id"])
        act = _activity(client, proc["id"])

        r = client.post("/api/processes/batch-delete", json={"ids": [proc["id"]]})
        ok(r.status_code == 409, f"sem cascade deveria ser 409, veio {r.status_code}: {r.text}")
        ok(client.get(f"/api/processes/{proc['id']}").status_code == 200, "processo preservado após 409")

        r = client.post("/api/processes/batch-delete", json={"ids": [cat["id"], proc["id"]], "cascade": True})
        ok(r.status_code == 200, r.text)
        body = r.json()
        ok(body["deleted"] == 3, f"esperava 3 nós (cat+grp+proc), veio {body}")
        ok(body["roots_deleted"] == 1, f"descendente deveria ser podado, veio {body}")
        ok(client.get(f"/api/processes/{proc['id']}").status_code == 404, "processo excluído em cascata")
        ok(client.get(f"/api/activities/{act['id']}").status_code == 404, "atividade excluída em cascata")

        # --- ids inexistentes são tolerados; lista vazia é 422
        fake = uuid.uuid4().hex
        r = client.post("/api/processes/batch-delete", json={"ids": [fake], "cascade": True})
        ok(r.status_code == 200 and r.json()["missing"] == [fake], r.text)
        r = client.post("/api/processes/batch-delete", json={"ids": []})
        ok(r.status_code == 422, f"ids vazios deveria ser 422, veio {r.status_code}")

        # --- arquivamento em lote
        p2 = _process(client)
        p3 = _process(client)
        r = client.post("/api/processes/batch-archive", json={"ids": [p2["id"], p3["id"], fake]})
        ok(r.status_code == 200 and r.json()["archived"] == 2 and r.json()["missing"] == [fake], r.text)
        got = client.get(f"/api/processes/{p2['id']}").json()
        ok(got.get("archived_at"), "processo arquivado em lote")

        # --- atividades: status + exclusão em lote
        base = _process(client)
        a1, a2 = _activity(client, base["id"]), _activity(client, base["id"])
        r = client.post("/api/activities/batch-status", json={"ids": [a1["id"], a2["id"]], "status": "inativa"})
        ok(r.status_code == 200 and r.json()["updated"] == 2, r.text)
        r = client.post("/api/activities/batch-delete", json={"ids": [a1["id"], a2["id"]]})
        ok(r.status_code == 200 and r.json()["deleted"] == 2, r.text)
        ok(client.get(f"/api/activities/{a1['id']}").status_code == 404, "atividade excluída em lote")

        host = _process(client)

        def _batch(path, payload, expect_deleted):
            r = client.post(path, json=payload)
            ok(r.status_code == 200, f"{path}: {r.text}")
            ok(r.json()["deleted"] == expect_deleted, f"{path}: {r.json()}")
            return r.json()

        ind1 = client.post("/api/indicators", json={"name": _unique("KPI"), "process_id": host["id"]}).json()
        ind2 = client.post("/api/indicators", json={"name": _unique("KPI"), "process_id": host["id"]}).json()
        _batch("/api/indicators/batch-delete", {"ids": [ind1["id"], ind2["id"]]}, 2)

        pop1 = client.post("/api/pops", json={"title": _unique("POP")}).json()
        pop2 = client.post("/api/pops", json={"title": _unique("POP")}).json()
        _batch("/api/pops/batch-delete", {"ids": [pop1["id"], pop2["id"]]}, 2)

        ck1 = client.post("/api/checklists", json={"name": _unique("Checklist")}).json()
        ck2 = client.post("/api/checklists", json={"name": _unique("Checklist")}).json()
        _batch("/api/checklists/batch-delete", {"ids": [ck1["id"], ck2["id"]]}, 2)

        risk1 = client.post("/api/risks", json={"process_id": host["id"], "title": _unique("Risco")}).json()
        risk2 = client.post("/api/risks", json={"process_id": host["id"], "title": _unique("Risco")}).json()
        _batch("/api/risks/batch-delete", {"ids": [risk1["id"], risk2["id"]]}, 2)

        diag1 = client.post("/api/diagrams", json={"process_id": host["id"], "name": _unique("Diagrama"), "bpmn_xml": MINIMAL_BPMN}).json()
        diag2 = client.post("/api/diagrams", json={"process_id": host["id"], "name": _unique("Diagrama"), "bpmn_xml": MINIMAL_BPMN}).json()
        _batch("/api/diagrams/batch-delete", {"ids": [diag1["id"], diag2["id"]]}, 2)

        cyc1 = client.post("/api/cycles", json={"process_id": host["id"], "title": _unique("Ciclo")}).json()
        cyc2 = client.post("/api/cycles", json={"process_id": host["id"], "title": _unique("Ciclo")}).json()
        _batch("/api/cycles/batch-delete", {"ids": [cyc1["id"], cyc2["id"]]}, 2)

        # --- ocorrências em lote: cancelar / iniciar / concluir / excluir (concluída ignorada)
        occ_host = _process(client)
        occ_act = _activity(client, occ_host["id"])
        occs = client.get(f"/api/occurrences?activity_id={occ_act['id']}").json()
        ok(len(occs) >= 3, f"esperava ocorrências geradas, veio {len(occs)}")
        first, second, third = occs[0], occs[1], occs[2]

        r = client.post("/api/occurrences/batch-action", json={"ids": [first["id"]], "action": "iniciar"})
        ok(r.status_code == 200 and r.json()["updated"] == 1, r.text)
        r = client.post("/api/occurrences/batch-action", json={"ids": [first["id"]], "action": "concluir"})
        ok(r.status_code == 200 and r.json()["updated"] == 1, r.text)

        r = client.post("/api/occurrences/batch-action", json={"ids": [second["id"]], "action": "cancelar"})
        ok(r.json()["updated"] == 1, r.text)

        r = client.post("/api/occurrences/batch-action",
                        json={"ids": [first["id"], third["id"]], "action": "excluir"})
        ok(r.status_code == 200, r.text)
        body = r.json()
        ok(body["deleted"] == 1 and body["skipped"] == [first["id"]], f"concluída deveria ser ignorada: {body}")
        ok(client.get(f"/api/occurrences/{first['id']}").status_code == 200, "ocorrência concluída preservada")
        ok(client.get(f"/api/occurrences/{third['id']}").status_code == 404, "ocorrência pendente excluída")

    print(f"OK — {CHECKS} verificações de exclusão/ações em lote passaram.")


if __name__ == "__main__":
    main()
