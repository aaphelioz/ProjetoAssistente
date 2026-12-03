// Utilitários de interface: escapes, notificações, modais e formatação.

export function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

export function toast(message, kind = 'info', timeout = 5000) {
  const root = document.getElementById('toast-root');
  const node = document.createElement('div');
  node.className = `toast ${kind}`;
  node.textContent = message;
  root.appendChild(node);
  setTimeout(() => node.remove(), timeout);
}

export function errorMessage(error) {
  if (error?.details && Array.isArray(error.details)) {
    return error.details.map((d) => `${d.field}: ${d.message}`).join(' · ');
  }
  return error?.message || 'Erro inesperado.';
}

export function confirmModal(title, message, { danger = true, label = 'Confirmar' } = {}) {
  return new Promise((resolve) => {
    const root = document.getElementById('modal-root');
    const backdrop = document.createElement('div');
    backdrop.className = 'modal-backdrop';
    backdrop.innerHTML = `
      <div class="modal" role="dialog" aria-modal="true">
        <h3 class="display-title" style="font-size:20px">${escapeHtml(title)}</h3>
        <p class="muted">${escapeHtml(message)}</p>
        <div class="modal-actions">
          <button class="btn btn-ghost" data-act="cancel">Cancelar</button>
          <button class="btn ${danger ? 'btn-danger' : 'btn-primary'}" data-act="ok">${escapeHtml(label)}</button>
        </div>
      </div>`;
    root.appendChild(backdrop);
    const finish = (value) => { backdrop.remove(); resolve(value); };
    backdrop.querySelector('[data-act="cancel"]').onclick = () => finish(false);
    backdrop.querySelector('[data-act="ok"]').onclick = () => finish(true);
    backdrop.onclick = (event) => { if (event.target === backdrop) finish(false); };
  });
}

export function formatBytes(bytes) {
  if (!bytes) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  const index = Math.min(units.length - 1, Math.floor(Math.log(bytes) / Math.log(1024)));
  return `${(bytes / 1024 ** index).toFixed(index ? 1 : 0)} ${units[index]}`;
}

export function formatDate(value, withTime = false) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleDateString('pt-BR', {
    day: '2-digit', month: 'short', year: 'numeric',
    ...(withTime ? { hour: '2-digit', minute: '2-digit' } : {}),
  });
}

export function showScreen(name) {
  for (const id of ['auth-screen', 'onboarding-screen', 'main-screen']) {
    document.getElementById(id).classList.toggle('hidden', id !== name);
  }
}

export function setBusy(button, busy, label) {
  if (!button) return;
  button.disabled = busy;
  if (label !== undefined) button.textContent = label;
}
