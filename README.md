# NexoFlow 

SaaS de gestão **estratégia → processos → operação → comercial**, por empresa
(workspace). Começou como uma ferramenta de Scrumban (Kanban + Sprints) e
cresceu para uma plataforma completa de gestão operacional com indicadores
reais, diagramas BPMN e planejamento estratégico.

> **Case de portfólio.** O código-fonte está neste repositório; os dados de
> operação reais (bancos por empresa, logs, documentos de negócio) não são
> publicados.

**Stack:** Python · FastAPI · SQLAlchemy · SQLite (um banco por workspace) ·
HTML/CSS/JS puro no frontend · [bpmn-js](https://bpmn.io) (editor BPMN 2.0
offline) · Testes com `fastapi.testclient` (httpx)

---

## O problema

Quem opera um pequeno negócio acaba gerenciando estratégia em um slide,
processo em documento, tarefa em quadro e indicador em planilha — e nada
conversa. O NexoFlow une as quatro camadas em uma ferramenta local, simples
de rodar, em que o dado do indicador vem do registro real da operação (nunca
de estimativa).

## Módulos

| Módulo | O que faz |
|---|---|
| **Projetos** | Quadro Kanban, Sprints, histórico de decisões e detecção de conflitos de arquivos/módulos entre tarefas em andamento |
| **Processos** | Arquitetura de processos (categorias → processos → subprocessos), POPs, checklists, riscos, ciclos PDCA/SDCA e diagramas BPMN 2.0 |
| **Atividades** | Motor de recorrências (diária … anual ou personalizada) com ocorrências individuais e tela "Minhas atividades" com atraso derivado do prazo |
| **Estratégia** | Identidade, cenários, 5 Forças de Porter, SWOT com cruzamento que gera iniciativas, BSC com mapa estratégico (causa-efeito), planos de ação |
| **Indicadores** | KPIs transversais com meta, linha de base e histórico de resultados — calculados a partir dos registros, com vínculo explícito a processos |

## Decisões técnicas

1. **Isolamento por empresa no banco, não no código.** Cada workspace tem seu
   próprio arquivo SQLite e a identidade viaja em todo request
   (`X-Workspace-Id`). Erro de filtro não vaza dado entre empresas — o request
   sem workspace válido retorna `400`. A suite tem testes dedicados de
   isolamento multi-workspace.

2. **Histórico imutável.** Concluir uma ocorrência nunca reescreve o registro:
   o histórico é preservado e a próxima execução nasce como registro novo
   (`unicidade activity_id + reference_date`). Correção = novo registro com
   nota, nunca edição silenciosa.

3. **Nunca inventar número.** Regra do produto: fonte indisponível →
   `SEM DADO` + motivo. "Sem dado" ≠ `0`. Dashboard e indicadores são
   calculados a partir de registros reais; o seed cria apenas estrutura e
   metas.

4. **Módulos aditivos e independentes.** Projetos, processos e estratégia são
   pacotes separados com tabelas próprias; a única ponte entre domínios são
   vínculos explícitos (`project_process_links`, `objective_process_links`).
   Isso permitiu crescer de MVP para plataforma sem reescrever o que já
   funcionava.

5. **Motor de recorrências idempotente.** As ocorrências são geradas sob
   demanda de forma conservadora (`ensure_occurrences` só adiciona o que
   falta) — leituras repetidas não duplicam dados e conclusões nunca são
   sobrescritas.

6. **Validação de mudança em cadeia curta.** Toda alteração passa por:
   sintaxe → suíte de testes → teste no servidor real (HTTP/Playwright
   clicando de verdade) → relatório com evidência. Aprendizado documentado:
   TestClient pode validar código novo enquanto o servidor roda código antigo
   — mudou backend, reinicia e retesta no ar.

## Testes

```
cd fluxo-agil
python tests\test_api.py                # projetos, sprints, decisões, conflitos
python tests\test_process_api.py        # processos, recorrências, PDCA, riscos, BPMN
python tests\test_strategy_api.py       # estratégia, SWOT, BSC, iniciativas
python tests\test_workspace_api.py      # isolamento multi-workspace
python tests\test_my_activities_api.py  # minhas atividades / atrasos
```

Cobertura inclui: histórico imutável de recorrências, cascade de exclusão,
persistência após reinício, independência entre módulos e tratamento de erros
(422/404 com mensagens compreensíveis).

## Como rodar

```
cd fluxo-agil
run.bat     # sobe em http://127.0.0.1:8010 (ou porta livre)
```

Sem dependência externa: SQLite local, frontend servido pela própria API.
Detalhes de arquitetura e endpoints em [`fluxo-agil/README.md`](fluxo-agil/README.md).

## Galeria

| | |
|---|---|
| ![Projetos - Kanban](docs/prints/tela-projetos-kanban.png) | ![Processos - visão geral](docs/prints/tela-processos.png) |
| ![Atividades](docs/prints/tela-atividades.png) | ![Estratégia](docs/prints/tela-estrategia.png) |
| ![Indicadores](docs/prints/tela-indicadores.png) | ![KPIs](docs/prints/tela-kpis.png) |
| ![Arquitetura de processos](docs/prints/arquitetura-processos.png) | ![Editor BPMN 2.0](docs/prints/editor-bpmn.png) |

## O que eu aprendi com este projeto

- Modelar "histórico imutável" desde o início evita uma categoria inteira de
  bugs de concorrência e de auditoria depois.
- Regra de negócio dura ("nunca inventar indicador") vira teste — e o teste
  vira confiança para quem usa.
- Módulos aditivos com pontes explícitas escalam melhor que um monólito
  "engenhoso" — o custo de manter separado é menor que o custo de desembaraçar.
