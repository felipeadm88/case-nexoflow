"""Exemplo de implementação inicial (seção 13 da especificação).

Semeia a estrutura de processos do wireframe + a família de operação de
Google Ads (Marketing e Aquisição de Clientes › Gestão de Tráfego Pago) com
suas atividades, rotinas, tarefas e indicadores.

IMPORTANTE: semeia apenas ESTRUTURA (cadastros, rotinas e metas configuradas).
Nenhum resultado de indicador, execução ou ciclo é inventado — o dashboard e
os indicadores exibem exclusivamente registros reais do uso do sistema.
"""

import json

from sqlalchemy import select

from app.database import SessionLocal
from app.processes.models import (
    Activity,
    ActivityTask,
    Checklist,
    Indicator,
    Pop,
    ProcessNode,
)
from app.utils import new_id, now


def _node(name, node_type, process_class, parent_id=None, code=None,
         owner=None, objective=None, purpose=None, customer=None,
         description=None, status="ativo"):
    return ProcessNode(
        id=new_id(),
        code=code,
        name=name,
        node_type=node_type,
        parent_id=parent_id,
        process_class=process_class,
        description=description,
        objective=objective,
        purpose=purpose,
        customer=customer,
        owner=owner,
        status=status,
        created_at=now(),
        updated_at=now(),
    )


def seed_process_examples() -> bool:
    """Executa uma única vez, quando não há nenhum processo cadastrado."""
    db = SessionLocal()
    try:
        exists = db.execute(select(ProcessNode).limit(1)).scalars().first()
        if exists is not None:
            return False

        timestamp = now()
        today = timestamp[:10]

        # ------------------------------------------------- arquitetura base
        cat_gestao = _node(
            "Processos de Gestão", "categoria", "gestao",
            objective="Direcionar, planejar e controlar a organização.")
        cat_principais = _node(
            "Processos Principais", "categoria", "principal",
            objective="Entregar valor diretamente ao cliente.")
        cat_apoio = _node(
            "Processos de Apoio", "categoria", "apoio",
            objective="Fornecer recursos, infraestrutura e suporte.")
        db.add_all([cat_gestao, cat_principais, cat_apoio])
        db.flush()

        gestao_nodes = [
            ("Planejamento e Estratégia", "Metas, direcionamento e governança."),
            ("Gestão de Indicadores", "Monitoramento de resultados e metas."),
            ("Melhoria Contínua", "Ciclos PDCA e SDCA da organização."),
        ]
        for name, purpose in gestao_nodes:
            db.add(_node(name, "processo", "gestao", cat_gestao.id,
                         purpose=purpose))

        principais_nodes = [
            ("Aquisição de Leads", "Captação de oportunidades comerciais."),
            ("Atendimento e Qualificação", "Relacionamento inicial com leads."),
            ("Conversão", "Agendamento e fechamento comercial."),
            ("Entrega do Serviço", "Prestação do serviço / atendimento."),
        ]
        for name, purpose in principais_nodes:
            db.add(_node(name, "processo", "principal", cat_principais.id,
                         purpose=purpose))

        grupo_mkt = _node(
            "Gestão Comercial e Marketing", "grupo", "apoio", cat_apoio.id,
            purpose="Atração e aquisição de clientes.")
        tecnologia = _node(
            "Tecnologia e Sistemas", "processo", "apoio", cat_apoio.id,
            purpose="Infraestrutura e suporte de sistemas.")
        financeiro = _node(
            "Financeiro e Administração", "processo", "apoio", cat_apoio.id,
            purpose="Suporte administrativo e financeiro.")
        db.add_all([grupo_mkt, tecnologia, financeiro])
        db.flush()

        # -------------------------------------- família Google Ads (spec 13)
        mkt = _node(
            "Marketing e Aquisição de Clientes", "processo", "apoio",
            grupo_mkt.id, code="MKT-01",
            objective="Gerar oportunidades comerciais qualificadas por meio "
                      "de campanhas de publicidade digital.",
            purpose="Transformar investimento em mídia em leads qualificados.",
            customer="Equipe comercial (cliente interno)",
            description="Processo permanente de aquisição de clientes via "
                        "mídia paga, monitorado e melhorado continuamente.")
        db.add(mkt)
        db.flush()

        trafego = _node(
            "Gestão de Tráfego Pago", "subprocesso", "apoio", mkt.id,
            code="MKT-01.01",
            objective="Gerar oportunidades comerciais qualificadas por meio "
                      "de campanhas de publicidade digital.",
            purpose="Planejar, configurar, monitorar e otimizar campanhas de "
                    "Google Ads.",
            customer="Equipe comercial (cliente interno)",
            description="Operação recorrente de Google Ads.")
        conteudo = _node(
            "Gestão de Conteúdo", "subprocesso", "apoio", mkt.id, code="MKT-01.02",
            purpose="Produzir conteúdos que sustentam as campanhas.")
        landing = _node(
            "Gestão de Landing Pages", "subprocesso", "apoio", mkt.id, code="MKT-01.03",
            purpose="Construir e manter páginas de conversão.")
        cro = _node(
            "Otimização de Conversões", "subprocesso", "apoio", mkt.id, code="MKT-01.04",
            purpose="Melhorar continuamente as taxas de conversão.")
        db.add_all([trafego, conteudo, landing, cro])
        db.flush()

        # ------------------------------------------------------- atividades
        def activity(name, frequency, order, tasks=None, checklist=None,
                     due_offset=0, duration="30 min", description=None):
            return Activity(
                id=new_id(),
                process_id=trafego.id,
                name=name,
                description=description,
                owner="Camilla",
                order_index=order,
                frequency=frequency,
                start_date=today,
                due_offset_days=due_offset,
                estimated_duration=duration,
                instructions=None,
                checklist_json=(
                    json.dumps(checklist, ensure_ascii=False)
                    if checklist else None
                ),
                completion_criteria="Execução registrada com resultado e "
                                    "evidências na ocorrência.",
                evidence_required="Registro de tela ou relatório da plataforma.",
                status="ativa",
                created_at=timestamp,
                updated_at=timestamp,
                tasks=[
                    ActivityTask(
                        id=new_id(),
                        name=task_name,
                        order_index=task_index,
                        created_at=timestamp,
                    )
                    for task_index, task_name in enumerate(tasks or [])
                ],
            )

        activities = [
            activity(
                "Planejar campanhas", "mensal", 1,
                tasks=["Definir objetivos do período", "Definir orçamento previsto",
                       "Selecionar campanhas ativas"],
                description="Definir objetivos, verbas e escopo das campanhas "
                            "do período.",
                due_offset=2, duration="2 h"),
            activity(
                "Configurar campanhas", "quinzenal", 2,
                tasks=["Criar grupos de anúncios", "Configurar segmentação",
                       "Configurar lances"],
                due_offset=1, duration="1 h"),
            activity(
                "Monitorar campanhas", "diaria", 3,
                checklist=[
                    {"label": "Conferir aprovação dos anúncios", "required": True},
                    {"label": "Verificar gasto do dia", "required": True},
                    {"label": "Conferir alertas da plataforma", "required": True},
                    {"label": "Checar volume de leads do dia", "required": False},
                ],
                tasks=["Conferir orçamento da campanha X",
                       "Verificar aprovação dos anúncios"],
                description="Monitorar desempenho diário, alertas e gastos.",
                due_offset=0, duration="15 min"),
            activity(
                "Revisar palavras-chave", "semanal", 4,
                checklist=[
                    {"label": "Analisar termos de pesquisa", "required": True},
                    {"label": "Incluir termos negativos", "required": True},
                    {"label": "Testar novos termos", "required": False},
                ],
                tasks=["Revisar palavras-chave"],
                due_offset=1, duration="45 min"),
            activity(
                "Otimizar anúncios", "semanal", 5,
                tasks=["Testar novos títulos", "Pausar anúncios de baixa CTR"],
                due_offset=1, duration="45 min"),
            activity(
                "Controlar orçamento", "semanal", 6,
                tasks=["Conferir orçamento da campanha X", "Ajustar lances"],
                description="Revisão semanal de orçamento e lances.",
                due_offset=1, duration="30 min"),
            activity(
                "Analisar conversões", "mensal", 7,
                tasks=["Verificar conversões", "Mapear origem dos leads"],
                due_offset=3, duration="1 h"),
            activity(
                "Elaborar relatórios", "mensal", 8,
                checklist=[
                    {"label": "Consolidar métricas do período", "required": True},
                    {"label": "Atualizar relatório mensal", "required": True},
                    {"label": "Enviar ao responsável", "required": True},
                ],
                tasks=["Atualizar relatório mensal"],
                description="Relatório gerencial mensal da operação.",
                due_offset=3, duration="1 h"),
            activity(
                "Avaliar desempenho", "mensal", 9,
                tasks=["Comparar resultados com as metas",
                       "Registrar aprendizados"],
                due_offset=4, duration="1 h"),
        ]
        db.add_all(activities)

        # ------------------------------------------------------- indicadores
        indicators = [
            ("Custo por Lead (CPL)", "Investimento em campanhas / leads gerados",
             "R$", "menor_melhor", "20,00",
             "Acompanhar o custo de aquisição de cada oportunidade."),
            ("Custo por Aquisição (CPA)", "Investimento total / clientes conquistados",
             "R$", "menor_melhor", "60,00",
             "Acompanhar o custo de cada cliente conquistado."),
            ("Taxa de conversão", "Leads convertidos / leads gerados × 100",
             "%", "maior_melhor", "5,0",
             "Medir a qualidade dos leads gerados."),
            ("ROAS", "Receita atribuída / investimento em mídia",
             "x", "maior_melhor", "4,0",
             "Medir o retorno do investimento em publicidade."),
            ("Volume de leads", "Contagem de leads gerados no período",
             "un.", "maior_melhor", "120",
             "Acompanhar o volume de oportunidades."),
        ]
        for name, formula, unit, polarity, target, objective in indicators:
            db.add(Indicator(
                id=new_id(),
                process_id=trafego.id,
                name=name,
                description=objective,
                objective=objective,
                formula=formula,
                unit=unit,
                polarity=polarity,
                target_value=target,
                frequency="mensal",
                owner="Camilla",
                data_source="Google Ads e planilha comercial",
                status="ativo",
                created_at=timestamp,
                updated_at=timestamp,
            ))

        # ------------------------------------------- POPs e checklists base
        db.add(Pop(
            id=new_id(),
            code="POP-MKT-01",
            title="Monitoramento de campanhas de Google Ads",
            process_id=trafego.id,
            objective="Padronizar a rotina diária de monitoramento das campanhas.",
            scope="Todas as campanhas ativas de mídia paga.",
            owner="Camilla",
            materials="Acesso ao Google Ads, planilha de monitoramento.",
            steps_json=json.dumps([
                "Acessar a conta do Google Ads",
                "Conferir alertas e notificações",
                "Verificar gasto e desempenho do dia anterior",
                "Registrar anormalidades e encaminhar",
            ], ensure_ascii=False),
            execution_criteria="Executar até o início da tarde, todos os dias úteis.",
            quality_criteria="Nenhum alerta crítico sem tratamento registrado.",
            records="Planilha de monitoramento diário.",
            elaboration_date=today,
            version="1.0",
            approval_status="aprovado",
            created_at=timestamp,
            updated_at=timestamp,
        ))
        db.add(Checklist(
            id=new_id(),
            name="Revisão semanal de campanhas",
            process_id=trafego.id,
            items_json=json.dumps([
                {"label": "Termos de pesquisa revisados", "required": True},
                {"label": "Termos negativos atualizados", "required": True},
                {"label": "Orçamento conferido", "required": True},
                {"label": "Anúncios de baixo desempenho pausados", "required": True},
                {"label": "Novos testes de anúncios criados", "required": False},
                {"label": "Lances ajustados", "required": True},
                {"label": "Landing pages ativas conferidas", "required": True},
                {"label": "Relatório semanal atualizado", "required": False},
            ], ensure_ascii=False),
            owner="Camilla",
            created_at=timestamp,
            updated_at=timestamp,
        ))

        db.commit()
        return True
    finally:
        db.close()
