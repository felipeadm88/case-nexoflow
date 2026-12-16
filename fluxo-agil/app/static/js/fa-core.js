/* Fluxo Ágil — núcleo compartilhado do módulo de Processos e Operações. */
(function () {
  'use strict';

  const state = {
    dashboard: null,
    tree: [],
    processes: [],
    activities: [],
    occurrences: [],
    cycles: [],
    indicators: [],
    pops: [],
    checklists: [],
    risks: [],
    diagrams: [],
    selectedProcessId: null
  };

  const esc = s => String(s ?? '').replace(/[&<>"']/g, c =>
    ({ '&': '\u0026amp;', '<': '\u0026lt;', '>': '\u0026gt;', '"': '\u0026quot;', "'": '\u0026#39;' }[c]));

  const $ = id => document.getElementById(id);

  function fmtDate(value) {
    if (!value) return '—';
    const s = String(value);
    const m = s.match(/^(\d{4})-(\d{2})-(\d{2})/);
    return m ? `${m[3]}/${m[2]}/${m[1]}` : s;
  }

  function fmtDateTime(value) {
    if (!value) return '—';
    const s = String(value);
    const m = s.match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
    return m ? `${m[3]}/${m[2]}/${m[1]} ${m[4]}:${m[5]}` : fmtDate(s);
  }

  function todayISO() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  }

  const FREQ = {
    diaria: 'Diária', semanal: 'Semanal', quinzenal: 'Quinzenal', mensal: 'Mensal',
    bimestral: 'Bimestral', trimestral: 'Trimestral', semestral: 'Semestral',
    anual: 'Anual', custom: 'Personalizada'
  };
  const NODE_TYPES = {
    categoria: 'Categoria', grupo: 'Grupo', processo: 'Processo', subprocesso: 'Subprocesso'
  };
  const PROCESS_CLASS = {
    gestao: 'Gestão', principal: 'Principal', apoio: 'Apoio'
  };
  const OCC_STATUS = {
    prevista: 'Prevista', em_execucao: 'Em execução', concluida: 'Concluída', cancelada: 'Cancelada'
  };
  const CYCLE_STATUS = {
    planejamento: 'Plan / Standard', execucao: 'Do · Executar',
    verificacao: 'Check · Verificar', agir: 'Act · Agir', encerrado: 'Encerrado'
  };
  const PERF = {
    na_meta: ['Na meta', 'green'], atencao: ['Atenção', 'orange'],
    fora_da_meta: ['Fora da meta', 'red'], sem_dados: ['Sem dados', 'gray']
  };

  function occStatusLabel(o) {
    if (o.late && o.status !== 'concluida' && o.status !== 'cancelada') return 'Atrasada';
    return OCC_STATUS[o.status] || o.status;
  }

  function occStatusPill(o) {
    if (o.late && o.status !== 'concluida' && o.status !== 'cancelada')
      return '<span class="pill red">Atrasada</span>';
    const map = {
      prevista: ['Prevista', 'blue'], em_execucao: ['Em execução', 'orange'],
      concluida: ['Concluída', 'green'], cancelada: ['Cancelada', 'gray']
    };
    const [label, color] = map[o.status] || [o.status, 'gray'];
    return `<span class="pill ${color}">${label}</span>`;
  }

  function classPill(value) {
    const map = {
      gestao: ['Gestão', 'purple'], principal: ['Principal', 'blue'], apoio: ['Apoio', 'green']
    };
    if (!value) return '<span class="pill gray">Sem classificação</span>';
    const [label, color] = map[value] || [value, 'gray'];
    return `<span class="pill ${color}">${label}</span>`;
  }

  function statusPill(value) {
    const map = {
      ativo: ['Ativo', 'green'], implantacao: ['Em implantação', 'orange'], inativo: ['Inativo', 'gray'],
      ativa: ['Ativa', 'green'], aprovado: ['Vigente', 'green'], em_revisao: ['Em revisão', 'orange'],
      rascunho: ['Rascunho', 'gray'], obsoleto: ['Obsoleto', 'gray'],
      aberta: ['Aberta', 'red'], em_tratamento: ['Em tratamento', 'orange'],
      resolvida: ['Resolvida', 'green'], cancelada: ['Cancelada', 'gray']
    };
    const [label, color] = map[value] || [value, 'gray'];
    return `<span class="pill ${color}">${label}</span>`;
  }

  // ------------------------------------------------------------- notificações
  function notice(msg, type) {
    const area = $('noticeArea');
    if (!area) return;
    const el = document.createElement('div');
    el.className = 'app-notice' + (type ? ' ' + type : '');
    el.textContent = msg;
    area.appendChild(el);
    setTimeout(() => el.remove(), 4800);
  }

  // ------------------------------------------------------------------- API
  function apiError(res, data) {
    let detail = `Erro HTTP ${res.status}`;
    if (data && data.detail) {
      detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
    }
    return new Error(detail);
  }

  const api = {
    async request(method, path, body) {
      const res = await fetch(path, {
        method,
        headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
        body: body !== undefined ? JSON.stringify(body) : undefined
      });
      if (res.status === 204) return null;
      let data = null;
      try { data = await res.json(); } catch (e) { data = null; }
      if (!res.ok) throw apiError(res, data);
      return data;
    },
    get: p => api.request('GET', p),
    post: (p, b) => api.request('POST', p, b ?? {}),
    put: (p, b) => api.request('PUT', p, b ?? {}),
    del: p => api.request('DELETE', p)
  };

  // ------------------------------------------------------------------ modais
  function openModal(id) {
    const el = $(id);
    if (!el) return;
    el.classList.add('open');
    // toda modal com navegação interna abre na primeira aba
    const firstTab = el.querySelector('.form-tabs .form-tab');
    if (firstTab) firstTab.click();
  }

  function closeModal(id) {
    const el = $(id);
    if (el) el.classList.remove('open');
  }

  // modal de lista genérico (ciclos, etc.)
  function openList(title, subtitle, items, onClick) {
    let backdrop = $('modalLista');
    if (!backdrop) {
      backdrop = document.createElement('div');
      backdrop.id = 'modalLista';
      backdrop.className = 'modal-backdrop';
      backdrop.innerHTML = `
        <div class="modal">
          <div class="modal-head"><div><h2 id="listaTitle"></h2><p id="listaSub"></p></div>
            <button class="close" data-close="modalLista">×</button></div>
          <div class="modal-body"><div class="activity-list" id="listaItens"></div></div>
        </div>`;
      document.body.appendChild(backdrop);
    }
    $('listaTitle').textContent = title;
    $('listaSub').textContent = subtitle || '';
    const holder = $('listaItens');
    holder.innerHTML = items.length
      ? items.map((it, i) => `
        <div class="activity clickable" data-list-index="${i}">
          <div>${it.html}</div>
        </div>`).join('')
      : '<div class="empty-hint">Nada por aqui ainda.</div>';
    holder.querySelectorAll('[data-list-index]').forEach(el => {
      el.addEventListener('click', () => {
        closeModal('modalLista');
        onClick(items[Number(el.dataset.listIndex)]);
      });
    });
    openModal('modalLista');
  }

  // --------------------------------------------------- linhas dinâmicas
  function addRow(containerId, preset) {
    const holder = $(containerId);
    if (!holder) return;
    const row = document.createElement('div');
    row.className = 'badge-row';
    row.style.marginBottom = '6px';

    const make = (tag, cls, placeholder, value) => {
      const el = document.createElement(tag);
      if (cls) el.className = cls;
      if (placeholder) el.placeholder = placeholder;
      if (value !== undefined) el.value = value;
      el.style.flex = '1';
      return el;
    };

    if (containerId === 'atividadeChecklist' || containerId === 'checklistItens') {
      row.appendChild(make('input', '', 'Item do checklist', preset?.label || ''));
      const label = document.createElement('label');
      label.className = 'checkbox-row';
      label.style.flex = 'none';
      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.checked = preset ? !!preset.required : true;
      cb.style.width = 'auto';
      label.appendChild(cb);
      label.appendChild(document.createTextNode(' obrigatório'));
      row.appendChild(label);
    } else if (containerId === 'atividadeTarefas') {
      row.appendChild(make('input', '', 'Tarefa operacional', preset?.name || ''));
      row.appendChild(make('input', '', 'Descrição', preset?.description || ''));
    } else if (containerId === 'popEtapas') {
      row.appendChild(make('input', '', 'Etapa do procedimento', preset || ''));
    } else {
      row.appendChild(make('input', '', 'Descrição', preset || ''));
    }

    const rm = document.createElement('button');
    rm.className = 'btn small danger';
    rm.type = 'button';
    rm.textContent = '×';
    rm.addEventListener('click', () => row.remove());
    row.appendChild(rm);
    holder.appendChild(row);
  }

  function readRows(containerId) {
    const holder = $(containerId);
    if (!holder) return [];
    const rows = [...holder.querySelectorAll(':scope > div')];
    return rows.map(row => {
      const inputs = row.querySelectorAll('input');
      if (containerId === 'atividadeChecklist' || containerId === 'checklistItens') {
        return { label: inputs[0].value.trim(), required: inputs[1].checked };
      }
      if (containerId === 'atividadeTarefas') {
        return { name: inputs[0].value.trim(), description: inputs[1].value.trim() || null };
      }
      return inputs[0].value.trim();
    }).filter(item => {
      if (typeof item === 'string') return item.length > 0;
      if (item.name !== undefined) return item.name.length > 0;
      return item.label.length > 0;
    });
  }

  function clearRows(containerId) {
    const holder = $(containerId);
    if (holder) holder.innerHTML = '';
  }

  function fillRows(containerId, values) {
    clearRows(containerId);
    (values || []).forEach(v => addRow(containerId, v));
  }

  // ------------------------------------------------------------------ charts
  function drawChart(svg, results, targetNumeric, polarity) {
    if (!svg) return;
    const W = 560, H = 170, P = 26;
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.innerHTML = '';
    if (!results.length) {
      svg.innerHTML = `<text x="${W / 2}" y="${H / 2}" text-anchor="middle">Sem resultados registrados</text>`;
      return;
    }
    const values = results.map(r => parseFloat(String(r.value).replace(',', '.'))).filter(v => !isNaN(v));
    const all = targetNumeric != null && !isNaN(targetNumeric) ? values.concat([targetNumeric]) : values;
    let min = Math.min(...all), max = Math.max(...all);
    if (min === max) { min -= 1; max += 1; }
    const x = i => P + (i * (W - 2 * P)) / Math.max(1, values.length - 1);
    const y = v => H - P - ((v - min) / (max - min)) * (H - 2 * P);

    let html = `<line class="axis" x1="${P}" y1="${H - P}" x2="${W - P}" y2="${H - P}"></line>`;
    if (targetNumeric != null && !isNaN(targetNumeric)) {
      html += `<line class="target" x1="${P}" y1="${y(targetNumeric)}" x2="${W - P}" y2="${y(targetNumeric)}"></line>`;
      html += `<text x="${W - P}" y="${y(targetNumeric) - 4}" text-anchor="end">meta</text>`;
    }
    const pts = values.map((v, i) => `${x(i)},${y(v)}`).join(' ');
    html += `<polyline class="line" points="${pts}"></polyline>`;
    values.forEach((v, i) => {
      html += `<circle class="pt" cx="${x(i)}" cy="${y(v)}" r="3.5"></circle>`;
    });
    results.forEach((r, i) => {
      if (results.length <= 12 || i % Math.ceil(results.length / 12) === 0) {
        html += `<text x="${x(i)}" y="${H - 8}" text-anchor="middle">${esc(r.reference_period || fmtDate(r.reference_date))}</text>`;
      }
    });
    svg.innerHTML = html;
  }

  // ------------------------------------------------------------------- dados
  // ------------------------------------------------- seleção em lote (bulk)
  const bulkControllers = [];

  function bulkBarHtml(opts) {
    const o = opts || {};
    const actions = (o.actions || []).map(a =>
      `<button type="button" class="btn small ${esc(a.cls || '')}" data-bulk-action="${esc(a.key)}" disabled>${esc(a.label)}</button>`).join('');
    const del = o.showDelete === false ? '' :
      `<button type="button" class="btn small danger" data-bulk-delete disabled>${esc(o.deleteLabel || 'Excluir selecionados')}</button>`;
    return `<div class="bulk-bar">
      <label class="bulk-all"><input type="checkbox" data-bulk-all> Selecionar todos</label>
      <span class="bulk-count" data-bulk-count>0 selecionado(s)</span>
      <span class="bulk-bar-actions">${actions}${del}
        <button type="button" class="btn small ghost" data-bulk-clear>Limpar</button>
      </span>
    </div>`;
  }

  function injectBulkBar(slotId, opts) {
    const el = $(slotId);
    if (!el || el.firstChild) return;
    el.innerHTML = bulkBarHtml(opts);
  }

  // Delegação na raiz da seção/card: sobrevive à re-renderização das listas.
  // opts: onDelete(els), onAction(key, els), confirmDelete(els)->string,
  //       onItemToggle(el), countText(els), alwaysShow
  function wireBulkBar(root, opts) {
    const options = opts || {};
    if (!root || root.dataset.bulkWired) return { refresh() {} };
    root.dataset.bulkWired = '1';
    const items = () => [...root.querySelectorAll('[data-bulk-check]')];
    const checkedEls = () => items().filter(el => el.checked);

    function refresh() {
      const list = items();
      const sel = list.filter(el => el.checked);
      root.querySelectorAll('[data-bulk-count]').forEach(el => {
        el.textContent = options.countText ? options.countText(sel)
          : `${sel.length} selecionado(s)`;
      });
      root.querySelectorAll('[data-bulk-delete],[data-bulk-action]').forEach(btn => {
        btn.disabled = !sel.length;
      });
      root.querySelectorAll('[data-bulk-all]').forEach(cb => {
        cb.checked = list.length > 0 && sel.length === list.length;
        cb.indeterminate = sel.length > 0 && sel.length < list.length;
      });
      list.forEach(el => {
        const row = el.closest('[data-bulk-row],.tree-row,.activity,tr');
        if (row) row.classList.toggle('bulk-selected', el.checked);
      });
      const bar = root.querySelector('.bulk-bar');
      if (bar && !options.alwaysShow) bar.classList.toggle('hidden', !list.length);
      return sel;
    }

    root.addEventListener('change', e => {
      const t = e.target;
      if (t.matches('[data-bulk-all]')) {
        items().forEach(el => { el.checked = t.checked; });
        refresh();
        return;
      }
      if (t.matches('[data-bulk-check]')) {
        if (options.onItemToggle) options.onItemToggle(t);
        refresh();
      }
    });

    root.addEventListener('click', async e => {
      if (e.target.closest('[data-bulk-clear]')) {
        items().forEach(el => { el.checked = false; });
        refresh();
        return;
      }
      const delBtn = e.target.closest('[data-bulk-delete]');
      if (delBtn) {
        const sel = checkedEls();
        if (!sel.length) return;
        const msg = options.confirmDelete ? options.confirmDelete(sel)
          : `Excluir ${sel.length} item(ns) selecionado(s)? Esta ação não pode ser desfeita.`;
        if (msg === false || !confirm(msg)) return;
        try { await options.onDelete(sel); }
        catch (err) { notice(err.message, 'error'); }
        finally { refresh(); }
        return;
      }
      const actBtn = e.target.closest('[data-bulk-action]');
      if (actBtn) {
        const sel = checkedEls();
        if (!sel.length || !options.onAction) return;
        try { await options.onAction(actBtn.dataset.bulkAction, sel); }
        catch (err) { notice(err.message, 'error'); }
        finally { refresh(); }
      }
    });

    const controller = { refresh };
    bulkControllers.push(controller);
    refresh();
    return controller;
  }

  function refreshBulkBars() {
    bulkControllers.forEach(c => { try { c.refresh(); } catch (e) { /* sem DOM */ } });
  }

  async function load() {
    try {
      state.occurrences = await api.get('/api/occurrences'); // dispara a geração de ocorrências
      const [dashboard, tree, processes, activities, cycles, indicators, pops, checklists, risks, diagrams] =
        await Promise.all([
          api.get('/api/process-dashboard'),
          api.get('/api/processes/tree'),
          api.get('/api/processes'),
          api.get('/api/activities'),
          api.get('/api/cycles'),
          api.get('/api/indicators'),
          api.get('/api/pops'),
          api.get('/api/checklists'),
          api.get('/api/risks'),
          api.get('/api/diagrams')
        ]);
      Object.assign(state, { dashboard, tree, processes, activities, cycles, indicators, pops, checklists, risks, diagrams });

      if (!state.selectedProcessId || !state.processes.some(p => p.id === state.selectedProcessId)) {
        const withActivities = state.processes.filter(p => (p.counts?.activities || 0) > 0);
        const first = withActivities.find(p => p.node_type === 'subprocesso')
          || withActivities[0]
          || state.processes.find(p => p.node_type === 'processo')
          || state.processes[0];
        state.selectedProcessId = first ? first.id : null;
      }
    } catch (err) {
      notice(err.message, 'error');
    }
    renderAll();
  }

  const renderers = [];
  function renderAll() {
    renderers.forEach(fn => {
      try { fn(); } catch (err) { console.error(err); }
    });
    refreshBulkBars();
  }

  // ---------------------------------------------------------------- selects
  function fillProcessSelect(select, opts) {
    if (!select) return;
    const options = opts || {};
    const keep = select.value;
    const list = state.processes.filter(p =>
      options.onlyLeaf === false || ['processo', 'subprocesso'].includes(p.node_type));
    select.innerHTML = (options.allowEmpty !== false
      ? `<option value="">${options.emptyLabel || '—'}</option>` : '')
      + list.map(p => `<option value="${p.id}">${esc(p.code ? p.code + ' — ' : '')}${esc(p.name)}</option>`).join('');
    if (keep && [...select.options].some(o => o.value === keep)) select.value = keep;
  }

  function processLabel(id) {
    const p = state.processes.find(x => x.id === id);
    return p ? p.name : '—';
  }

  function download(filename, content, mime) {
    const blob = new Blob([content], { type: mime || 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }

  window.FA = {
    state, esc, $, fmtDate, fmtDateTime, todayISO,
    FREQ, NODE_TYPES, PROCESS_CLASS, OCC_STATUS, CYCLE_STATUS, PERF,
    occStatusLabel, occStatusPill, classPill, statusPill,
    notice, api, openModal, closeModal, openList,
    addRow, readRows, clearRows, fillRows, drawChart,
    load, renderers, renderAll, fillProcessSelect, processLabel, download,
    bulkBarHtml, injectBulkBar, wireBulkBar, refreshBulkBars
  };

  document.addEventListener('click', e => {
    const closer = e.target.closest('[data-close]');
    if (closer) {
      closeModal(closer.dataset.close);
      return;
    }
    const adder = e.target.closest('[data-additem]');
    if (adder) {
      addRow(adder.dataset.additem);
    }
    if (e.target.classList && e.target.classList.contains('modal-backdrop')) {
      e.target.classList.remove('open');
    }
  });
})();
