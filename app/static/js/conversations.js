// Histórico lateral: criar, renomear, excluir e selecionar conversas.
import { api } from './api.js';
import { state } from './state.js';
import { confirmModal, errorMessage, escapeHtml, toast } from './ui.js';
import { loadConversation, renderEmptyChat } from './chat.js';

export async function loadConversations() {
  try {
    const data = await api.get('/api/conversations');
    state.conversations = data.conversations;
  } catch (error) {
    toast(errorMessage(error), 'error');
  }
  renderConversations();
}

export function renderConversations() {
  const host = document.getElementById('conversation-list');
  if (!state.conversations.length) {
    host.innerHTML = '<p class="empty-state" style="padding:14px 8px;font-size:12px">Nenhuma conversa ainda.</p>';
    return;
  }
  host.innerHTML = state.conversations.map((item) => `
    <div class="conversation-item ${item.id === state.currentConversationId ? 'active' : ''}" data-id="${item.id}">
      <span class="title" title="${escapeHtml(item.title)}">${escapeHtml(item.title)}</span>
      <button class="rename-conv" data-rename="${item.id}" title="Renomear conversa">✎</button>
      <button class="delete-conv" data-delete="${item.id}" title="Excluir conversa">✕</button>
    </div>`).join('');

  host.querySelectorAll('.conversation-item').forEach((node) => {
    node.onclick = (event) => {
      if (event.target.closest('[data-delete]')) return;
      selectConversation(Number(node.dataset.id));
    };
  });
  host.querySelectorAll('[data-rename]').forEach((button) => {
    button.onclick = (event) => {
      event.stopPropagation();
      const item = state.conversations.find((c) => c.id === Number(button.dataset.rename));
      renameConversationPrompt(item.id, item.title);
    };
  });
  host.querySelectorAll('[data-delete]').forEach((button) => {
    button.onclick = async (event) => {
      event.stopPropagation();
      const id = Number(button.dataset.delete);
      const item = state.conversations.find((c) => c.id === id);
      if (!await confirmModal('Excluir conversa?', `“${item?.title || 'Esta conversa'}” será removida da sua lista.`, { label: 'Excluir' })) return;
      try {
        await api.delete(`/api/conversations/${id}`);
        state.conversations = state.conversations.filter((c) => c.id !== id);
        if (state.currentConversationId === id) {
          state.currentConversationId = null;
          state.messages = [];
          renderEmptyChat();
        }
        renderConversations();
        toast('Conversa excluída.', 'success');
      } catch (error) {
        toast(errorMessage(error), 'error');
      }
    };
  });
}

export async function selectConversation(id) {
  if (state.sending) return;
  state.currentConversationId = id;
  renderConversations();
  await loadConversation(id);
  closeSidebarOnMobile();
}

export async function newConversation() {
  if (state.sending) return;
  state.currentConversationId = null;
  state.messages = [];
  renderEmptyChat();
  renderConversations();
  closeSidebarOnMobile();
  document.getElementById('chat-input').focus();
}

export function renameConversationPrompt(id, currentTitle) {
  const root = document.getElementById('modal-root');
  const backdrop = document.createElement('div');
  backdrop.className = 'modal-backdrop';
  backdrop.innerHTML = `
    <div class="modal" role="dialog" aria-modal="true">
      <h3 class="display-title" style="font-size:20px">Renomear conversa</h3>
      <form id="rename-form">
        <label for="rename-title">Novo título</label>
        <input id="rename-title" maxlength="200" required value="${escapeHtml(currentTitle)}">
        <div class="form-actions">
          <button class="btn btn-ghost" type="button" data-close>Cancelar</button>
          <button class="btn btn-primary" type="submit">Salvar</button>
        </div>
      </form>
    </div>`;
  root.appendChild(backdrop);
  const close = () => backdrop.remove();
  backdrop.querySelector('[data-close]').onclick = close;
  backdrop.onclick = (e) => { if (e.target === backdrop) close(); };
  backdrop.querySelector('#rename-form').onsubmit = async (event) => {
    event.preventDefault();
    try {
      const updated = await api.patch(`/api/conversations/${id}`, { title: $('rename-title').value.trim() });
      const index = state.conversations.findIndex((c) => c.id === id);
      if (index >= 0) state.conversations[index].title = updated.title;
      renderConversations();
      close();
    } catch (error) {
      toast(errorMessage(error), 'error');
    }
  };
  function $(id) { return document.getElementById(id); }
}

function closeSidebarOnMobile() {
  if (window.innerWidth <= 860) {
    document.getElementById('sidebar').classList.remove('open');
    document.getElementById('mobile-scrim').classList.remove('visible');
  }
}
