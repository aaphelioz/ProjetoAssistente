// Biblioteca de arquivos enviados pelo usuário.
import { api } from './api.js';
import { state } from './state.js';
import { confirmModal, errorMessage, escapeHtml, formatBytes, formatDate, toast } from './ui.js';

const $ = (id) => document.getElementById(id);

export async function loadFiles() {
  try {
    state.files = await api.get('/api/files');
  } catch (error) {
    toast(errorMessage(error), 'error');
  }
  renderFiles();
}

export function renderFiles() {
  const host = $('files-view');
  host.innerHTML = `
    <div class="panel-header">
      <img src="/static/assets/sigil.svg" alt="" class="panel-mark">
      <div><h2>Arquivos</h2><p>Envie documentos e código para usar como contexto nas conversas.</p></div>
    </div>
    <div class="card">
      <label class="btn btn-primary" for="panel-file-input" style="display:inline-block;margin-bottom:10px">+ Enviar arquivo</label>
      <input type="file" id="panel-file-input" class="hidden" multiple>
      ${state.files.length ? state.files.map((file) => `
        <div class="file-item">
          <span class="file-name" title="${escapeHtml(file.original_name)}">▤ ${escapeHtml(file.original_name)}</span>
          <span class="file-meta">${formatBytes(file.size_bytes)} · ${formatDate(file.created_at)}</span>
          <a class="btn btn-ghost" href="/api/files/${file.id}/download" download="${escapeHtml(file.original_name)}">Baixar</a>
          <button class="btn btn-danger" data-delete-file="${file.id}">Excluir</button>
        </div>`).join('') : '<div class="empty-state"><strong>Nenhum arquivo</strong>Anexe arquivos pelo campo do chat ou por aqui.</div>'}
    </div>`;

  $('panel-file-input').onchange = async (event) => {
    for (const file of Array.from(event.target.files || [])) {
      const form = new FormData();
      form.append('file', file);
      try {
        await api.upload('/api/files/upload', form);
        toast(`${file.name} enviado.`, 'success');
      } catch (error) {
        toast(errorMessage(error), 'error');
      }
    }
    event.target.value = '';
    await loadFiles();
  };

  host.querySelectorAll('[data-delete-file]').forEach((button) => {
    button.onclick = async () => {
      if (!await confirmModal('Excluir arquivo?', 'O arquivo será removido desta conta.', { label: 'Excluir' })) return;
      try {
        await api.delete(`/api/files/${button.dataset.deleteFile}`);
        await loadFiles();
        toast('Arquivo excluído.', 'success');
      } catch (error) {
        toast(errorMessage(error), 'error');
      }
    };
  });
}
