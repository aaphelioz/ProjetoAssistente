// Estado único da aplicação (SPA sem framework).

export const state = {
  user: null,
  view: 'chat',
  conversations: [],
  currentConversationId: null,
  messages: [],
  settings: null,
  models: null,
  memories: [],
  files: [],
  sessions: [],
  usage: null,
  pendingFiles: [],
  sending: false,
};

export function setUser(user) {
  state.user = user;
  const name = user?.assistant_name || '—';
  const display = user?.display_name || user?.email?.split('@')[0] || '—';
  document.getElementById('sidebar-ai-name').textContent = name;
  document.getElementById('topbar-name').textContent = name;
  document.getElementById('user-name').textContent = display;
  document.getElementById('user-email').textContent = user?.email || '';
  document.getElementById('user-avatar').textContent = (display || '◈').slice(0, 1).toUpperCase();
}

export function resetState() {
  state.user = null;
  state.view = 'chat';
  state.conversations = [];
  state.currentConversationId = null;
  state.messages = [];
  state.settings = null;
  state.models = null;
  state.memories = [];
  state.files = [];
  state.sessions = [];
  state.pendingFiles = [];
  state.sending = false;
}
