/* Workspace / empresa selector shared by all Fluxo Ágil pages. */
(function () {
  'use strict';

  const STORAGE_KEY = 'fluxoAgil.workspaceId';
  const HEADER_NAME = 'X-Workspace-Id';
  const DEFAULT_WORKSPACE_ID = 'psiqueflow';

  const fallbackWorkspaces = [
    {
      id: 'diario-do-psique', display_name: 'Diário do Psique', initials: 'DP',
      accent_color: '#6d5bd0', description: 'Workspace isolado para Diário do Psique.'
    },
    {
      id: 'psiqueflow', display_name: 'PsiqueFlow', initials: 'PF',
      accent_color: '#6256c8', description: 'Workspace isolado para PsiqueFlow.'
    },
    {
      id: 'agencia-cria', display_name: 'Agência Cria', initials: 'AC',
      accent_color: '#0f766e', description: 'Workspace isolado para Agência Cria.'
    }
  ];

  let workspaces = fallbackWorkspaces;
  let workspacesLoaded = false;
  let selectedWorkspaceId = readStoredWorkspaceId();
  const originalFetch = window.fetch.bind(window);
  const originalTitle = document.title;

  function readStoredWorkspaceId() {
    try {
      const stored = window.localStorage.getItem(STORAGE_KEY);
      return stored || DEFAULT_WORKSPACE_ID;
    } catch (e) {
      return DEFAULT_WORKSPACE_ID;
    }
  }

  function persistWorkspaceId(workspaceId) {
    try { window.localStorage.setItem(STORAGE_KEY, workspaceId); } catch (e) { /* local storage indisponível */ }
  }

  function currentWorkspace() {
    return workspaces.find(w => w.id === selectedWorkspaceId) ||
      workspaces.find(w => w.id === DEFAULT_WORKSPACE_ID) ||
      workspaces[0] || fallbackWorkspaces[0];
  }

  function apiUrl(url) {
    try {
      const parsed = new URL(url, window.location.origin);
      return parsed.origin === window.location.origin && parsed.pathname.startsWith('/api/');
    } catch (e) {
      return String(url).startsWith('/api/');
    }
  }

  // Add explicit workspace context to every API call made by any module.
  window.fetch = function (input, init) {
    const request = input instanceof Request ? input : null;
    const url = request ? request.url : String(input || '');
    const options = Object.assign({}, init || {});
    if (!apiUrl(url)) return originalFetch(input, init);

    const headers = new Headers(request?.headers || {});
    new Headers(options.headers || {}).forEach((value, name) => headers.set(name, value));
    if (!headers.has(HEADER_NAME)) headers.set(HEADER_NAME, selectedWorkspaceId);
    options.headers = headers;
    return originalFetch(input, options);
  };

  function injectStyles() {
    if (document.getElementById('faWorkspaceStyles')) return;
    const style = document.createElement('style');
    style.id = 'faWorkspaceStyles';
    style.textContent = `
      .workspace-switcher { display:flex; align-items:center; gap:7px; min-width:190px; }
      .workspace-switcher label { color:#737991; font-size:11px; font-weight:750; white-space:nowrap; }
      .workspace-switcher select { width:auto; min-width:155px; max-width:230px; padding:7px 9px; border-radius:9px; font-size:12px; font-weight:650; }
      @media(max-width:700px) { .workspace-switcher { min-width:0; } .workspace-switcher label { display:none; } .workspace-switcher select { max-width:160px; min-width:120px; } }
    `;
    document.head.appendChild(style);
  }

  function renderWorkspaceChrome() {
    const workspace = currentWorkspace();
    document.querySelectorAll('.topbar .logo, .topbar .avatar').forEach(el => {
      el.textContent = workspace.initials || (workspace.display_name || 'WS').slice(0, 2).toUpperCase();
    });
    document.querySelectorAll('.workspace-name').forEach(el => { el.textContent = workspace.display_name; });
    document.documentElement.style.setProperty('--primary', workspace.accent_color || '#6256c8');
    document.documentElement.style.setProperty('--purple', workspace.accent_color || '#6256c8');
    document.documentElement.style.setProperty('--blue', workspace.accent_color || '#6256c8');
    const titleWithWorkspace = originalTitle.replace(/PsiqueFlow/g, () => workspace.display_name);
    document.title = titleWithWorkspace.includes(workspace.display_name)
      ? titleWithWorkspace
      : `${titleWithWorkspace} · ${workspace.display_name}`;
    renderWorkspaceOptions();
  }

  function renderWorkspaceOptions() {
    const select = document.getElementById('workspaceSelect');
    if (!select) return;
    select.replaceChildren();
    workspaces.forEach(workspace => {
      const option = document.createElement('option');
      option.value = workspace.id;
      option.textContent = workspace.display_name;
      select.appendChild(option);
    });
    select.value = selectedWorkspaceId;
    if (!select.value && workspaces.length) {
      if (!workspacesLoaded) {
        const pending = document.createElement('option');
        pending.value = selectedWorkspaceId;
        pending.textContent = 'Carregando empresa…';
        pending.selected = true;
        select.insertBefore(pending, select.firstChild);
      } else {
        selectedWorkspaceId = workspaces.find(w => w.id === DEFAULT_WORKSPACE_ID)?.id || workspaces[0].id;
        persistWorkspaceId(selectedWorkspaceId);
        select.value = selectedWorkspaceId;
      }
    }
  }

  function injectSelector() {
    if (document.getElementById('workspaceSelect')) return;
    const actions = document.querySelector('.topbar .top-actions');
    if (!actions) return;
    injectStyles();

    const wrapper = document.createElement('div');
    wrapper.className = 'workspace-switcher';
    const label = document.createElement('label');
    label.htmlFor = 'workspaceSelect';
    label.textContent = 'Empresa';
    const select = document.createElement('select');
    select.id = 'workspaceSelect';
    select.name = 'workspace';
    select.setAttribute('aria-label', 'Empresa / workspace');
    select.title = currentWorkspace().description || 'Selecionar empresa';
    select.addEventListener('change', () => {
      selectedWorkspaceId = select.value;
      persistWorkspaceId(selectedWorkspaceId);
      window.location.reload();
    });
    wrapper.append(label, select);
    actions.insertBefore(wrapper, actions.firstChild);
    renderWorkspaceChrome();
  }

  async function loadWorkspaces() {
    try {
      const res = await originalFetch('/api/workspaces', { headers: { [HEADER_NAME]: DEFAULT_WORKSPACE_ID } });
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data) && data.length) workspaces = data;
      }
      workspacesLoaded = true;
      if (!workspaces.some(w => w.id === selectedWorkspaceId)) {
        selectedWorkspaceId = DEFAULT_WORKSPACE_ID;
        persistWorkspaceId(selectedWorkspaceId);
      }
    } catch (e) {
      workspacesLoaded = true;
      if (!workspaces.some(w => w.id === selectedWorkspaceId)) {
        selectedWorkspaceId = DEFAULT_WORKSPACE_ID;
        persistWorkspaceId(selectedWorkspaceId);
      }
    }
    renderWorkspaceChrome();
  }

  window.FluxoWorkspace = {
    headerName: HEADER_NAME,
    getWorkspaceId: () => selectedWorkspaceId,
    getWorkspace: currentWorkspace,
    reloadWorkspaces: loadWorkspaces
  };

  function boot() {
    injectSelector();
    renderWorkspaceChrome();
    loadWorkspaces();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
