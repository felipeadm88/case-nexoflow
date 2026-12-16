/* Fluxo Ágil — área transversal de Indicadores. */
(function () {
  'use strict';
  const F = window.FA;
  const { esc, $, fmtDate, fmtDateTime, state, api, notice } = F;

  let selectedIndicatorId = null;

  function renderKpis() {
    const list = state.indicators || [];
    const counts = { na_meta: 0, atencao: 0, fora_da_meta: 0, sem_dados: 0 };
    list.forEach(i => { counts[i.performance] = (counts[i.performance] || 0) + 1; });
    $('indTotal').textContent = list.length;
    $('indMeta').textContent = counts.na_meta;
    $('indAtencao').textContent = counts.atencao;
    $('indFora').textContent = counts.fora_da_meta;
  }

  function renderTabela() {
    const holder = $('tabelaIndicadores');
    const list = state.indicators || [];
    if (!list.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhum indicador cadastrado.</div>';
      return;
    }
    holder.innerHTML = `<table class="compact"><thead><tr>
      <th>Indicador</th><th>Processo</th><th>Último resultado</th><th>Meta</th><th>Unidade</th><th>Situação</th><th>Apuração</th>
    </tr></thead><tbody>${list.map(i => {
      const perf = F.PERF[i.performance] || F.PERF.sem_dados;
      const polarity = i.polarity === 'menor_melhor' ? '≤' : '≥';
      return `<tr class="clickable" data-ind="${i.id}">
        <td>${esc(i.name)}</td>
        <td>${esc(F.processLabel(i.process_id))}</td>
        <td>${i.latest ? esc(i.latest.value) : '—'}</td>
        <td>${i.target_value ? polarity + ' ' + esc(i.target_value) : '—'}</td>
        <td>${esc(i.unit || '—')}</td>
        <td><span class="pill ${perf[1]}">${perf[0]}</span></td>
        <td>${esc(F.FREQ[i.frequency] || i.frequency)}</td>
      </tr>`;
    }).join('')}</tbody></table>`;
    holder.querySelectorAll('[data-ind]').forEach(el =>
      el.addEventListener('click', () => openIndicator(el.dataset.ind)));
  }

  function renderTendencias() {
    const holder = $('tendencias');
    const withData = (state.indicators || []).filter(i => (i.results || []).length);
    if (!withData.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhum resultado registrado ainda. Registre resultados reais para acompanhar as tendências.</div>';
      return;
    }
    holder.innerHTML = withData.map((i, idx) => `
      <div style="margin-bottom:18px">
        <div class="badge-row" style="justify-content:space-between">
          <strong>${esc(i.name)}</strong>
          <span class="pill ${(F.PERF[i.performance] || F.PERF.sem_dados)[1]}">${(F.PERF[i.performance] || F.PERF.sem_dados)[0]}</span>
        </div>
        <svg class="chart" data-chart="${idx}"></svg>
      </div>`).join('');
    withData.forEach((i, idx) => {
      const svg = holder.querySelector(`[data-chart="${idx}"]`);
      F.drawChart(svg, i.results, i.target_numeric);
    });
  }

  function renderHistorico() {
    const holder = $('tabelaHistorico');
    const rows = [];
    (state.indicators || []).forEach(i => {
      (i.results || []).forEach(r => rows.push({ ind: i, r }));
    });
    rows.sort((a, b) => (b.r.reference_date || '').localeCompare(a.r.reference_date || ''));
    if (!rows.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhum resultado registrado ainda.</div>';
      return;
    }
    holder.innerHTML = `<table class="compact"><thead><tr>
      <th>Referência</th><th>Indicador</th><th>Processo</th><th>Resultado</th><th>Observações</th>
    </tr></thead><tbody>${rows.slice(0, 50).map(({ ind, r }) => `
      <tr class="clickable" data-ind="${ind.id}">
        <td>${fmtDate(r.reference_date)}${r.reference_period ? ' · ' + esc(r.reference_period) : ''}</td>
        <td>${esc(ind.name)}</td>
        <td>${esc(F.processLabel(ind.process_id))}</td>
        <td><strong>${esc(r.value)}</strong> ${esc(ind.unit || '')}</td>
        <td>${esc(r.notes || '—')}</td>
      </tr>`).join('')}</tbody></table>`;
    holder.querySelectorAll('[data-ind]').forEach(el =>
      el.addEventListener('click', () => openIndicator(el.dataset.ind)));
  }

  function renderDesempenho() {
    const holder = $('tabelaProcessos');
    const byProcess = {};
    (state.indicators || []).forEach(i => {
      const key = i.process_id || '—';
      byProcess[key] = byProcess[key] || { total: 0, ok: 0, warn: 0, bad: 0 };
      byProcess[key].total++;
      if (i.performance === 'na_meta') byProcess[key].ok++;
      else if (i.performance === 'atencao') byProcess[key].warn++;
      else if (i.performance === 'fora_da_meta') byProcess[key].bad++;
    });
    const keys = Object.keys(byProcess);
    if (!keys.length) {
      holder.innerHTML = '<div class="empty-hint">Sem processos com indicadores.</div>';
      return;
    }
    holder.innerHTML = `<table class="compact"><thead><tr>
      <th>Processo</th><th>Indicadores</th><th>Na meta</th><th>Atenção</th><th>Fora da meta</th><th>Desempenho</th>
    </tr></thead><tbody>${keys.map(k => {
      const b = byProcess[k];
      const pct = b.total ? Math.round((b.ok / b.total) * 100) : 0;
      return `<tr>
        <td>${esc(F.processLabel(k))}</td>
        <td>${b.total}</td>
        <td>${b.ok}</td>
        <td>${b.warn}</td>
        <td>${b.bad}</td>
        <td><div class="progress wide"><i style="width:${pct}%"></i></div></td>
      </tr>`;
    }).join('')}</tbody></table>`;
  }

  async function openIndicator(id) {
    const ind = (state.indicators || []).find(i => i.id === id) || await api.get('/api/indicators/' + id);
    selectedIndicatorId = id;
    $('indicadorModalTitle').textContent = ind.name;
    $('indicadorId').value = id;
    const perf = F.PERF[ind.performance] || F.PERF.sem_dados;
    $('indicadorDados').innerHTML = `
      <dt>Processo</dt><dd>${esc(F.processLabel(ind.process_id))}</dd>
      <dt>Objetivo</dt><dd>${esc(ind.objective || '—')}</dd>
      <dt>Fórmula</dt><dd>${esc(ind.formula || '—')}</dd>
      <dt>Unidade</dt><dd>${esc(ind.unit || '—')}</dd>
      <dt>Polaridade</dt><dd>${ind.polarity === 'menor_melhor' ? 'Quanto menor, melhor' : 'Quanto maior, melhor'}</dd>
      <dt>Meta</dt><dd>${ind.target_value ? (ind.polarity === 'menor_melhor' ? '≤ ' : '≥ ') + esc(ind.target_value) + ' ' + esc(ind.unit || '') : '—'}</dd>
      <dt>Frequência</dt><dd>${esc(F.FREQ[ind.frequency] || ind.frequency)}</dd>
      <dt>Responsável</dt><dd>${esc(ind.owner || '—')}</dd>
      <dt>Fonte de dados</dt><dd>${esc(ind.data_source || '—')}</dd>
      <dt>Situação</dt><dd><span class="pill ${perf[1]}">${perf[0]}</span></dd>`;
    F.drawChart($('indicadorChart'), ind.results || [], ind.target_numeric);
    $('indicadorResultados').innerHTML = (ind.results || []).length
      ? (ind.results || []).slice().reverse().map(r => `
        <tr><td>${fmtDate(r.reference_date)}${r.reference_period ? ' · ' + esc(r.reference_period) : ''}</td>
        <td><strong>${esc(r.value)}</strong> ${esc(ind.unit || '')}</td>
        <td>${esc(r.notes || '—')}</td><td>${fmtDateTime(r.recorded_at)}</td></tr>`).join('')
      : '<tr><td colspan="4" class="empty-hint">Sem resultados registrados.</td></tr>';
    $('resultadoData').value = F.todayISO();
    F.openModal('modalIndicador');
  }

  async function adicionarResultado() {
    const id = $('indicadorId').value;
    if (!id) return;
    if (!$('resultadoValor').value.trim()) { notice('Informe o resultado apurado.', 'error'); return; }
    await api.post(`/api/indicators/${id}/results`, {
      reference_date: $('resultadoData').value || F.todayISO(),
      reference_period: $('resultadoPeriodo').value || null,
      value: $('resultadoValor').value,
      notes: $('resultadoNotas').value || null
    });
    $('resultadoValor').value = '';
    $('resultadoNotas').value = '';
    $('resultadoPeriodo').value = '';
    notice('Resultado registrado.', 'ok');
    await F.load();
    openIndicator(id);
  }

  F.renderers.push(renderKpis, renderTabela, renderTendencias, renderHistorico, renderDesempenho);

  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.side-link').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.side-link').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        const target = document.getElementById(btn.dataset.target);
        if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    });
    $('btnNovoIndicador').addEventListener('click', () => {
      notice('Cadastre indicadores no módulo de Processos, vinculados a um processo.', false);
      window.location.href = '/processos';
    });
    $('resultadoAdicionar').addEventListener('click', adicionarResultado);
    F.load();
  });
})();
