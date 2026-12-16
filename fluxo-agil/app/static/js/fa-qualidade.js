/* Fluxo Ágil — qualidade: PDCA/SDCA, indicadores, POPs, checklists e riscos. */
(function () {
  'use strict';
  const F = window.FA;
  const { esc, $, fmtDate, fmtDateTime, state, api, notice } = F;

  // ======================================================= cards por processo
  function renderProcessCards() {
    renderIndicadoresCard();
    renderDocumentosCard();
    renderRiscosCard();
  }

  function renderIndicadoresCard() {
    const holder = $('tabelaIndicadores');
    const list = state.indicators.filter(i => i.process_id === state.selectedProcessId);
    if (!list.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhum KPI cadastrado para o processo selecionado.</div>';
      return;
    }
    const rows = list.map(i => {
      const perf = F.PERF[i.performance] || F.PERF.sem_dados;
      const polarity = i.polarity === 'menor_melhor' ? '≤' : '≥';
      return `<tr class="clickable" data-ind="${i.id}">
        <td class="bulk-col"><input type="checkbox" data-bulk-check="indicador" value="${i.id}" aria-label="Selecionar KPI ${esc(i.name)}"></td>
        <td>${esc(i.name)}</td>
        <td>${i.latest ? esc(i.latest.value) + ' ' + esc(i.unit || '') : '—'}</td>
        <td>${i.target_value ? polarity + ' ' + esc(i.target_value) + ' ' + esc(i.unit || '') : '—'}</td>
        <td><span class="pill ${perf[1]}">${perf[0]}</span></td>
      </tr>`;
    }).join('');
    holder.innerHTML = `<table class="compact"><thead><tr>
      <th class="bulk-col"><input type="checkbox" data-bulk-all aria-label="Selecionar todos"></th>
      <th>KPI</th><th>Atual</th><th>Meta</th><th>Situação</th></tr></thead><tbody>${rows}</tbody></table>`;
    holder.querySelectorAll('[data-ind]').forEach(el =>
      el.addEventListener('click', e => {
        if (e.target.closest('input')) return;
        openIndicatorModal(el.dataset.ind);
      }));
  }

  function renderDocumentosCard() {
    const holder = $('listaDocumentos');
    const pops = state.pops.filter(p => p.process_id === state.selectedProcessId);
    const checks = state.checklists.filter(c => c.process_id === state.selectedProcessId || c.activity_id);
    const risks = state.risks.filter(r => r.process_id === state.selectedProcessId
      && (r.status === 'aberta' || r.status === 'em_tratamento'));

    const popRows = pops.map(p => `
      <div class="activity has-bulk clickable" data-pop="${p.id}">
        <input type="checkbox" data-bulk-check="pop" value="${p.id}" aria-label="Selecionar POP ${esc(p.title)}">
        <div><strong>POP — ${esc(p.title)}</strong><small>Versão ${esc(p.version)} · revisão ${p.review_date ? fmtDate(p.review_date) : '—'}</small></div>
        <select class="row-select" data-pop-status="${p.id}" aria-label="Alterar aprovação do POP">
          <option value="rascunho" ${p.approval_status === 'rascunho' ? 'selected' : ''}>Rascunho</option>
          <option value="em_revisao" ${p.approval_status === 'em_revisao' ? 'selected' : ''}>Em revisão</option>
          <option value="aprovado" ${p.approval_status === 'aprovado' ? 'selected' : ''}>Vigente</option>
          <option value="obsoleto" ${p.approval_status === 'obsoleto' ? 'selected' : ''}>Obsoleto</option>
        </select>
        <button class="btn small" data-open-pop="${p.id}">Abrir</button>
      </div>`);
    const checkRows = checks.slice(0, 6).map(c => `
      <div class="activity has-bulk clickable" data-check="${c.id}">
        <input type="checkbox" data-bulk-check="checklist" value="${c.id}" aria-label="Selecionar checklist ${esc(c.name)}">
        <div><strong>Checklist — ${esc(c.name)}</strong><small>${(c.items || []).length} itens</small></div>
        <span class="pill blue">Ativo</span>
        <button class="btn small" data-open-check="${c.id}">Abrir</button>
      </div>`);
    const riskRow = `
      <div class="activity clickable" id="docRiscosRow">
        <div><strong>Registro de não conformidades</strong><small>Ocorrências vinculadas ao processo</small></div>
        <span class="pill ${risks.length ? 'orange' : 'green'}">${risks.length} aberta(s)</span>
        <button class="btn small" id="docRiscosAbrir">Abrir</button>
      </div>`;

    holder.innerHTML = [...popRows, ...checkRows, riskRow].join('')
      || '<div class="empty-hint">Nenhum documento vinculado.</div>';
    holder.querySelectorAll('[data-open-pop]').forEach(el =>
      el.addEventListener('click', e => { e.stopPropagation(); openPopModal(el.dataset.openPop); }));
    holder.querySelectorAll('[data-open-check]').forEach(el =>
      el.addEventListener('click', e => { e.stopPropagation(); openChecklistModal(el.dataset.openCheck); }));
    holder.querySelectorAll('[data-pop]').forEach(el =>
      el.addEventListener('click', e => {
        if (e.target.closest('select,input') || e.target.closest('button')) return;
        openPopModal(el.dataset.pop);
      }));
    holder.querySelectorAll('[data-check]').forEach(el =>
      el.addEventListener('click', e => {
        if (e.target.closest('input')) return;
        openChecklistModal(el.dataset.check);
      }));
    const riskBtn = $('docRiscosAbrir');
    if (riskBtn) riskBtn.addEventListener('click', e => {
      e.stopPropagation();
      $('riscos').scrollIntoView({ behavior: 'smooth' });
    });
    F.wireInline(holder);
  }

  function renderRiscosCard() {
    const holder = $('tabelaRiscos');
    const status = $('riscoFiltro').value;
    let list = state.risks.slice();
    if (status) list = list.filter(r => r.status === status);
    if (!list.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhum risco registrado.</div>';
      return;
    }
    holder.innerHTML = `<table class="compact"><thead><tr>
      <th class="bulk-col"><input type="checkbox" data-bulk-all aria-label="Selecionar todos"></th>
      <th>Risco</th><th>Processo</th><th>Tipo</th><th>Severidade</th><th>Prazo</th><th>Status</th></tr></thead>
      <tbody>${list.map(r => `
        <tr class="clickable" data-risk="${r.id}">
          <td class="bulk-col"><input type="checkbox" data-bulk-check="risco" value="${r.id}" aria-label="Selecionar risco ${esc(r.title)}"></td>
          <td>${esc(r.title)}</td>
          <td>${esc(F.processLabel(r.process_id))}</td>
          <td>${esc(String(r.risk_type).replace('_', ' '))}</td>
          <td>${r.severity ? `<span class="pill ${r.severity === 'critica' || r.severity === 'alta' ? 'red' : r.severity === 'media' ? 'orange' : 'gray'}">${esc(r.severity)}</span>` : '—'}</td>
          <td>${r.due_date ? fmtDate(r.due_date) : '—'}</td>
          <td><select class="row-select" data-risk-status="${r.id}" aria-label="Alterar status da ocorrência">
            <option value="aberta" ${r.status === 'aberta' ? 'selected' : ''}>Aberta</option>
            <option value="em_tratamento" ${r.status === 'em_tratamento' ? 'selected' : ''}>Em tratamento</option>
            <option value="resolvida" ${r.status === 'resolvida' ? 'selected' : ''}>Resolvida</option>
            <option value="cancelada" ${r.status === 'cancelada' ? 'selected' : ''}>Cancelada</option>
          </select></td>
        </tr>`).join('')}
      </tbody></table>`;
    holder.querySelectorAll('[data-risk]').forEach(el =>
      el.addEventListener('click', e => {
        if (e.target.closest('input,select')) return;
        openRiskModal(el.dataset.risk);
      }));
    F.wireInline(holder);
  }

  // ============================================================== ciclos
  let cycleCache = null;

  async function openCycleModal(id) {
    cycleCache = null;
    $('cicloErro').classList.add('hidden');
    F.fillProcessSelect($('cicloProcesso'), { allowEmpty: false, emptyLabel: 'Selecione...' });
    $('cicloIndicadores').innerHTML = state.indicators.map(i => `
      <label class="checkbox-row"><input type="checkbox" data-ciclo-ind="${i.id}"> ${esc(i.name)}</label>`).join('')
      || '<div class="empty-hint">Cadastre indicadores para vinculá-los ao ciclo.</div>';

    if (id) {
      cycleCache = await api.get('/api/cycles/' + id);
      $('cicloModalTitle').textContent = cycleCache.title;
      $('cicloModalSub').textContent = `${cycleCache.cycle_type.toUpperCase()} · ${F.CYCLE_STATUS[cycleCache.status] || cycleCache.status}`;
      $('cicloId').value = cycleCache.id;
      $('cicloTipo').value = cycleCache.cycle_type;
      $('cicloProcesso').value = cycleCache.process_id;
      $('cicloStatus').value = cycleCache.status;
      $('cicloTitulo').value = cycleCache.title;
      $('cicloResponsavel').value = cycleCache.responsible || '';
      $('cicloProblema').value = cycleCache.problem || cycleCache.opportunity || '';
      $('cicloSituacao').value = cycleCache.current_situation || '';
      $('cicloCausas').value = cycleCache.causes || '';
      $('cicloMeta').value = cycleCache.goal_text || '';
      $('cicloPrazo').value = cycleCache.due_date || '';
      $('cicloPlan').value = cycleCache.plan_notes || '';
      $('cicloDo').value = cycleCache.do_notes || '';
      $('cicloCheck').value = cycleCache.check_notes || '';
      $('cicloCheckConclusao').value = cycleCache.check_conclusion || '';
      $('cicloAct').value = cycleCache.act_notes || '';
      $('cicloPadrao').value = cycleCache.standard_description || '';
      $('cicloCriterios').value = cycleCache.quality_criteria || '';
      $('cicloResultado').value = cycleCache.final_result || '';
      document.querySelectorAll('[data-ciclo-ind]').forEach(cb => {
        cb.checked = (cycleCache.indicator_ids || []).includes(cb.dataset.cicloInd);
      });
      renderCycleActions(cycleCache);
      renderCycleLogs(id);
    } else {
      $('cicloModalTitle').textContent = 'Novo ciclo PDCA / SDCA';
      $('cicloModalSub').textContent = 'Abra um ciclo quando houver melhoria (PDCA) ou manutenção de padrão (SDCA).';
      $('cicloId').value = '';
      ['cicloTitulo', 'cicloResponsavel', 'cicloProblema', 'cicloSituacao', 'cicloCausas', 'cicloMeta',
        'cicloPlan', 'cicloDo', 'cicloCheck', 'cicloCheckConclusao', 'cicloAct', 'cicloPadrao',
        'cicloCriterios', 'cicloResultado'].forEach(fid => $(fid).value = '');
      $('cicloPrazo').value = '';
      $('cicloTipo').value = 'pdca';
      $('cicloStatus').value = 'planejamento';
      $('cicloProcesso').value = state.selectedProcessId || '';
      document.querySelectorAll('[data-ciclo-ind]').forEach(cb => cb.checked = false);
      $('cicloAcoesTabela').innerHTML = '<tr><td colspan="6" class="empty-hint">Salve o ciclo para registrar ações.</td></tr>';
      $('cicloLogs').innerHTML = '';
    }
    $('fasePlanTitulo').textContent = $('cicloTipo').value === 'sdca'
      ? 'STANDARD · Padronizar' : 'PLAN · Planejar';
    $('cicloExcluir').style.display = id ? '' : 'none';
    F.openModal('modalCiclo');
  }

  function renderCycleActions(cycle) {
    const holder = $('cicloAcoesTabela');
    const actions = cycle.actions || [];
    if (!actions.length) {
      holder.innerHTML = '<tr><td colspan="6" class="empty-hint">Nenhuma ação registrada.</td></tr>';
      return;
    }
    holder.innerHTML = actions.map(a => `
      <tr>
        <td>${esc(a.phase.toUpperCase())}</td>
        <td>${esc(a.description)}</td>
        <td>${esc(a.responsible || '—')}</td>
        <td>${a.due_date ? fmtDate(a.due_date) : '—'}</td>
        <td>
          <select class="mini" data-action-status="${a.id}">
            ${['pendente', 'em_andamento', 'concluida', 'cancelada'].map(s =>
              `<option value="${s}" ${a.status === s ? 'selected' : ''}>${s}</option>`).join('')}
          </select>
        </td>
        <td><button class="btn small danger" data-action-del="${a.id}">×</button></td>
      </tr>`).join('');
    holder.querySelectorAll('[data-action-status]').forEach(sel =>
      sel.addEventListener('change', async () => {
        await api.put('/api/cycle-actions/' + sel.dataset.actionStatus, { status: sel.value });
        notice('Ação atualizada.', 'ok');
        openCycleModal(cycle.id);
      }));
    holder.querySelectorAll('[data-action-del]').forEach(btn =>
      btn.addEventListener('click', async () => {
        if (!confirm('Remover esta ação do ciclo?')) return;
        await api.del('/api/cycle-actions/' + btn.dataset.actionDel);
        openCycleModal(cycle.id);
      }));
  }

  async function renderCycleLogs(id) {
    const detail = await api.get('/api/cycles/' + id);
    $('cicloLogs').innerHTML = (detail.logs || []).slice().reverse().map(l => `
      <tr><td>${fmtDateTime(l.created_at)}</td><td>${esc(l.description)}</td></tr>`).join('')
      || '<tr><td colspan="2" class="empty-hint">Sem alterações registradas.</td></tr>';
  }

  async function salvarCiclo() {
    const id = $('cicloId').value;
    const indicatorIds = [...document.querySelectorAll('[data-ciclo-ind]')].filter(cb => cb.checked).map(cb => cb.dataset.cicloInd);
    const body = {
      cycle_type: $('cicloTipo').value,
      process_id: $('cicloProcesso').value,
      title: $('cicloTitulo').value,
      responsible: $('cicloResponsavel').value || null,
      problem: $('cicloProblema').value || null,
      current_situation: $('cicloSituacao').value || null,
      causes: $('cicloCausas').value || null,
      goal_text: $('cicloMeta').value || null,
      due_date: $('cicloPrazo').value || null,
      indicator_ids: indicatorIds,
      plan_notes: $('cicloPlan').value || null,
      do_notes: $('cicloDo').value || null,
      check_notes: $('cicloCheck').value || null,
      check_conclusion: $('cicloCheckConclusao').value || null,
      act_notes: $('cicloAct').value || null,
      standard_description: $('cicloPadrao').value || null,
      quality_criteria: $('cicloCriterios').value || null,
      final_result: $('cicloResultado').value || null,
      status: $('cicloStatus').value
    };
    try {
      const saved = id ? await api.put('/api/cycles/' + id, body) : await api.post('/api/cycles', body);
      $('cicloId').value = saved.id;
      notice(id ? 'Ciclo atualizado.' : 'Ciclo aberto.', 'ok');
      await F.load();
      await openCycleModal(saved.id);
      return saved;
    } catch (err) {
      const box = $('cicloErro');
      box.textContent = err.message;
      box.classList.remove('hidden');
      return null;
    }
  }

  async function excluirCiclo() {
    const id = $('cicloId').value;
    if (!id || !confirm('Excluir este ciclo e todo o seu histórico de ações?')) return;
    await api.del('/api/cycles/' + id);
    F.closeModal('modalCiclo');
    notice('Ciclo excluído.', 'ok');
    await F.load();
  }

  // =========================================================== indicadores
  async function openIndicatorModal(id) {
    const ind = id ? state.indicators.find(i => i.id === id) : null;
    $('indicadorErro').classList.add('hidden');
    $('indicadorModalTitle').textContent = ind ? ind.name : 'Novo KPI';
    $('indicadorId').value = ind ? ind.id : '';
    F.fillProcessSelect($('indicadorProcesso'), { allowEmpty: false, emptyLabel: 'Selecione...' });
    $('indicadorNome').value = ind?.name || '';
    $('indicadorProcesso').value = ind?.process_id || state.selectedProcessId || '';
    $('indicadorDescricao').value = ind?.description || '';
    $('indicadorObjetivo').value = ind?.objective || '';
    $('indicadorFormula').value = ind?.formula || '';
    $('indicadorUnidade').value = ind?.unit || '';
    $('indicadorPolaridade').value = ind?.polarity || 'maior_melhor';
    $('indicadorMeta').value = ind?.target_value || '';
    $('indicadorFrequencia').value = ind?.frequency || 'mensal';
    $('indicadorResponsavel').value = ind?.owner || '';
    $('indicadorStatus').value = ind?.status || 'ativo';
    $('indicadorFonte').value = ind?.data_source || '';
    $('indicadorExcluir').style.display = ind ? '' : 'none';

    const results = ind ? (ind.results || []) : [];
    F.drawChart($('indicadorChart'), results, ind ? ind.target_numeric : null);
    $('indicadorResultados').innerHTML = results.length
      ? results.slice().reverse().map(r => `
        <tr>
          <td>${fmtDate(r.reference_date)}${r.reference_period ? ' · ' + esc(r.reference_period) : ''}</td>
          <td><strong>${esc(r.value)}</strong> ${esc(ind?.unit || '')}</td>
          <td>${esc(r.notes || '—')}</td>
          <td>${fmtDateTime(r.recorded_at)}</td>
          <td><button class="btn small danger" data-del-result="${r.id}">×</button></td>
        </tr>`).join('')
      : '<tr><td colspan="5" class="empty-hint">Sem resultados registrados — registre apenas valores reais apurados.</td></tr>';
    $('indicadorResultados').querySelectorAll('[data-del-result]').forEach(btn =>
      btn.addEventListener('click', async () => {
        if (!confirm('Remover este resultado do histórico?')) return;
        await api.del('/api/indicator-results/' + btn.dataset.delResult);
        await F.load();
        openIndicatorModal(ind.id);
      }));
    $('resultadoData').value = F.todayISO();
    F.openModal('modalIndicador');
  }

  async function salvarIndicador() {
    const id = $('indicadorId').value;
    const body = {
      name: $('indicadorNome').value,
      process_id: $('indicadorProcesso').value || null,
      description: $('indicadorDescricao').value || null,
      objective: $('indicadorObjetivo').value || null,
      formula: $('indicadorFormula').value || null,
      unit: $('indicadorUnidade').value || null,
      polarity: $('indicadorPolaridade').value,
      target_value: $('indicadorMeta').value || null,
      frequency: $('indicadorFrequencia').value,
      owner: $('indicadorResponsavel').value || null,
      data_source: $('indicadorFonte').value || null,
      status: $('indicadorStatus').value
    };
    try {
      const saved = id ? await api.put('/api/indicators/' + id, body) : await api.post('/api/indicators', body);
      $('indicadorId').value = saved.id;
      notice(id ? 'KPI atualizado.' : 'KPI criado.', 'ok');
      await F.load();
      await openIndicatorModal(saved.id);
      return saved;
    } catch (err) {
      const box = $('indicadorErro');
      box.textContent = err.message;
      box.classList.remove('hidden');
      return null;
    }
  }

  async function adicionarResultado() {
    const id = $('indicadorId').value;
    if (!id) {
      notice('Salve o indicador antes de registrar resultados.', 'error');
      return;
    }
    if (!$('resultadoValor').value.trim()) {
      notice('Informe o resultado apurado.', 'error');
      return;
    }
    await api.post(`/api/indicators/${id}/results`, {
      reference_date: $('resultadoData').value || F.todayISO(),
      reference_period: $('resultadoPeriodo').value || null,
      value: $('resultadoValor').value,
      notes: $('resultadoNotas').value || null
    });
    $('resultadoValor').value = '';
    $('resultadoNotas').value = '';
    $('resultadoPeriodo').value = '';
    notice('Resultado registrado no histórico.', 'ok');
    await F.load();
    openIndicatorModal(id);
  }

  async function excluirIndicador() {
    const id = $('indicadorId').value;
    if (!id || !confirm('Excluir este KPI e todo o histórico de resultados?')) return;
    await api.del('/api/indicators/' + id);
    F.closeModal('modalIndicador');
    notice('KPI excluído.', 'ok');
    await F.load();
  }

  // ================================================================== POPs
  async function openPopModal(id) {
    const pop = id ? state.pops.find(p => p.id === id) : null;
    $('popErro').classList.add('hidden');
    $('popModalTitle').textContent = pop ? pop.title : 'Novo POP';
    $('popId').value = pop ? pop.id : '';
    F.fillProcessSelect($('popProcesso'), { allowEmpty: false, emptyLabel: 'Sem vínculo' });
    $('popTitulo').value = pop?.title || '';
    $('popCodigo').value = pop?.code || '';
    $('popProcesso').value = pop?.process_id || state.selectedProcessId || '';
    $('popResponsavel').value = pop?.owner || '';
    $('popObjetivo').value = pop?.objective || '';
    $('popAbrangencia').value = pop?.scope || '';
    $('popMateriais').value = pop?.materials || '';
    $('popCriterioExec').value = pop?.execution_criteria || '';
    $('popCriterioQual').value = pop?.quality_criteria || '';
    $('popRegistros').value = pop?.records || '';
    $('popElaboracao').value = pop?.elaboration_date || '';
    $('popRevisao').value = pop?.review_date || '';
    $('popVersao').value = pop?.version || '1.0';
    $('popAprovacao').value = pop?.approval_status || 'rascunho';
    F.fillRows('popEtapas', pop?.steps || []);
    $('popExcluir').style.display = pop ? '' : 'none';
    F.openModal('modalPop');
  }

  async function salvarPop() {
    const id = $('popId').value;
    const body = {
      title: $('popTitulo').value,
      code: $('popCodigo').value || null,
      process_id: $('popProcesso').value || null,
      owner: $('popResponsavel').value || null,
      objective: $('popObjetivo').value || null,
      scope: $('popAbrangencia').value || null,
      materials: $('popMateriais').value || null,
      steps: F.readRows('popEtapas'),
      execution_criteria: $('popCriterioExec').value || null,
      quality_criteria: $('popCriterioQual').value || null,
      records: $('popRegistros').value || null,
      elaboration_date: $('popElaboracao').value || null,
      review_date: $('popRevisao').value || null,
      version: $('popVersao').value || '1.0',
      approval_status: $('popAprovacao').value
    };
    try {
      if (id) await api.put('/api/pops/' + id, body); else await api.post('/api/pops', body);
      F.closeModal('modalPop');
      notice('POP salvo.', 'ok');
      await F.load();
    } catch (err) {
      const box = $('popErro');
      box.textContent = err.message;
      box.classList.remove('hidden');
    }
  }

  async function excluirPop() {
    const id = $('popId').value;
    if (!id || !confirm('Excluir este POP?')) return;
    await api.del('/api/pops/' + id);
    F.closeModal('modalPop');
    notice('POP excluído.', 'ok');
    await F.load();
  }

  // ============================================================ checklists
  async function openChecklistModal(id) {
    const ck = id ? state.checklists.find(c => c.id === id) : null;
    $('checklistErro').classList.add('hidden');
    $('checklistModalTitle').textContent = ck ? ck.name : 'Novo checklist';
    $('checklistId').value = ck ? ck.id : '';
    F.fillProcessSelect($('checklistProcesso'), { emptyLabel: '—' });
    F.fillProcessSelect($('checklistAtividade'), { onlyLeaf: true, emptyLabel: '—' });
    $('checklistNome').value = ck?.name || '';
    $('checklistProcesso').value = ck?.process_id || '';
    $('checklistAtividade').value = ck?.activity_id || '';
    $('checklistResponsavel').value = ck?.owner || '';
    F.fillRows('checklistItens', ck?.items || []);
    $('checklistExcluir').style.display = ck ? '' : 'none';

    if (ck) {
      const detail = await api.get('/api/checklists/' + ck.id);
      $('checklistHistorico').innerHTML = (detail.executions || []).map(e => `
        <tr><td>${fmtDateTime(e.completed_at)}</td><td>${esc(e.verified_by || '—')}</td>
        <td>${(e.items || []).filter(i => i.checked).length}/${(e.items || []).length}</td>
        <td>${esc(e.notes || '—')}</td></tr>`).join('')
        || '<tr><td colspan="4" class="empty-hint">Sem execuções registradas.</td></tr>';
    } else {
      $('checklistHistorico').innerHTML = '';
    }
    F.openModal('modalChecklist');
  }

  async function salvarChecklist() {
    const id = $('checklistId').value;
    const body = {
      name: $('checklistNome').value,
      process_id: $('checklistProcesso').value || null,
      activity_id: $('checklistAtividade').value || null,
      owner: $('checklistResponsavel').value || null,
      items: F.readRows('checklistItens')
    };
    try {
      if (id) await api.put('/api/checklists/' + id, body); else await api.post('/api/checklists', body);
      F.closeModal('modalChecklist');
      notice('Checklist salvo.', 'ok');
      await F.load();
    } catch (err) {
      const box = $('checklistErro');
      box.textContent = err.message;
      box.classList.remove('hidden');
    }
  }

  async function excluirChecklist() {
    const id = $('checklistId').value;
    if (!id || !confirm('Excluir este checklist e suas execuções?')) return;
    await api.del('/api/checklists/' + id);
    F.closeModal('modalChecklist');
    notice('Checklist excluído.', 'ok');
    await F.load();
  }

  // ================================================================ riscos
  function openRiskModal(id) {
    const risk = id ? state.risks.find(r => r.id === id) : null;
    $('riscoErro').classList.add('hidden');
    $('riscoModalTitle').textContent = risk ? risk.title : 'Novo risco / ocorrência';
    $('riscoId').value = risk ? risk.id : '';
    F.fillProcessSelect($('riscoProcesso'), { allowEmpty: false, emptyLabel: 'Selecione...' });
    $('riscoTitulo').value = risk?.title || '';
    $('riscoProcesso').value = risk?.process_id || state.selectedProcessId || '';
    $('riscoTipo').value = risk?.risk_type || 'nao_conformidade';
    $('riscoProbabilidade').value = risk?.probability || '';
    $('riscoSeveridade').value = risk?.severity || '';
    $('riscoDescricao').value = risk?.description || '';
    $('riscoCausa').value = risk?.cause || '';
    $('riscoImpacto').value = risk?.impact || '';
    $('riscoCorretiva').value = risk?.corrective_action || '';
    $('riscoPreventiva').value = risk?.preventive_action || '';
    $('riscoResponsavel').value = risk?.responsible || '';
    $('riscoPrazo').value = risk?.due_date || '';
    $('riscoStatus').value = risk?.status || 'aberta';
    $('riscoResolucao').value = risk?.resolution_notes || '';
    $('riscoEvidencia').value = risk?.evidence || '';
    $('riscoExcluir').style.display = risk ? '' : 'none';
    $('riscoGerarPdca').style.display = risk && !risk.cycle_id ? '' : 'none';
    F.openModal('modalRisco');
  }

  async function salvarRisco() {
    const id = $('riscoId').value;
    const body = {
      title: $('riscoTitulo').value,
      process_id: $('riscoProcesso').value,
      risk_type: $('riscoTipo').value,
      probability: $('riscoProbabilidade').value || null,
      severity: $('riscoSeveridade').value || null,
      description: $('riscoDescricao').value || null,
      cause: $('riscoCausa').value || null,
      impact: $('riscoImpacto').value || null,
      corrective_action: $('riscoCorretiva').value || null,
      preventive_action: $('riscoPreventiva').value || null,
      responsible: $('riscoResponsavel').value || null,
      due_date: $('riscoPrazo').value || null,
      status: $('riscoStatus').value,
      resolution_notes: $('riscoResolucao').value || null,
      evidence: $('riscoEvidencia').value || null
    };
    try {
      if (id) await api.put('/api/risks/' + id, body); else await api.post('/api/risks', body);
      F.closeModal('modalRisco');
      notice('Ocorrência registrada.', 'ok');
      await F.load();
    } catch (err) {
      const box = $('riscoErro');
      box.textContent = err.message;
      box.classList.remove('hidden');
    }
  }

  async function excluirRisco() {
    const id = $('riscoId').value;
    if (!id || !confirm('Excluir esta ocorrência?')) return;
    await api.del('/api/risks/' + id);
    F.closeModal('modalRisco');
    notice('Ocorrência excluída.', 'ok');
    await F.load();
  }

  async function gerarPdca() {
    const id = $('riscoId').value;
    if (!id) return;
    try {
      const cycle = await api.post(`/api/risks/${id}/to-pdca`);
      F.closeModal('modalRisco');
      notice('Ciclo PDCA criado a partir da ocorrência.', 'ok');
      await F.load();
      openCycleModal(cycle.id);
    } catch (err) { notice(err.message, 'error'); }
  }

  // ============================================================== bulk
  function bulkIdsOf(els, type) {
    return els.filter(el => el.dataset.bulkCheck === type).map(el => el.value);
  }

  async function bulkDeleteIndicators(els) {
    const ids = bulkIdsOf(els, 'indicador');
    if (!ids.length) return;
    const r = await api.post('/api/indicators/batch-delete', { ids });
    notice(`${r.deleted} KPI(s) excluído(s) com o histórico de resultados.`, 'ok');
    await F.load();
  }

  async function bulkDeleteDocuments(els) {
    const popIds = bulkIdsOf(els, 'pop');
    const checkIds = bulkIdsOf(els, 'checklist');
    let deleted = 0;
    if (popIds.length) deleted += (await api.post('/api/pops/batch-delete', { ids: popIds })).deleted;
    if (checkIds.length) deleted += (await api.post('/api/checklists/batch-delete', { ids: checkIds })).deleted;
    notice(`${deleted} documento(s) excluído(s).`, 'ok');
    await F.load();
  }

  async function bulkDeleteRisks(els) {
    const ids = bulkIdsOf(els, 'risco');
    if (!ids.length) return;
    const r = await api.post('/api/risks/batch-delete', { ids });
    notice(`${r.deleted} risco(s)/ocorrência(s) excluído(s).`, 'ok');
    await F.load();
  }

  // ============================================================== eventos
  function wireEvents() {
    F.injectBulkBar('bulkIndicadores', {});
    F.injectBulkBar('bulkDocumentos', {});
    F.injectBulkBar('bulkRiscos', {});

    F.wireBulkBar($('indicadores'), {
      confirmDelete: els => `Excluir ${els.length} KPI(s) selecionado(s) e todo o histórico de resultados?\n\nEsta ação não pode ser desfeita.`,
      countText: els => `${els.length} KPI(s) selecionado(s)`,
      onDelete: bulkDeleteIndicators
    });
    F.wireBulkBar($('documentos'), {
      confirmDelete: els => `Excluir ${els.length} documento(s) selecionado(s) (POPs/checklists)?\n\nEsta ação não pode ser desfeita.`,
      countText: els => `${els.length} documento(s) selecionado(s)`,
      onDelete: bulkDeleteDocuments
    });
    F.wireBulkBar($('riscos'), {
      confirmDelete: els => `Excluir ${els.length} risco(s)/ocorrência(s) selecionado(s)?\n\nEsta ação não pode ser desfeita.`,
      countText: els => `${els.length} item(ns) selecionado(s)`,
      onDelete: bulkDeleteRisks
    });
    $('btnVerCiclos').addEventListener('click', () => {
      const list = state.cycles.map(c => ({
        cycle: c,
        html: `<strong>${esc(c.title)}</strong>
          <small>${c.cycle_type.toUpperCase()} · ${esc(F.CYCLE_STATUS[c.status] || c.status)} · ${esc(F.processLabel(c.process_id))}</small>`
      }));
      F.openList('Ciclos PDCA / SDCA', 'Melhoria contínua e manutenção de padrões.',
        list, item => openCycleModal(item.cycle.id));
    });
    $('btnNovoCiclo').addEventListener('click', () => openCycleModal(null));
    $('cicloSalvar').addEventListener('click', salvarCiclo);
    $('cicloExcluir').addEventListener('click', excluirCiclo);
    $('cicloTipo').addEventListener('change', () => {
      $('fasePlanTitulo').textContent = $('cicloTipo').value === 'sdca'
        ? 'STANDARD · Padronizar' : 'PLAN · Planejar';
    });
    $('acaoAdicionar').addEventListener('click', async () => {
      let id = $('cicloId').value;
      if (!id) {
        const saved = await salvarCiclo();
        if (!saved) return;
        id = saved.id;
      }
      if (!$('acaoDescricao').value.trim()) { notice('Descreva a ação.', 'error'); return; }
      await api.post(`/api/cycles/${id}/actions`, {
        phase: $('acaoFase').value,
        description: $('acaoDescricao').value,
        responsible: $('acaoResponsavel').value || null,
        due_date: $('acaoPrazo').value || null
      });
      $('acaoDescricao').value = '';
      $('acaoResponsavel').value = '';
      $('acaoPrazo').value = '';
      openCycleModal(id);
    });

    $('btnNovoIndicador').addEventListener('click', () => openIndicatorModal(null));
    $('indicadorSalvar').addEventListener('click', salvarIndicador);
    $('indicadorExcluir').addEventListener('click', excluirIndicador);
    $('resultadoAdicionar').addEventListener('click', adicionarResultado);

    $('btnNovoDocumento').addEventListener('click', () => openPopModal(null));
    $('popSalvar').addEventListener('click', salvarPop);
    $('popExcluir').addEventListener('click', excluirPop);
    $('checklistSalvar').addEventListener('click', salvarChecklist);
    $('checklistExcluir').addEventListener('click', excluirChecklist);

    $('btnNovaOcorrencia').addEventListener('click', () => openRiskModal(null));
    $('riscoSalvar').addEventListener('click', salvarRisco);
    $('riscoExcluir').addEventListener('click', excluirRisco);
    $('riscoGerarPdca').addEventListener('click', gerarPdca);
    $('riscoFiltro').addEventListener('change', renderRiscosCard);
  }

  window.FAQualidade = { openCycleModal, renderProcessCards };

  document.addEventListener('DOMContentLoaded', wireEvents);
})();
