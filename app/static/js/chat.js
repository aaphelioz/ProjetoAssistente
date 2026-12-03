// Conversação: histórico, envio, indicador de geração e anexos.
import { api } from './api.js';
import { state, setUser } from './state.js';
import { escapeHtml, errorMessage, formatBytes, toast } from './ui.js';
import { renderMarkdown } from './markdown.js';

const $ = (id) => document.getElementById(id);
const messagesHost = () => $('messages');

function assistantName() {
  return state.user?.assistant_name || 'Assistente';
}

export function renderEmptyChat() {
  messagesHost().innerHTML = `
    <div class="welcome">
      <img src="/static/assets/sigil.svg" alt="" class="sigil-large">
      <p class="brand-eyebrow">CONVERSACIONAL · MEMÓRIA · FERRAMENTAS</p>
      <h2>${escapeHtml(assistantName())}</h2>
      <p>Pergunte, peça ajuda com código, planeje estudos ou escreva algo. Suas conversas e memórias ficam vinculadas somente à sua conta.</p>
      <div class="ornament-line"><i></i><b>◆</b><i></i></div>
      <p class="muted" style="font-size:12px">Para pesquisar na internet, marque “Pesquisar” ou peça explicitamente.</p>
    </div>`;
}

function renderSources(sources) {
  if (!Array.isArray(sources) || !sources.length) return '';
  return `<div class="sources">
    <span class="sources-label">Fontes consultadas</span>
    <ol>${sources.slice(0, 6).map((source) => `
      <li><a href="${escapeHtml(source.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(source.title || source.url)}</a>
      ${source.snippet ? `<span class="muted">— ${escapeHtml(source.snippet.slice(0, 160))}</span>` : ''}</li>`).join('')}</ol>
  </div>`;
}

function messageNode(message) {
  const isUser = message.role === 'user';
  const author = isUser ? (state.user?.display_name || 'Você') : assistantName();
  const attachmentCount = message.attachments?.length || 0;
  const node = document.createElement('article');
  node.className = `message ${isUser ? 'user' : 'assistant'}`;
  node.innerHTML = `
    <div class="message-avatar">${isUser ? '◈' : '✦'}</div>
    <div class="message-body">
      <div class="message-author">${escapeHtml(author)}</div>
      <div class="message-content md">${renderMarkdown(message.content)}</div>
      ${renderSources(message.meta_json?.sources)}
      ${attachmentCount ? `<div class="muted" style="font-size:11px;margin-top:6px">${attachmentCount} arquivo(s) anexado(s)</div>` : ''}
      <time class="message-time">${escapeHtml(message.created_at || '')}</time>
    </div>`;
  return node;
}

export function renderMessages() {
  const host = messagesHost();
  host.innerHTML = '';
  if (!state.messages.length) { renderEmptyChat(); return; }
  for (const message of state.messages) host.appendChild(messageNode(message));
  scrollToBottom(false);
}

export function scrollToBottom(smooth = true) {
  const host = messagesHost();
  host.scrollTo({ top: host.scrollHeight, behavior: smooth ? 'smooth' : 'auto' });
}

export async function loadConversation(id) {
  try {
    const data = await api.get(`/api/conversations/${id}/messages`);
    state.messages = data.messages;
    renderMessages();
  } catch (error) {
    toast(errorMessage(error), 'error');
  }
}

function showTyping(show) {
  let node = $('typing-indicator');
  if (show) {
    if (node) return;
    node = document.createElement('div');
    node.id = 'typing-indicator';
    node.className = 'message assistant';
    node.innerHTML = `<div class="message-avatar">✦</div><div class="message-body">
      <div class="message-author">${escapeHtml(assistantName())}</div>
      <div class="typing"><i></i><i></i><i></i></div></div>`;
    messagesHost().appendChild(node);
    scrollToBottom();
  } else if (node) {
    node.remove();
  }
}

function clearError() {
  document.querySelector('.error-inline')?.remove();
}

function showError(message) {
  clearError();
  const node = document.createElement('div');
  node.className = 'error-inline';
  node.textContent = message;
  messagesHost().prepend(node);
}

function updateComposer(busy) {
  state.sending = busy;
  $('send-btn').disabled = busy;
  $('topbar-status').classList.toggle('busy', busy);
  $('topbar-status').title = busy ? 'Gerando resposta' : 'Pronto';
}

export async function sendMessage(content) {
  if (state.sending) return;
  const text = String(content || '').trim();
  if (!text) return;
  clearError();
  const placeholder = { role: 'user', content: text, created_at: new Date().toISOString(), attachments: state.pendingFiles.map((f) => ({ original_name: f.name })) };
  state.messages.push(placeholder);
  if (!state.currentConversationId) renderEmptyChat();
  for (const message of state.messages) messagesHost().appendChild(messageNode(message));
  const input = $('chat-input');
  input.value = '';
  input.style.height = 'auto';
  const allowSearch = true;
  const attachmentIds = state.pendingFiles.map((file) => file.id);
  state.pendingFiles = [];
  renderAttachments();

  updateComposer(true);
  showTyping(true);
  try {
    const data = await api.post('/api/chat', {
      content: text,
      conversation_id: state.currentConversationId,
      attachment_ids: attachmentIds,
      allow_web_search: allowSearch,
    });
    showTyping(false);
    state.currentConversationId = data.conversation_id;
    state.messages[state.messages.length - 1] = data.user_message;
    state.messages.push(data.assistant_message);
    renderMessages();
    if (data.notes?.length) toast(data.notes.join(' · '), 'info', 7000);
    const { loadConversations } = await import('./conversations.js');
    await loadConversations();
    // Título pode ter sido gerado automaticamente na primeira mensagem.
    const active = state.conversations.find((c) => c.id === data.conversation_id);
    const titleNode = document.querySelector(`.conversation-item[data-id="${data.conversation_id}"] .title`);
    if (active && titleNode) titleNode.textContent = active.title;
  } catch (error) {
    showTyping(false);
    state.messages.pop();
    renderMessages();
    showError(errorMessage(error));
    toast(errorMessage(error), 'error', 8000);
  } finally {
    updateComposer(false);
  }
}

function renderAttachments() {
  $('attachment-list').innerHTML = state.pendingFiles.map((file, index) => `
    <span class="attachment-chip">${escapeHtml(file.name)} <button type="button" data-remove-attachment="${index}" style="background:none;border:none;color:inherit;cursor:pointer">✕</button></span>`).join('');
  $('attachment-list').querySelectorAll('[data-remove-attachment]').forEach((button) => {
    button.onclick = () => {
      state.pendingFiles.splice(Number(button.dataset.removeAttachment), 1);
      renderAttachments();
    };
  });
}

async function handleFileSelection(event) {
  const files = Array.from(event.target.files || []);
  for (const file of files.slice(0, 10 - state.pendingFiles.length)) {
    const form = new FormData();
    form.append('file', file);
    if (state.currentConversationId) form.append('conversation_id', String(state.currentConversationId));
    try {
      const saved = await api.upload('/api/files/upload', form);
      state.pendingFiles.push({ id: saved.id, name: saved.original_name, size: saved.size_bytes });
      toast(`${saved.original_name} anexado (${formatBytes(saved.size_bytes)})`, 'success', 3000);
    } catch (error) {
      toast(errorMessage(error), 'error');
    }
  }
  event.target.value = '';
  renderAttachments();
}

export function initChat() {
  const form = $('chat-form');
  form.onsubmit = (event) => {
    event.preventDefault();
    const text = $('chat-input').value;
    if (text.trim()) sendMessage(text);
  };
  const input = $('chat-input');
  input.oninput = () => {
    input.style.height = 'auto';
    input.style.height = `${Math.min(input.scrollHeight, 180)}px`;
  };
  input.onkeydown = (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  };
  $('file-input').onchange = handleFileSelection;
  messagesHost().addEventListener('click', async (event) => {
    const button = event.target.closest('.copy-code');
    if (!button) return;
    const code = button.closest('.code-block')?.querySelector('code')?.textContent || '';
    try {
      await navigator.clipboard.writeText(code);
      button.textContent = 'copiado';
      setTimeout(() => { button.textContent = 'copiar'; }, 1400);
    } catch {
      toast('Não foi possível copiar. Verifique as permissões do navegador.', 'error');
    }
  });
}
