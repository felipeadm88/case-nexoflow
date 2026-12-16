"""Testes do módulo de Gestão por Processos e Operações (Fluxo Ágil).

Execução: python tests/test_process_api.py

Cobre os critérios de aceite da especificação: hierarquia e classificação de
processos, fichas, atividades e tarefas operacionais, recorrências com
ocorrências independentes e histórico imutável, indicadores com resultados
reais, ciclos PDCA/SDCA, POPs e checklists, riscos, diagramas BPMN,
dashboard com dados reais, persistência e independência em relação ao módulo
de projetos.
"""

import sys
import tempfile
import uuid
from pathlib import Path
import os

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

# Isola os testes do banco real do aplicativo.
_TEST_DATA_DIR = tempfile.TemporaryDirectory(prefix="fluxo-agil-process-tests-")
os.environ["FLUXO_AGIL_DB_PATH"] = str(Path(_TEST_DATA_DIR.name) / "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402

MINIMAL_BPMN = """<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL"
  xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI"
  xmlns:dc="http://www.omg.org/spec/DD/20100524/DC"
  id="Defs_1" targetNamespace="http://test">
  <bpmn:process id="Process_1" isExecutable="false">
    <bpmn:startEvent id="StartEvent_1" />
  </bpmn:process>
  <bpmndi:BPMNDiagram id="Diagram_1">
    <bpmndi:BPMNPlane id="Plane_1" bpmnElement="Process_1">
      <bpmndi:BPMNShape id="Shape_1" bpmnElement="StartEvent_1">
        <dc:Bounds x="100" y="100" width="36" height="36" />
      </bpmndi:BPMNShape>
    </bpmndi:BPMNPlane>
  </bpmndi:BPMNDiagram>
</bpmn:definitions>"""


def _unique(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _make_process(client, name=None, node_type="processo", parent_id=None,
                  process_class="apoio", **extra):
    body = {
        "name": name or _unique("Processo"),
        "node_type": node_type,
        "parent_id": parent_id,
        "process_class": process_class,
    }
    body.update(extra)
    r = client.post("/api/processes", json=body)
    assert r.status_code == 201, f"falha ao criar processo: {r.text}"
    return r.json()


def _make_activity(client, process_id, **extra):
    body = {
        "process_id": process_id,
        "name": _unique("Atividade"),
        "frequency": "semanal",
        "start_date": "2026-12-01",
    }
    body.update(extra)
    r = client.post("/api/activities", json=body)
    assert r.status_code == 201, f"falha ao criar atividade: {r.text}"
    return r.json()


# ------------------------------------------------------------------------


def test_seed_example(client):
    """Seção 13: exemplo inicial (estrutura real, sem resultados inventados)."""
    r = client.get("/api/processes")
    assert r.status_code == 200
    names = [p["name"] for p in r.json()]
    assert "Marketing e Aquisição de Clientes" in names
    assert "Gestão de Tráfego Pago" in names

    r = client.get("/api/activities")
    assert r.status_code == 200
    act_names = [a["name"] for a in r.json()]
    assert "Monitorar campanhas" in act_names
    assert "Elaborar relatórios" in act_names

    r = client.get("/api/indicators")
    indicators = r.json()
    assert len(indicators) >= 5
    # nenhum resultado inventado no seed
    assert all(i["results"] == [] for i in indicators), "seed não pode criar resultados"


def test_process_hierarchy(client):
    """Hierarquia flexível + classificação + árvore + pesquisa (G3)."""
    cat = _make_process(client, node_type="categoria", process_class="gestao",
                        name=_unique("Categoria"))
    proc = _make_process(client, node_type="processo", parent_id=cat["id"],
                         process_class="principal", name=_unique("ProcessoPai"),
                         code="TST-01")
    sub = _make_process(client, node_type="subprocesso", parent_id=proc["id"],
                        process_class="principal", name=_unique("Subprocesso"))

    r = client.get("/api/processes/tree")
    assert r.status_code == 200
    roots = r.json()
    node = next(n for n in roots if n["id"] == cat["id"])
    assert node["children"][0]["id"] == proc["id"]
    assert node["children"][0]["children"][0]["id"] == sub["id"]

    # filtros
    r = client.get(f"/api/processes?node_type=subprocesso&process_class=principal")
    assert sub["id"] in [p["id"] for p in r.json()]
    r = client.get(f"/api/processes?q={proc['name'][:12]}")
    assert proc["id"] in [p["id"] for p in r.json()]

    # ciclo na hierarquia é bloqueado
    r = client.put(f"/api/processes/{cat['id']}", json={"parent_id": sub["id"]})
    assert r.status_code == 422
    r = client.put(f"/api/processes/{proc['id']}", json={"parent_id": proc["id"]})
    assert r.status_code == 422


def test_process_reorder_siblings(client):
    parent = _make_process(client, node_type="categoria", name=_unique("Ordem"))
    first = _make_process(client, name=_unique("Primeiro"), parent_id=parent["id"])
    second = _make_process(client, name=_unique("Segundo"), parent_id=parent["id"])
    third = _make_process(client, name=_unique("Terceiro"), parent_id=parent["id"])

    response = client.post(
        "/api/processes/reorder",
        json={
            "parent_id": parent["id"],
            "ordered_ids": [third["id"], first["id"], second["id"]],
        },
    )
    assert response.status_code == 200, response.text

    tree = client.get("/api/processes/tree").json()
    parent_node = next(node for node in tree if node["id"] == parent["id"])
    assert [node["id"] for node in parent_node["children"]] == [
        third["id"], first["id"], second["id"]
    ]

    invalid = client.post(
        "/api/processes/reorder",
        json={"parent_id": parent["id"], "ordered_ids": [first["id"], first["id"]]},
    )
    assert invalid.status_code == 422


def test_process_sheet_fields(client):
    """Ficha completa: identificação, escopo, entradas/saídas, recursos (G3)."""
    proc = _make_process(
        client, name=_unique("Ficha"),
        objective="Objetivo teste", purpose="Finalidade teste",
        customer="Cliente interno", needs_met="Necessidade X",
        scope="Escopo teste", boundaries="Limites teste",
        inputs=["Solicitação", "Dados de campanha"],
        outputs=["Relatório", "Lead qualificado"],
        suppliers="Processo fornecedor", internal_customers="Processo cliente",
        owner="Camilla", participants="Equipe A",
        systems="Google Ads", tools="Planilha", resources="Orçamento",
        monitoring_frequency="mensal",
    )
    r = client.get(f"/api/processes/{proc['id']}")
    data = r.json()
    assert data["objective"] == "Objetivo teste"
    assert data["inputs"] == ["Solicitação", "Dados de campanha"]
    assert data["outputs"] == ["Relatório", "Lead qualificado"]
    assert data["owner"] == "Camilla"
    assert data["monitoring_frequency"] == "mensal"

    r = client.put(f"/api/processes/{proc['id']}", json={"objective": "Novo objetivo"})
    assert r.json()["objective"] == "Novo objetivo"
    assert r.json()["inputs"] == ["Solicitação", "Dados de campanha"]


def test_process_archive_and_protected_delete(client):
    """Arquivamento + exclusão protegida com tratamento de registros (G3/G11)."""
    proc = _make_process(client, name=_unique("Protegido"))
    _make_activity(client, proc["id"])

    r = client.post(f"/api/processes/{proc['id']}/archive")
    assert r.status_code == 200
    assert r.json()["archived_at"] is not None
    r = client.post(f"/api/processes/{proc['id']}/unarchive")
    assert r.json()["archived_at"] is None

    # sem confirmação: 409 descrevendo o que será afetado
    r = client.delete(f"/api/processes/{proc['id']}")
    assert r.status_code == 409
    assert "registros relacionados" in r.json()["detail"]

    # com confirmação em cascata: trata os relacionados
    r = client.delete(f"/api/processes/{proc['id']}?cascade=true")
    assert r.status_code == 200
    r = client.get(f"/api/processes/{proc['id']}")
    assert r.status_code == 404


def test_activities_tasks_and_checklist(client):
    """Atividades, tarefas operacionais e checklist padrão (G4)."""
    proc = _make_process(client, name=_unique("Ops"))
    act = _make_activity(
        client, proc["id"],
        name="Revisar campanhas teste",
        frequency="semanal",
        due_offset_days=2,
        checklist=[{"label": "Conferir gasto", "required": True},
                   {"label": "Testar anúncios", "required": False}],
        tasks=[{"name": "Conferir orçamento da campanha X"},
               {"name": "Revisar palavras-chave"}],
        completion_criteria="Registro com evidência",
    )
    assert len(act["tasks"]) == 2
    assert act["checklist"][0]["required"] is True
    assert act["due_offset_days"] == 2

    r = client.put(f"/api/activities/{act['id']}",
                   json={"name": "Revisar campanhas (v2)",
                         "tasks": [{"name": "Nova tarefa"}]})
    assert r.status_code == 200
    data = r.json()
    assert data["name"] == "Revisar campanhas (v2)"
    assert [t["name"] for t in data["tasks"]] == ["Nova tarefa"]

    r = client.get(f"/api/activities/{act['id']}")
    assert r.status_code == 200
    assert "occurrences" in r.json()

    r = client.delete(f"/api/activities/{act['id']}")
    assert r.status_code == 204


def _count_occurrences(activity_id):
    """Consulta direta ao banco: mede sem disparar a ponterlagem de geração."""
    import sqlite3

    from app.database import DB_PATH

    conn = sqlite3.connect(str(DB_PATH))
    try:
        rows = conn.execute(
            "SELECT id, reference_date, status, executed_at "
            "FROM operational_occurrences WHERE activity_id = ? "
            "ORDER BY reference_date",
            (activity_id,),
        ).fetchall()
    finally:
        conn.close()
    return rows


def test_recurrence_generates_independent_occurrences(client):
    """Coração do G5: cada execução é uma ocorrência nova, com histórico.

    - ocorrências são geradas por recorrência, com unicidade por data;
    - concluir preserva o registro (nunca reabre);
    - a próxima execução nasce como um NOVO registro.
    """
    proc = _make_process(client, name=_unique("Recorrente"))
    act = _make_activity(client, proc["id"], frequency="diaria",
                         start_date="2026-12-01", end_date="2026-12-02",
                         owner="Camilla")

    r = client.get(f"/api/occurrences?activity_id={act['id']}")
    occs = r.json()
    assert len(occs) == 2, "recorrência diária deve gerar as ocorrências do período"

    # mantém apenas a primeira ocorrência para provar a geração na conclusão
    first = sorted(occs, key=lambda o: o["reference_date"])[0]
    for occ in sorted(occs, key=lambda o: o["reference_date"])[1:]:
        assert client.delete(f"/api/occurrences/{occ['id']}").status_code == 204
    assert len(_count_occurrences(act["id"])) == 1

    # conclusão: preserva registro e gera a próxima como NOVA ocorrência
    r = client.post(f"/api/occurrences/{first['id']}/complete",
                    json={"result": "Campanhas monitoradas",
                          "evidence": "registro-de-tela.png",
                          "checklist_items": [{"label": "Conferir gasto",
                                               "required": True, "checked": True}]})
    assert r.status_code == 200
    done = r.json()
    assert done["status"] == "concluida"
    assert done["executed_at"] is not None
    assert done["result"] == "Campanhas monitoradas"
    assert done["checklist_result"][0]["checked"] is True

    rows = _count_occurrences(act["id"])
    assert len(rows) == 2, "a próxima ocorrência deve ser gerada como registro novo"
    done_row = next(row for row in rows if row[0] == done["id"])
    assert done_row[2] == "concluida", "histórico preservado (não reaberto)"
    assert done_row[3] is not None
    pending_row = [row for row in rows if row[0] != done["id"]][0]
    assert pending_row[2] == "prevista"
    assert pending_row[1] > done["reference_date"], (
        "a nova ocorrência deve referenciar o próximo período, não reabrir o anterior"
    )

    # concluir novamente é bloqueado — histórico não é reaberto
    r = client.post(f"/api/occurrences/{done['id']}/complete", json={})
    assert r.status_code == 409
    r = client.put(f"/api/occurrences/{done['id']}", json={"status": "prevista"})
    assert r.status_code == 409

    # duplicidade de referência é impossível
    r = client.post("/api/occurrences", json={
        "activity_id": act["id"],
        "reference_date": pending_row[1],
        "due_date": pending_row[1],
    })
    assert r.status_code == 409


def test_frequency_change_preserves_history(client):
    """Trocar a frequência não reescreve o histórico de ocorrências (G5)."""
    proc = _make_process(client, name=_unique("Freq"))
    act = _make_activity(client, proc["id"], frequency="semanal",
                         start_date="2026-12-01")
    before = client.get(f"/api/occurrences?activity_id={act['id']}").json()
    refs_before = sorted(o["reference_date"] for o in before)
    assert len(refs_before) >= 2

    r = client.put(f"/api/activities/{act['id']}", json={"frequency": "mensal"})
    assert r.status_code == 200

    after = client.get(f"/api/occurrences?activity_id={act['id']}").json()
    refs_after = sorted(o["reference_date"] for o in after)
    for ref in refs_before:
        assert ref in refs_after, f"ocorrência {ref} sumiu do histórico após mudança de frequência"


def test_indicators_and_real_results(client):
    """Indicadores com meta, polaridade e histórico de resultados reais (G6)."""
    proc = _make_process(client, name=_unique("KPI"))
    r = client.post("/api/indicators", json={
        "process_id": proc["id"], "name": "CPL Teste",
        "formula": "investimento / leads", "unit": "R$",
        "polarity": "menor_melhor", "target_value": "20,00",
        "frequency": "mensal", "owner": "Camilla",
    })
    assert r.status_code == 201
    ind = r.json()
    assert ind["results"] == [], "indicador novo não pode ter resultados fabricados"
    assert ind["performance"] == "sem_dados"

    for value, period in [("18,40", "2026-11"), ("25,10", "2026-12")]:
        r = client.post(f"/api/indicators/{ind['id']}/results", json={
            "reference_date": f"{period}-05", "reference_period": period, "value": value,
        })
        assert r.status_code == 201

    r = client.get(f"/api/indicators/{ind['id']}")
    data = r.json()
    assert [x["value"] for x in data["results"]] == ["18,40", "25,10"]
    assert data["latest"]["value"] == "25,10"
    assert data["performance"] == "fora_da_meta", "25,10 > meta 20,00 (menor é melhor)"

    r = client.put(f"/api/indicators/{ind['id']}", json={"target_value": "30,00"})
    assert r.json()["performance"] == "na_meta"

    # remoção de resultado preserva os demais
    last = r.json()["results"][-1]
    assert client.delete(f"/api/indicator-results/{last['id']}").status_code == 204
    r = client.get(f"/api/indicators/{ind['id']}")
    assert [x["value"] for x in r.json()["results"]] == ["18,40"]


def test_pdca_sdca_cycles(client):
    """Ciclos PDCA e SDCA vinculados a processos, com ações e histórico (G7)."""
    proc = _make_process(client, name=_unique("Ciclos"))
    r = client.post("/api/cycles", json={
        "process_id": proc["id"], "cycle_type": "pdca",
        "title": "Reduzir CPL", "problem": "CPL acima da meta",
        "current_situation": "CPL médio 25", "causes": "Poucos termos negativos",
        "goal_text": "CPL <= 20", "responsible": "Camilla",
    })
    assert r.status_code == 201
    cycle = r.json()
    assert cycle["status"] == "planejamento"

    r = client.post(f"/api/cycles/{cycle['id']}/actions", json={
        "phase": "plan", "description": "Revisar termos negativos",
        "responsible": "Camilla", "due_date": "2026-12-20",
    })
    assert r.status_code == 201
    action = r.json()
    r = client.put(f"/api/cycle-actions/{action['id']}", json={"status": "concluida"})
    assert r.json()["status"] == "concluida"
    assert r.json()["done_at"] is not None

    for phase in ["execucao", "verificacao", "agir", "encerrado"]:
        r = client.post(f"/api/cycles/{cycle['id']}/phase",
                        json={"status": phase, "note": f"para {phase}"})
        assert r.status_code == 200
        assert r.json()["status"] == phase

    r = client.get(f"/api/cycles/{cycle['id']}")
    data = r.json()
    assert data["closed_at"] is not None
    assert len(data["logs"]) >= 6, "histórico de alterações deve ser preservado"
    assert any("execucao" in log["description"] for log in data["logs"])

    # SDCA com campos de padronização
    r = client.post("/api/cycles", json={
        "process_id": proc["id"], "cycle_type": "sdca",
        "title": "Manter padrão de monitoramento",
        "standard_description": "Monitorar diariamente às 14h",
        "quality_criteria": "100% dos dias úteis",
    })
    assert r.status_code == 201
    sdca = r.json()
    assert sdca["cycle_type"] == "sdca"
    assert sdca["standard_description"] == "Monitorar diariamente às 14h"

    assert client.delete(f"/api/cycles/{sdca['id']}").status_code == 204


def test_risks_and_pdca_link(client):
    """Riscos/não conformidades e geração de PDCA a partir de ocorrência (G7)."""
    proc = _make_process(client, name=_unique("Riscos"))
    r = client.post("/api/risks", json={
        "process_id": proc["id"], "title": "Campanha pausada por rejeição",
        "risk_type": "nao_conformidade", "description": "Anúncios rejeitados",
        "cause": "Política de destinos", "impact": "Perda de tráfego",
        "probability": "media", "severity": "alta",
        "corrective_action": "Ajustar destinos", "due_date": "2026-12-15",
    })
    assert r.status_code == 201
    risk = r.json()
    assert risk["status"] == "aberta"

    r = client.put(f"/api/risks/{risk['id']}", json={"status": "resolvida",
                                                     "resolution_notes": "Destinos ajustados"})
    assert r.json()["status"] == "resolvida"
    assert r.json()["resolved_at"] is not None

    r = client.post("/api/risks", json={
        "process_id": proc["id"], "title": "Desvio de orçamento",
        "risk_type": "falha_operacional", "description": "Gasto acima do previsto",
    })
    risk2 = r.json()
    r = client.post(f"/api/risks/{risk2['id']}/to-pdca")
    assert r.status_code == 201
    cycle = r.json()
    assert cycle["cycle_type"] == "pdca"
    assert cycle["problem"] == "Gasto acima do previsto"
    r = client.get(f"/api/risks/{risk2['id']}")
    assert r.json()["cycle_id"] == cycle["id"], "risco vinculado ao PDCA gerado"


def test_pops_checklists_and_executions(client):
    """POPs, checklists e histórico de execuções de verificação (G8)."""
    proc = _make_process(client, name=_unique("Docs"))
    r = client.post("/api/pops", json={
        "title": "POP Monitoramento", "code": "POP-TESTE-01",
        "process_id": proc["id"], "objective": "Padronizar monitoramento",
        "scope": "Campanhas ativas", "owner": "Camilla",
        "materials": "Acesso ao Google Ads",
        "steps": ["Acessar conta", "Conferir alertas", "Registrar anormalidades"],
        "execution_criteria": "Diariamente", "quality_criteria": "Sem alerta crítico",
        "records": "Planilha", "elaboration_date": "2026-12-01",
        "version": "1.2", "approval_status": "aprovado",
    })
    assert r.status_code == 201
    pop = r.json()
    assert pop["steps"] == ["Acessar conta", "Conferir alertas", "Registrar anormalidades"]
    assert pop["approval_status"] == "aprovado"

    r = client.put(f"/api/pops/{pop['id']}", json={"version": "1.3",
                                                   "review_date": "2026-12-31"})
    assert r.json()["version"] == "1.3"
    assert r.json()["review_date"] == "2026-12-31"

    r = client.post("/api/checklists", json={
        "name": "Revisão semanal teste", "process_id": proc["id"],
        "owner": "Camilla",
        "items": [{"label": "Termos revisados", "required": True},
                  {"label": "Teste criado", "required": False}],
    })
    assert r.status_code == 201
    ck = r.json()
    assert len(ck["items"]) == 2

    for note in ["1ª execução", "2ª execução"]:
        r = client.post("/api/checklist-executions", json={
            "checklist_id": ck["id"],
            "items": [{"label": "Termos revisados", "required": True, "checked": True}],
            "verified_by": "Camilla", "notes": note,
        })
        assert r.status_code == 201

    r = client.get(f"/api/checklists/{ck['id']}")
    data = r.json()
    assert len(data["executions"]) == 2, "histórico de execuções não pode ser reescrito"
    assert {e["notes"] for e in data["executions"]} == {"1ª execução", "2ª execução"}


def test_bpmn_diagrams(client):
    """Diagramas BPMN 2.0 associados a processos, com XML persistido (G9)."""
    proc = _make_process(client, name=_unique("BPMN"))
    r = client.post("/api/diagrams", json={
        "process_id": proc["id"], "name": "Fluxo principal", "bpmn_xml": MINIMAL_BPMN,
    })
    assert r.status_code == 201
    diagram = r.json()
    assert diagram["bpmn_xml"] == MINIMAL_BPMN

    r = client.get(f"/api/diagrams?process_id={proc['id']}")
    listed = r.json()
    assert [d["id"] for d in listed] == [diagram["id"]]
    assert listed[0]["bpmn_xml"] is None, "listagem não precisa transportar o XML"

    r = client.get(f"/api/diagrams/{diagram['id']}")
    assert r.json()["bpmn_xml"] == MINIMAL_BPMN

    updated_xml = MINIMAL_BPMN.replace('id="Defs_1"', 'id="Defs_2"')
    r = client.put(f"/api/diagrams/{diagram['id']}",
                   json={"bpmn_xml": updated_xml, "name": "Fluxo v2"})
    assert r.json()["name"] == "Fluxo v2"
    assert "Defs_2" in r.json()["bpmn_xml"]

    assert client.delete(f"/api/diagrams/{diagram['id']}").status_code == 204


def test_dashboard_real_data(client):
    """Dashboard calculado a partir de registros reais (G10)."""
    proc = _make_process(client, name=_unique("Dash"), status="implantacao")
    act = _make_activity(client, proc["id"], frequency="diaria",
                         start_date="2026-12-01")
    occs = client.get(f"/api/occurrences?activity_id={act['id']}").json()
    assert occs

    dash = client.get("/api/process-dashboard").json()
    kpis = dash["kpis"]
    assert kpis["processes_active"] > 0
    assert kpis["processes_implantacao"] >= 1
    assert kpis["activities_planned"] >= len(occs)
    assert kpis["conformity"] is None or 0 <= kpis["conformity"] <= 100

    total_occ = len(client.get("/api/occurrences").json())
    op = dash["operational"]
    assert op["pending"] + op["running"] + op["done"] + op["cancelled"] == total_occ

    # mapa de processos reflete a classificação real
    assert any(dash["process_map"].values())
    for bucket in ("gestao", "principal", "apoio"):
        assert bucket in dash["process_map"]


def test_module_independence(client):
    """Projetos e operação não se misturam (G12 + diretriz 1 do usuário)."""
    tasks_before = client.get("/api/tasks").json()
    task_ids_before = {t["id"] for t in tasks_before}

    proc = _make_process(client, name=_unique("Independencia"))
    act = _make_activity(client, proc["id"], frequency="diaria",
                         start_date="2026-12-01")
    occs = client.get(f"/api/occurrences?activity_id={act['id']}").json()
    client.post(f"/api/occurrences/{occs[0]['id']}/complete",
                json={"result": "ok"})

    # nada do módulo de projetos foi alterado
    tasks_after = client.get("/api/tasks").json()
    assert {t["id"] for t in tasks_after} == task_ids_before
    for task in tasks_after:
        assert "occurrences" not in task

    # ocorrências operacionais não aparecem como tarefas de projeto
    for occ in client.get("/api/occurrences").json():
        assert occ["id"] not in task_ids_before

    # vínculo explícito projeto <-> processo (única ponte permitida)
    projects = client.get("/api/projects").json()
    r = client.post(f"/api/processes/{proc['id']}/project-links",
                    json={"project_id": projects[0]["id"], "note": "implantação"})
    assert r.status_code == 201
    r = client.post(f"/api/processes/{proc['id']}/project-links",
                    json={"project_id": projects[0]["id"]})
    assert r.status_code == 409, "vínculo duplicado é bloqueado"
    r = client.get(f"/api/project-links?process_id={proc['id']}")
    assert len(r.json()) == 1


def test_persistence_across_restart(client):
    """Dados do módulo sobrevivem a reinício da aplicação (G11)."""
    proc = _make_process(client, name=_unique("Persistido"))
    act = _make_activity(client, proc["id"], frequency="mensal",
                         start_date="2026-12-01")
    ind = client.post("/api/indicators", json={
        "process_id": proc["id"], "name": _unique("Ind"),
        "polarity": "maior_melhor",
    }).json()

    with TestClient(app) as second_client:
        r = second_client.get(f"/api/processes/{proc['id']}")
        assert r.status_code == 200
        assert r.json()["name"] == proc["name"]
        r = second_client.get(f"/api/activities/{act['id']}")
        assert r.status_code == 200
        r = second_client.get(f"/api/indicators/{ind['id']}")
        assert r.status_code == 200


def test_validation_and_errors(client):
    """Validação de formulários e erros compreensíveis (G11)."""
    assert client.post("/api/processes", json={"name": "   "}).status_code == 422
    assert client.get("/api/processes/nao-existe").status_code == 404
    assert client.put("/api/processes/nao-existe", json={"name": "X"}).status_code == 404

    proc = _make_process(client, name=_unique("Erros"))
    assert client.post("/api/activities", json={
        "process_id": "nao-existe", "name": "X", "start_date": "2026-12-01",
    }).status_code == 404
    assert client.post("/api/activities", json={
        "process_id": proc["id"], "name": "X",
        "start_date": "2026-12-10", "end_date": "2026-12-01",
    }).status_code == 422
    assert client.post("/api/cycles", json={
        "process_id": "nao-existe", "title": "X",
    }).status_code == 404
    assert client.post("/api/risks", json={
        "process_id": "nao-existe", "title": "X",
    }).status_code == 404
    assert client.get("/api/occurrences/nao-existe").status_code == 404


def main():
    with TestClient(app) as client:
        tests = [
            test_seed_example,
            test_process_hierarchy,
            test_process_reorder_siblings,
            test_process_sheet_fields,
            test_process_archive_and_protected_delete,
            test_activities_tasks_and_checklist,
            test_recurrence_generates_independent_occurrences,
            test_frequency_change_preserves_history,
            test_indicators_and_real_results,
            test_pdca_sdca_cycles,
            test_risks_and_pdca_link,
            test_pops_checklists_and_executions,
            test_bpmn_diagrams,
            test_dashboard_real_data,
            test_module_independence,
            test_persistence_across_restart,
            test_validation_and_errors,
        ]
        for test in tests:
            test(client)
            print(f"PASS: {test.__name__}")
    print("\nTodos os testes do módulo de processos passaram.")


if __name__ == "__main__":
    try:
        main()
    finally:
        engine.dispose()
        _TEST_DATA_DIR.cleanup()
