// Ponto de entrada do SPA: sessão, navegação e carregamento das visões.
import { api } from './api.js';
import { state, setUser } from './state.js';
import { errorMessage, showScreen, toast } from './ui.js';
import { initAuth, routeAfterAuth } from './auth.js';
import { initChat, renderEmptyChat, renderMessages } from './chat.js';
import { loadConversations, newConversation, renderConversations } from './conversations.js';
import { loadMemories, renderMemories } from './memories.js';
import { loadFiles, renderFiles } from './files.js';
import { loadSettings, renderSettings } from './settings.js';

const VIEWS = {
  chat: { element: 'chat-view', nav: null },
  settings: { element: 'settings-view', nav: 'settings', loader: loadSettings, renderer: renderSettings },
  memories: { element: 'memories-view', nav: 'memories', loader: loadMemories, renderer: renderMemories },
  files: { element: 'files-view', nav: 'files', loader: loadFiles, renderer: renderFiles },
};

export async function setView(name, { updateHash = true } = {}) {
  if (!VIEWS[name]) name = 'chat';
  state.view = name;
  for (const [key, config] of Object.entries(VIEWS)) {
    document.getElementById(config.element).classList.toggle('hidden', key !== name);
  }
  document.querySelectorAll('.sidebar-nav .nav-item').forEach((item) => {
    item.classList.toggle('active', item.dataset.view === name);
  });
  if (updateHash) history.replaceState(null, '', `#${name}`);
  const config = VIEWS[name];
  if (config.loader) await config.loader();
  else if (config.renderer) config.renderer();
  closeSidebar();
}

function closeSidebar() {
  document.getElementById('sidebar').classList.remove('open');
  document.getElementById('mobile-scrim').classList.remove('visible');
}

let applicationEntered = false;

export async function enterApplication() {
  if (!state.user || state.user.onboarding_completed === false) return;
  showScreen('main-screen');
  if (!applicationEntered) {
    initChat();
    applicationEntered = true;
  }
  await loadConversations();
  if (state.currentConversationId && state.conversations.some((c) => c.id === state.currentConversationId)) {
    const { loadConversation } = await import('./chat.js');
    await loadConversation(state.currentConversationId);
  } else if (!state.messages.length) {
    renderEmptyChat();
  } else {
    renderMessages();
  }
  const requested = (location.hash || '').replace('#', '');
  await setView(requested || 'chat', { updateHash: false });
}

function bindNavigation() {
  document.getElementById('new-chat-btn').onclick = async () => {
    await setView('chat');
    await newConversation();
  };
  document.querySelectorAll('.sidebar-nav .nav-item').forEach((item) => {
    item.onclick = () => setView(item.dataset.view);
  });
  document.getElementById('header-settings').onclick = () => setView('settings');
  document.getElementById('mobile-menu').onclick = () => {
    document.getElementById('sidebar').classList.add('open');
    document.getElementById('mobile-scrim').classList.add('visible');
  };
  document.getElementById('sidebar-close').onclick = closeSidebar;
  document.getElementById('mobile-scrim').onclick = closeSidebar;
  window.addEventListener('hashchange', () => {
    if (state.user) setView((location.hash || '').replace('#', '') || 'chat', { updateHash: false });
  });
  document.addEventListener('click', async (event) => {
    const item = event.target.closest('.conversation-item');
    if (item && state.view !== 'chat') await setView('chat');
  });
}

async function bootstrap() {
  initAuth();
  bindNavigation();
  try {
    const data = await api.get('/api/auth/me');
    setUser(data.user);
    await routeAfterAuth();
  } catch (error) {
    if (error.status !== 401) toast(errorMessage(error), 'error');
    showScreen('auth-screen');
  }
}

bootstrap();
