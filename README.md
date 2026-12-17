# NexoFlow

SaaS local de gestão que liga **estratégia → processos → operação**, por
empresa (workspace). Começou como uma ferramenta de Scrumban (quadro Kanban +
sprints) e cresceu para uma plataforma completa: arquitetura de processos com
diagramas BPMN, rotinas recorrentes com prazos, planejamento estratégico
(SWOT, BSC, cenários) e indicadores calculados dos registros reais.

> **Case de portfólio.** O código-fonte está neste repositório; os dados de
> operação reais (bancos por empresa, logs, documentos de negócio) não são
> publicados.

## O que é

Uma ferramenta única para quem opera um negócio pequeno e não quer quatro
sistemas desconectados. Tem quadro de projetos, gestão de processos (com
POPs, checklists, riscos e ciclos PDCA/SDCA), tela de atividades com o que
está no prazo, em alerta ou atrasado, módulo de estratégia e uma visão
transversal de indicadores por empresa.

## Por quê

O padrão era: estratégia num slide, processo num documento, tarefa num quadro
e indicador numa planilha — e nada conversava. Pior: número "estimado"
convencia todo mundo de que estava tudo bem. Daí duas regras de ouro do
produto: os quatro níveis moram no mesmo sistema, ligados por vínculo
explícito; e **nunca inventar número** — sem fonte, o indicador mostra
"sem dado" com o motivo, em vez de um zero confortável.

## Como

**Cada empresa isolada no seu banco.** Um arquivo SQLite próprio por
workspace; a empresa selecionada viaja em toda requisição. Um filtro
esquecido não vaza dado entre empresas — e há testes dedicados só para provar
esse isolamento.

**Histórico que não se reescreve.** Concluir uma rotina não edita o passado:
o registro concluído fica como está e a próxima execução nasce como registro
novo. Correção vira novo registro com nota, nunca edição silenciosa —
auditoria limpa por construção.

**Módulos independentes, pontes explícitas.** Projetos, processos e estratégia
são pacotes separados com tabelas próprias; a ligação entre eles é um vínculo
declarado (ex.: objetivo estratégico ↔ processo). Isso permitiu sair de um
quadro Kanban para uma plataforma sem reescrever o que já funcionava.

**Mudança validada em cadeia curta.** Antes de reportar uma alteração como
pronta: sintaxe → suíte de testes → teste no servidor real, clicando como
usuário (não só conferindo código). Aprendizado caro: teste local pode passar
com código novo enquanto o servidor roda código antigo — mudou o backend,
reinicia e retesta no ar.

## Com o que

- **Backend:** Python + FastAPI + SQLAlchemy; SQLite (um banco por workspace)
- **Frontend:** HTML/CSS/JS puro, servido pela própria API; editor BPMN 2.0 offline (bpmn-js)
- **Testes:** 5 suítes automatizadas (projetos, processos, estratégia, isolamento multi-workspace e atividades)

Rodar localmente (sem dependência externa):

```
cd fluxo-agil
run.bat     # http://127.0.0.1:8010 (ou outra porta livre)
```

Detalhes de arquitetura e endpoints em [`fluxo-agil/README.md`](fluxo-agil/README.md).

## Resultado

Em uso nos três workspaces (Diário do Psique, PsiqueFlow e Agência Cria). O
uso é medido pelos próprios indicadores do produto: ocorrências por período,
rotinas no prazo/em alerta/atrasadas, metas × resultados por empresa e
processo — sempre a partir de registros reais, nunca de estimativa. Lições
do caminho: modelar histórico imutável desde o início evita uma categoria
inteira de bugs; regra de negócio dura, virando teste, vira confiança de quem
opera.

## Galeria

| | |
|---|---|
| ![Projetos - Kanban](docs/prints/tela-projetos-kanban.png) | ![Processos - visão geral](docs/prints/tela-processos.png) |
| ![Atividades](docs/prints/tela-atividades.png) | ![Estratégia](docs/prints/tela-estrategia.png) |
| ![Indicadores](docs/prints/tela-indicadores.png) | ![KPIs](docs/prints/tela-kpis.png) |
| ![Arquitetura de processos](docs/prints/arquitetura-processos.png) | ![Editor BPMN 2.0](docs/prints/editor-bpmn.png) |
