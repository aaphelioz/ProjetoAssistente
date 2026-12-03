// Configurações pessoais: nome da IA, modelo, preferências, senha, sessões e catálogo.
import { api } from './api.js';
import { state, setUser } from './state.js';
import { confirmModal, errorMessage, escapeHtml, formatDate, toast } from './ui.js';

const $ = (id) => document.getElementById(id);

export async function loadSettings() {
  try {
    const [settingsData, catalogData, sessionsData, usageData] = await Promise.all([
      api.get('/api/settings'),
      api.get('/api/models/catalog'),
      api.get('/api/sessions'),
      api.get('/api/usage'),
    ]);
    state.settings = settingsData;
    state.catalog = catalogData;
    state.sessions = sessionsData;
    state.usage = usageData;
  } catch (error) {
    toast(errorMessage(error), 'error');
  }
  renderSettings();
}

function modelOption(model, selectedId) {
  const isSelected = model.id === selectedId;
  const capabilities = model.capabilities?.length ? model.capabilities.map(c => `<span class="cap-tag">${escapeHtml(c)}</span>`).join('') : '<span class="cap-tag">—</span>';
  const availabilityBadge = model.availability === 'available' ? '' : 
    model.availability === 'limited' ? '<span class="badge limited">limitado</span>' :
    '<span class="badge unavailable">indisponível</span>';
  const recommendedBadge = model.is_recommended ? '<span class="badge recommended">♡</span>' : '';
  return `
    <label class="model-option${isSelected ? ' selected' : ''}" data-model-id="${escapeHtml(model.id)}">
      <input type="radio" name="model-choice" value="${escapeHtml(model.id)}" ${isSelected ? 'checked' : ''} ${model.availability !== 'available' ? 'disabled' : ''}>
      <span class="model-info">
        <span class="model-name">${escapeHtml(model.name)} ${recommendedBadge}</span>
        <span class="model-meta">${escapeHtml(model.id)} · ${escapeHtml(model.provider)} ${availabilityBadge}</span>
        <span class="model-caps">${capabilities}</span>
      </span>
    </label>`;
}

function renderModelList(models, selectedId, containerId) {
  const container = $(containerId);
  if (!models?.length) {
    container.innerHTML = '<p class="muted">Nenhum modelo encontrado.</p>';
    return;
  }
  container.innerHTML = models.map(m => modelOption(m, selectedId)).join('');
  
  container.querySelectorAll('.model-option').forEach(option => {
    option.onclick = () => {
      const radio = option.querySelector('input[type="radio"]');
      if (!radio.disabled) {
        radio.checked = true;
        container.querySelectorAll('.model-option').forEach(o => o.classList.remove('selected'));
        option.classList.add('selected');
      }
    };
  });
}

function catalogTabs() {
  return `
    <div class="catalog-tabs" role="tablist">
      <button type="button" class="catalog-tab active" data-tab="recommended" role="tab">♡ Recomendados</button>
      <button type="button" class="catalog-tab" data-tab="all" role="tab">✧ Todos os gratuitos</button>
    </div>
  `;
}

function providerFilter() {
  const providers = state.catalog?.providers || [];
  if (providers.length <= 1) return '';
  return `
    <div class="catalog-filter">
      <select id="catalog-provider-filter" autocomplete="off">
        <option value="">Todos os provedores</option>
        ${providers.map(p => `<option value="${escapeHtml(p)}">${escapeHtml(p)}</option>`).join('')}
      </select>
    </div>
  `;
}

function renderSettings() {
  const settings = state.settings || {};
  const catalog = state.catalog || { recommended: [], all_free: [], providers: [], stats: {} };
  const host = $('settings-view');
  
  const recommendedModels = catalog.recommended || [];
  const allModels = catalog.all_free || [];
  const selectedModelId = settings.model_id;

  host.innerHTML = `
    <div class="settings-layout">
      <!-- Sidebar Navigation -->
      <aside class="settings-sidebar" id="settings-sidebar">
        <nav class="settings-nav" aria-label="Navegação de configurações">
          <button type="button" class="settings-nav-item active" data-section="identity">
            <span class="nav-icon">✦</span>
            <span class="nav-label">Identidade da Assistente</span>
          </button>
          <button type="button" class="settings-nav-item" data-section="catalog">
            <span class="nav-icon">◈</span>
            <span class="nav-label">Catálogo de Modelos</span>
          </button>
          <button type="button" class="settings-nav-item" data-section="preferences">
            <span class="nav-icon">⚙</span>
            <span class="nav-label">Preferências de Conversa</span>
          </button>
          <button type="button" class="settings-nav-item" data-section="security">
            <span class="nav-icon">◉</span>
            <span class="nav-label">Segurança da Conta</span>
          </button>
          <button type="button" class="settings-nav-item" data-section="usage">
            <span class="nav-icon">▣</span>
            <span class="nav-label">Histórico de Utilização</span>
          </button>
          <button type="button" class="settings-nav-item" data-section="sessions">
            <span class="nav-icon">⟐</span>
            <span class="nav-label">Sessões Ativas</span>
          </button>
        </nav>
        <div class="sidebar-footer">
          <div class="user-info">
            <span class="user-avatar">${(settings.display_name || state.user?.email || 'U')[0].toUpperCase()}</span>
            <div class="user-meta">
              <strong>${escapeHtml(settings.display_name || state.user?.email || 'Usuário')}</strong>
              <small>${escapeHtml(state.user?.email || '')}</small>
            </div>
          </div>
        </div>
      </aside>

      <!-- Main Content Area -->
      <main class="settings-main" id="settings-main">
        <header class="settings-header">
          <div class="header-content">
            <img src="/static/assets/sigil.svg" alt="" class="header-sigil">
            <div>
              <h1>Configurações</h1>
              <p>Tudo aqui é individual desta conta e persiste no MySQL.</p>
            </div>
          </div>
        </header>

        <div class="settings-content" id="settings-content">
          <!-- Section: Identidade da Assistente -->
          <section class="settings-section active" id="section-identity" aria-labelledby="title-identity">
            <header class="section-header">
              <h2 id="title-identity"><span class="section-icon">✦</span> Identidade da Assistente</h2>
            </header>
            <div class="card">
              <div class="form-group">
                <label for="setting-name">Nome da Assistente</label>
                <input 
                  type="text" 
                  id="setting-name" 
                  maxlength="60" 
                  value="${escapeHtml(settings.assistant_name || '')}" 
                  autocomplete="off"
                  placeholder="Escolha um nome para sua assistente"
                >
                <p class="form-hint">Mudar o nome não apaga conversas, memórias nem preferências.</p>
              </div>
              <div class="form-actions">
                <button type="button" class="btn btn-primary" id="save-name">Salvar nome</button>
              </div>
            </div>
          </section>

          <!-- Section: Catálogo de Modelos -->
          <section class="settings-section" id="section-catalog" aria-labelledby="title-catalog">
            <header class="section-header">
              <h2 id="title-catalog"><span class="section-icon">◈</span> Catálogo de Modelos Gratuitos</h2>
            </header>
            <div class="card catalog-card">
              ${catalog.stats?.warning ? `<p class="form-hint warning">${escapeHtml(catalog.stats.warning)}</p>` : ''}
              <p class="catalog-stats">
                <strong>${catalog.stats?.total_free ?? 0}</strong> modelos gratuitos · 
                <strong>${catalog.stats?.recommended ?? 0}</strong> recomendados · 
                <strong>${catalog.stats?.providers ?? 0}</strong> provedores
                ${catalog.stats?.last_update ? ` · atualizado ${new Date(catalog.stats.last_update * 1000).toLocaleString()}` : ''}
              </p>
              
              <div class="catalog-toolbar">
                <div class="catalog-search-wrapper">
                  <label for="catalog-search" class="visually-hidden">Buscar modelo</label>
                  <input 
                    type="search" 
                    id="catalog-search" 
                    placeholder="Buscar modelo por nome ou ID..." 
                    autocomplete="off"
                    spellcheck="false"
                  >
                </div>
                ${providerFilter()}
              </div>
              
              <div class="catalog-tabs" role="tablist">
                <button type="button" class="catalog-tab active" data-tab="recommended" role="tab">♡ Recomendados</button>
                <button type="button" class="catalog-tab" data-tab="all" role="tab">✧ Todos os gratuitos</button>
              </div>
              
              <div class="tab-panel active" id="tab-recommended" role="tabpanel">
                <div id="model-list-recommended"></div>
              </div>
              <div class="tab-panel" id="tab-all" role="tabpanel">
                <div id="model-list-all"></div>
              </div>
              
              <div class="form-actions">
                <button type="button" class="btn btn-primary" id="save-model">Usar modelo selecionado</button>
                <button type="button" class="btn btn-ghost" id="refresh-catalog">Atualizar catálogo</button>
              </div>
              <p class="form-hint">Fonte: OpenRouter (filtrado para gratuitos) · trocar de modelo não altera a personalidade nem apaga dados.</p>
            </div>
          </section>

          <!-- Section: Preferências de Conversa -->
          <section class="settings-section" id="section-preferences" aria-labelledby="title-preferences">
            <header class="section-header">
              <h2 id="title-preferences"><span class="section-icon">⚙</span> Preferências de Conversa</h2>
            </header>
            <div class="card">
              <div class="form-group">
                <label for="setting-context">Contexto Pessoal</label>
                <textarea 
                  id="setting-context" 
                  rows="3" 
                  maxlength="2000" 
                  placeholder="Ex.: estudo engenharia, prefiro explicações objetivas...">${escapeHtml(settings.personal_context || '')}</textarea>
              </div>
              <div class="grid-3">
                <div class="form-group">
                  <label for="setting-temp">Criatividade (temperatura)</label>
                  <input type="number" id="setting-temp" min="0" max="2" step="0.1" value="${Number(settings.temperature ?? 0.7)}">
                </div>
                <div class="form-group">
                  <label for="setting-maxtokens">Máx. tokens</label>
                  <input type="number" id="setting-maxtokens" min="256" max="16384" step="256" value="${Number(settings.max_tokens ?? 2048)}">
                </div>
                <div class="form-group">
                  <label for="setting-search">Pesquisa padrão</label>
                  <select id="setting-search">
                    ${['duckduckgo', 'brave', 'tavily'].map((p) => `<option value="${p}" ${settings.search_provider === p ? 'selected' : ''}>${p}</option>`).join('')}
                  </select>
                </div>
              </div>
              <div class="form-group form-group-checkbox">
                <label class="switch">
                  <input type="checkbox" id="setting-memory-auto" ${settings.auto_save_memories ? 'checked' : ''} autocomplete="off">
                  <span class="switch-slider"></span>
                  <span class="switch-label">Salvar memórias automaticamente</span>
                </label>
                <p class="form-hint">Extração acontece apenas durante o chat.</p>
              </div>
              <div class="form-actions">
                <button type="button" class="btn btn-primary" id="save-preferences">Salvar preferências</button>
              </div>
            </div>
          </section>

          <!-- Section: Segurança da Conta -->
          <section class="settings-section" id="section-security" aria-labelledby="title-security">
            <header class="section-header">
              <h2 id="title-security"><span class="section-icon">◉</span> Segurança da Conta</h2>
            </header>
            <div class="card">
              <div class="form-group">
                <label for="current-password">Senha atual</label>
                <input type="password" id="current-password" autocomplete="current-password">
              </div>
              <div class="form-group">
                <label for="new-password">Nova senha</label>
                <input type="password" id="new-password" minlength="8" autocomplete="new-password">
              </div>
              <div class="form-actions">
                <button type="button" class="btn btn-ghost" id="change-password">Alterar senha</button>
              </div>
            </div>
          </section>

          <!-- Section: Histórico de Utilização -->
          <section class="settings-section" id="section-usage" aria-labelledby="title-usage">
            <header class="section-header">
              <h2 id="title-usage"><span class="section-icon">▣</span> Histórico de Utilização</h2>
            </header>
            <div class="card">
              <div class="grid-3">
                <div class="stat-item">
                  <span class="stat-label">Conversas <small>desta conta</small></span>
                  <span class="stat-value">${state.usage?.conversations ?? 0}</span>
                </div>
                <div class="stat-item">
                  <span class="stat-label">Mensagens <small>histórico persistido</small></span>
                  <span class="stat-value">${state.usage?.messages ?? 0}</span>
                </div>
                <div class="stat-item">
                  <span class="stat-label">Tokens <small>requisições ao modelo</small></span>
                  <span class="stat-value">${state.usage?.tokens ?? 0}</span>
                </div>
              </div>
              <p class="form-hint">${state.usage?.requests ?? 0} requisição(ões) registrada(s), incluindo extração de memórias.</p>
            </div>
          </section>

          <!-- Section: Sessões Ativas -->
          <section class="settings-section" id="section-sessions" aria-labelledby="title-sessions">
            <header class="section-header">
              <h2 id="title-sessions"><span class="section-icon">⟐</span> Sessões Ativas</h2>
            </header>
            <div class="card">
              ${(state.sessions || []).map((session) => `
                <div class="session-item">
                  <div class="session-info">
                    <span class="session-device">${escapeHtml(session.user_agent || 'Dispositivo desconhecido')}</span>
                    <span class="session-meta">${escapeHtml(session.ip_address || '—')} · último acesso ${formatDate(session.last_seen_at, true)}</span>
                  </div>
                  <div class="session-actions">
                    ${session.is_current ? '<span class="badge current">nesta sessão</span>' : `<button type="button" class="btn btn-danger btn-sm" data-revoke="${session.id}">Revogar</button>`}
                  </div>
                </div>`).join('') || '<p class="muted">Nenhuma sessão ativa.</p>'}
              <div class="form-actions">
                <button type="button" class="btn btn-danger" id="revoke-others">Encerrar outras sessões</button>
              </div>
            </div>
          </section>
        </div>
      </main>
    </div>

    <!-- Mobile sidebar toggle -->
    <button type="button" class="sidebar-toggle" id="sidebar-toggle" aria-label="Abrir menu" aria-expanded="false">
      <span class="toggle-icon">☰</span>
    </button>
    <div class="sidebar-overlay" id="sidebar-overlay" aria-hidden="true" hidden></div>
  `;

  // Render model lists
  renderModelList(recommendedModels, selectedModelId, 'model-list-recommended');
  renderModelList(allModels, selectedModelId, 'model-list-all');

  // Setup all event handlers
  setupEventHandlers();
}

function setupEventHandlers() {
  const host = $('settings-view');
  if (!host) return;

  // Sidebar navigation
  host.querySelectorAll('.settings-nav-item').forEach(item => {
    item.onclick = () => {
      const section = item.dataset.section;
      activateSection(section);
    };
  });

  // Mobile sidebar toggle
  const sidebarToggle = $('sidebar-toggle');
  const sidebarOverlay = $('sidebar-overlay');
  const sidebar = $('settings-sidebar');
  
  if (sidebarToggle) {
    sidebarToggle.onclick = () => {
      const isOpen = sidebar.classList.toggle('open');
      sidebarToggle.setAttribute('aria-expanded', isOpen);
      sidebarOverlay.hidden = !isOpen;
    };
  }
  if (sidebarOverlay) {
    sidebarOverlay.onclick = () => {
      sidebar.classList.remove('open');
      sidebarToggle.setAttribute('aria-expanded', 'false');
      sidebarOverlay.hidden = true;
    };
  }

  // Tab switching for catalog
  host.querySelectorAll('.catalog-tab').forEach(tab => {
    tab.onclick = () => {
      host.querySelectorAll('.catalog-tab').forEach(t => t.classList.remove('active'));
      host.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
      tab.classList.add('active');
      $(`tab-${tab.dataset.tab}`).classList.add('active');
    };
  });

  // Search filter
  const searchInput = $('catalog-search');
  if (searchInput) {
    searchInput.oninput = () => {
      const query = searchInput.value.toLowerCase();
      document.querySelectorAll('.model-option').forEach(option => {
        const text = option.textContent.toLowerCase();
        option.classList.toggle('hidden', !text.includes(query));
      });
    };
  }

  // Provider filter
  const providerFilterEl = $('catalog-provider-filter');
  if (providerFilterEl) {
    providerFilterEl.onchange = () => {
      const provider = providerFilterEl.value.toLowerCase();
      document.querySelectorAll('.model-option').forEach(option => {
        const modelProvider = option.dataset.modelId?.split('/')[0]?.toLowerCase() || '';
        option.classList.toggle('hidden', provider && modelProvider !== provider);
      });
    };
  }

  // Refresh catalog
  const refreshBtn = $('refresh-catalog');
  if (refreshBtn) {
    refreshBtn.onclick = async () => {
      refreshBtn.disabled = true;
      refreshBtn.textContent = 'Atualizando...';
      try {
        await api.post('/api/models/catalog/refresh');
        await loadSettings();
        toast('Catálogo atualizado.', 'success');
      } catch (error) {
        toast(errorMessage(error), 'error');
      } finally {
        refreshBtn.disabled = false;
        refreshBtn.textContent = 'Atualizar catálogo';
      }
    };
  }

  // Event handlers for forms
  const saveName = $('save-name');
  if (saveName) {
    saveName.onclick = async () => {
      try {
        const data = await api.patch('/api/settings/assistant-name', { assistant_name: $('setting-name').value.trim() });
        state.settings.assistant_name = data.assistant_name;
        state.user.assistant_name = data.assistant_name;
        setUser(state.user);
        toast('Nome atualizado.', 'success');
      } catch (error) { toast(errorMessage(error), 'error'); }
    };
  }

  const saveModel = $('save-model');
  if (saveModel) {
    saveModel.onclick = async () => {
      const checked = document.querySelector('input[name="model-choice"]:checked');
      if (!checked) { toast('Escolha um modelo.', 'error'); return; }
      try {
        await api.patch('/api/settings', { model_id: checked.value });
        state.settings.model_id = checked.value;
        toast('Modelo atualizado.', 'success');
        renderSettings();
      } catch (error) { toast(errorMessage(error), 'error'); }
    };
  }

  const savePreferences = $('save-preferences');
  if (savePreferences) {
    savePreferences.onclick = async () => {
      try {
        const data = await api.patch('/api/settings', {
          personal_context: $('setting-context').value.trim(),
          temperature: Number($('setting-temp').value),
          max_tokens: Number($('setting-maxtokens').value),
          search_provider: $('setting-search').value,
          auto_save_memories: $('setting-memory-auto').checked,
        });
        state.settings = data;
        toast('Preferências salvas.', 'success');
      } catch (error) { toast(errorMessage(error), 'error'); }
    };
  }

  const changePassword = $('change-password');
  if (changePassword) {
    changePassword.onclick = async () => {
      if (!await confirmModal('Alterar senha?', 'As demais sessões não serão encerradas automaticamente.', { danger: false, label: 'Alterar' })) return;
      try {
        await api.patch('/api/auth/change-password', {
          current_password: $('current-password').value,
          new_password: $('new-password').value,
        });
        $('current-password').value = '';
        $('new-password').value = '';
        toast('Senha alterada.', 'success');
      } catch (error) { toast(errorMessage(error), 'error'); }
    };
  }

  host.querySelectorAll('[data-revoke]').forEach(btn => {
    btn.onclick = async () => {
      if (!await confirmModal('Revogar sessão?', 'Esta ação encerra a sessão selecionada.')) return;
      try {
        await api.del(`/api/sessions/${btn.dataset.revoke}`);
        await loadSettings();
        toast('Sessão revogada.', 'success');
      } catch (error) { toast(errorMessage(error), 'error'); }
    };
  });

  const revokeOthers = $('revoke-others');
  if (revokeOthers) {
    revokeOthers.onclick = async () => {
      if (!await confirmModal('Encerrar outras sessões?', 'Todas as demais sessões serão encerradas.')) return;
      try {
        await api.post('/api/sessions/revoke-others');
        await loadSettings();
        toast('Outras sessões encerradas.', 'success');
      } catch (error) { toast(errorMessage(error), 'error'); }
    };
  }
}

function activateSection(section) {
  const host = $('settings-view');
  if (!host) return;

  // Update nav
  host.querySelectorAll('.settings-nav-item').forEach(item => {
    item.classList.toggle('active', item.dataset.section === section);
  });

  // Show/hide sections
  host.querySelectorAll('.settings-section').forEach(sec => {
    sec.classList.toggle('active', sec.id === `section-${section}`);
  });

  // Close mobile sidebar
  const sidebar = $('settings-sidebar');
  const sidebarToggle = $('sidebar-toggle');
  const sidebarOverlay = $('sidebar-overlay');
  if (sidebar) sidebar.classList.remove('open');
  if (sidebarToggle) sidebarToggle.setAttribute('aria-expanded', 'false');
  if (sidebarOverlay) sidebarOverlay.hidden = true;
}