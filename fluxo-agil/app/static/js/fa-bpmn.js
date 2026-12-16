/* Fluxo Ágil — mapeamento BPMN 2.0 (editor bpmn-js, XML persistido no backend). */
(function () {
  'use strict';
  const F = window.FA;
  const { esc, $, state, api, notice } = F;

  const TEMPLATE = `<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL"
                  xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI"
                  xmlns:dc="http://www.omg.org/spec/DD/20100524/DC"
                  id="Definitions_1" targetNamespace="http://fluxoagil.local/bpmn">
  <bpmn:process id="Process_1" isExecutable="false">
    <bpmn:startEvent id="StartEvent_1" name="Início" />
  </bpmn:process>
  <bpmndi:BPMNDiagram id="BPMNDiagram_1">
    <bpmndi:BPMNPlane id="BPMNPlane_1" bpmnElement="Process_1">
      <bpmndi:BPMNShape id="StartEvent_1_di" bpmnElement="StartEvent_1">
        <dc:Bounds x="200" y="160" width="36" height="36" />
      </bpmndi:BPMNShape>
    </bpmndi:BPMNPlane>
  </bpmndi:BPMNDiagram>
</bpmn:definitions>`;

  // extensão de moddle: atributo fa:assignee (responsável pela atividade)
  const faModdle = {
    name: 'FA',
    uri: 'http://fluxoagil.local/schema/bpmn/fa',
    prefix: 'fa',
    xml: { tagAlias: 'lowerCase' },
    types: [
      {
        name: 'AssigneeProps',
        isAbstract: true,
        extends: ['bpmn:BaseElement'],
        properties: [
          { name: 'assignee', isAttr: true, type: 'String' }
        ]
      }
    ]
  };

  let modeler = null;
  let currentDiagramId = null;
  let dirty = false;

  function ensureModeler() {
    if (modeler) return modeler;
    modeler = new BpmnJS({
      container: '#bpmnCanvas',
      moddleExtensions: { fa: faModdle }
    });
    modeler.on('commandStack.changed', () => { dirty = true; });
    modeler.on('selection.changed', syncProperties);
    modeler.on('element.changed', (e) => {
      if (e && e.element && e.element === selectedElement()) syncProperties();
    });
    return modeler;
  }

  function selectedElement() {
    const sel = modeler.get('selection').get();
    return sel && sel[0] ? sel[0] : null;
  }

  function syncProperties() {
    const el = selectedElement();
    const name = $('bpmnElName'), docs = $('bpmnElDocs'), assignee = $('bpmnElAssignee'), info = $('bpmnElInfo');
    if (!el) {
      name.value = ''; docs.value = ''; assignee.value = '';
      info.textContent = 'Nenhum elemento selecionado. Eventos, atividades, subprocessos, gateways, pools, lanes, fluxos de sequência e de mensagem são suportados nativamente pelo BPMN 2.0.';
      return;
    }
    const bo = el.businessObject;
    name.value = bo.name || '';
    const doc = (bo.documentation && bo.documentation[0]) ? bo.documentation[0].text || '' : '';
    docs.value = doc;
    let asg = '';
    try { asg = bo.get('fa:assignee') || bo.get('assignee') || (bo.$attrs && bo.$attrs['fa:assignee']) || ''; } catch (e) { asg = ''; }
    assignee.value = asg || '';
    info.textContent = `Elemento: ${bo.$type} · id ${bo.id}`;
  }

  function resizeCanvas() {
    if (!modeler) return;
    requestAnimationFrame(() => {
      try { modeler.get('canvas').resized(); } catch (e) { /* editor may be closing */ }
    });
  }

  function fitDiagram() {
    if (!modeler) return;
    const canvas = modeler.get('canvas');
    canvas.zoom('fit-viewport');
    const fitZoom = canvas.zoom();
    // Prioriza a altura dos elementos em fluxos muito largos. O usuário pode
    // percorrer o diagrama com a ferramenta mão e retornar ao ajuste completo.
    const readableZoom = Math.min(0.9, fitZoom * 2.4);
    if (readableZoom > fitZoom) canvas.zoom(readableZoom);
  }

  function zoomBy(factor) {
    if (!modeler) return;
    const canvas = modeler.get('canvas');
    canvas.zoom(Math.max(0.15, Math.min(1.5, canvas.zoom() * factor)));
  }

  async function toggleFullscreen() {
    const editor = $('bpmnEditor');
    const button = $('bpmnToggleFullscreen');
    try {
      if (document.fullscreenElement === editor) {
        await document.exitFullscreen();
      } else if (editor.requestFullscreen) {
        await editor.requestFullscreen();
      }
    } catch (err) {
      notice('Não foi possível ativar tela inteira neste navegador.', 'error');
    }
    const active = document.fullscreenElement === editor;
    button.setAttribute('aria-pressed', String(active));
    button.textContent = active ? '⛶ Sair da tela inteira' : '⛶ Tela inteira';
    resizeCanvas();
  }

  function applyProperties() {
    const el = selectedElement();
    if (!el) return;
    const modeling = modeler.get('modeling');
    const moddle = modeler.get('moddle');
    const bo = el.businessObject;
    try {
      const props = { name: $('bpmnElName').value || undefined };
      const docText = $('bpmnElDocs').value || '';
      if (docText) {
        props.documentation = [moddle.create('bpmn:Documentation', { text: docText })];
      } else {
        props.documentation = [];
      }
      modeling.updateProperties(el, props);
      const asg = $('bpmnElAssignee').value || '';
      try {
        modeling.updateProperties(el, { 'fa:assignee': asg || undefined });
      } catch (e) {
        if (asg) { bo.$attrs = bo.$attrs || {}; bo.$attrs['fa:assignee'] = asg; }
      }
    } catch (e) {
      notice('Não foi possível atualizar o elemento: ' + e.message, 'error');
    }
  }

  async function open(diagramId) {
    ensureModeler();
    currentDiagramId = diagramId || null;
    dirty = false;
    F.fillProcessSelect($('bpmnProcesso'), { allowEmpty: false, emptyLabel: 'Selecione...' });

    let xml = TEMPLATE;
    if (diagramId) {
      const d = await api.get('/api/diagrams/' + diagramId);
      $('bpmnNome').value = d.name;
      $('bpmnProcesso').value = d.process_id;
      $('bpmnModalTitle').textContent = 'BPMN — ' + d.name;
      xml = d.bpmn_xml;
    } else {
      $('bpmnNome').value = 'Fluxo do processo';
      $('bpmnProcesso').value = state.selectedProcessId || '';
      $('bpmnModalTitle').textContent = 'Novo diagrama BPMN';
    }

    F.openModal('modalBpmn');
    $('bpmnProperties').hidden = true;
    $('bpmnToggleProperties').setAttribute('aria-expanded', 'false');
    try {
      const result = await modeler.importXML(xml);
      if (result.warnings && result.warnings.length) {
        console.warn('Avisos bpmn-js:', result.warnings);
      }
      fitDiagram();
      dirty = false;
    } catch (err) {
      notice('Erro ao abrir o diagrama: ' + err.message, 'error');
      await modeler.importXML(TEMPLATE);
      dirty = false;
    }
    syncProperties();
  }

  async function salvar() {
    if (!$('bpmnNome').value.trim()) { notice('Dê um nome ao diagrama.', 'error'); return; }
    if (!$('bpmnProcesso').value) { notice('Vincule o diagrama a um processo.', 'error'); return; }
    try {
      const { xml } = await modeler.saveXML({ format: true });
      const body = {
        name: $('bpmnNome').value,
        process_id: $('bpmnProcesso').value,
        bpmn_xml: xml
      };
      let saved;
      if (currentDiagramId) {
        saved = await api.put('/api/diagrams/' + currentDiagramId,
          { name: body.name, bpmn_xml: body.bpmn_xml });
      } else {
        saved = await api.post('/api/diagrams', body);
        currentDiagramId = saved.id;
      }
      dirty = false;
      notice('Diagrama BPMN salvo.', 'ok');
      await F.load();
    } catch (err) {
      notice(err.message, 'error');
    }
  }

  function downloadFile(name, content, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }

  async function exportarXml() {
    const { xml } = await modeler.saveXML({ format: true });
    downloadFile(($('bpmnNome').value || 'diagrama') + '.bpmn', xml, 'application/xml');
  }

  async function exportarSvg() {
    const { svg } = await modeler.saveSVG();
    downloadFile(($('bpmnNome').value || 'diagrama') + '.svg', svg, 'image/svg+xml');
  }

  async function exportarPng() {
    const { svg } = await modeler.saveSVG();
    const img = new Image();
    const blob = new Blob([svg], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    img.onload = () => {
      const canvas = document.createElement('canvas');
      canvas.width = (img.width || 1200) * 2;
      canvas.height = (img.height || 800) * 2;
      const ctx = canvas.getContext('2d');
      ctx.scale(2, 2);
      ctx.drawImage(img, 0, 0);
      canvas.toBlob(b => {
        if (!b) { notice('Não foi possível gerar o PNG.', 'error'); return; }
        const purl = URL.createObjectURL(b);
        const a = document.createElement('a');
        a.href = purl;
        a.download = ($('bpmnNome').value || 'diagrama') + '.png';
        a.click();
        setTimeout(() => URL.revokeObjectURL(purl), 2000);
      });
      URL.revokeObjectURL(url);
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      notice('Não foi possível gerar o PNG — exporte em SVG.', 'error');
    };
    img.src = url;
  }

  function wire() {
    $('btnNovoDiagrama').addEventListener('click', () => open(null));
    $('bpmnSalvar').addEventListener('click', salvar);
    $('bpmnExportarXml').addEventListener('click', exportarXml);
    $('bpmnExportarSvg').addEventListener('click', exportarSvg);
    $('bpmnExportarPng').addEventListener('click', exportarPng);
    $('bpmnToggleProperties').addEventListener('click', () => {
      const panel = $('bpmnProperties');
      panel.hidden = !panel.hidden;
      $('bpmnToggleProperties').setAttribute('aria-expanded', String(!panel.hidden));
      resizeCanvas();
    });
    $('bpmnZoomIn').addEventListener('click', () => zoomBy(1.25));
    $('bpmnZoomOut').addEventListener('click', () => zoomBy(0.8));
    $('bpmnFit').addEventListener('click', () => fitDiagram());
    $('bpmnToggleFullscreen').addEventListener('click', toggleFullscreen);
    document.addEventListener('fullscreenchange', () => {
      const active = document.fullscreenElement === $('bpmnEditor');
      $('bpmnToggleFullscreen').setAttribute('aria-pressed', String(active));
      $('bpmnToggleFullscreen').textContent = active ? '⛶ Sair da tela inteira' : '⛶ Tela inteira';
      resizeCanvas();
    });
    $('bpmnNovo').addEventListener('click', async () => {
      currentDiagramId = null;
      await modeler.importXML(TEMPLATE);
      fitDiagram();
      dirty = false;
    });
    ['bpmnElName', 'bpmnElDocs', 'bpmnElAssignee'].forEach(fid =>
      $(fid).addEventListener('change', applyProperties));

    // proteção contra fechar sem salvar
    const closeBtn = document.querySelector('#modalBpmn [data-close="modalBpmn"]');
    if (closeBtn) {
      closeBtn.addEventListener('click', e => {
        if (dirty && !confirm('Há alterações não salvas no diagrama. Fechar mesmo assim?')) {
          e.stopPropagation();
          e.preventDefault();
        }
      }, true);
    }
    document.querySelector('#modalBpmn [data-close="modalBpmn"]').addEventListener('click', async () => {
      if (document.fullscreenElement === $('bpmnEditor')) await document.exitFullscreen();
    });
  }

  window.FABpmn = { open };

  document.addEventListener('DOMContentLoaded', wire);
})();
