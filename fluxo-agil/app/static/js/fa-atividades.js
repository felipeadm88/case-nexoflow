/* Fluxo Ágil — “Minhas atividades”: produtividade do responsável.
   Números e listas sempre derivados de ocorrências reais (API). */
(function () {
  'use strict';
  const F = window.FA;
  const { esc, $, fmtDate, api, notice } = F;

  const RESP_KEY = 'fluxoAgil.responsible';

  function monthStrOf(d) {
    const p = n => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}`;
  }
  function shiftMonth(monthStr, delta) {
    const [y, m] = monthStr.split('-').map(Number);
    const d = new Date(y, (m - 1) + delta, 1);
    return monthStrOf(d);
  }
  function monthBounds(monthStr) {
    const [y, m] = monthStr.split('-').map(Number);
    const last = new Date(y, m, 0).getDate();
    const p = n => String(n).padStart(2, '0');
    return {
      from: `${y}-${p(m)}-01`,
      to: `${y}-${p(m)}-${p(last)}`,
      label: (state.data && state.data.date_from) ? '' : monthStr
    };
  }
  function periodBounds() {
    const cur = monthStrOf(new Date());
    if (state.period === 'todos') return null;
    if (state.period === 'anterior') return monthBounds(shiftMonth(cur, -1));
    if (state.period === 'proximo') return monthBounds(shiftMonth(cur, 1));
    if (state.period === 'custom') return monthBounds(state.month || cur);
    return monthBounds(cur); // 'atual' (padrão)
  }

  const state = {
    responsible: '',
    view: 'todas',
    processId: '',
    period: 'atual',
    month: monthStrOf(new Date()),
    data: null,
    expandedOccurrences: new Set(),
    activityCache: new Map()
  };

  function buildQuery() {
    const params = new URLSearchParams();
    if (state.responsible) params.set('responsible', state.responsible);
    if (state.view) params.set('view', state.view);
    if (state.processId) params.set('process_id', state.processId);
    const b = periodBounds();
    if (b) { params.set('date_from', b.from); params.set('date_to', b.to); }
    const qs = params.toString();
    return '/api/my-activities' + (qs ? `?${qs}` : '');
  }

  // ------------------------------------------------------------- render
  function bucketPills(row) {
    const pills = [];
    if (row.late) pills.push('<span class="pill red">atraso</span>');
    if (row.in_alert) pills.push('<span class="pill orange">em alerta</span>');
    if (row.on_time) pills.push('<span class="pill blue">no prazo</span>');
    return pills.join(' ');
  }

  function renderSummary() {
    const s = (state.data && state.data.summary) || { total: 0, on_time: 0, in_alert: 0, late: 0 };
    $('atTotal').textContent = s.total;
    $('atPrazo').textContent = s.on_time;
    $('atAlerta').textContent = s.in_alert;
    $('atAtraso').textContent = s.late;
    document.querySelectorAll('.at-kpi').forEach(k =>
      k.classList.toggle('active', k.dataset.view === state.view));
  }

  function renderViews() {
    document.querySelectorAll('.at-view').forEach(b =>
      b.classList.toggle('active', b.dataset.view === state.view));
  }

  function renderPeriod() {
    const chip = $('atPeriod');
    const b = periodBounds();
    if (!chip) return;
    if (!b) { chip.textContent = 'Todos os meses'; return; }
    const fmt = s => { const [y, m, d] = s.split('-'); return `${d}/${m}/${y}`; };
    chip.textContent = `${fmt(b.from)} – ${fmt(b.to)}`;
  }

  function renderProcesses() {
    const rows = (state.data && state.data.by_process) || [];
    const holder = $('atProcList');
    if (!rows.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhuma atividade aberta para os filtros atuais.</div>';
      return;
    }
    holder.innerHTML = rows.map(row => `
      <div class="at-proc-row clickable${state.processId && state.processId === row.process_id ? ' active' : ''}" data-proc="${esc(row.process_id || '')}" title="Filtrar por este processo">
        <div class="nm"><button class="at-process-link" data-edit-process="${esc(row.process_id || '')}" ${row.process_id ? '' : 'disabled'} aria-label="Editar processo ${esc(row.process_name || '')}">${esc(row.process_name || 'Sem processo')}</button>
          <small>${esc(row.process_code || '—')} · ${row.total} aberta(s)</small>
        </div>
        <div class="at-count">${row.total} atividade(s)</div>
        <div>${bucketPills(row)}</div>
      </div>`).join('');
    holder.querySelectorAll('[data-edit-process]').forEach(button =>
      button.addEventListener('click', event => {
        event.stopPropagation();
        if (button.dataset.editProcess) openProcessEditor(button.dataset.editProcess);
      }));
    holder.querySelectorAll('[data-proc]').forEach(el => {
      el.addEventListener('click', () => {
        state.processId = (state.processId && state.processId === el.dataset.proc)
          ? ''
          : (el.dataset.proc || '');
        load();
      });
    });
  }

  function renderProcessFilter() {
    const chip = $('atProcFilter');
    if (!chip) return;
    const list = (state.data && state.data.processes) || [];
    const current = list.find(p => p.process_id === state.processId);
    if (state.processId && current) {
      chip.textContent = `Processo: ${current.process_name}`;
      chip.classList.remove('hidden');
    } else if (state.processId) {
      chip.textContent = 'Processo filtrado';
      chip.classList.remove('hidden');
    } else {
      chip.textContent = '';
      chip.classList.add('hidden');
    }
  }

  const STATUS_OPTS = [
    ['prevista', 'Prevista'],
    ['em_execucao', 'Em execução'],
    ['concluida', 'Concluída'],
    ['cancelada', 'Cancelada']
  ];

  function statusCell(o) {
    // Atrasada é DERIVADA (prazo vencido e não concluída/cancelada): muda
    // sozinha quando o prazo vence — nunca é gravada como status.
    const late = o.late && o.status !== 'concluida' && o.status !== 'cancelada';
    const done = o.status === 'concluida';
    const cls = late ? 'late' : o.status;
    const atrasada = `<option value="atrasada"${late ? ' selected' : ' disabled'}>Atrasada</option>`;
    const opts = STATUS_OPTS.map(([v, l]) =>
      `<option value="${v}" ${(!late && v === o.status) ? 'selected' : ''}>${l}</option>`).join('');
    const title = done
      ? 'Concluída — histórico preservado, não reabre'
      : (late ? 'Atrasada automaticamente — prazo vencido e não concluída (para sair: conclua ou cancele)' : 'Alterar situação');
    return `<select class="at-status st-${esc(cls)}" data-status-occ="${esc(o.id)}"${done ? ' disabled' : ''} title="${esc(title)}">${atrasada}${opts}</select>`;
  }

  function activityDetailRow(o) {
    const detail = state.activityCache.get(o.activity_id);
    if (!detail) {
      return `<tr class="at-detail-row"><td colspan="7"><div class="empty-hint">Carregando tarefas…</div></td></tr>`;
    }
    const tasks = detail.tasks || [];
    const checklist = detail.checklist || [];
    const tasksHtml = tasks.length
      ? `<table class="at-tasks-table"><thead><tr><th style="width:26px">#</th><th>Tarefa da atividade</th><th>Descrição</th></tr></thead><tbody>${
          tasks.map((t, i) => `<tr><td>${i + 1}</td><td><strong>${esc(t.name)}</strong></td><td>${esc(t.description || '—')}</td></tr>`).join('')
        }</tbody></table>`
      : '<div class="empty-hint">Sem tarefas cadastradas nesta atividade.</div>';
    const checklistHtml = checklist.length
      ? `<div class="at-detail-sub"><strong>Checklist de conclusão</strong><ul class="at-checklist">${
          checklist.map(c => `<li>${esc(typeof c === 'string' ? c : (c.label || ''))}</li>`).join('')
        }</ul></div>`
      : '';
    const meta = [
      detail.frequency ? `frequência: ${esc(detail.frequency)}` : '',
      detail.estimated_duration ? `duração: ${esc(detail.estimated_duration)}` : '',
      detail.owner ? `responsável: ${esc(detail.owner)}` : ''
    ].filter(Boolean).join(' · ');
    return `<tr class="at-detail-row"><td colspan="7"><div class="at-detail">
      ${tasksHtml}${checklistHtml}
      ${detail.description ? `<div class="at-detail-sub">${esc(detail.description)}</div>` : ''}
      <div class="at-detail-foot"><span>${meta}</span>
        <button class="btn small" data-edit-activity="${esc(o.activity_id)}">Editar atividade</button></div>
    </div></td></tr>`;
  }

  function renderTable() {
    const items = (state.data && state.data.items) || [];
    const body = $('atTableBody');
    $('atCount').textContent = `${items.length} registro(s)`;
    if (!items.length) {
      body.innerHTML = '<tr><td colspan="7"><div class="empty-hint">Nada por aqui para os filtros atuais.</div></td></tr>';
      if (bulkCtrl) bulkCtrl.refresh();
      return;
    }
    body.innerHTML = items.map(o => {
      const open = state.expandedOccurrences.has(o.id);
      const cached = state.activityCache.get(o.activity_id);
      const taskHint = cached ? ` · ${(cached.tasks || []).length} tarefa(s)` : '';
      const main = `
      <tr>
        <td class="bulk-col"><input type="checkbox" data-bulk-check="ocorrencia" value="${esc(o.id)}" aria-label="Selecionar atividade ${esc(o.activity_name)}"></td>
        <td><div class="at-act-name">
          <button class="at-caret" data-toggle-occ="${esc(o.id)}" data-activity="${esc(o.activity_id)}" aria-expanded="${open}" title="Mostrar tarefas da atividade">${open ? '▾' : '▸'}</button>
          <button class="at-act-link" data-edit-activity="${esc(o.activity_id)}" title="Editar atividade">${esc(o.activity_name)}</button>
          <small>${esc(o.activity_code || o.frequency || '')}${taskHint}</small></div></td>
        <td>${o.process_id
          ? `<button class="at-process-link" data-edit-process="${esc(o.process_id)}" aria-label="Editar processo ${esc(o.process_name || '')}" title="Abrir processo para edição">${esc(o.process_name || '—')}</button>`
          : esc(o.process_name || '—')}</td>
        <td>${esc(o.responsible || '—')}</td>
        <td>${fmtDate(o.reference_date)}</td>
        <td>${fmtDate(o.due_date)}</td>
        <td>${statusCell(o)}</td>
      </tr>`;
      return open ? main + activityDetailRow(o) : main;
    }).join('');

    body.querySelectorAll('[data-status-occ]').forEach(sel =>
      sel.addEventListener('change', async () => {
        const id = sel.dataset.statusOcc;
        const value = sel.value;
        if (value === 'atrasada') {
          notice('Atrasada é automática: aparece sozinha quando o prazo vence sem concluir. Para sair dela, conclua ou cancele a atividade.', 'error');
          await load();
          return;
        }
        const item = items.find(i => i.id === id);
        if (value === 'concluida' && item && item.status !== 'concluida' &&
            !confirm('Concluir esta atividade? O histórico é preservado e a próxima execução é gerada pela recorrência.')) {
          sel.value = item.status;
          return;
        }
        try {
          await api.put(`/api/occurrences/${id}`, { status: value });
          notice(value === 'concluida' ? 'Atividade concluída.' : 'Situação atualizada.', 'ok');
          await load();
        } catch (err) {
          notice(err.message, 'error');
          await load();
        }
      }));
    body.querySelectorAll('[data-edit-process]').forEach(button =>
      button.addEventListener('click', () => openProcessEditor(button.dataset.editProcess)));
    body.querySelectorAll('[data-toggle-occ]').forEach(btn =>
      btn.addEventListener('click', async () => {
        const occId = btn.dataset.toggleOcc;
        const actId = btn.dataset.activity;
        if (state.expandedOccurrences.has(occId)) {
          state.expandedOccurrences.delete(occId);
          renderTable();
          return;
        }
        state.expandedOccurrences.add(occId);
        renderTable();
        if (!state.activityCache.has(actId)) {
          try {
            const detail = await api.get(`/api/activities/${actId}`);
            state.activityCache.set(actId, detail);
          } catch (err) {
            notice(err.message, 'error');
            state.expandedOccurrences.delete(occId);
          }
          renderTable();
        }
      }));
    body.querySelectorAll('[data-edit-activity]').forEach(button =>
      button.addEventListener('click', () => openActivityEditor(button.dataset.editActivity)));
    if (bulkCtrl) bulkCtrl.refresh();
  }

  // ------------------------------------------------------- seleção em lote
  let bulkCtrl = null;

  async function bulkOccurrenceAction(ids, action) {
    const r = await api.post('/api/occurrences/batch-action', { ids, action });
    const parts = [];
    if (r.updated) parts.push(`${r.updated} atualizada(s)`);
    if (r.deleted) parts.push(`${r.deleted} excluída(s)`);
    if (r.skipped.length) parts.push(`${r.skipped.length} ignorada(s) (já concluída/cancelada)`);
    if (r.missing.length) parts.push(`${r.missing.length} não encontrada(s)`);
    notice(parts.join(' · ') || 'Nada foi atualizado.', 'ok');
    await load();
  }

  function wireBulk() {
    F.injectBulkBar('bulkMinhasAtividades', {
      showDelete: false,
      actions: [
        { key: 'iniciar', label: 'Iniciar selecionadas' },
        { key: 'concluir', label: 'Concluir selecionadas', cls: 'primary' },
        { key: 'cancelar', label: 'Cancelar selecionadas' }
      ]
    });
    bulkCtrl = F.wireBulkBar($('atLista'), {
      countText: els => `${els.length} atividade(s) selecionada(s)`,
      onAction: async (key, els) => {
        const ids = els.map(el => el.value);
        const label = { iniciar: 'iniciar', concluir: 'concluir', cancelar: 'cancelar' }[key] || key;
        if (!confirm(`${label.charAt(0).toUpperCase() + label.slice(1)} ${ids.length} atividade(s) selecionada(s)?` +
          (key === 'concluir' ? ' O histórico é preservado e a próxima execução é gerada.' : ''))) return;
        await bulkOccurrenceAction(ids, key);
      }
    });
  }

  function openProcessEditor(processId) {
    if (!processId) return;
    window.location.href = `/processos?edit_process=${encodeURIComponent(processId)}#cadastro`;
  }

  function openActivityEditor(activityId) {
    if (!activityId) return;
    window.location.href = `/processos?edit_activity=${encodeURIComponent(activityId)}#rotina`;
  }

  function render() {
    renderSummary();
    renderViews();
    renderPeriod();
    renderProcesses();
    renderProcessFilter();
    renderTable();
    fillProcesses();
    fillResponsibles();
  }

  // --------------------------------------------------------------- load
  async function load() {
    try {
      state.data = await api.get(buildQuery());
      render();
    } catch (err) {
      notice(err.message, 'error');
    }
  }

  function fillResponsibles() {
    const select = $('respSelect');
    const current = state.responsible;
    select.innerHTML = '<option value="">Todos os responsáveis</option>' +
      ((state.data && state.data.responsibles) || []).map(r =>
        `<option value="${esc(r)}" ${r === current ? 'selected' : ''}>${esc(r)}</option>`).join('');
    if (current) select.value = current;
  }

  function fillProcesses() {
    const select = $('procSelect');
    const current = state.processId;
    select.innerHTML = '<option value="">Todos os processos</option>' +
      ((state.data && state.data.processes) || []).map(p =>
        `<option value="${esc(p.process_id)}" ${p.process_id === current ? 'selected' : ''}>${esc(p.process_name || 'Sem processo')}</option>`).join('');
    if (current) select.value = current;
  }

  // --------------------------------------------------------------- wire
  function wire() {
    $('respSelect').addEventListener('change', () => {
      state.responsible = $('respSelect').value;
      try { localStorage.setItem(RESP_KEY, state.responsible); } catch (e) { /* sem localStorage */ }
      load();
    });
    $('procSelect').addEventListener('change', () => {
      state.processId = $('procSelect').value;
      load();
    });
    const periodSelect = $('periodSelect');
    const monthInput = $('monthInput');
    if (periodSelect) {
      periodSelect.addEventListener('change', () => {
        state.period = periodSelect.value;
        const showMonth = state.period === 'custom';
        if (monthInput) {
          monthInput.classList.toggle('hidden', !showMonth);
          if (showMonth && !monthInput.value) monthInput.value = state.month;
        }
        load();
      });
    }
    if (monthInput) {
      monthInput.addEventListener('change', () => {
        if (monthInput.value) { state.month = monthInput.value; load(); }
      });
    }
    $('btnLimpar').addEventListener('click', () => {
      state.responsible = '';
      state.processId = '';
      state.view = 'todas';
      state.period = 'atual';
      state.month = monthStrOf(new Date());
      const ps = $('periodSelect'); if (ps) ps.value = 'atual';
      const mi = $('monthInput'); if (mi) { mi.classList.add('hidden'); mi.value = state.month; }
      try { localStorage.setItem(RESP_KEY, ''); } catch (e) { /* sem localStorage */ }
      load();
    });
    $('btnAtualizar').addEventListener('click', load);

    document.querySelectorAll('.at-view').forEach(btn =>
      btn.addEventListener('click', () => {
        state.view = btn.dataset.view;
        load();
      }));

    document.querySelectorAll('.at-kpi').forEach(card =>
      card.addEventListener('click', () => {
        state.view = card.dataset.view;
        load();
      }));
  }

  // --------------------------------------------------------------- boot
  document.addEventListener('DOMContentLoaded', async () => {
    try { state.responsible = localStorage.getItem(RESP_KEY) || ''; } catch (e) { state.responsible = ''; }
    const mi = $('monthInput');
    if (mi) mi.value = state.month;
    wire();
    wireBulk();
    await load();
  });
})();
