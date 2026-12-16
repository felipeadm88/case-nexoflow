/* Fluxo Ágil — Gestão Estratégica: cenários, Porter, SWOT, BSC, OEs/IEs,
   planos de ação e indicadores estratégicos. */
(function () {
  'use strict';
  const F = window.FA;
  const { esc, $, fmtDate, fmtDateTime, api, notice } = F;

  const S = {
    profile: null, scenarios: [], porter: [], swot: [], crossings: [],
    themes: [], objectives: [], objLinks: [], objProcessLinks: [],
    initiatives: [], plans: [], indicators: [], processes: []
  };

  const PERSP = {
    financeira: 'Financeira', clientes: 'Clientes',
    processos: 'Processos internos', aprendizado: 'Aprendizado e crescimento'
  };
  const CROSS = {
    ofensiva: 'Ofensiva (força × oportunidade)',
    retencao: 'Retenção (força × ameaça)',
    superacao: 'Superação (fraqueza × oportunidade)',
    defensiva: 'Defensiva (fraqueza × ameaça)'
  };
  const CROSS_MAP = {
    'forca|oportunidade': 'ofensiva', 'oportunidade|forca': 'ofensiva',
    'forca|ameaca': 'retencao', 'ameaca|forca': 'retencao',
    'fraqueza|oportunidade': 'superacao', 'oportunidade|fraqueza': 'superacao',
    'fraqueza|ameaca': 'defensiva', 'ameaca|fraqueza': 'defensiva'
  };
  const QUAD = {
    forca: ['Forças', 'level-support'], fraqueza: ['Fraquezas', 'level-other'],
    oportunidade: ['Oportunidades', 'level-main'], ameaca: ['Ameaças', 'level-strategy']
  };
  const PERF = F.PERF;
  const PRIOR = { alta: ['Alta', 'red'], media: ['Média', 'orange'], baixa: ['Baixa', 'gray'] };

  const objLabel = id => {
    const o = S.objectives.find(x => x.id === id);
    return o ? (o.code ? o.code + ' — ' : '') + o.title : '—';
  };

  // ---------------------------------------------------------------- carga
  async function load() {
    try {
      const [profile, scenarios, porter, swot, crossings, themes, objectives,
        objLinks, objProcessLinks, initiatives, plans, indicators, processes] =
        await Promise.all([
          api.get('/api/strategy/profile'),
          api.get('/api/strategy/scenarios'),
          api.get('/api/strategy/porter'),
          api.get('/api/strategy/swot'),
          api.get('/api/strategy/crossings'),
          api.get('/api/strategy/themes'),
          api.get('/api/strategy/objectives'),
          api.get('/api/strategy/objective-links'),
          api.get('/api/strategy/objective-process-links'),
          api.get('/api/strategy/initiatives'),
          api.get('/api/strategy/plans'),
          api.get('/api/strategy/indicators'),
          api.get('/api/processes')
        ]);
      Object.assign(S, {
        profile, scenarios, porter, swot, crossings, themes, objectives,
        objLinks, objProcessLinks, initiatives, plans, indicators, processes
      });
    } catch (err) {
      notice(err.message, 'error');
    }
    renderAll();
  }

  const renderers = [];
  function renderAll() {
    renderers.forEach(fn => { try { fn(); } catch (e) { console.error(e); } });
  }

  // ================================================================ KPIs
  function renderKpis() {
    const onTarget = S.indicators.filter(i => i.performance === 'na_meta').length;
    $('kpiOes').textContent = S.objectives.filter(o => o.status === 'ativo').length;
    $('kpiIniciativas').textContent = S.initiatives.filter(
      i => ['planejada', 'em_andamento'].includes(i.status)).length;
    $('kpiPlanos').textContent = S.plans.filter(
      p => ['planejado', 'em_andamento'].includes(p.status)).length;
    $('kpiMeta').textContent = onTarget;
    $('kpiSwot').textContent = S.swot.length;
    $('kpiCenarios').textContent = S.scenarios.length;
  }

  // ============================================================== perfil
  function renderPerfil() {
    const p = S.profile || {};
    const row = (label, value) => `
      <div class="improvement"><strong>${label}</strong>
        <small>${value ? esc(value) : 'Não definido'}</small></div>`;
    $('perfilResumo').innerHTML =
      row('Missão', p.mission) + row('Visão', p.vision) + row('Valores', p.values)
      + (p.competitive_advantage ? row('Vantagem competitiva', p.competitive_advantage) : '');
  }

  function renderBsc() {
    const byPersp = { financeira: [], clientes: [], processos: [], aprendizado: [] };
    S.objectives.forEach(o => (byPersp[o.perspective] || byPersp.financeira).push(o));
    $('bscMini').innerHTML = Object.keys(PERSP).map(key => `
      <div class="tree-level level-other" style="margin-bottom:8px">
        <h3>${PERSP[key]} · ${byPersp[key].length} objetivo(s)</h3>
        <div class="tree-items">${byPersp[key].slice(0, 3).map(o =>
          `<button class="tree-item" data-open-obj="${o.id}">${esc(o.title)}<small>${esc(o.owner || 'Sem responsável')}</small></button>`
        ).join('') || '<div class="empty-hint" style="flex:1">Sem objetivos.</div>'}</div>
      </div>`).join('');
    $('bscMini').querySelectorAll('[data-open-obj]').forEach(el =>
      el.addEventListener('click', () => openObjetivo(el.dataset.openObj)));
  }

  // ================================================================ SWOT
  function renderSwot() {
    $('swotGrid').innerHTML = Object.keys(QUAD).map(quadrant => {
      const items = S.swot.filter(i => i.quadrant === quadrant)
        .sort((a, b) => b.weight - a.weight);
      const [title, cls] = QUAD[quadrant];
      return `<div class="tree-level ${cls}">
        <h3>${title} · ${items.length}</h3>
        <div class="tree-items">${items.map(i => `
          <button class="tree-item" data-open-swot="${i.id}">${esc(i.title)}
            <small>Relevância ${i.weight}/5${i.source ? ' · ' + esc(i.source) : ''}</small></button>`
        ).join('') || '<div class="empty-hint" style="flex:1">Sem itens.</div>'}</div>
      </div>`;
    }).join('');
    $('swotGrid').querySelectorAll('[data-open-swot]').forEach(el =>
      el.addEventListener('click', () => openSwot(el.dataset.openSwot)));

    $('listaCruzamentos').innerHTML = S.crossings.length
      ? S.crossings.map(c => `
        <div class="activity clickable" data-open-cruz="${c.id}">
          <div><strong>${esc(c.item_a_title)} × ${esc(c.item_b_title)}</strong>
            <small>${esc(c.strategy_label || CROSS[c.strategy_type] || '')}${c.assessment ? ' · ' + esc(c.assessment.slice(0, 60)) : ''}</small></div>
          <span class="pill purple">${esc(c.strategy_type)}</span>
          <button class="btn small" data-cruz-ini="${c.id}">⤳ Iniciativa</button>
        </div>`).join('')
      : '<div class="empty-hint">Nenhum cruzamento registrado. Combine um fator interno com um externo.</div>';
    $('listaCruzamentos').querySelectorAll('[data-open-cruz]').forEach(el =>
      el.addEventListener('click', e => {
        if (e.target.closest('button')) return;
        openCruzamento(el.dataset.openCruz);
      }));
    $('listaCruzamentos').querySelectorAll('[data-cruz-ini]').forEach(el =>
      el.addEventListener('click', () => openCruzamento(el.dataset.cruzIni, 'ini')));
  }

  // =============================================================== porter
  function renderPorter() {
    $('porterLista').innerHTML = S.porter.length
      ? S.porter.map(f => `
        <div class="activity clickable" data-open-porter="${f.id}">
          <div><strong>${esc(f.name)}</strong>
            <small>${esc((f.description || '').slice(0, 70)) || 'Sem avaliação registrada'}</small></div>
          <span class="pill ${f.intensity === 'alta' ? 'red' : f.intensity === 'media' ? 'orange' : 'green'}">${esc(f.intensity)}</span>
          <div class="progress"><i style="width:${(f.score / 5) * 100}%"></i></div>
        </div>`).join('')
      : '<div class="empty-hint">Carregue as forças para avaliar.</div>';
    $('porterLista').querySelectorAll('[data-open-porter]').forEach(el =>
      el.addEventListener('click', () => openPorter(el.dataset.openPorter)));
  }

  // ============================================================= cenários
  function renderCenarios() {
    const holder = $('tabelaCenarios');
    if (!S.scenarios.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhum cenário cadastrado.</div>';
      return;
    }
    holder.innerHTML = `<table class="compact"><thead><tr>
      <th>Cenário</th><th>Tipo</th><th>Impacto</th><th>Probabilidade</th><th>Implicações</th></tr></thead>
      <tbody>${S.scenarios.map(s => `
        <tr class="clickable" data-open-cenario="${s.id}">
          <td>${esc(s.name)}</td>
          <td><span class="pill blue">${esc(s.scenario_type)}</span></td>
          <td>${esc(s.impact || '—')}</td>
          <td>${esc(s.probability || '—')}</td>
          <td>${esc((s.implications || '—').slice(0, 60))}</td>
        </tr>`).join('')}</tbody></table>`;
    holder.querySelectorAll('[data-open-cenario]').forEach(el =>
      el.addEventListener('click', () => openCenario(el.dataset.openCenario)));
  }

  // ============================================================ objetivos
  function renderObjetivos() {
    const holder = $('tabelaObjetivos');
    if (!S.objectives.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhum objetivo estratégico cadastrado.</div>';
      return;
    }
    holder.innerHTML = `<table class="compact"><thead><tr>
      <th>Objetivo</th><th>Perspectiva</th><th>Tema</th><th>Horizonte</th><th>Indicadores</th><th>Status</th></tr></thead>
      <tbody>${S.objectives.map(o => `
        <tr class="clickable" data-open-obj="${o.id}">
          <td>${esc(o.code ? o.code + ' — ' : '')}${esc(o.title)}</td>
          <td><span class="pill purple">${esc(PERSP[o.perspective] || o.perspective)}</span></td>
          <td>${esc((S.themes.find(t => t.id === o.theme_id) || {}).name || '—')}</td>
          <td>${o.horizon ? fmtDate(o.horizon) : '—'}</td>
          <td>${S.indicators.filter(i => i.objective_id === o.id).length}</td>
          <td><select class="row-select" data-obj-status="${o.id}" aria-label="Alterar status">
            <option value="ativo" ${o.status === 'ativo' ? 'selected' : ''}>Ativo</option>
            <option value="suspenso" ${o.status === 'suspenso' ? 'selected' : ''}>Suspenso</option>
            <option value="concluido" ${o.status === 'concluido' ? 'selected' : ''}>Concluído</option>
          </select></td>
        </tr>`).join('')}</tbody></table>`;
    holder.querySelectorAll('[data-open-obj]').forEach(el =>
      el.addEventListener('click', () => openObjetivo(el.dataset.openObj)));
    wireInline(holder);
  }

  // ================================================================ mapa
  function mapHtml(full) {
    const order = ['aprendizado', 'processos', 'clientes', 'financeira'];
    const cols = order.map(persp => {
      const objs = S.objectives.filter(o => o.perspective === persp);
      return `<div class="tree-level ${persp === 'financeira' ? 'level-strategy' : persp === 'clientes' ? 'level-main' : persp === 'processos' ? 'level-support' : 'level-other'}">
        <h3>${PERSP[persp]}</h3>
        <div class="tree-items">${objs.map(o => `
          <button class="tree-item" data-open-obj="${o.id}">${esc(o.title)}
            <small>${S.objLinks.filter(l => l.to_objective_id === o.id).length} causa(s) · ${S.indicators.filter(i => i.objective_id === o.id).length} indicador(es)</small></button>`
        ).join('') || '<div class="empty-hint" style="flex:1">Sem objetivos.</div>'}</div>
      </div>`;
    }).join('');
    const links = S.objLinks.map(l => {
      const from = S.objectives.find(o => o.id === l.from_objective_id);
      const to = S.objectives.find(o => o.id === l.to_objective_id);
      return `<div class="activity"><div><strong>${esc(from ? from.title : '—')} → ${esc(to ? to.title : '—')}</strong>
        <small>${esc(l.note || 'Relação causa-efeito')}</small></div><span></span>
        ${full ? `<button class="btn small danger" data-del-link="${l.id}">×</button>` : '<span></span>'}</div>`;
    }).join('');
    return cols + (full && links ? `<div class="section-label">Relações causa-efeito</div>${links}` : '');
  }

  function renderMapa() {
    $('mapaMini').innerHTML = mapHtml(false);
    $('mapaMini').querySelectorAll('[data-open-obj]').forEach(el =>
      el.addEventListener('click', () => openObjetivo(el.dataset.openObj)));
    $('mapaCompleto').innerHTML = mapHtml(true);
    $('mapaCompleto').querySelectorAll('[data-open-obj]').forEach(el =>
      el.addEventListener('click', () => openObjetivo(el.dataset.openObj)));
    $('mapaCompleto').querySelectorAll('[data-del-link]').forEach(el =>
      el.addEventListener('click', async () => {
        if (!confirm('Remover esta relação do mapa?')) return;
        await api.del('/api/strategy/objective-links/' + el.dataset.delLink);
        await load();
        F.openModal('modalMapa');
      }));
  }

  // ========================================================== iniciativas
  function renderIniciativas() {
    const holder = $('tabelaIniciativas');
    if (!S.initiatives.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhuma iniciativa cadastrada.</div>';
      return;
    }
    holder.innerHTML = `<table class="compact"><thead><tr>
      <th>Iniciativa</th><th>Origem</th><th>Objetivo</th><th>Prioridade</th><th>Progresso</th><th>Status</th></tr></thead>
      <tbody>${S.initiatives.map(i => {
        const pri = PRIOR[i.priority] || PRIOR.media;
        return `<tr class="clickable" data-open-ini="${i.id}">
          <td>${esc(i.code ? i.code + ' — ' : '')}${esc(i.title)}</td>
          <td><span class="pill gray">${esc(i.origin)}</span></td>
          <td>${esc(objLabel(i.objective_id))}</td>
          <td><span class="pill ${pri[1]}">${pri[0]} · ${i.score}</span></td>
          <td><div class="progress wide"><i style="width:${i.progress}%"></i></div></td>
          <td><select class="row-select" data-ini-status="${i.id}" aria-label="Alterar status">
            ${['planejada', 'em_andamento', 'concluida', 'suspensa', 'cancelada'].map(s =>
              `<option value="${s}" ${i.status === s ? 'selected' : ''}>${s.replace('_', ' ')}</option>`).join('')}
          </select></td>
        </tr>`;
      }).join('')}</tbody></table>`;
    holder.querySelectorAll('[data-open-ini]').forEach(el =>
      el.addEventListener('click', () => openIniciativa(el.dataset.openIni)));
    wireInline(holder);
  }

  // ================================================================ planos
  function renderPlanos() {
    const holder = $('tabelaPlanos');
    if (!S.plans.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhum plano de ação cadastrado.</div>';
      return;
    }
    holder.innerHTML = `<table class="compact"><thead><tr>
      <th>Plano</th><th>Vinculado a</th><th>Responsável</th><th>Prazo</th><th>Progresso</th><th>Status</th></tr></thead>
      <tbody>${S.plans.map(p => `
        <tr class="clickable" data-open-plano="${p.id}">
          <td>${esc(p.code ? p.code + ' — ' : '')}${esc(p.title)}</td>
          <td>${esc(p.objective_id ? 'OE: ' + objLabel(p.objective_id) : p.initiative_id ? 'IE: ' + (S.initiatives.find(x => x.id === p.initiative_id) || {}).title : '—')}</td>
          <td>${esc(p.owner || '—')}</td>
          <td>${p.due_date ? fmtDate(p.due_date) : '—'}</td>
          <td><div class="progress wide"><i style="width:${p.progress}%"></i></div>
            <small class="muted">${p.done}/${p.total} etapas</small></td>
          <td><select class="row-select" data-plano-status="${p.id}" aria-label="Alterar status">
            ${['planejado', 'em_andamento', 'concluido', 'atrasado', 'cancelado'].map(s =>
              `<option value="${s}" ${p.status === s ? 'selected' : ''}>${s.replace('_', ' ')}</option>`).join('')}
          </select></td>
        </tr>`).join('')}</tbody></table>`;
    holder.querySelectorAll('[data-open-plano]').forEach(el =>
      el.addEventListener('click', () => openPlano(el.dataset.openPlano)));
    wireInline(holder);
  }

  // ============================================================ indicadores
  function renderIndicadores() {
    const holder = $('tabelaIndicadores');
    if (!S.indicators.length) {
      holder.innerHTML = '<div class="empty-hint">Nenhum indicador estratégico cadastrado.</div>';
      return;
    }
    holder.innerHTML = `<table class="compact"><thead><tr>
      <th>Indicador</th><th>Objetivo</th><th>Último resultado</th><th>Meta</th><th>Situação</th></tr></thead>
      <tbody>${S.indicators.map(i => {
        const perf = PERF[i.performance] || PERF.sem_dados;
        const pol = i.polarity === 'menor_melhor' ? '≤' : '≥';
        return `<tr class="clickable" data-open-ind="${i.id}">
          <td>${esc(i.name)}</td>
          <td>${esc(objLabel(i.objective_id))}</td>
          <td>${i.latest ? esc(i.latest.value) + ' ' + esc(i.unit || '') : '—'}</td>
          <td>${i.target_value ? pol + ' ' + esc(i.target_value) + ' ' + esc(i.unit || '') : '—'}</td>
          <td><span class="pill ${perf[1]}">${perf[0]}</span></td>
        </tr>`;
      }).join('')}</tbody></table>`;
    holder.querySelectorAll('[data-open-ind]').forEach(el =>
      el.addEventListener('click', () => openIndicador(el.dataset.openInd)));
  }

  // ======================================================== edição inline
  async function putInline(path, body, msg) {
    try {
      await api.put(path, body);
      notice(msg, 'ok');
      await load();
    } catch (err) {
      notice(err.message, 'error');
      await load();
    }
  }

  function wireInline(scope) {
    scope.querySelectorAll('[data-obj-status]').forEach(sel => {
      sel.addEventListener('click', e => e.stopPropagation());
      sel.addEventListener('change', () => putInline(
        '/api/strategy/objectives/' + sel.dataset.objStatus,
        { status: sel.value }, 'Status do objetivo atualizado.'));
    });
    scope.querySelectorAll('[data-ini-status]').forEach(sel => {
      sel.addEventListener('click', e => e.stopPropagation());
      sel.addEventListener('change', () => putInline(
        '/api/strategy/initiatives/' + sel.dataset.iniStatus,
        { status: sel.value }, 'Status da iniciativa atualizado.'));
    });
    scope.querySelectorAll('[data-plano-status]').forEach(sel => {
      sel.addEventListener('click', e => e.stopPropagation());
      sel.addEventListener('change', () => putInline(
        '/api/strategy/plans/' + sel.dataset.planoStatus,
        { status: sel.value }, 'Status do plano atualizado.'));
    });
    scope.querySelectorAll('[data-etapa-status]').forEach(sel => {
      sel.addEventListener('click', e => e.stopPropagation());
      sel.addEventListener('change', () => putInline(
        '/api/strategy/plan-items/' + sel.dataset.etapaStatus,
        { status: sel.value }, 'Etapa atualizada.'));
    });
  }

  // ============================================================== modais
  function fillObjSelect(sel, keep) {
    if (!sel) return;
    sel.innerHTML = '<option value="">—</option>' + S.objectives.map(o =>
      `<option value="${o.id}">${esc(objLabel(o.id))}</option>`).join('');
    if (keep) sel.value = keep;
  }

  function openPerfil() {
    const p = S.profile || {};
    $('perfilMissao').value = p.mission || '';
    $('perfilVisao').value = p.vision || '';
    $('perfilValores').value = p.values || '';
    $('perfilVantagem').value = p.competitive_advantage || '';
    $('perfilEscopo').value = p.scope || '';
    $('perfilAmbicao').value = p.ambition || '';
    F.openModal('modalPerfil');
  }

  async function salvarPerfil() {
    try {
      await api.put('/api/strategy/profile', {
        mission: $('perfilMissao').value || null,
        vision: $('perfilVisao').value || null,
        values: $('perfilValores').value || null,
        competitive_advantage: $('perfilVantagem').value || null,
        scope: $('perfilEscopo').value || null,
        ambition: $('perfilAmbicao').value || null
      });
      F.closeModal('modalPerfil');
      notice('Identidade estratégica salva.', 'ok');
      await load();
    } catch (err) { notice(err.message, 'error'); }
  }

  function openCenario(id) {
    const s = id ? S.scenarios.find(x => x.id === id) : null;
    $('cenarioTitulo').textContent = s ? s.name : 'Novo cenário';
    $('cenarioErro').classList.add('hidden');
    $('cenarioId').value = s ? s.id : '';
    $('cenarioNome').value = s?.name || '';
    $('cenarioTipo').value = s?.scenario_type || 'externo';
    $('cenarioDescricao').value = s?.description || '';
    $('cenarioTendencias').value = s?.trends || '';
    $('cenarioIncertezas').value = s?.uncertainties || '';
    $('cenarioPremissas').value = s?.assumptions || '';
    $('cenarioImpacto').value = s?.impact || '';
    $('cenarioProbabilidade').value = s?.probability || '';
    $('cenarioImplicacoes').value = s?.implications || '';
    $('cenarioExcluir').style.display = s ? '' : 'none';
    F.openModal('modalCenario');
  }

  async function salvarCenario() {
    const id = $('cenarioId').value;
    const body = {
      name: $('cenarioNome').value,
      scenario_type: $('cenarioTipo').value,
      description: $('cenarioDescricao').value || null,
      trends: $('cenarioTendencias').value || null,
      uncertainties: $('cenarioIncertezas').value || null,
      assumptions: $('cenarioPremissas').value || null,
      impact: $('cenarioImpacto').value || null,
      probability: $('cenarioProbabilidade').value || null,
      implications: $('cenarioImplicacoes').value || null
    };
    try {
      if (id) await api.put('/api/strategy/scenarios/' + id, body);
      else await api.post('/api/strategy/scenarios', body);
      F.closeModal('modalCenario');
      notice('Cenário salvo.', 'ok');
      await load();
    } catch (err) {
      $('cenarioErro').textContent = err.message;
      $('cenarioErro').classList.remove('hidden');
    }
  }

  function openPorter(id) {
    const f = S.porter.find(x => x.id === id);
    if (!f) return;
    $('porterTitulo').textContent = f.name;
    $('porterErro').classList.add('hidden');
    $('porterId').value = f.id;
    $('porterIntensidade').value = f.intensity;
    $('porterScore').value = f.score;
    $('porterDescricao').value = f.description || '';
    $('porterEvidencias').value = f.evidence || '';
    $('porterImplicacoes').value = f.implications || '';
    F.openModal('modalPorter');
  }

  async function salvarPorter() {
    try {
      await api.put('/api/strategy/porter/' + $('porterId').value, {
        intensity: $('porterIntensidade').value,
        score: Number($('porterScore').value || 3),
        description: $('porterDescricao').value || null,
        evidence: $('porterEvidencias').value || null,
        implications: $('porterImplicacoes').value || null
      });
      F.closeModal('modalPorter');
      notice('Força de Porter avaliada.', 'ok');
      await load();
    } catch (err) {
      $('porterErro').textContent = err.message;
      $('porterErro').classList.remove('hidden');
    }
  }

  function openSwot(id) {
    const item = id ? S.swot.find(x => x.id === id) : null;
    $('swotTitulo').textContent = item ? item.title : 'Novo item SWOT';
    $('swotErro').classList.add('hidden');
    $('swotId').value = item ? item.id : '';
    $('swotQuadrante').value = item?.quadrant || 'forca';
    $('swotPeso').value = item?.weight ?? 3;
    $('swotTituloItem').value = item?.title || '';
    $('swotDescricao').value = item?.description || '';
    $('swotOrigem').value = item?.source || '';
    $('swotCenario').innerHTML = '<option value="">—</option>' + S.scenarios.map(s =>
      `<option value="${s.id}">${esc(s.name)}</option>`).join('');
    $('swotCenario').value = item?.scenario_id || '';
    $('swotExcluir').style.display = item ? '' : 'none';
    F.openModal('modalSwotItem');
  }

  async function salvarSwot() {
    const id = $('swotId').value;
    const body = {
      quadrant: $('swotQuadrante').value,
      title: $('swotTituloItem').value,
      weight: Number($('swotPeso').value || 3),
      description: $('swotDescricao').value || null,
      source: $('swotOrigem').value || null,
      scenario_id: $('swotCenario').value || null
    };
    try {
      if (id) await api.put('/api/strategy/swot/' + id, body);
      else await api.post('/api/strategy/swot', body);
      F.closeModal('modalSwotItem');
      notice('Item SWOT salvo.', 'ok');
      await load();
    } catch (err) {
      $('swotErro').textContent = err.message;
      $('swotErro').classList.remove('hidden');
    }
  }

  function cruzamentoPreview() {
    const a = S.swot.find(i => i.id === $('cruzItemA').value);
    const b = S.swot.find(i => i.id === $('cruzItemB').value);
    if (!a || !b) {
      $('cruzTipo').textContent = 'Selecione um fator interno (força/fraqueza) e um externo (oportunidade/ameaça).';
      return null;
    }
    const type = CROSS_MAP[a.quadrant + '|' + b.quadrant];
    $('cruzTipo').textContent = type
      ? `Estratégia resultante: ${CROSS[type]}`
      : 'Combinação inválida: use um fator interno (força/fraqueza) com um externo (oportunidade/ameaça).';
    return type;
  }

  function openCruzamento(id, tab) {
    const c = id ? S.crossings.find(x => x.id === id) : null;
    $('cruzTitulo').textContent = c ? 'Cruzamento SWOT' : 'Novo cruzamento SWOT';
    $('cruzErro').classList.add('hidden');
    $('cruzId').value = c ? c.id : '';
    const options = S.swot.map(i =>
      `<option value="${i.id}">${esc(QUAD[i.quadrant][0])} · ${esc(i.title)}</option>`).join('');
    $('cruzItemA').innerHTML = options;
    $('cruzItemB').innerHTML = options;
    $('cruzItemA').value = c?.item_a_id || '';
    $('cruzItemB').value = c?.item_b_id || '';
    $('cruzAvaliacao').value = c?.assessment || '';
    $('cruzExcluir').style.display = c ? '' : 'none';
    fillObjSelect($('iniObjetivo'));
    cruzamentoPreview();
    F.openModal('modalCruzamento');
    if (tab === 'ini') {
      const btn = document.querySelector('#modalCruzamento [data-ftab="ini"]');
      if (btn) btn.click();
    }
  }

  async function salvarCruzamento() {
    const id = $('cruzId').value;
    try {
      if (id) {
        await api.put('/api/strategy/crossings/' + id,
          { assessment: $('cruzAvaliacao').value || null });
      } else {
        await api.post('/api/strategy/crossings', {
          item_a_id: $('cruzItemA').value,
          item_b_id: $('cruzItemB').value,
          assessment: $('cruzAvaliacao').value || null
        });
      }
      F.closeModal('modalCruzamento');
      notice('Cruzamento salvo.', 'ok');
      await load();
    } catch (err) {
      $('cruzErro').textContent = err.message;
      $('cruzErro').classList.remove('hidden');
    }
  }

  async function gerarIniciativa() {
    let id = $('cruzId').value;
    if (!id) {
      // grava o cruzamento antes de gerar a iniciativa
      try {
        const created = await api.post('/api/strategy/crossings', {
          item_a_id: $('cruzItemA').value,
          item_b_id: $('cruzItemB').value,
          assessment: $('cruzAvaliacao').value || null
        });
        id = created.id;
        $('cruzId').value = id;
      } catch (err) {
        $('cruzErro').textContent = err.message;
        $('cruzErro').classList.remove('hidden');
        return;
      }
    }
    if (!$('iniTitulo').value.trim()) {
      $('cruzErro').textContent = 'Informe o título da iniciativa.';
      $('cruzErro').classList.remove('hidden');
      return;
    }
    try {
      await api.post(`/api/strategy/crossings/${id}/initiative`, {
        title: $('iniTitulo').value,
        description: $('iniDescricao').value || null,
        objective_id: $('iniObjetivo').value || null,
        owner: $('iniResponsavel').value || null,
        impact: Number($('iniImpacto').value || 3),
        effort: Number($('iniEsforco').value || 3)
      });
      F.closeModal('modalCruzamento');
      notice('Iniciativa estratégica gerada a partir do cruzamento.', 'ok');
      await load();
    } catch (err) {
      $('cruzErro').textContent = err.message;
      $('cruzErro').classList.remove('hidden');
    }
  }

  function openObjetivo(id) {
    const o = id ? S.objectives.find(x => x.id === id) : null;
    $('objTitulo').textContent = o ? (o.code ? o.code + ' — ' : '') + o.title : 'Novo objetivo estratégico';
    $('objErro').classList.add('hidden');
    $('objId').value = o ? o.id : '';
    $('objTituloInput').value = o?.title || '';
    $('objCodigo').value = o?.code || '';
    $('objDescricao').value = o?.description || '';
    $('objPerspectiva').value = o?.perspective || 'financeira';
    $('objTema').innerHTML = '<option value="">—</option>' + S.themes.map(t =>
      `<option value="${t.id}">${esc(t.name)}</option>`).join('');
    $('objTema').value = o?.theme_id || '';
    $('objHorizonte').value = o?.horizon || '';
    $('objResponsavel').value = o?.owner || '';
    $('objStatus').value = o?.status || 'ativo';
    $('objExcluir').style.display = o ? '' : 'none';

    // vínculos
    const links = S.objLinks.filter(
      l => l.from_objective_id === id || l.to_objective_id === id);
    $('objLinks').innerHTML = o ? (links.length ? links.map(l => {
      const other = S.objectives.find(x => x.id === (
        l.from_objective_id === id ? l.to_objective_id : l.from_objective_id));
      return `<div class="activity"><div><strong>${l.from_objective_id === id ? '→ ' : '← '}${esc(other ? other.title : '—')}</strong>
        <small>${esc(l.note || 'Relação causa-efeito')}</small></div><span></span>
        <button class="btn small danger" data-del-link="${l.id}">×</button></div>`;
    }).join('') : '<div class="empty-hint">Nenhuma relação cadastrada.</div>') : '';

    $('objProcessos').innerHTML = o ? (() => {
      const pl = S.objProcessLinks.filter(p => p.objective_id === id);
      return pl.length ? pl.map(p => `
        <div class="activity"><div><strong>${esc((S.processes.find(x => x.id === p.process_id) || {}).name || '—')}</strong>
          <small>${esc(p.note || 'Processo da operação')}</small></div><span></span>
          <button class="btn small danger" data-del-proc-link="${p.id}">×</button></div>`).join('')
        : '<div class="empty-hint">Nenhum processo vinculado.</div>';
    })() : '';

    const others = S.objectives.filter(x => x.id !== id);
    $('objLinkAlvo').innerHTML = others.map(x =>
      `<option value="${x.id}">${esc(objLabel(x.id))}</option>`).join('');
    $('objProcessoSelect').innerHTML = S.processes.map(p =>
      `<option value="${p.id}">${esc(p.name)}</option>`).join('');

    // execução
    $('objIndicadores').innerHTML = o
      ? (S.indicators.filter(i => i.objective_id === id).map(i => `
        <div class="activity"><div><strong>${esc(i.name)}</strong>
          <small>${i.latest ? 'Último: ' + esc(i.latest.value) : 'Sem resultados'}</small></div>
          <span class="pill ${(PERF[i.performance] || PERF.sem_dados)[1]}">${(PERF[i.performance] || PERF.sem_dados)[0]}</span><span></span></div>`).join('')
        || '<div class="empty-hint">Sem indicadores.</div>') : '';
    $('objIniciativas').innerHTML = o
      ? (S.initiatives.filter(i => i.objective_id === id).map(i => `
        <div class="activity"><div><strong>${esc(i.title)}</strong>
          <small>${esc(i.status)} · ${i.progress}%</small></div><span></span><span></span></div>`).join('')
        || '<div class="empty-hint">Sem iniciativas.</div>') : '';
    $('objPlanos').innerHTML = o
      ? (S.plans.filter(p => p.objective_id === id).map(p => `
        <div class="activity"><div><strong>${esc(p.title)}</strong>
          <small>${esc(p.status)} · ${p.progress}%</small></div><span></span><span></span></div>`).join('')
        || '<div class="empty-hint">Sem planos.</div>') : '';

    if (o) {
      $('objLinks').querySelectorAll('[data-del-link]').forEach(b =>
        b.addEventListener('click', async () => {
          if (!confirm('Remover relação do mapa?')) return;
          await api.del('/api/strategy/objective-links/' + b.dataset.delLink);
          await load();
          openObjetivo(id);
        }));
      $('objProcessos').querySelectorAll('[data-del-proc-link]').forEach(b =>
        b.addEventListener('click', async () => {
          if (!confirm('Remover vínculo com o processo?')) return;
          await api.del('/api/strategy/objective-process-links/' + b.dataset.delProcLink);
          await load();
          openObjetivo(id);
        }));
    }
    F.openModal('modalObjetivo');
  }

  async function salvarObjetivo() {
    const id = $('objId').value;
    const body = {
      title: $('objTituloInput').value,
      code: $('objCodigo').value || null,
      description: $('objDescricao').value || null,
      perspective: $('objPerspectiva').value,
      theme_id: $('objTema').value || null,
      horizon: $('objHorizonte').value || null,
      owner: $('objResponsavel').value || null,
      status: $('objStatus').value
    };
    try {
      const saved = id
        ? await api.put('/api/strategy/objectives/' + id, body)
        : await api.post('/api/strategy/objectives', body);
      $('objId').value = saved.id;
      notice(id ? 'Objetivo atualizado.' : 'Objetivo criado.', 'ok');
      await load();
      openObjetivo(saved.id);
    } catch (err) {
      $('objErro').textContent = err.message;
      $('objErro').classList.remove('hidden');
    }
  }

  function openIniciativa(id) {
    const i = id ? S.initiatives.find(x => x.id === id) : null;
    $('iniModalTitulo').textContent = i ? i.title : 'Nova iniciativa estratégica';
    $('iniErro').classList.add('hidden');
    $('iniId').value = i ? i.id : '';
    $('iniModalTituloInput').value = i?.title || '';
    $('iniCodigo').value = i?.code || '';
    $('iniModalDescricao').value = i?.description || '';
    $('iniResultado').value = i?.expected_result || '';
    $('iniOrigem').value = i?.origin || 'manual';
    $('iniImpactoModal').value = i?.impact ?? 3;
    $('iniEsforcoModal').value = i?.effort ?? 3;
    $('iniResponsavelModal').value = i?.owner || '';
    $('iniInicio').value = i?.start_date || '';
    $('iniPrazo').value = i?.due_date || '';
    $('iniStatusModal').value = i?.status || 'planejada';
    $('iniProgresso').value = i?.progress ?? 0;
    fillObjSelect($('iniObjetivoModal'), i?.objective_id || '');
    $('iniSwotLinks').innerHTML = S.swot.map(s => `
      <label class="checkbox-row"><input type="checkbox" data-swot-link="${s.id}"
        ${(i?.swot_item_ids || []).includes(s.id) ? 'checked' : ''}> ${esc(QUAD[s.quadrant][0])} · ${esc(s.title)}</label>`).join('');
    $('iniPlanos').innerHTML = i
      ? (S.plans.filter(p => p.initiative_id === id).map(p => `
        <div class="activity"><div><strong>${esc(p.title)}</strong><small>${esc(p.status)} · ${p.progress}%</small></div><span></span><span></span></div>`).join('')
        || '<div class="empty-hint">Sem planos vinculados.</div>') : '';
    $('iniExcluir').style.display = i ? '' : 'none';
    F.openModal('modalIniciativa');
  }

  async function salvarIniciativa() {
    const id = $('iniId').value;
    const body = {
      title: $('iniModalTituloInput').value,
      code: $('iniCodigo').value || null,
      description: $('iniModalDescricao').value || null,
      expected_result: $('iniResultado').value || null,
      origin: $('iniOrigem').value,
      impact: Number($('iniImpactoModal').value || 3),
      effort: Number($('iniEsforcoModal').value || 3),
      owner: $('iniResponsavelModal').value || null,
      start_date: $('iniInicio').value || null,
      due_date: $('iniPrazo').value || null,
      status: $('iniStatusModal').value,
      progress: Number($('iniProgresso').value || 0),
      objective_id: $('iniObjetivoModal').value || null,
      swot_item_ids: [...document.querySelectorAll('[data-swot-link]')]
        .filter(cb => cb.checked).map(cb => cb.dataset.swotLink)
    };
    try {
      const saved = id
        ? await api.put('/api/strategy/initiatives/' + id, body)
        : await api.post('/api/strategy/initiatives', body);
      $('iniId').value = saved.id;
      notice(id ? 'Iniciativa atualizada.' : 'Iniciativa criada.', 'ok');
      await load();
      openIniciativa(saved.id);
    } catch (err) {
      $('iniErro').textContent = err.message;
      $('iniErro').classList.remove('hidden');
    }
  }

  function openPlano(id) {
    const p = id ? S.plans.find(x => x.id === id) : null;
    $('planoTitulo').textContent = p ? p.title : 'Novo plano de ação';
    $('planoErro').classList.add('hidden');
    $('planoId').value = p ? p.id : '';
    $('planoTituloInput').value = p?.title || '';
    $('planoCodigo').value = p?.code || '';
    $('planoDescricao').value = p?.description || '';
    fillObjSelect($('planoObjetivo'), p?.objective_id || '');
    $('planoIniciativa').innerHTML = '<option value="">—</option>' + S.initiatives.map(i =>
      `<option value="${i.id}">${esc(i.title)}</option>`).join('');
    $('planoIniciativa').value = p?.initiative_id || '';
    $('planoResponsavel').value = p?.owner || '';
    $('planoInicio').value = p?.start_date || '';
    $('planoPrazo').value = p?.due_date || '';
    $('planoPrioridade').value = p?.priority || 'media';
    $('planoStatus').value = p?.status || 'planejado';
    $('planoExcluir').style.display = p ? '' : 'none';

    $('planoEtapasTabela').innerHTML = p ? ((p.items || []).length
      ? p.items.map(item => `
        <tr>
          <td>${esc(item.description)}</td>
          <td>${esc(item.responsible || '—')}</td>
          <td>${item.due_date ? fmtDate(item.due_date) : '—'}</td>
          <td><select class="row-select" data-etapa-status="${item.id}">
            ${['pendente', 'em_andamento', 'concluida', 'cancelada'].map(s =>
              `<option value="${s}" ${item.status === s ? 'selected' : ''}>${s.replace('_', ' ')}</option>`).join('')}
          </select></td>
          <td><button class="btn small danger" data-del-etapa="${item.id}">×</button></td>
        </tr>`).join('')
      : '<tr><td colspan="5" class="empty-hint">Sem etapas cadastradas.</td></tr>')
      : '<tr><td colspan="5" class="empty-hint">Salve o plano para cadastrar etapas.</td></tr>';

    if (p) {
      $('planoEtapasTabela').querySelectorAll('[data-del-etapa]').forEach(b =>
        b.addEventListener('click', async () => {
          if (!confirm('Remover esta etapa?')) return;
          await api.del('/api/strategy/plan-items/' + b.dataset.delEtapa);
          await load();
          openPlano(id);
        }));
      wireInline($('planoEtapasTabela'));
    }
    F.openModal('modalPlano');
  }

  async function salvarPlano() {
    const id = $('planoId').value;
    const body = {
      title: $('planoTituloInput').value,
      code: $('planoCodigo').value || null,
      description: $('planoDescricao').value || null,
      objective_id: $('planoObjetivo').value || null,
      initiative_id: $('planoIniciativa').value || null,
      owner: $('planoResponsavel').value || null,
      start_date: $('planoInicio').value || null,
      due_date: $('planoPrazo').value || null,
      priority: $('planoPrioridade').value,
      status: $('planoStatus').value
    };
    try {
      const saved = id
        ? await api.put('/api/strategy/plans/' + id, body)
        : await api.post('/api/strategy/plans', body);
      $('planoId').value = saved.id;
      notice(id ? 'Plano atualizado.' : 'Plano criado.', 'ok');
      await load();
      openPlano(saved.id);
    } catch (err) {
      $('planoErro').textContent = err.message;
      $('planoErro').classList.remove('hidden');
    }
  }

  function openIndicador(id) {
    const i = id ? S.indicators.find(x => x.id === id) : null;
    $('indModalTitulo').textContent = i ? i.name : 'Novo indicador estratégico';
    $('indErro').classList.add('hidden');
    $('indId').value = i ? i.id : '';
    $('indNome').value = i?.name || '';
    fillObjSelect($('indObjetivo'), i?.objective_id || '');
    $('indDescricao').value = i?.description || '';
    $('indFormula').value = i?.formula || '';
    $('indUnidade').value = i?.unit || '';
    $('indPolaridade').value = i?.polarity || 'maior_melhor';
    $('indMeta').value = i?.target_value || '';
    $('indBaseline').value = i?.baseline_value || '';
    $('indFrequencia').value = i?.frequency || 'mensal';
    $('indResponsavel').value = i?.owner || '';
    $('indFonte').value = i?.data_source || '';
    $('indStatus').value = i?.status || 'ativo';
    $('indExcluir').style.display = i ? '' : 'none';
    $('indResData').value = F.todayISO();

    F.drawChart($('indChart'), i?.results || [], i?.target_numeric);
    $('indResultados').innerHTML = i && (i.results || []).length
      ? i.results.slice().reverse().map(r => `
        <tr>
          <td>${fmtDate(r.reference_date)}${r.reference_period ? ' · ' + esc(r.reference_period) : ''}</td>
          <td><strong>${esc(r.value)}</strong> ${esc(i.unit || '')}</td>
          <td>${esc(r.notes || '—')}</td>
          <td>${fmtDateTime(r.recorded_at)}</td>
          <td><button class="btn small danger" data-del-res="${r.id}">×</button></td>
        </tr>`).join('')
      : '<tr><td colspan="5" class="empty-hint">Sem resultados — registre apenas valores reais apurados.</td></tr>';

    if (i) {
      $('indResultados').querySelectorAll('[data-del-res]').forEach(b =>
        b.addEventListener('click', async () => {
          if (!confirm('Remover este resultado do histórico?')) return;
          await api.del('/api/strategy/indicator-results/' + b.dataset.delRes);
          await load();
          openIndicador(id);
        }));
    }
    F.openModal('modalIndicador');
  }

  async function salvarIndicador() {
    const id = $('indId').value;
    const body = {
      name: $('indNome').value,
      objective_id: $('indObjetivo').value || null,
      description: $('indDescricao').value || null,
      formula: $('indFormula').value || null,
      unit: $('indUnidade').value || null,
      polarity: $('indPolaridade').value,
      target_value: $('indMeta').value || null,
      baseline_value: $('indBaseline').value || null,
      frequency: $('indFrequencia').value,
      owner: $('indResponsavel').value || null,
      data_source: $('indFonte').value || null,
      status: $('indStatus').value
    };
    try {
      const saved = id
        ? await api.put('/api/strategy/indicators/' + id, body)
        : await api.post('/api/strategy/indicators', body);
      $('indId').value = saved.id;
      notice(id ? 'Indicador atualizado.' : 'Indicador criado.', 'ok');
      await load();
      openIndicador(saved.id);
    } catch (err) {
      $('indErro').textContent = err.message;
      $('indErro').classList.remove('hidden');
    }
  }

  // ============================================================ eventos
  function wire() {
    document.querySelectorAll('.side-link').forEach(btn =>
      btn.addEventListener('click', () => {
        document.querySelectorAll('.side-link').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        const target = document.getElementById(btn.dataset.target);
        if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }));

    $('btnEditarPerfil').addEventListener('click', openPerfil);
    $('perfilSalvar').addEventListener('click', salvarPerfil);

    $('btnNovoSwot').addEventListener('click', () => openSwot(null));
    $('swotSalvar').addEventListener('click', salvarSwot);
    $('swotExcluir').addEventListener('click', async () => {
      const id = $('swotId').value;
      if (!id || !confirm('Excluir este item SWOT?')) return;
      await api.del('/api/strategy/swot/' + id);
      F.closeModal('modalSwotItem');
      await load();
    });

    $('btnNovoCruzamento').addEventListener('click', () => openCruzamento(null));
    $('cruzItemA').addEventListener('change', cruzamentoPreview);
    $('cruzItemB').addEventListener('change', cruzamentoPreview);
    $('cruzSalvar').addEventListener('click', salvarCruzamento);
    $('btnGerarIniciativa').addEventListener('click', gerarIniciativa);
    $('cruzExcluir').addEventListener('click', async () => {
      const id = $('cruzId').value;
      if (!id || !confirm('Excluir este cruzamento?')) return;
      await api.del('/api/strategy/crossings/' + id);
      F.closeModal('modalCruzamento');
      await load();
    });

    $('porterSalvar').addEventListener('click', salvarPorter);

    $('btnNovoCenario').addEventListener('click', () => openCenario(null));
    $('cenarioSalvar').addEventListener('click', salvarCenario);
    $('cenarioExcluir').addEventListener('click', async () => {
      const id = $('cenarioId').value;
      if (!id || !confirm('Excluir este cenário?')) return;
      await api.del('/api/strategy/scenarios/' + id);
      F.closeModal('modalCenario');
      await load();
    });

    [$('btnNovoObjetivo'), $('btnNovoObjetivoTopo')].forEach(b =>
      b.addEventListener('click', () => openObjetivo(null)));
    $('objSalvar').addEventListener('click', salvarObjetivo);
    $('objExcluir').addEventListener('click', async () => {
      const id = $('objId').value;
      if (!id || !confirm('Excluir este objetivo estratégico?')) return;
      await api.del('/api/strategy/objectives/' + id);
      F.closeModal('modalObjetivo');
      await load();
    });
    $('btnAddLink').addEventListener('click', async () => {
      const id = $('objId').value;
      const alvo = $('objLinkAlvo').value;
      if (!id || !alvo) { notice('Selecione o objetivo relacionado.', 'error'); return; }
      const sentido = $('objLinkSentido').value;
      try {
        await api.post('/api/strategy/objective-links', {
          from_objective_id: sentido === 'to' ? id : alvo,
          to_objective_id: sentido === 'to' ? alvo : id
        });
        await load();
        openObjetivo(id);
      } catch (err) { notice(err.message, 'error'); }
    });
    $('btnAddProcesso').addEventListener('click', async () => {
      const id = $('objId').value;
      const proc = $('objProcessoSelect').value;
      if (!id || !proc) return;
      try {
        await api.post(`/api/strategy/objectives/${id}/process-links`,
          { process_id: proc });
        await load();
        openObjetivo(id);
      } catch (err) { notice(err.message, 'error'); }
    });

    $('btnVerMapa').addEventListener('click', () => F.openModal('modalMapa'));
    $('btnGerenciarLinks').addEventListener('click', () => F.openModal('modalMapa'));

    [$('btnNovaIniciativa'), $('btnNovaIniciativaTopo')].forEach(b =>
      b.addEventListener('click', () => openIniciativa(null)));
    $('iniSalvar').addEventListener('click', salvarIniciativa);
    $('iniExcluir').addEventListener('click', async () => {
      const id = $('iniId').value;
      if (!id || !confirm('Excluir esta iniciativa?')) return;
      await api.del('/api/strategy/initiatives/' + id);
      F.closeModal('modalIniciativa');
      await load();
    });

    $('btnNovoPlano').addEventListener('click', () => openPlano(null));
    $('planoSalvar').addEventListener('click', salvarPlano);
    $('planoExcluir').addEventListener('click', async () => {
      const id = $('planoId').value;
      if (!id || !confirm('Excluir este plano de ação?')) return;
      await api.del('/api/strategy/plans/' + id);
      F.closeModal('modalPlano');
      await load();
    });
    $('btnAddEtapa').addEventListener('click', async () => {
      let id = $('planoId').value;
      if (!id) {
        const saved = await salvarPlano().then(() => $('planoId').value);
        id = saved;
        if (!id) return;
      }
      if (!$('etapaDescricao').value.trim()) { notice('Descreva a etapa.', 'error'); return; }
      const plano = S.plans.find(p => p.id === id);
      const items = (plano?.items || []).map(i => ({
        description: i.description,
        responsible: i.responsible || null,
        due_date: i.due_date || null,
        notes: i.notes || null
      }));
      items.push({
        description: $('etapaDescricao').value,
        responsible: $('etapaResponsavel').value || null,
        due_date: $('etapaPrazo').value || null,
        notes: null
      });
      await api.put('/api/strategy/plans/' + id, { items });
      $('etapaDescricao').value = '';
      $('etapaResponsavel').value = '';
      $('etapaPrazo').value = '';
      await load();
      openPlano(id);
    });

    $('btnNovoIndicador').addEventListener('click', () => openIndicador(null));
    $('indSalvar').addEventListener('click', salvarIndicador);
    $('indExcluir').addEventListener('click', async () => {
      const id = $('indId').value;
      if (!id || !confirm('Excluir este indicador e seu histórico?')) return;
      await api.del('/api/strategy/indicators/' + id);
      F.closeModal('modalIndicador');
      await load();
    });
    $('btnAddResultado').addEventListener('click', async () => {
      const id = $('indId').value;
      if (!id) { notice('Salve o indicador antes de registrar resultados.', 'error'); return; }
      if (!$('indResValor').value.trim()) { notice('Informe o resultado apurado.', 'error'); return; }
      await api.post(`/api/strategy/indicators/${id}/results`, {
        reference_date: $('indResData').value || F.todayISO(),
        reference_period: $('indResPeriodo').value || null,
        value: $('indResValor').value,
        notes: $('indResNotas').value || null
      });
      $('indResValor').value = '';
      $('indResNotas').value = '';
      $('indResPeriodo').value = '';
      await load();
      openIndicador(id);
    });

    $('btnExportar').addEventListener('click', () => {
      F.download(`fluxo-agil-estrategia-${F.todayISO()}.json`, JSON.stringify(S, null, 2));
    });
  }

  renderers.push(renderKpis, renderPerfil, renderBsc, renderSwot, renderPorter,
    renderCenarios, renderObjetivos, renderMapa, renderIniciativas,
    renderPlanos, renderIndicadores);

  document.addEventListener('DOMContentLoaded', () => {
    wire();
    load();
  });
})();
