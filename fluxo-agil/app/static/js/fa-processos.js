/* Fluxo Ágil — visões do módulo de Processos (dashboard, arquitetura, operações). */
(function () {
  'use strict';
  const F = window.FA;
  const { esc, $, fmtDate, fmtDateTime, state, api, notice } = F;

  const filters = {
    agenda: 'todas',
    calMonth: new Date(new Date().getFullYear(), new Date().getMonth(), 1)
  };

  // ============================================================ navegação
  const PROCESS_VIEW_SECTIONS = {
    visao: ['kpis', 'arquitetura', 'pdca', 'desempenho'],
    cadastro: ['cadastro', 'arquitetura'],
    bpmn: ['bpmn'],
    rotina: ['operacao'],
    kpis: ['indicadores'],
    melhoria: ['pdca', 'documentos', 'riscos']
  };
  const PROCESS_SECTION_IDS = [
    'kpis', 'arquitetura', 'pdca', 'desempenho', 'cadastro',
    'operacao', 'indicadores', 'documentos', 'riscos', 'bpmn'
  ];
  function setProcessView(view) {
    if (!PROCESS_VIEW_SECTIONS[view]) view = 'visao';
    const shown = new Set(PROCESS_VIEW_SECTIONS[view]);

    PROCESS_SECTION_IDS.forEach(id => {
      const el = $(id);
      if (el) el.classList.toggle('hidden', !shown.has(id));
    });
    document.querySelectorAll('.grid-main, .lower-grid').forEach(grid => {
      const visibleCards = [...grid.children].filter(child => !child.classList.contains('hidden'));
      grid.classList.toggle('single-visible', visibleCards.length === 1);
    });

    document.querySelectorAll('.side-link[data-pview]').forEach(link => {
      const active = link.dataset.pview === view;
      link.classList.toggle('active', active);
      link.setAttribute('aria-selected', String(active));
    });
  }

  function setupNav() {
    document.querySelectorAll('.side-link[data-pview]').forEach(btn => {
      btn.addEventListener('click', () => setProcessView(btn.dataset.pview));
    });
  
    document.querySelectorAll('#operacao .tab').forEach(tab => {
      tab.addEventListener('click', () => {
        document.querySelectorAll('#operacao .tab').forEach(t => t.classList.remove('active'));
        tab.classList.add('active');
        ['rotinas', 'agenda', 'historico'].forEach(id => {
          $('otab-' + id).classList.toggle('hidden', id !== tab.dataset.otab);
        });
      });
    });

    // navegação interna dos formulários (abas) — genérica para todos os modais
    document.querySelectorAll('.form-tabs').forEach(group => {
      const scope = group.closest('.modal-body') || document;
      group.querySelectorAll('.form-tab').forEach(tab => {
        tab.addEventListener('click', () => {
          group.querySelectorAll('.form-tab').forEach(t => t.classList.remove('active'));
          tab.classList.add('active');
          scope.querySelectorAll('[data-ftab-panel]').forEach(p => {
            p.classList.toggle('hidden', p.dataset.ftabPanel !== tab.dataset.ftab);
          });
        });
      });
    });
  }

  // ================================================= edição rápida (inline)
  async function putInline(path, body, okMsg) {
    try {
      await api.put(path, body);
      notice(okMsg, 'ok');
      await F.load();
    } catch (err) {
      notice(err.message, 'error');
      await F.load();
    }
  }

  function occurrenceSelect(o) {
    const late = o.late && o.status !== 'concluida' && o.status !== 'cancelada';
    return `<select class="row-select" data-occ-status="${o.id}" aria-label="Alterar status da ocorrência">
      ${['prevista', 'em_execucao', 'concluida', 'cancelada'].map(s =>
        `<option value="${s}" ${o.status === s ? 'selected' : ''}>${F.OCC_STATUS[s]}</option>`).join('')}
    </select>${late ? ' <span class="pill red">Atrasada</span>' : ''}`;
  }

  function wireInline(scope) {
    scope.querySelectorAll('[data-occ-status]').forEach(sel => {
      sel.addEventListener('click', e => e.stopPropagation());
      sel.addEventListener('change', async () => {
        const value = sel.value;
        if (value === 'concluida') {
          notice('Registre o resultado e as evidências para concluir a ocorrência.', false);
          openOccurrenceModal(sel.dataset.occStatus);
          await F.load();
          return;
        }
        await putInline('/api/occurrences/' + sel.dataset.occStatus,
          { status: value }, 'Status da ocorrência atualizado.');
      });
    });
    scope.querySelectorAll('[data-proc-status]').forEach(sel => {
      sel.addEventListener('click', e => e.stopPropagation());
      sel.addEventListener('change', () => putInline(
        '/api/processes/' + sel.dataset.procStatus,
        { status: sel.value }, 'Status do processo atualizado.'));
    });
    scope.querySelectorAll('[data-act-status]').forEach(sel => {
      sel.addEventListener('click', e => e.stopPropagation());
      sel.addEventListener('change', () => putInline(
        '/api/activities/' + sel.dataset.actStatus,
        { status: sel.value }, 'Status da atividade atualizado.'));
    });
    scope.querySelectorAll('[data-cycle-status]').forEach(sel => {
      sel.addEventListener('click', e => e.stopPropagation());
      sel.addEventListener('change', () => putInline(
        '/api/cycles/' + sel.dataset.cycleStatus,
        { status: sel.value }, 'Fase do ciclo atualizada.'));
    });
    scope.querySelectorAll('[data-pop-status]').forEach(sel => {
      sel.addEventListener('click', e => e.stopPropagation());
      sel.addEventListener('change', () => putInline(
        '/api/pops/' + sel.dataset.popStatus,
        { approval_status: sel.value }, 'Status do POP atualizado.'));
    });
    scope.querySelectorAll('[data-risk-status]').forEach(sel => {
      sel.addEventListener('click', e => e.stopPropagation());
      sel.addEventListener('change', () => putInline(
        '/api/risks/' + sel.dataset.riskStatus,
        { status: sel.value }, 'Status da ocorrência atualizado.'));
    });
  }

  F.wireInline = wireInline;
  F.occurrenceSelect = occurrenceSelect;

  // ================================================================ KPIs
  function renderKpis() {
    const d = state.dashboard;
    if (!d) return;
    const k = d.kpis;
    const activeLeafProcesses = state.processes.filter(p =>
      !p.archived_at && p.status === 'ativo' && ['processo', 'subprocesso'].includes(p.node_type)).length;
    $('kpiAtivos').textContent = activeLeafProcesses;
    $('kpiImplantacao').textContent = k.processes_implantacao;
    $('kpiPrevistas').textContent = k.activities_planned;
    $('kpiAtrasadas').textContent = k.activities_late;
    $('kpiConformidade').textContent = k.conformity == null ? '—' : k.conformity + '%';
    $('kpiCiclos').textContent = k.cycles_active;
  }

  // ================================================== mapa de processos
  const CLASS_META = [
    ['gestao', 'level-strategy', 'Processos de gestão · estratégicos'],
    ['principal', 'level-main', 'Processos principais · finalísticos'],
    ['apoio', 'level-support', 'Processos de apoio']
  ];

  function renderMapa() {
    const d = state.dashboard;
    const holder = $('processMap');
    if (!d) return;
    const buckets = d.process_map || {};
    const total = Object.values(buckets).reduce((acc, list) => acc + list.length, 0);
    if (!total) {
      holder.innerHTML = '<div class="empty-hint">Nenhum processo cadastrado. Use “＋ Novo processo” para criar a arquitetura.</div>';
      return;
    }
    holder.innerHTML = CLASS_META.map(([key, cls, title]) => {
      const items = buckets[key] || [];
      return `<div class="tree-level ${cls}"><h3>${title}</h3>
        <div class="tree-items">${items.length
          ? items.map(p => `<button class="tree-item" data-open-process="${p.id}">${esc(p.name)}<small>${esc(p.owner || 'Sem responsável')}${p.counts ? ' · ' + p.counts.activities + ' atividades' : ''}</small></button>`).join('')
          : '<div class="empty-hint" style="flex:1">Sem processos nesta classificação.</div>'}
        </div></div>`;
    }).join('');
    holder.querySelectorAll('[data-open-process]').forEach(el =>
      el.addEventListener('click', () => openProcessModal(el.dataset.openProcess)));
  }

  // ==================================================== ciclos (card 12.3)
  function renderCiclosCard() {
    const d = state.dashboard;
    if (!d) return;
    const s = d.cycles_summary;
    $('cicPdca').textContent = s.pdca_active;
    $('cicSdca').textContent = s.sdca_active;
    $('cicConcluidos').textContent = s.concluded;
    $('cicDesvios').textContent = s.open_risks;

    const holder = $('ciclosAtivos');
    if (!s.recent.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhum ciclo de melhoria aberto. Use “＋ Abrir ciclo”.</div>';
      return;
    }
    holder.innerHTML = s.recent.map(c => `
      <div class="improvement clickable" data-cycle="${c.id}" style="cursor:pointer">
        <label class="checkbox-row" style="margin:0"><input type="checkbox" data-bulk-check="ciclo" value="${c.id}" aria-label="Selecionar ciclo ${esc(c.title)}"> Selecionar</label>
        <strong>${esc(c.title)}</strong>
        <small>${c.cycle_type.toUpperCase()} · ${esc(F.CYCLE_STATUS[c.status] || c.status)}${c.responsible ? ' · ' + esc(c.responsible) : ''}</small>
        <select class="row-select" data-cycle-status="${c.id}" style="margin:7px 0 2px" aria-label="Alterar fase do ciclo">
          ${['planejamento', 'execucao', 'verificacao', 'agir', 'encerrado'].map(st =>
            `<option value="${st}" ${c.status === st ? 'selected' : ''}>${esc(F.CYCLE_STATUS[st])}</option>`).join('')}
        </select>
        <div class="progress wide"><i style="width:${cycleProgress(c)}%"></i></div>
      </div>`).join('');
    holder.querySelectorAll('[data-cycle]').forEach(el =>
      el.addEventListener('click', e => {
        if (e.target.closest('input,select,button')) return;
        window.FAQualidade.openCycleModal(el.dataset.cycle);
      }));
    wireInline(holder);
  }

  function cycleProgress(c) {
    const order = ['planejamento', 'execucao', 'verificacao', 'agir', 'encerrado'];
    const idx = order.indexOf(c.status);
    return Math.max(8, Math.round(((idx + 1) / order.length) * 100));
  }

  // ================================================== desempenho (12.4)
  function renderDesempenho() {
    const d = state.dashboard;
    if (!d) return;
    const op = d.operational;
    $('depPendentes').textContent = op.pending;
    $('depAtrasadas').textContent = op.late;
    $('depConcluidas').textContent = op.done;
    $('depForaMeta').textContent = d.indicators_off_target.length;
    $('depOcorrencias').textContent = d.risks.open;

    const holder = $('proximasOcorrencias');
    const rows = op.upcoming;
    if (!rows.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhuma ocorrência prevista.</div>';
      return;
    }
    holder.innerHTML = `<table class="compact"><thead><tr>
      <th>Ocorrência</th><th>Referência</th><th>Prazo</th><th>Responsável</th><th>Status</th></tr></thead>
      <tbody>${rows.map(o => `
        <tr class="clickable" data-occ="${o.id}">
          <td>${esc(occLabel(o))}</td>
          <td>${fmtDate(o.reference_date)}</td>
          <td>${fmtDate(o.due_date)}</td>
          <td>${esc(o.responsible || '—')}</td>
          <td>${occurrenceSelect(o)}</td>
        </tr>`).join('')}
      </tbody></table>`;
    holder.querySelectorAll('[data-occ]').forEach(el =>
      el.addEventListener('click', () => openOccurrenceModal(el.dataset.occ)));
    wireInline(holder);
  }

  function occLabel(o) {
    const act = state.activities.find(a => a.id === o.activity_id);
    return act ? act.name : 'Ocorrência';
  }

  // ============================================ cadastro de processos
  function renderTabelaProcessos() {
    const holder = $('tabelaProcessos');
    const nodes = state.processes
      .filter(p => !p.archived_at && ['processo', 'subprocesso'].includes(p.node_type))
      .slice()
      .sort((a, b) => (a.code || '').localeCompare(b.code || '') || a.name.localeCompare(b.name));
    if (!nodes.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhum processo cadastrado.</div>';
      return;
    }
    const rows = nodes;
    holder.innerHTML = `<table class="compact"><thead><tr>
      <th class="bulk-col"><input type="checkbox" data-bulk-all aria-label="Selecionar todos"></th>
      <th>Processo</th><th>Nível</th><th>Status</th></tr></thead>
      <tbody>${rows.map(p => `
        <tr class="clickable" data-open-process="${p.id}">
          <td class="bulk-col"><input type="checkbox" data-bulk-check="processo" value="${p.id}" aria-label="Selecionar ${esc(p.name)}"></td>
          <td>${esc(p.code ? p.code + ' — ' : '')}${esc(p.name)}</td>
          <td><span class="pill gray">${esc(F.NODE_TYPES[p.node_type] || p.node_type)}</span></td>
          <td><select class="row-select" data-proc-status="${p.id}" aria-label="Alterar status do processo">
            <option value="ativo" ${p.status === 'ativo' ? 'selected' : ''}>Ativo</option>
            <option value="implantacao" ${p.status === 'implantacao' ? 'selected' : ''}>Em implantação</option>
            <option value="inativo" ${p.status === 'inativo' ? 'selected' : ''}>Inativo</option>
          </select></td>
        </tr>`).join('')}
      </tbody></table>`;
    holder.querySelectorAll('[data-open-process]').forEach(el =>
      el.addEventListener('click', e => {
        if (e.target.closest('input,select,button')) return;
        openProcessModal(el.dataset.openProcess);
      }));
    wireInline(holder);
  }

  // =============================================== operação (atividades)
  function renderOperacao() {
    const select = $('operacaoProcesso');
    const bpmnSelect = $('bpmnProcessoSelecionado');
    const keep = state.selectedProcessId;
    F.fillProcessSelect(select, { allowEmpty: false, emptyLabel: 'Selecione um processo' });
    if (keep) select.value = keep;
    if (!select.value && select.options.length) select.value = select.options[0].value;
    state.selectedProcessId = select.value || null;

    if (bpmnSelect) {
      F.fillProcessSelect(bpmnSelect, { allowEmpty: false, emptyLabel: 'Selecione um processo' });
      bpmnSelect.value = state.selectedProcessId || '';
    }

    const proc = state.processes.find(p => p.id === state.selectedProcessId);
    $('operacaoTitulo').textContent = proc ? `Rotina: ${proc.name}` : 'Rotina';
    $('operacaoStatus').textContent = proc
      ? (proc.status === 'ativo' ? 'Processo ativo' : proc.status === 'implantacao' ? 'Em implantação' : 'Inativo')
      : 'Selecione um processo';
    $('operacaoStatus').className = 'pill ' + (proc && proc.status === 'ativo' ? 'green' : 'orange');

    renderAtividades();
    renderAgenda();
    renderHistorico();
    renderDiagramas();
    window.FAQualidade.renderProcessCards();
  }

  function activitiesOfSelected() {
    return state.activities.filter(a => a.process_id === state.selectedProcessId)
      .sort((a, b) => a.order_index - b.order_index || a.name.localeCompare(b.name));
  }

  function renderAtividades() {
    const holder = $('listaAtividades');
    const acts = activitiesOfSelected();
    const monthLabel = new Date().toLocaleDateString('pt-BR', { month: 'long', year: 'numeric' });
    $('rotinasLabel').textContent = `Rotinas recorrentes · ${monthLabel.charAt(0).toUpperCase() + monthLabel.slice(1)}`;
    if (!acts.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhuma rotina recorrente cadastrada para este processo.</div>';
      return;
    }
    holder.innerHTML = acts.map(a => {
      const st = a.stats || { done: 0, total: 0, late: 0, next: null };
      const pct = st.total ? Math.round((st.done / st.total) * 100) : 0;
      let pill;
      if (st.late > 0) pill = `<span class="pill red">${st.late} atrasada(s)</span>`;
      else if (st.next) pill = `<span class="pill blue">Próxima: ${fmtDate(st.next.reference_date)}</span>`;
      else pill = '<span class="pill green">Em dia</span>';
      return `<div class="activity has-bulk clickable" data-activity="${a.id}">
        <input type="checkbox" data-bulk-check="atividade" value="${a.id}" aria-label="Selecionar rotina ${esc(a.name)}">
        <div><strong>${esc(a.name)}</strong>
          <small>${esc(F.FREQ[a.frequency] || a.frequency)}${a.owner ? ' · Responsável: ' + esc(a.owner) : ''}${st.next ? ' · Prazo: ' + fmtDate(st.next.due_date) : ''}</small></div>
        ${pill}
        <div class="progress" title="${st.done}/${st.total} executadas"><i style="width:${pct}%"></i></div>
        <div class="badge-row" style="grid-column:1/-1">
          <button class="btn small" data-occ-list="${a.id}">Ocorrências (${st.total})</button>
          <button class="btn small" data-edit-activity="${a.id}">Editar</button>
          <select class="row-select" data-act-status="${a.id}" aria-label="Alterar status da atividade">
            <option value="ativa" ${a.status === 'ativa' ? 'selected' : ''}>Ativa</option>
            <option value="inativa" ${a.status === 'inativa' ? 'selected' : ''}>Inativa</option>
          </select>
        </div>
      </div>`;
    }).join('');

    holder.querySelectorAll('[data-activity]').forEach(el =>
      el.addEventListener('click', e => {
        if (e.target.closest('button,input') || e.target.closest('select')) return;
        openActivityModal(el.dataset.activity);
      }));
    holder.querySelectorAll('[data-edit-activity]').forEach(el =>
      el.addEventListener('click', () => openActivityModal(el.dataset.editActivity)));
    holder.querySelectorAll('[data-occ-list]').forEach(el =>
      el.addEventListener('click', () => {
        const act = state.activities.find(a => a.id === el.dataset.occList);
        const occs = state.occurrences.filter(o => o.activity_id === el.dataset.occList)
          .sort((a, b) => b.reference_date.localeCompare(a.reference_date));
        F.openList(`Ocorrências — ${act ? act.name : ''}`,
          'Cada execução é um registro histórico próprio.',
          occs.slice(0, 40).map(o => ({
            occ: o,
            html: `<strong>${esc(occLabel(o))} · ${fmtDate(o.reference_date)}</strong>
              <small>Prazo ${fmtDate(o.due_date)} · ${esc(F.occStatusLabel(o))}${o.executed_at ? ' · executada em ' + fmtDateTime(o.executed_at) : ''}</small>`
          })),
          item => openOccurrenceModal(item.occ.id));
      }));
    wireInline(holder);
  }

  // ================================================================ agenda
  function renderAgenda() {
    renderCalendario();
    renderAgendaLista();
  }

  function occurrencesOfSelected() {
    const ids = new Set(activitiesOfSelected().map(a => a.id));
    return state.occurrences.filter(o => ids.has(o.activity_id));
  }

  function renderCalendario() {
    const holder = $('calendario');
    const m = filters.calMonth;
    $('calTitulo').textContent = m.toLocaleDateString('pt-BR', { month: 'long', year: 'numeric' })
      .replace(/^./, c => c.toUpperCase());
    const first = new Date(m.getFullYear(), m.getMonth(), 1);
    const startPad = (first.getDay() + 6) % 7; // segunda = 0
    const daysInMonth = new Date(m.getFullYear(), m.getMonth() + 1, 0).getDate();
    const occs = occurrencesOfSelected();
    const today = F.todayISO();

    let html = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom']
      .map(d => `<div class="cal-head">${d}</div>`).join('');
    for (let i = 0; i < startPad; i++) html += '<div class="cal-day muted"></div>';
    for (let day = 1; day <= daysInMonth; day++) {
      const iso = `${m.getFullYear()}-${String(m.getMonth() + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
      const dayOccs = occs.filter(o => o.reference_date === iso);
      html += `<div class="cal-day ${iso === today ? 'today' : ''}">
        <strong>${day}</strong>
        ${dayOccs.slice(0, 4).map(o => {
          const cls = o.late ? 'atrasada' : o.status;
          return `<span class="cal-chip ${cls}" data-occ="${o.id}" title="${esc(occLabel(o))}">${esc(occLabel(o))}</span>`;
        }).join('')}
      </div>`;
    }
    holder.innerHTML = html;
    holder.querySelectorAll('[data-occ]').forEach(el =>
      el.addEventListener('click', () => openOccurrenceModal(el.dataset.occ)));
  }

  function renderAgendaLista() {
    const holder = $('agendaLista');
    let occs = occurrencesOfSelected()
      .sort((a, b) => a.due_date.localeCompare(b.due_date));
    const f = filters.agenda;
    if (f === 'atrasada') occs = occs.filter(o => o.late);
    else if (f !== 'todas') occs = occs.filter(o => o.status === f);
    if (!occs.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhuma ocorrência neste filtro.</div>';
      return;
    }
    holder.innerHTML = occs.slice(0, 25).map(o => `
      <div class="activity has-bulk clickable" data-occ="${o.id}">
        <input type="checkbox" data-bulk-check="ocorrencia" value="${o.id}" aria-label="Selecionar ocorrência de ${esc(occLabel(o))}">
        <div><strong>${esc(occLabel(o))}</strong>
          <small>Referência ${fmtDate(o.reference_date)} · Prazo ${fmtDate(o.due_date)} · ${esc(o.responsible || 'Sem responsável')}</small></div>
        ${occurrenceSelect(o)}
        <div class="progress"></div>
      </div>`).join('');
    holder.querySelectorAll('[data-occ]').forEach(el =>
      el.addEventListener('click', e => {
        if (e.target.closest('select,input')) return;
        openOccurrenceModal(el.dataset.occ);
      }));
    wireInline(holder);
  }

  // =============================================================== histórico
  function renderHistorico() {
    const holder = $('historicoLista');
    const status = $('histStatus').value;
    const de = $('histDe').value;
    const ate = $('histAte').value;
    let occs = occurrencesOfSelected().slice().sort((a, b) => b.reference_date.localeCompare(a.reference_date));
    if (status === 'atrasada') occs = occs.filter(o => o.late);
    else if (status) occs = occs.filter(o => o.status === status);
    else occs = occs.filter(o => o.status !== 'prevista' || o.late);
    if (de) occs = occs.filter(o => o.reference_date >= de);
    if (ate) occs = occs.filter(o => o.reference_date <= ate);

    if (!occs.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhuma execução registrada neste período.</div>';
      return;
    }
    holder.innerHTML = `<table class="compact"><thead><tr>
      <th class="bulk-col"><input type="checkbox" data-bulk-all aria-label="Selecionar todos"></th>
      <th>Rotina</th><th>Referência</th><th>Prazo</th><th>Executada em</th><th>Status</th><th>Resultado</th></tr></thead>
      <tbody>${occs.map(o => `
        <tr class="clickable" data-occ="${o.id}">
          <td class="bulk-col"><input type="checkbox" data-bulk-check="ocorrencia" value="${o.id}" aria-label="Selecionar ocorrência de ${esc(occLabel(o))}"></td>
          <td>${esc(occLabel(o))}</td>
          <td>${fmtDate(o.reference_date)}</td>
          <td>${fmtDate(o.due_date)}</td>
          <td>${o.executed_at ? fmtDateTime(o.executed_at) : '—'}</td>
          <td>${occurrenceSelect(o)}</td>
          <td>${esc((o.result || '—').slice(0, 60))}</td>
        </tr>`).join('')}
      </tbody></table>`;
    holder.querySelectorAll('[data-occ]').forEach(el =>
      el.addEventListener('click', e => {
        if (e.target.closest('input,select')) return;
        openOccurrenceModal(el.dataset.occ);
      }));
    wireInline(holder);
  }

  // =============================================================== diagramas
  function renderDiagramas() {
    const holder = $('listaDiagramas');
    const list = state.diagrams.filter(d => d.process_id === state.selectedProcessId);
    if (!list.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhum diagrama BPMN para este processo. Crie o mapeamento do fluxo.</div>';
      return;
    }
    holder.innerHTML = list.map(d => `
      <div class="activity has-bulk clickable" data-diagram="${d.id}">
        <input type="checkbox" data-bulk-check="diagrama" value="${d.id}" aria-label="Selecionar diagrama ${esc(d.name)}">
        <div><strong>${esc(d.name)}</strong><small>Atualizado em ${fmtDateTime(d.updated_at)}</small></div>
        <span class="pill blue">BPMN 2.0</span>
        <button class="btn small" data-open-diagram="${d.id}">Abrir editor</button>
      </div>`).join('');
    holder.querySelectorAll('[data-open-diagram]').forEach(el =>
      el.addEventListener('click', e => {
        e.stopPropagation();
        window.FABpmn.open(el.dataset.openDiagram);
      }));
    holder.querySelectorAll('[data-diagram]').forEach(el =>
      el.addEventListener('click', e => {
        if (e.target.closest('input,button')) return;
        window.FABpmn.open(el.dataset.diagram);
      }));
  }

  // ============================================== modal: ficha de processo
  function allNodesFlat() {
    const out = [];
    (function walk(list) {
      list.forEach(n => { out.push(n); walk(n.children || []); });
    })(state.tree);
    return out;
  }

  function openProcessModal(id) {
    const node = id ? state.processes.find(p => p.id === id) : null;
    $('processoModalTitle').textContent = node ? node.name : 'Novo processo';
    $('processoErro').classList.add('hidden');
    $('processoId').value = node ? node.id : '';

    const parents = allNodesFlat().filter(n => n.id !== id);
    $('processoPai').innerHTML = '<option value="">— (nível raiz)</option>'
      + parents.map(n => `<option value="${n.id}">${esc(F.NODE_TYPES[n.node_type] || n.node_type)} · ${esc(n.name)}</option>`).join('');

    $('processoNome').value = node?.name || '';
    $('processoCodigo').value = node?.code || '';
    $('processoNivel').value = node?.node_type || 'processo';
    $('processoTipo').value = node?.process_class || '';
    $('processoStatus').value = node?.status || 'ativo';
    $('processoPai').value = node?.parent_id || '';
    $('processoResponsavel').value = node?.owner || '';
    $('processoDescricao').value = node?.description || '';
    $('processoParticipantes').value = node?.participants || '';
    $('processoObjetivo').value = node?.objective || '';
    $('processoFinalidade').value = node?.purpose || '';
    $('processoCliente').value = node?.customer || '';
    $('processoNecessidades').value = node?.needs_met || '';
    $('processoEscopo').value = node?.scope || '';
    $('processoLimites').value = node?.boundaries || '';
    $('processoFornecedores').value = node?.suppliers || '';
    $('processoClientesInternos').value = node?.internal_customers || '';
    $('processoResponsavel2').value = node?.owner || '';
    $('processoExecutores').value = node?.participants || '';
    $('processoSistemas').value = node?.systems || '';
    $('processoFerramentas').value = node?.tools || '';
    $('processoRecursos').value = node?.resources || '';
    $('processoFreqMonitoramento').value = node?.monitoring_frequency || '';
    $('processoUltimaRevisao').value = node?.last_review_at ? fmtDateTime(node.last_review_at) : '—';
    F.fillRows('processoEntradas', node?.inputs || []);
    F.fillRows('processoSaidas', node?.outputs || []);

    // aba desempenho
    const inds = state.indicators.filter(i => i.process_id === id);
    $('processoIndicadores').innerHTML = inds.length
      ? inds.map(i => `<div class="activity"><div><strong>${esc(i.name)}</strong><small>${esc(i.formula || '')}</small></div>
          <span class="pill ${F.PERF[i.performance][1]}">${F.PERF[i.performance][0]}</span><span></span></div>`).join('')
      : '<div class="empty-hint">Sem indicadores vinculados.</div>';
    const pops = state.pops.filter(p => p.process_id === id);
    $('processoPops').innerHTML = pops.length
      ? pops.map(p => `<div class="activity"><div><strong>${esc(p.title)}</strong><small>Versão ${esc(p.version)} · ${esc(p.approval_status)}</small></div><span></span><span></span></div>`).join('')
      : '<div class="empty-hint">Sem POPs vinculados.</div>';
    const risks = state.risks.filter(r => r.process_id === id && r.status !== 'resolvida' && r.status !== 'cancelada');
    $('processoRiscos').innerHTML = risks.length
      ? risks.map(r => `<div class="activity"><div><strong>${esc(r.title)}</strong><small>${esc(r.risk_type)} · ${esc(r.severity || '—')}</small></div>
          ${F.statusPill(r.status)}<span></span></div>`).join('')
      : '<div class="empty-hint">Sem riscos abertos.</div>';
    renderProcessRoutines(id);

    $('processoArquivar').style.display = node ? '' : 'none';
    $('processoExcluir').style.display = node ? '' : 'none';

    // abre na primeira aba
    const firstTab = document.querySelector('#processoTabs .form-tab');
    if (firstTab) firstTab.click();
    F.openModal('modalProcesso');
  }

  function renderProcessRoutines(processId) {
    const holder = $('processoRotinas');
    if (!holder) return;
    if (!processId) {
      holder.innerHTML = '<div class="empty-hint">Salve o processo para vincular rotinas.</div>';
      return;
    }
    const routines = state.activities
      .filter(activity => activity.process_id === processId)
      .sort((a, b) => (a.order_index || 0) - (b.order_index || 0)
        || a.name.localeCompare(b.name, 'pt-BR'));
    holder.innerHTML = routines.length
      ? routines.map(activity => `
        <div class="activity">
          <div><strong>${esc(activity.name)}</strong>
            <small>${esc(activity.code || 'Sem código')} · ${esc(F.FREQ[activity.frequency] || activity.frequency)} · ${activity.task_count || 0} tarefa(s)</small>
          </div>
          ${F.statusPill(activity.status)}
          <button class="btn small" type="button" data-edit-process-routine="${activity.id}">Editar rotina</button>
        </div>`).join('')
      : '<div class="empty-hint">Este processo ainda não possui rotinas.</div>';
    holder.querySelectorAll('[data-edit-process-routine]').forEach(button =>
      button.addEventListener('click', () => openActivityModal(button.dataset.editProcessRoutine)));
  }

  async function salvarProcesso() {
    const id = $('processoId').value;
    const body = {
      name: $('processoNome').value,
      code: $('processoCodigo').value || null,
      node_type: $('processoNivel').value,
      parent_id: $('processoPai').value || null,
      process_class: $('processoTipo').value || null,
      status: $('processoStatus').value,
      description: $('processoDescricao').value || null,
      objective: $('processoObjetivo').value || null,
      purpose: $('processoFinalidade').value || null,
      customer: $('processoCliente').value || null,
      needs_met: $('processoNecessidades').value || null,
      scope: $('processoEscopo').value || null,
      boundaries: $('processoLimites').value || null,
      inputs: F.readRows('processoEntradas'),
      outputs: F.readRows('processoSaidas'),
      suppliers: $('processoFornecedores').value || null,
      internal_customers: $('processoClientesInternos').value || null,
      owner: $('processoResponsavel').value || $('processoResponsavel2').value || null,
      participants: $('processoParticipantes').value || $('processoExecutores').value || null,
      systems: $('processoSistemas').value || null,
      tools: $('processoFerramentas').value || null,
      resources: $('processoRecursos').value || null,
      monitoring_frequency: $('processoFreqMonitoramento').value || null
    };
    try {
      const saved = id ? await api.put('/api/processes/' + id, body) : await api.post('/api/processes', body);
      F.closeModal('modalProcesso');
      notice(id ? 'Processo atualizado.' : 'Processo cadastrado.', 'ok');
      state.selectedProcessId = saved.id;
      await F.load();
    } catch (err) {
      const box = $('processoErro');
      box.textContent = err.message;
      box.classList.remove('hidden');
    }
  }

  async function arquivarProcesso() {
    const id = $('processoId').value;
    if (!id) return;
    if (!confirm('Arquivar este processo? Ele sai das listagens ativas e o histórico é preservado.')) return;
    try {
      await api.post(`/api/processes/${id}/archive`);
      F.closeModal('modalProcesso');
      notice('Processo arquivado.', 'ok');
      await F.load();
    } catch (err) { notice(err.message, 'error'); }
  }

  async function excluirProcesso() {
    const id = $('processoId').value;
    if (!id) return;
    if (!confirm('Excluir definitivamente este processo?')) return;
    try {
      await api.del('/api/processes/' + id);
      F.closeModal('modalProcesso');
      notice('Processo excluído.', 'ok');
      await F.load();
    } catch (err) {
      if (/registros relacionados/.test(err.message)) {
        if (confirm(err.message + '\n\nCONFIRME a exclusão em cascata (removerá os registros relacionados).')) {
          try {
            await api.del(`/api/processes/${id}?cascade=true`);
            F.closeModal('modalProcesso');
            notice('Processo excluído em cascata.', 'ok');
            await F.load();
          } catch (err2) { notice(err2.message, 'error'); }
        }
      } else {
        notice(err.message, 'error');
      }
    }
  }

  // ============================================== modal: árvore completa
  function renderArvore() {
    const holder = $('arvoreCompleta');
    const term = ($('arvoreBusca').value || '').trim().toLowerCase();
    let draggingNodeId = null;

    function matches(n) {
      if (!term) return true;
      return (n.name || '').toLowerCase().includes(term)
        || (n.code || '').toLowerCase().includes(term)
        || (n.children || []).some(matches)
        || (n.activities || []).some(a => (a.name || '').toLowerCase().includes(term));
    }

    function nodeHtml(n, level) {
      const open = term ? true : (level < 3);
      return `<div class="tree-node" data-tree-node="${n.id}">
        <div class="tree-row" data-node="${n.id}">
          <input type="checkbox" data-bulk-check="processo" value="${n.id}" aria-label="Selecionar ${esc(n.name)} e tudo abaixo">
          <button class="tree-drag-handle" type="button" draggable="true" data-drag-node="${n.id}" aria-label="Arrastar ${esc(n.name)} para reordenar" title="Arraste para reordenar neste nível">⠿</button>
          <span class="caret" data-caret="${n.id}">${(n.children || []).length || (n.activities || []).length ? (open ? '▾' : '▸') : '·'}</span>
          <span class="node-name">${esc(n.code ? n.code + ' — ' : '')}${esc(n.name)}</span>
          <span class="node-meta">${F.NODE_TYPES[n.node_type] || ''}</span>
          ${F.classPill(n.process_class)}
          ${F.statusPill(n.status)}
          <button class="btn small" data-add-child="${n.id}">＋ filho</button>
        </div>
        <div class="tree-children ${open ? '' : 'collapsed'}" data-children="${n.id}">
          ${(n.activities || []).map(a => `
            <div class="tree-row" data-edit-activity="${a.id}" style="background:#fafbfe">
              <input type="checkbox" data-bulk-check="atividade" value="${a.id}" aria-label="Selecionar atividade ${esc(a.name)}">
              <span class="caret">↻</span>
              <span class="node-name">${esc(a.name)}</span>
              <span class="node-meta">${esc(F.FREQ[a.frequency] || a.frequency)} · ${a.task_count} tarefa(s)</span>
            </div>`).join('')}
          ${(n.children || []).filter(matches).map(c => nodeHtml(c, level + 1)).join('')}
        </div>
      </div>`;
    }

    const roots = (state.tree || []).filter(matches);
    holder.innerHTML = roots.length
      ? roots.map(n => nodeHtml(n, 0)).join('')
      : '<div class="empty-hint">Nenhum nó encontrado.</div>';

    holder.querySelectorAll('[data-caret]').forEach(el =>
      el.addEventListener('click', e => {
        e.stopPropagation();
        const box = holder.querySelector(`[data-children="${el.dataset.caret}"]`);
        if (!box) return;
        box.classList.toggle('collapsed');
        el.textContent = box.classList.contains('collapsed') ? '▸' : '▾';
      }));
    holder.querySelectorAll('[data-node]').forEach(el =>
      el.addEventListener('click', e => {
        if (e.target.closest('button,input,select') || e.target.closest('[data-caret]')) return;
        openProcessModal(el.dataset.node);
      }));
    holder.querySelectorAll('[data-add-child]').forEach(el =>
      el.addEventListener('click', e => {
        e.stopPropagation();
        F.closeModal('modalArquitetura');
        openProcessModal(null);
        $('processoPai').value = el.dataset.addChild;
        const parent = allNodesFlat().find(node => node.id === el.dataset.addChild);
        const childType = {
          categoria: 'grupo',
          grupo: 'processo',
          processo: 'subprocesso',
          subprocesso: 'subprocesso'
        };
        $('processoNivel').value = childType[parent?.node_type] || 'processo';
        $('processoTipo').value = parent?.process_class || '';
      }));
    holder.querySelectorAll('[data-edit-activity]').forEach(el =>
      el.addEventListener('click', e => {
        if (e.target.closest('input')) return;
        openActivityModal(el.dataset.editActivity);
      }));

    holder.querySelectorAll('[data-drag-node]').forEach(handle => {
      handle.addEventListener('dragstart', event => {
        const node = handle.closest('[data-tree-node]');
        if (!node) return;
        draggingNodeId = handle.dataset.dragNode;
        event.dataTransfer.effectAllowed = 'move';
        event.dataTransfer.setData('text/plain', draggingNodeId);
        node.classList.add('dragging');
      });
      handle.addEventListener('dragend', () => {
        draggingNodeId = null;
        holder.querySelectorAll('.dragging').forEach(node => node.classList.remove('dragging'));
        holder.querySelectorAll('.drop-before,.drop-after').forEach(row =>
          row.classList.remove('drop-before', 'drop-after'));
      });
    });
    holder.querySelectorAll('.tree-row[data-node]').forEach(row => {
      row.addEventListener('dragover', event => {
        if (!draggingNodeId) return;
        event.preventDefault();
        event.dataTransfer.dropEffect = 'move';
        const bounds = row.getBoundingClientRect();
        const after = event.clientY > bounds.top + bounds.height / 2;
        row.classList.toggle('drop-before', !after);
        row.classList.toggle('drop-after', after);
      });
      row.addEventListener('dragleave', event => {
        if (!row.contains(event.relatedTarget)) row.classList.remove('drop-before', 'drop-after');
      });
      row.addEventListener('drop', async event => {
        event.preventDefault();
        row.classList.remove('drop-before', 'drop-after');
        const draggedId = event.dataTransfer.getData('text/plain');
        const targetId = row.dataset.node;
        if (!draggedId || draggedId === targetId) return;
        const nodes = allNodesFlat();
        const dragged = nodes.find(node => node.id === draggedId);
        const target = nodes.find(node => node.id === targetId);
        if (!dragged || !target) return;
        if ((dragged.parent_id || null) !== (target.parent_id || null)) {
          notice('A reordenação mantém os itens no mesmo nível. Para mover de nível, edite “Processo superior”.', 'error');
          return;
        }
        const siblings = dragged.parent_id
          ? (nodes.find(node => node.id === dragged.parent_id)?.children || [])
          : state.tree;
        const orderedIds = siblings.map(node => node.id).filter(id => id !== draggedId);
        const targetIndex = orderedIds.indexOf(targetId);
        const bounds = row.getBoundingClientRect();
        const after = event.clientY > bounds.top + bounds.height / 2;
        orderedIds.splice(targetIndex + (after ? 1 : 0), 0, draggedId);
        try {
          await api.post('/api/processes/reorder', {
            parent_id: dragged.parent_id || null,
            ordered_ids: orderedIds
          });
          await F.load();
          renderArvore();
          notice('Ordem da estrutura atualizada.', 'ok');
        } catch (err) {
          notice(err.message, 'error');
        }
      });
    });
  }

  // ============================================== modal: atividade
  function openActivityModal(id) {
    const act = id ? state.activities.find(a => a.id === id) : null;
    $('atividadeModalTitle').textContent = act ? act.name : 'Nova rotina recorrente';
    $('atividadeErro').classList.add('hidden');
    $('atividadeId').value = act ? act.id : '';
    F.fillProcessSelect($('atividadeProcesso'), { allowEmpty: false, emptyLabel: 'Selecione...' });
    $('atividadeProcesso').value = act ? act.process_id : (state.selectedProcessId || '');
    $('atividadeNome').value = act?.name || '';
    $('atividadeDescricao').value = act?.description || '';
    $('atividadeCodigo').value = act?.code || '';
    $('atividadeResponsavel').value = act?.owner || '';
    $('atividadeExecutores').value = act?.executors || '';
    $('atividadeFrequencia').value = act?.frequency || 'semanal';
    $('atividadeIntervalo').value = act?.custom_interval_days || '';
    $('atividadePrazo').value = act?.due_offset_days ?? 0;
    $('atividadeDuracao').value = act?.estimated_duration || '';
    $('atividadeInicio').value = act?.start_date || F.todayISO();
    $('atividadeFim').value = act?.end_date || '';
    $('atividadeOrdem').value = act?.order_index ?? 0;
    $('atividadeInstrucoes').value = act?.instructions || '';
    $('atividadeRecursos').value = act?.resources || '';
    $('atividadeCriterio').value = act?.completion_criteria || '';
    $('atividadeEvidencias').value = act?.evidence_required || '';
    $('atividadeStatus').value = act?.status || 'ativa';
    F.fillRows('atividadeChecklist', act?.checklist || []);
    F.fillRows('atividadeTarefas', act?.tasks || []);
    toggleCustomInterval();
    $('atividadeExcluir').style.display = act ? '' : 'none';
    F.openModal('modalAtividade');
  }

  function toggleCustomInterval() {
    $('campoIntervaloCustom').classList.toggle('hidden', $('atividadeFrequencia').value !== 'custom');
  }

  async function salvarAtividade() {
    const id = $('atividadeId').value;
    const body = {
      name: $('atividadeNome').value,
      process_id: $('atividadeProcesso').value,
      description: $('atividadeDescricao').value || null,
      code: $('atividadeCodigo').value || null,
      owner: $('atividadeResponsavel').value || null,
      executors: $('atividadeExecutores').value || null,
      frequency: $('atividadeFrequencia').value,
      custom_interval_days: $('atividadeFrequencia').value === 'custom'
        ? Number($('atividadeIntervalo').value || 1) : null,
      due_offset_days: Number($('atividadePrazo').value || 0),
      estimated_duration: $('atividadeDuracao').value || null,
      start_date: $('atividadeInicio').value,
      end_date: $('atividadeFim').value || null,
      order_index: Number($('atividadeOrdem').value || 0),
      instructions: $('atividadeInstrucoes').value || null,
      resources: $('atividadeRecursos').value || null,
      completion_criteria: $('atividadeCriterio').value || null,
      evidence_required: $('atividadeEvidencias').value || null,
      status: $('atividadeStatus').value,
      checklist: F.readRows('atividadeChecklist'),
      tasks: F.readRows('atividadeTarefas')
    };
    try {
      const saved = id
        ? await api.put('/api/activities/' + id, body)
        : await api.post('/api/activities', body);
      F.closeModal('modalAtividade');
      notice(id ? 'Rotina atualizada — ocorrências pendentes geradas.' : 'Rotina criada — ocorrências geradas.', 'ok');
      state.selectedProcessId = saved.process_id;
      await F.load();
      if ($('processoId').value === saved.process_id) renderProcessRoutines(saved.process_id);
    } catch (err) {
      const box = $('atividadeErro');
      box.textContent = err.message;
      box.classList.remove('hidden');
    }
  }

  async function excluirAtividade() {
    const id = $('atividadeId').value;
    if (!id) return;
    const act = state.activities.find(a => a.id === id);
    const total = act?.stats?.total || 0;
    if (!confirm(`Excluir a rotina "${act?.name}"? ${total} ocorrência(s) do histórico também serão removidas.`)) return;
    try {
      await api.del('/api/activities/' + id);
      F.closeModal('modalAtividade');
      notice('Rotina excluída.', 'ok');
      await F.load();
      if ($('processoId').value === act?.process_id) renderProcessRoutines(act.process_id);
    } catch (err) { notice(err.message, 'error'); }
  }

  // ============================================== modal: ocorrência
  let currentOccurrenceId = null;

  async function openOccurrenceModal(id) {
    currentOccurrenceId = id;
    const o = state.occurrences.find(x => x.id === id) || await api.get('/api/occurrences/' + id);
    const act = state.activities.find(a => a.id === o.activity_id);
    $('ocorrErro').classList.add('hidden');
    $('ocorrTitulo').textContent = `${act ? act.name : 'Ocorrência'} · ${fmtDate(o.reference_date)}`;
    $('ocorrSub').textContent = o.status === 'concluida'
      ? 'Registro histórico — ocorrências concluídas não são reabertas.'
      : 'Execução individual da rotina — registro histórico permanente.';

    $('ocorrDados').innerHTML = `
      <dt>Rotina</dt><dd>${esc(act?.name || '—')}</dd>
      <dt>Frequência</dt><dd>${esc(F.FREQ[act?.frequency] || '—')}</dd>
      <dt>Data de referência</dt><dd>${fmtDate(o.reference_date)}</dd>
      <dt>Prazo</dt><dd>${fmtDate(o.due_date)}</dd>
      <dt>Situação</dt><dd>${F.occStatusPill(o)}</dd>
      <dt>Executada em</dt><dd>${o.executed_at ? fmtDateTime(o.executed_at) : '—'}</dd>`;

    $('ocorrResponsavel').value = o.responsible || '';
    $('ocorrPrazo').value = o.due_date || '';
    $('ocorrResultado').value = o.result || '';
    $('ocorrEvidencia').value = o.evidence || '';
    $('ocorrNotas').value = o.notes || '';

    const closed = o.status === 'concluida' || o.status === 'cancelada';
    ['ocorrResponsavel', 'ocorrPrazo', 'ocorrResultado', 'ocorrEvidencia', 'ocorrNotas'].forEach(fid => {
      $(fid).disabled = closed;
    });
    $('ocorrIniciar').style.display = closed ? 'none' : '';
    $('ocorrCancelar').style.display = closed ? 'none' : '';
    $('ocorrSalvar').style.display = closed ? 'none' : '';
    $('ocorrConcluir').style.display = o.status === 'concluida' ? 'none' : '';

    // checklist da atividade
    const holder = $('ocorrChecklist');
    const items = (act && act.checklist) ? act.checklist : [];
    if (items.length) {
      holder.innerHTML = items.map((it, i) => `
        <label class="checkbox-row"><input type="checkbox" data-ck="${i}" ${closed ? 'disabled' : ''}> ${esc(it.label)}
        ${it.required ? '<span class="pill orange">obrigatório</span>' : '<span class="pill gray">opcional</span>'}</label>`).join('');
    } else {
      holder.innerHTML = '<div class="empty-hint">Esta atividade não possui checklist padrão.</div>';
    }
    F.openModal('modalOcorrencia');
  }

  async function updateOccurrence(extra) {
    const body = {
      responsible: $('ocorrResponsavel').value || null,
      due_date: $('ocorrPrazo').value || null,
      result: $('ocorrResultado').value || null,
      evidence: $('ocorrEvidencia').value || null,
      notes: $('ocorrNotas').value || null
    };
    Object.assign(body, extra || {});
    try {
      await api.put('/api/occurrences/' + currentOccurrenceId, body);
      await F.load();
      return true;
    } catch (err) {
      const box = $('ocorrErro');
      box.textContent = err.message;
      box.classList.remove('hidden');
      return false;
    }
  }

  async function concluirOcorrencia() {
    const occ = state.occurrences.find(x => x.id === currentOccurrenceId);
    const act = state.activities.find(a => occ && a.id === occ.activity_id);
    const checks = [...document.querySelectorAll('#ocorrChecklist [data-ck]')];
    const checklistItems = (act && act.checklist && checks.length)
      ? act.checklist.map((it, i) => ({
          label: it.label, required: !!it.required,
          checked: checks[i] ? checks[i].checked : false
        }))
      : null;
    try {
      await api.post(`/api/occurrences/${currentOccurrenceId}/complete`, {
        result: $('ocorrResultado').value || null,
        evidence: $('ocorrEvidencia').value || null,
        notes: $('ocorrNotas').value || null,
        checklist_items: checklistItems
      });
      F.closeModal('modalOcorrencia');
      notice('Ocorrência concluída e registrada no histórico. Próxima ocorrência gerada.', 'ok');
      await F.load();
    } catch (err) {
      const box = $('ocorrErro');
      box.textContent = err.message;
      box.classList.remove('hidden');
    }
  }

  // ============================================== seleção em lote (bulk)
  function bulkIds(els, type) {
    return els.filter(el => el.dataset.bulkCheck === type).map(el => el.value);
  }

  function bulkItemName(el) {
    const type = el.dataset.bulkCheck;
    const byId = list => list.find(x => x.id === el.value);
    if (type === 'processo') { const p = byId(state.processes); return p ? (p.code ? p.code + ' — ' : '') + p.name : ''; }
    if (type === 'atividade') { const a = byId(state.activities); return a ? a.name : ''; }
    if (type === 'ocorrencia') { const o = byId(state.occurrences); return o ? occLabel(o) + ' · ' + fmtDate(o.reference_date) : ''; }
    if (type === 'diagrama') { const d = byId(state.diagrams); return d ? d.name : ''; }
    if (type === 'ciclo') { const c = byId(state.cycles); return c ? c.title : ''; }
    if (type === 'indicador') { const i = byId(state.indicators); return i ? i.name : ''; }
    if (type === 'pop') { const p = byId(state.pops); return p ? p.title : ''; }
    if (type === 'checklist') { const c = byId(state.checklists); return c ? c.name : ''; }
    if (type === 'risco') { const r = byId(state.risks); return r ? r.title : ''; }
    return '';
  }

  function bulkNames(els, max) {
    const names = els.map(bulkItemName).filter(Boolean);
    const shown = names.slice(0, max || 5).join('\n• ');
    return (shown ? '• ' + shown : '') + (names.length > (max || 5) ? `\n• … e mais ${names.length - (max || 5)}` : '');
  }

  function bulkConfirm(label) {
    return els => `Excluir ${els.length} ${label} selecionado(s)?\n\n${bulkNames(els)}\n\nEsta ação não pode ser desfeita.`;
  }

  async function bulkDeleteProcesses(els, skipLoad) {
    const ids = bulkIds(els, 'processo');
    if (!ids.length) return null;
    if (!confirm(`Excluir ${ids.length} processo(s) em cascata?\n\n${bulkNames(els)}\n\nFilhos, rotinas, ocorrências, KPIs, diagramas, POPs, checklists, riscos e ciclos vinculados também serão removidos. Esta ação não pode ser desfeita.`)) return null;
    const r = await api.post('/api/processes/batch-delete', { ids, cascade: true });
    notice(`${r.deleted} nó(s) excluído(s) em cascata.`, 'ok');
    if (!skipLoad) await F.load();
    return r;
  }

  async function bulkArchiveProcesses(els, skipLoad) {
    const ids = bulkIds(els, 'processo');
    if (!ids.length) return;
    if (!confirm(`Arquivar ${ids.length} processo(s) selecionado(s)? Eles saem das listagens ativas e o histórico é preservado.`)) return;
    const r = await api.post('/api/processes/batch-archive', { ids });
    notice(`${r.archived} processo(s) arquivado(s).`, 'ok');
    if (!skipLoad) await F.load();
  }

  async function bulkDeleteActivities(els, skipLoad) {
    const ids = bulkIds(els, 'atividade');
    if (!ids.length) return null;
    const r = await api.post('/api/activities/batch-delete', { ids });
    notice(`${r.deleted} rotina(s) excluída(s)${r.missing.length ? ` · ${r.missing.length} já não existia(m)` : ''}.`, 'ok');
    if (!skipLoad) await F.load();
    return r;
  }

  async function bulkActivityStatus(els, status) {
    const ids = bulkIds(els, 'atividade');
    if (!ids.length) return;
    const label = status === 'inativa' ? 'Inativar' : 'Ativar';
    if (!confirm(`${label} ${ids.length} rotina(s) selecionada(s)?`)) return;
    const r = await api.post('/api/activities/batch-status', { ids, status });
    notice(`${r.updated} rotina(s) atualizada(s).`, 'ok');
    await F.load();
  }

  async function bulkOccurrenceAction(els, action) {
    const ids = bulkIds(els, 'ocorrencia');
    if (!ids.length) return;
    const r = await api.post('/api/occurrences/batch-action', { ids, action });
    const parts = [];
    if (r.updated) parts.push(`${r.updated} atualizada(s)`);
    if (r.deleted) parts.push(`${r.deleted} excluída(s)`);
    if (r.skipped.length) parts.push(`${r.skipped.length} ignorada(s) (concluída/cancelada)`);
    if (r.missing.length) parts.push(`${r.missing.length} não encontrada(s)`);
    notice(parts.join(' · ') || 'Nada foi atualizado.', 'ok');
    await F.load();
  }

  async function bulkDeleteDiagrams(els) {
    const ids = bulkIds(els, 'diagrama');
    if (!ids.length) return;
    const r = await api.post('/api/diagrams/batch-delete', { ids });
    notice(`${r.deleted} diagrama(s) excluído(s).`, 'ok');
    await F.load();
  }

  async function bulkDeleteCycles(els) {
    const ids = bulkIds(els, 'ciclo');
    if (!ids.length) return;
    const r = await api.post('/api/cycles/batch-delete', { ids });
    notice(`${r.deleted} ciclo(s) excluído(s) com seu histórico.`, 'ok');
    await F.load();
  }

  function bulkOccurrenceConfirm(els) {
    return `Excluir ${els.length} ocorrência(s) selecionada(s)?\n\n${bulkNames(els)}\n\nOcorrências concluídas serão preservadas (ignoradas). Para pendentes, prefira “Cancelar selecionadas”.`;
  }

  async function bulkOccurrenceActionWithConfirm(els, key) {
    if (key !== 'cancelar') return;
    if (!confirm(`Cancelar ${els.length} ocorrência(s) selecionada(s)? Concluídas/canceladas serão ignoradas.`)) return;
    await bulkOccurrenceAction(els, 'cancelar');
  }

  function treeBulkCountText(els) {
    const p = bulkIds(els, 'processo').length;
    const a = bulkIds(els, 'atividade').length;
    if (p && a) return `${p} processo(s) · ${a} atividade(s) selecionada(s)`;
    if (p) return `${p} processo(s) selecionado(s)`;
    return `${a} atividade(s) selecionada(s)`;
  }

  async function bulkDeleteTreeSelection(els) {
    const procEls = els.filter(el => el.dataset.bulkCheck === 'processo');
    const actEls = els.filter(el => el.dataset.bulkCheck === 'atividade');
    if (procEls.length) await bulkDeleteProcesses(procEls, true);
    if (actEls.length) await bulkDeleteActivities(actEls, true);
    await F.load();
    renderArvore();
  }

  // ============================================================ eventos
  function wireEvents() {
    // barras de seleção em lote
    F.injectBulkBar('bulkProcessos', { actions: [{ key: 'arquivar', label: 'Arquivar selecionados' }] });
    F.injectBulkBar('bulkArvore', { actions: [{ key: 'arquivar', label: 'Arquivar selecionados' }] });
    F.injectBulkBar('bulkRotinas', { actions: [{ key: 'ativar', label: 'Ativar' }, { key: 'inativar', label: 'Inativar' }] });
    F.injectBulkBar('bulkDiagramas', {});
    F.injectBulkBar('bulkAgenda', { actions: [{ key: 'cancelar', label: 'Cancelar selecionadas' }], deleteLabel: 'Excluir ocorrências' });
    F.injectBulkBar('bulkHistorico', { actions: [{ key: 'cancelar', label: 'Cancelar selecionadas' }], deleteLabel: 'Excluir ocorrências' });
    F.injectBulkBar('bulkCiclos', {});

    F.wireBulkBar($('cadastro'), {
      confirmDelete: bulkConfirm('processo(s)'),
      countText: els => `${els.length} processo(s) selecionado(s)`,
      onDelete: els => bulkDeleteProcesses(els),
      onAction: (key, els) => key === 'arquivar' ? bulkArchiveProcesses(els) : null
    });
    F.wireBulkBar($('modalArquitetura'), {
      alwaysShow: true,
      countText: treeBulkCountText,
      confirmDelete: els => `Excluir a seleção da árvore?\n\n${treeBulkCountText(els)}\n\n${bulkNames(els)}\n\nProcessos excluídos removem filhos e registros vinculados em cascata. Esta ação não pode ser desfeita.`,
      onItemToggle: el => {
        if (el.dataset.bulkCheck !== 'processo') return;
        const box = el.closest('[data-tree-node]');
        if (!box) return;
        box.querySelectorAll('[data-bulk-check]').forEach(d => { if (d !== el) d.checked = el.checked; });
      },
      onDelete: bulkDeleteTreeSelection,
      onAction: async (key, els) => {
        if (key !== 'arquivar') return;
        await bulkArchiveProcesses(els, true);
        await F.load();
        renderArvore();
      }
    });
    F.wireBulkBar($('otab-rotinas'), {
      confirmDelete: bulkConfirm('rotina(s)'),
      countText: els => `${els.length} rotina(s) selecionada(s)`,
      onDelete: els => bulkDeleteActivities(els),
      onAction: (key, els) => bulkActivityStatus(els, key === 'inativar' ? 'inativa' : 'ativa')
    });
    F.wireBulkBar($('bpmn'), {
      confirmDelete: bulkConfirm('diagrama(s)'),
      countText: els => `${els.length} diagrama(s) selecionado(s)`,
      onDelete: bulkDeleteDiagrams
    });
    F.wireBulkBar($('otab-agenda'), {
      confirmDelete: bulkOccurrenceConfirm,
      countText: els => `${els.length} ocorrência(s) selecionada(s)`,
      onDelete: els => bulkOccurrenceAction(els, 'excluir'),
      onAction: bulkOccurrenceActionWithConfirm
    });
    F.wireBulkBar($('otab-historico'), {
      confirmDelete: bulkOccurrenceConfirm,
      countText: els => `${els.length} ocorrência(s) selecionada(s)`,
      onDelete: els => bulkOccurrenceAction(els, 'excluir'),
      onAction: bulkOccurrenceActionWithConfirm
    });
    F.wireBulkBar($('pdca'), {
      confirmDelete: bulkConfirm('ciclo(s)'),
      countText: els => `${els.length} ciclo(s) selecionado(s)`,
      onDelete: bulkDeleteCycles
    });

    $('btnNovoProcesso').addEventListener('click', () => openProcessModal(null));
    $('btnNovoProcesso2').addEventListener('click', () => openProcessModal(null));
    $('btnArquitetura').addEventListener('click', () => { renderArvore(); F.openModal('modalArquitetura'); });
    $('btnVerEstrutura').addEventListener('click', () => { renderArvore(); F.openModal('modalArquitetura'); });
    $('btnTodosProcessos').addEventListener('click', () => { renderArvore(); F.openModal('modalArquitetura'); });
    $('arvoreBusca').addEventListener('input', renderArvore);
    $('arvoreExpandir').addEventListener('click', () => {
      document.querySelectorAll('#arvoreCompleta .tree-children').forEach(c => c.classList.remove('collapsed'));
    });
    $('arvoreRecolher').addEventListener('click', () => {
      document.querySelectorAll('#arvoreCompleta .tree-children').forEach(c => c.classList.add('collapsed'));
    });
    $('arvoreNovo').addEventListener('click', () => openProcessModal(null));

    $('processoSalvar').addEventListener('click', salvarProcesso);
    $('processoArquivar').addEventListener('click', arquivarProcesso);
    $('processoExcluir').addEventListener('click', excluirProcesso);
    $('processoNovaRotina').addEventListener('click', () => {
      const processId = $('processoId').value;
      if (!processId) {
        notice('Salve o processo antes de cadastrar uma rotina.', 'error');
        return;
      }
      openActivityModal(null);
      $('atividadeProcesso').value = processId;
    });

    $('operacaoProcesso').addEventListener('change', () => {
      state.selectedProcessId = $('operacaoProcesso').value;
      renderOperacao();
    });
    $('bpmnProcessoSelecionado').addEventListener('change', () => {
      state.selectedProcessId = $('bpmnProcessoSelecionado').value;
      if ($('operacaoProcesso')) $('operacaoProcesso').value = state.selectedProcessId;
      renderOperacao();
    });
    $('btnNovaAtividade').addEventListener('click', () => openActivityModal(null));
    $('atividadeSalvar').addEventListener('click', salvarAtividade);
    $('atividadeExcluir').addEventListener('click', excluirAtividade);
    $('atividadeFrequencia').addEventListener('change', toggleCustomInterval);

    $('ocorrSalvar').addEventListener('click', async () => {
      if (await updateOccurrence()) {
        F.closeModal('modalOcorrencia');
        notice('Ocorrência atualizada.', 'ok');
      }
    });
    $('ocorrIniciar').addEventListener('click', async () => {
      if (await updateOccurrence({ status: 'em_execucao' })) {
        F.closeModal('modalOcorrencia');
        notice('Ocorrência em execução.', 'ok');
      }
    });
    $('ocorrCancelar').addEventListener('click', async () => {
      if (!confirm('Cancelar esta ocorrência? Ela permanecerá no histórico como cancelada.')) return;
      if (await updateOccurrence({ status: 'cancelada' })) {
        F.closeModal('modalOcorrencia');
        notice('Ocorrência cancelada.', 'ok');
      }
    });
    $('ocorrConcluir').addEventListener('click', concluirOcorrencia);

    document.querySelectorAll('#agendaFiltros [data-agf]').forEach(btn =>
      btn.addEventListener('click', () => {
        filters.agenda = btn.dataset.agf;
        renderAgendaLista();
      }));
    $('calPrev').addEventListener('click', () => {
      filters.calMonth = new Date(filters.calMonth.getFullYear(), filters.calMonth.getMonth() - 1, 1);
      renderCalendario();
    });
    $('calNext').addEventListener('click', () => {
      filters.calMonth = new Date(filters.calMonth.getFullYear(), filters.calMonth.getMonth() + 1, 1);
      renderCalendario();
    });
    ['histStatus', 'histDe', 'histAte'].forEach(fid =>
      $(fid).addEventListener('change', renderHistorico));
    $('btnHistoricoRapido').addEventListener('click', () => {
      setProcessView('rotina');
      const historicoTab = document.querySelector('#operacao .tab[data-otab="historico"]');
      if (historicoTab) historicoTab.click();
      $('operacao').scrollIntoView({ behavior: 'smooth' });
    });

    $('btnExportResumo').addEventListener('click', () => {
      F.download(`fluxo-agil-processos-${F.todayISO()}.json`, JSON.stringify({
        exported_at: new Date().toISOString(),
        dashboard: state.dashboard,
        processes: state.processes,
        activities: state.activities,
        occurrences: state.occurrences
      }, null, 2));
    });
  }

  // ============================================================ boot
  F.renderers.push(renderKpis, renderMapa, renderCiclosCard, renderDesempenho,
    renderTabelaProcessos, renderOperacao);

  F.setProcessView = setProcessView;

  document.addEventListener('DOMContentLoaded', () => {
    setupNav();
    wireEvents();

    const hashName = window.location.hash.replace(/^#/, '');
    const processViewByHash = {
      arquitetura: 'cadastro',
      cadastro: 'cadastro',
      bpmn: 'bpmn',
      operacao: 'rotina',
      rotina: 'rotina',
      indicadores: 'kpis',
      kpis: 'kpis',
      pdca: 'melhoria',
      documentos: 'melhoria',
      riscos: 'melhoria',
      melhoria: 'melhoria'
    };
    setProcessView(processViewByHash[hashName] || 'visao');
    if (hashName) {
      const scrollTargetId = { rotina: 'operacao', melhoria: 'pdca' }[hashName] || hashName;
      const target = document.getElementById(scrollTargetId);
      if (target) requestAnimationFrame(() => target.scrollIntoView({ block: 'start' }));
    }

    const editProcessId = new URLSearchParams(window.location.search).get('edit_process');
    const editActivityId = new URLSearchParams(window.location.search).get('edit_activity');
    F.load().then(() => {
      if (editActivityId) {
        if (!state.activities.some(activity => activity.id === editActivityId)) {
          notice('Não foi possível localizar essa atividade neste workspace.', 'error');
          return;
        }
        openActivityModal(editActivityId);
        window.history.replaceState({}, '', '/processos#rotina');
        return;
      }
      if (!editProcessId) return;
      if (!state.processes.some(process => process.id === editProcessId)) {
        notice('Não foi possível localizar esse processo neste workspace.', 'error');
        return;
      }
      openProcessModal(editProcessId);
      window.history.replaceState({}, '', '/processos#cadastro');
    });
  });
})();
