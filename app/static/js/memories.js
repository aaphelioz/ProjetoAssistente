// Gerenciamento das memórias de longo prazo da conta.
import { api } from './api.js';
import { state } from './state.js';
import { confirmModal, errorMessage, escapeHtml, formatDate, toast } from './ui.js';

const $ = (id) => document.getElementById(id);

export async function loadMemories() {
  try {
    const data = await api.get('/api/memories');
    state.memories = data.memories;
  } catch (error) {
    toast(errorMessage(error), 'error');
  }
  renderMemories();
}

function memoryForm(memory = null) {
  const root = $('modal-root');
  const backdrop = document.createElement('div');
  backdrop.className = 'modal-backdrop';
  backdrop.innerHTML = `
    <div class="modal" role="dialog" aria-modal="true">
      <h3 class="display-title" style="font-size:20px">${memory ? 'Editar memória' : 'Nova memória'}</h3>
      <form id="memory-form">
        <label for="memory-title">Título</label>
        <input id="memory-title" maxlength="200" required value="${escapeHtml(memory?.title || '')}">
        <label for="memory-content">Conteúdo</label>
        <textarea id="memory-content" rows="5" maxlength="4000" required>${escapeHtml(memory?.content || '')}</textarea>
        <div class="grid-2">
          <div><label for="memory-category">Categoria</label><input id="memory-category" maxlength="40" value="${escapeHtml(memory?.category || 'geral')}"></div>
          <div><label for="memory-importance">Relevância (1–10)</label><input id="memory-importance" type="number" min="1" max="10" value="${memory?.importance || 5}"></div>
        </div>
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
  backdrop.querySelector('#memory-form').onsubmit = async (event) => {
    event.preventDefault();
    const payload = {
      title: $('memory-title').value.trim(),
      content: $('memory-content').value.trim(),
      category: $('memory-category').value.trim() || 'geral',
      importance: Number($('memory-importance').value),
    };
    try {
      if (memory) await api.patch(`/api/memories/${memory.id}`, payload);
      else await api.post('/api/memories', payload);
      close();
      await loadMemories();
      toast('Memória salva.', 'success');
    } catch (error) {
      toast(errorMessage(error), 'error');
    }
  };
}

export function renderMemories() {
  const host = $('memories-view');
  host.innerHTML = `
    <div class="panel-header">
      <img src="/static/assets/sigil.svg" alt="" class="panel-mark">
      <div><h2>Memórias</h2><p>Informações de longo prazo que a assistente usa para manter contexto entre conversas.</p></div>
    </div>
    <div class="row">
      <div class="row-label">${state.memories.length} memória(s) nesta conta <small>Isoladas das demais contas</small></div>
      <div class="row-actions"><button class="btn btn-primary" id="add-memory">+ Nova memória</button></div>
    </div>
    <div style="margin-top:18px">
      ${state.memories.length ? state.memories.map((memory) => `
        <div class="memory-item">
          <div class="memory-item-head">
            <h4>${escapeHtml(memory.title)}</h4>
            <span class="badge">${escapeHtml(memory.category)} · ${memory.importance}/10</span>
          </div>
          <p>${escapeHtml(memory.content)}</p>
          <div class="meta">Atualizada em ${formatDate(memory.updated_at, true)} · ${memory.access_count} recuperação(ões)</div>
          <div class="row-actions" style="margin-top:10px">
            <button class="btn btn-ghost" data-edit="${memory.id}">Editar</button>
            <button class="btn btn-danger" data-delete="${memory.id}">Excluir</button>
          </div>
        </div>`).join('') : '<div class="empty-state"><strong>Nenhuma memória ainda</strong>Informações relevantes são registradas automaticamente durante as conversas.</div>'}
    </div>`;

  $('add-memory').onclick = () => memoryForm();
  host.querySelectorAll('[data-edit]').forEach((button) => {
    button.onclick = () => memoryForm(state.memories.find((m) => m.id === Number(button.dataset.edit)));
  });
  host.querySelectorAll('[data-delete]').forEach((button) => {
    button.onclick = async () => {
      const memory = state.memories.find((m) => m.id === Number(button.dataset.delete));
      if (!await confirmModal('Excluir memória?', `“${memory?.title}” não será mais usada como contexto.`, { label: 'Excluir' })) return;
      try {
        await api.delete(`/api/memories/${memory.id}`);
        await loadMemories();
        toast('Memória excluída.', 'success');
      } catch (error) {
        toast(errorMessage(error), 'error');
      }
    };
  });
}
