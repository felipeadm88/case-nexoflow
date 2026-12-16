"""Testes do módulo de Gestão Estratégica (Fluxo Ágil).

Execução: python tests/test_strategy_api.py

Cobre: identidade (missão/visão/valores), cenários, Forças de Porter, SWOT
com cruzamento e geração de iniciativas, objetivos estratégicos (BSC),
mapa estratégico (relações causa-efeito), vínculo com processos, iniciativas
estratégicas, planos de ação com etapas, indicadores estratégicos com metas e
resultados, dashboard e persistência.
"""

import os
import sys
import tempfile
import uuid
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

_TEST_DATA_DIR = tempfile.TemporaryDirectory(prefix="fluxo-agil-strategy-tests-")
os.environ["FLUXO_AGIL_DB_PATH"] = str(Path(_TEST_DATA_DIR.name) / "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402


def _unique(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _make_objective(client, **extra):
    body = {"title": _unique("OE"), "perspective": "financeira"}
    body.update(extra)
    r = client.post("/api/strategy/objectives", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_profile(client):
    r = client.get("/api/strategy/profile")
    assert r.status_code == 200
    assert r.json()["mission"] is None

    r = client.put("/api/strategy/profile", json={
        "mission": "Cuidar de pessoas", "vision": "Referência em terapia",
        "values": "Ética, ciência, acolhimento",
    })
    assert r.status_code == 200
    assert r.json()["mission"] == "Cuidar de pessoas"

    r = client.get("/api/strategy/profile")
    assert r.json()["vision"] == "Referência em terapia"


def test_scenarios_and_porter(client):
    r = client.post("/api/strategy/scenarios", json={
        "name": "Expansão de mercado", "scenario_type": "externo",
        "trends": "Digitalização do atendimento",
        "impact": "alto", "probability": "media",
        "implications": "Ampliar canais digitais",
    })
    assert r.status_code == 201
    scenario = r.json()
    assert scenario["impact"] == "alto"

    r = client.put(f"/api/strategy/scenarios/{scenario['id']}",
                   json={"probability": "alta"})
    assert r.json()["probability"] == "alta"

    # cinco forças garantidas + avaliação
    r = client.get("/api/strategy/porter")
    forces = r.json()
    assert len(forces) == 5
    keys = {f["force_key"] for f in forces}
    assert {"novos_entrantes", "fornecedores", "clientes", "substitutos",
            "rivalidade"} == keys

    r = client.put(f"/api/strategy/porter/{forces[0]['id']}",
                   json={"intensity": "alta", "score": 5,
                         "implications": "Barreiras baixas"})
    assert r.json()["intensity"] == "alta"
    assert r.json()["score"] == 5

    assert client.delete(
        f"/api/strategy/scenarios/{scenario['id']}").status_code == 204


def test_swot_crossing_and_initiative_generation(client):
    """Cruzamento SWOT classifica a estratégia e gera iniciativa vinculada."""
    r = client.post("/api/strategy/swot", json={
        "quadrant": "forca", "title": "Equipe clínica qualificada",
        "weight": 5,
    })
    forca = r.json()
    r = client.post("/api/strategy/swot", json={
        "quadrant": "oportunidade", "title": "Crescimento de planos online",
        "weight": 4,
    })
    oportunidade = r.json()
    r = client.post("/api/strategy/swot", json={
        "quadrant": "ameaca", "title": "Nova regulamentação", "weight": 3,
    })
    ameaca = r.json()

    # cruzamento válido: força × oportunidade => ofensiva
    r = client.post("/api/strategy/crossings", json={
        "item_a_id": forca["id"], "item_b_id": oportunidade["id"],
        "assessment": "Usar a equipe para liderar o online",
    })
    assert r.status_code == 201
    crossing = r.json()
    assert crossing["strategy_type"] == "ofensiva"
    assert crossing["item_a_title"] == "Equipe clínica qualificada"

    # cruzamento inválido: dois fatores externos
    r = client.post("/api/strategy/crossings", json={
        "item_a_id": oportunidade["id"], "item_b_id": ameaca["id"],
    })
    assert r.status_code == 422

    # gerar iniciativa a partir do cruzamento (vinculada aos dois itens)
    obj = _make_objective(client, perspective="clientes")
    r = client.post(
        f"/api/strategy/crossings/{crossing['id']}/initiative",
        json={"title": "Lançar atendimento online",
              "objective_id": obj["id"], "impact": 5, "effort": 2},
    )
    assert r.status_code == 201
    initiative = r.json()
    assert initiative["origin"] == "swot"
    assert initiative["crossing_id"] == crossing["id"]
    assert set(initiative["swot_item_ids"]) == {forca["id"], oportunidade["id"]}
    assert initiative["priority"] == "alta", "impacto 5 / esforço 2 => prioridade alta"


def test_objectives_bsc_and_map_links(client):
    aprendizado = _make_objective(client, perspective="aprendizado",
                                  title=_unique("Capacitar equipe"))
    clientes = _make_objective(client, perspective="clientes",
                               title=_unique("Satisfazer clientes"))
    financeira = _make_objective(client, perspective="financeira",
                                 title=_unique("Crescer receita"))

    # mapa estratégico: aprendizado -> clientes -> financeira
    r = client.post("/api/strategy/objective-links", json={
        "from_objective_id": aprendizado["id"],
        "to_objective_id": clientes["id"],
    })
    assert r.status_code == 201
    r = client.post("/api/strategy/objective-links", json={
        "from_objective_id": clientes["id"],
        "to_objective_id": financeira["id"],
    })
    assert r.status_code == 201
    # vínculo duplicado e auto-relação bloqueados
    assert client.post("/api/strategy/objective-links", json={
        "from_objective_id": clientes["id"],
        "to_objective_id": financeira["id"],
    }).status_code == 409
    assert client.post("/api/strategy/objective-links", json={
        "from_objective_id": clientes["id"],
        "to_objective_id": clientes["id"],
    }).status_code == 422

    r = client.get(f"/api/strategy/objectives/{clientes['id']}")
    data = r.json()
    assert len(data["links_from"]) == 1
    assert len(data["links_to"]) == 1

    # vínculo objetivo <-> processo da operação (ponte explícita)
    processes = client.get("/api/processes").json()
    assert processes, "estrutura de processos deve existir (seed)"
    r = client.post(
        f"/api/strategy/objectives/{financeira['id']}/process-links",
        json={"process_id": processes[0]["id"], "note": "alinhamento"},
    )
    assert r.status_code == 201
    r = client.get(
        f"/api/strategy/objective-process-links?objective_id={financeira['id']}")
    assert len(r.json()) == 1


def test_initiatives_with_swot_links(client):
    item = client.post("/api/strategy/swot", json={
        "quadrant": "fraqueza", "title": _unique("Fraqueza"),
    }).json()
    obj = _make_objective(client, perspective="processos")
    r = client.post("/api/strategy/initiatives", json={
        "title": _unique("IE"), "origin": "manual",
        "objective_id": obj["id"], "impact": 3, "effort": 3,
        "swot_item_ids": [item["id"]], "progress": 10,
    })
    assert r.status_code == 201
    initiative = r.json()
    assert initiative["swot_item_ids"] == [item["id"]]
    assert initiative["priority"] == "media"

    r = client.put(f"/api/strategy/initiatives/{initiative['id']}",
                   json={"status": "em_andamento", "progress": 50})
    assert r.json()["status"] == "em_andamento"
    assert r.json()["progress"] == 50

    r = client.get(f"/api/strategy/initiatives?objective_id={obj['id']}")
    assert len(r.json()) == 1


def test_action_plans_with_items(client):
    obj = _make_objective(client, perspective="processos")
    r = client.post("/api/strategy/plans", json={
        "title": _unique("Plano"), "objective_id": obj["id"],
        "priority": "alta",
        "items": [
            {"description": "Mapear jornada atual", "responsible": "Camilla"},
            {"description": "Desenhar novo fluxo", "responsible": "Equipe"},
        ],
    })
    assert r.status_code == 201
    plan = r.json()
    assert len(plan["items"]) == 2
    assert plan["progress"] == 0

    # concluir a primeira etapa recalcula o progresso
    first = plan["items"][0]
    r = client.put(f"/api/strategy/plan-items/{first['id']}",
                   json={"status": "concluida"})
    assert r.json()["status"] == "concluida"
    assert r.json()["done_at"] is not None

    r = client.get(f"/api/strategy/plans/{plan['id']}")
    data = r.json()
    assert data["done"] == 1
    assert data["progress"] == 50

    # adicionar etapa preserva as existentes
    items = [{"description": i["description"], "responsible": i["responsible"]}
             for i in data["items"]]
    items.append({"description": "Validar com clientes"})
    r = client.put(f"/api/strategy/plans/{plan['id']}", json={"items": items})
    assert len(r.json()["items"]) == 3

    assert client.delete(
        f"/api/strategy/plans/{plan['id']}").status_code == 204


def test_strategy_indicators_with_targets_and_results(client):
    obj = _make_objective(client, perspective="financeira")
    r = client.post("/api/strategy/indicators", json={
        "objective_id": obj["id"], "name": "Receita recorrente",
        "formula": "MRR do período", "unit": "R$", "polarity": "maior_melhor",
        "target_value": "50000", "baseline_value": "30000",
        "frequency": "mensal",
    })
    assert r.status_code == 201
    ind = r.json()
    assert ind["results"] == []
    assert ind["performance"] == "sem_dados"

    for value, period in [("28000", "2026-10"), ("52000", "2026-11")]:
        assert client.post(f"/api/strategy/indicators/{ind['id']}/results",
                           json={"reference_date": f"{period}-05",
                                 "reference_period": period,
                                 "value": value}).status_code == 201

    r = client.get(f"/api/strategy/indicators/{ind['id']}")
    data = r.json()
    assert [x["value"] for x in data["results"]] == ["28000", "52000"]
    assert data["performance"] == "na_meta"

    # histórico imutável: remoção de um resultado não reescreve os demais
    last = data["results"][-1]
    assert client.delete(
        f"/api/strategy/indicator-results/{last['id']}").status_code == 204
    r = client.get(f"/api/strategy/indicators/{ind['id']}")
    assert [x["value"] for x in r.json()["results"]] == ["28000"]


def test_strategy_dashboard_real_data(client):
    dash = client.get("/api/strategy-dashboard").json()
    kpis = dash["kpis"]
    assert kpis["objectives_active"] > 0
    assert kpis["swot_items"] > 0
    assert set(dash["bsc"].keys()) == {
        "financeira", "clientes", "processos", "aprendizado"}
    assert len(dash["porter"]) == 5

    # os contadores batem com as listagens reais
    objectives = client.get("/api/strategy/objectives").json()
    assert kpis["objectives_active"] == len(
        [o for o in objectives if o["status"] == "ativo"])


def test_persistence_across_restart(client):
    obj = _make_objective(client, title=_unique("Persistido"))
    with TestClient(app) as second_client:
        r = second_client.get(f"/api/strategy/objectives/{obj['id']}")
        assert r.status_code == 200
        assert r.json()["title"] == obj["title"]
        r = second_client.get("/api/strategy/profile")
        assert r.status_code == 200


def test_validation_errors(client):
    assert client.post("/api/strategy/objectives",
                       json={"title": "   "}).status_code == 422
    assert client.get("/api/strategy/objectives/nao-existe").status_code == 404
    assert client.put("/api/strategy/scenarios/nao-existe",
                      json={"name": "X"}).status_code == 404
    assert client.post("/api/strategy/crossings", json={
        "item_a_id": "nao-existe", "item_b_id": "tambem-nao",
    }).status_code == 404
    assert client.post("/api/strategy/plans", json={
        "title": "X", "objective_id": "nao-existe",
    }).status_code == 404
    assert client.post("/api/strategy/indicators", json={
        "name": "X", "objective_id": "nao-existe",
    }).status_code == 404


def main():
    with TestClient(app) as client:
        tests = [
            test_profile,
            test_scenarios_and_porter,
            test_swot_crossing_and_initiative_generation,
            test_objectives_bsc_and_map_links,
            test_initiatives_with_swot_links,
            test_action_plans_with_items,
            test_strategy_indicators_with_targets_and_results,
            test_strategy_dashboard_real_data,
            test_persistence_across_restart,
            test_validation_errors,
        ]
        for test in tests:
            test(client)
            print(f"PASS: {test.__name__}")
    print("\nTodos os testes do módulo de estratégia passaram.")


if __name__ == "__main__":
    try:
        main()
    finally:
        engine.dispose()
        _TEST_DATA_DIR.cleanup()
