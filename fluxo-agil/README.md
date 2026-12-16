# Fluxo Ágil — MVP (Scrumban)

Ferramenta local de gestão de desenvolvimento baseada em práticas de Scrumban.
Backend: FastAPI + SQLite. Frontend: HTML/CSS/JS servido pela própria API.

## Estrutura

```
fluxo-agil/
├── app/
│   ├── main.py              # App FastAPI; lifespan inicializa o banco no startup
│   ├── database.py          # Engine/Session do SQLite + seed do projeto PsiqueFlow
│   ├── models.py            # Modelos SQLAlchemy: projects, tasks, task_impacts, sprints, decisions
│   ├── schemas.py           # Schemas Pydantic de entrada/saída com validações
│   ├── serializers.py       # Serialização das respostas JSON
│   ├── utils.py             # new_id, now, get_first_project
│   ├── routes/
│   │   ├── projects.py      # GET /api/projects, POST /api/projects
│   │   ├── tasks.py         # GET /api/tasks, POST /api/tasks, PUT/DELETE /api/tasks/{id}, GET /api/tasks/{id}
│   │   ├── sprints.py       # GET /api/sprints, POST /api/sprints, PUT /api/sprints/{id}
│   │   ├── decisions.py     # GET /api/decisions, POST /api/decisions
│   │   └── conflicts.py     # GET /api/conflicts
│   └── static/
│       └── index.html       # Interface (baseada em fluxo_agil_mvp.html; localStorage substituído por fetch à API)
├── data/
│   └── fluxo_agil.db        # Banco SQLite criado automaticamente
├── tests/
│   └── test_api.py          # Validações obrigatórias do MVP
├── requirements.txt
├── run.bat
└── README.md
```

## Como executar

```
cd fluxo-agil
run.bat            # ou: python -m uvicorn app.main:app --reload
```

O servidor inicia em `http://127.0.0.1:8000`. O banco `data\fluxo_agil.db` é
criado automaticamente na primeira execução, e o projeto **PsiqueFlow** é
criado automaticamente se não existir.

## Banco de dados

- Local: `data\fluxo_agil.db` (em relação à raiz do projeto).
- SQLite nativo, sem configuração externa.
- FKs habilitadas via `PRAGMA foreign_keys=ON`; exclusão de tarefas remove os
  registros de `task_impacts` (cascade).

## Endpoints implementados

- Projetos: `GET /api/projects`, `POST /api/projects`
- Tarefas: `GET /api/tasks` (filtros: `project_id`, `status`, `sprint_id`),
  `POST /api/tasks` (201), `PUT /api/tasks/{id}`, `DELETE /api/tasks/{id}` (204),
  `GET /api/tasks/{id}`
- Sprint: `GET /api/sprints`, `POST /api/sprints` (201), `PUT /api/sprints/{id}`
- Decisões: `GET /api/decisions`, `POST /api/decisions` (201)
- Conflitos: `GET /api/conflicts` — retorna sobreposições de módulos/arquivos
  entre tarefas em "Em andamento" ou "Em revisão" (comparação ignora
  maiúsculas/minúsculas). Alerta de potencial conflito; não bloqueia.

Validações: título obrigatório (sem espaços em branco), tipos restritos
(Bug, Feature, Melhoria, Refatoração), prioridades (Alta, Média, Baixa),
status (backlog, doing, review, done), padrão `YYYY-MM-DD` para datas de Sprint.
Erros retornam 422/404 com mensagens compreensíveis.

## Executando os testes obrigatórios

```
cd fluxo-agil
python tests\test_api.py
```

Cobre: criação, edição, exclusão e cascade de tarefas; mudança de status;
persistência após reiniciar a aplicação; criação/edição de Sprint;
associação/remoção de tarefas da Sprint; registro de decisões; detecção de
sobreposição de módulos; tratamento de erros da API.

## Sobre o frontend

`app/static/index.html` mantém a identidade visual e o layout da referência
(`fluxo_agil_mvp.html`: quadro Kanban, modal de tarefas, planejamento de
Sprint, histórico de decisões e indicadores superiores). Toda persistência
passa por `fetch` aos endpoints da API. O uso de `localStorage` é apenas para
guardar a empresa/workspace selecionado, não para persistir dados da aplicação.

## Workspaces por empresa

Cada empresa tem um workspace isolado, com banco SQLite próprio, dados de
Projetos, Processos, Estratégia, Indicadores, documentos, planos, riscos,
indicadores e históricos separados.

Empresas disponíveis:

| Workspace id | Empresa | Banco |
|--------------|---------|-------|
| `diario-do-psique` | Diário do Psique | `data/workspaces/diario-do-psique.db` |
| `psiqueflow` | PsiqueFlow | `data/fluxo_agil.db` (banco legado preservado) |
| `agencia-cria` | Agência Cria | `data/workspaces/agencia-cria.db` |

- Seletor **Empresa** no topo de todas as telas; a escolha persiste em
  `localStorage` e é enviada no header `X-Workspace-Id`.
- API: envie `X-Workspace-Id: <workspace-id>`. O alias `?workspace_id=<id>`
  também é aceito. Sem workspace informado, usa `psiqueflow` para manter
  compatibilidade.
- Workspace inválido retorna `400`.
- Endpoints: `GET /api/workspaces`, `GET /api/workspaces/current`.
- `GET/POST/PUT/DELETE`, painéis, conflitos, sprints, processos, estratégia,
  indicadores e ocorrências são consultados e gravados somente no banco da
  empresa selecionada.
- PsiqueFlow reutiliza o banco legado. Os outros workspaces são criados e
  inicializados sob demanda. Se quiser migrar dados, faça backup e importação
  explícita; nenhum registro é movido automaticamente entre empresas.

## Módulo de Gestão por Processos e Operações

Áreas (navegação no topo de todas as telas):

- **Projetos** — `/` (Kanban, Sprints, conflitos e decisões; layout com menu
  lateral, alinhado aos demais módulos)
- **Processos** — `/processos` (arquitetura, operações, PDCA/SDCA, POPs, riscos, BPMN)
- **Atividades** — `/atividades` (tela “Minhas atividades”: produtividade do
  responsável com resumo No prazo / Em alerta / Atrasado, agrupamento por
  processo e ações rápidas de execução)
- **Estratégia** — `/estrategia` (cenários, Porter, SWOT, BSC, mapa estratégico,
  objetivos, iniciativas, planos de ação e indicadores estratégicos)
- **Indicadores** — `/indicadores` (visão transversal de KPIs, metas e tendências)

Estrutura adicionada (pacote independente, mudança estritamente aditiva):

```
app/
├── processes/
│   ├── models.py        # 15 tabelas próprias (process_nodes, activities,
│   │                    # operational_occurrences, indicators, improvement_cycles,
│   │                    # pops, checklists, risks, process_diagrams, ...)
│   ├── schemas.py       # Schemas Pydantic do módulo
│   ├── serializers.py   # Serialização JSON (ocorrências com atraso derivado)
│   ├── services.py      # Motor de recorrências + dashboard + migrações aditivas
│   ├── seed.py          # Exemplo inicial (estrutura Google Ads, sem dados fabricados)
│   └── routes/          # processes, activities, occurrences, diagrams,
│                        # indicators, cycles, documentation, risks, dashboard
└── static/
    ├── processos.html / indicadores.html
    ├── css/fa-processos.css
    ├── js/fa-core.js / fa-processos.js / fa-qualidade.js / fa-bpmn.js / fa-indicadores.js
    └── vendor/bpmn-js/  # bpmn-js 17 (editor BPMN 2.0 local, offline)
```

Conceitos-chave:

- **Recorrências**: cada atividade tem frequência própria (diária … anual ou
  personalizada). O motor (`services.generate_occurrences`) cria **ocorrências
  individuais** (`operational_occurrences`, unicidade por `activity_id +
  reference_date`). Concluir uma ocorrência **nunca a reabre** — o registro é
  preservado no histórico e a próxima execução nasce como um registro novo.
  Uma ponterlagem (`ensure_occurrences`) mantém as ocorrências em dia nas
  leituras, apenas adicionando o que falta.
- **Independência dos módulos**: as tabelas e rotas de projetos não foram
  alteradas. Tarefas de projeto e ocorrências operacionais são entidades
  distintas; a única ponte é o vínculo explícito `project_process_links`.
- **BPMN 2.0**: editor completo (bpmn-js) com persistência do XML, propriedades
  de elemento e exportação BPMN XML / SVG / PNG.
- **PDCA/SDCA**: ciclos vinculados a processos, com fases, ações, logs de
  alterações e ligação com indicadores, atividades e ocorrências.
- **Dados reais**: dashboard e indicadores são calculados a partir dos
  registros; o seed cria apenas estrutura e metas, nunca resultados.

## Módulo de Gestão Estratégica

Pacote `app/strategy/` (mesma arquitetura do módulo de processos — aditivo):

- **Identidade**: missão, visão, valores, vantagem competitiva, escopo, ambição
- **Cenários**: avaliação de ambientes internos/externos e projeções
  (tendências, incertezas, premissas, impacto, probabilidade)
- **Forças de Porter**: as cinco forças com intensidade, pontuação e implicações
- **SWOT (FOFA)**: itens por quadrante com relevância + **cruzamento**
  interna × externa que classifica a estratégia (ofensiva, retenção,
  superação, defensiva) e **gera iniciativas vinculadas aos itens**
- **BSC**: objetivos estratégicos (OEs) nas quatro perspectivas, temas
  estratégicos e **mapa estratégico** com relações causa-efeito
- **Iniciativas estratégicas (IEs)**: origem SWOT/manual/cenário/Porter,
  prioridade derivada de impacto × esforço, vínculo a OEs
- **Planos de ação** para OEs e IEs, com etapas, responsáveis e progresso
- **Indicadores estratégicos** com meta, linha de base, polaridade e
  histórico de resultados reais
- **Vínculo estratégia → operação**: cada OE pode estar ligado a processos
  do módulo de Processos (ponte explícita `objective_process_links`)

Endpoints sob `/api/strategy/...` + `/api/strategy-dashboard`.

## Testes

```
cd fluxo-agil
python tests\test_api.py                  # módulo de projetos (12 testes)
python tests\test_process_api.py          # módulo de processos (16 testes)
python tests\test_strategy_api.py         # módulo de estratégia (10 testes)
python tests\test_workspace_api.py        # isolamento multi-workspace (6 testes)
python tests\test_my_activities_api.py    # Minhas atividades (6 testes)
```

A suite de processos cobre: hierarquia e classificação, fichas, exclusão
protegida, atividades/tarefas, **recorrências com histórico imutável**,
mudança de frequência, indicadores e resultados, ciclos PDCA/SDCA, riscos,
POPs e checklists, diagramas BPMN, dashboard, independência entre módulos,
persistência após reinício e tratamento de erros.

## Problemas conhecidos

- No ambiente local, a porta 8000 já pode estar ocupada por outro serviço
  ("Radar Profissional"); se for o caso, inicie o Fluxo Ágil em outra porta,
  ex.: `python -m uvicorn app.main:app --port 8010`.
- Testes usam `fastapi.testclient` (requer `httpx`, já instalado).

## Limpeza de dados e seed de demonstração

O seed de processos de demonstração (Google Ads) roda **apenas na primeira
execução**, quando o banco ainda não existe. Depois disso, nada é recriado
automaticamente — uma limpeza de dados não é desfeita no próximo startup.

Os dados apagados ficam em `data/backups/<data-hora>/`. Para restaurar um
backup, basta substituir o arquivo `.db` correspondente com o servidor parado.
