// Cliente HTTP: CSRF double-submit, credenciais de sessão e erros padronizados.

function readCookie(name) {
  const match = document.cookie.match(new RegExp('(^|;\\s*)' + name + '=([^;]*)'));
  return match ? decodeURIComponent(match[2]) : null;
}

export function csrfToken() {
  return readCookie('nina_csrf');
}

async function request(path, { method = 'GET', body, form = false } = {}) {
  const options = { method, credentials: 'same-origin', headers: {} };
  if (!['GET', 'HEAD'].includes(method)) {
    const token = csrfToken();
    if (token) options.headers['X-CSRF-Token'] = token;
  }
  if (body !== undefined && body !== null) {
    if (form) {
      options.body = body;
    } else {
      options.headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(body);
    }
  }
  let response;
  try {
    response = await fetch(path, options);
  } catch (error) {
    const err = new Error('Não foi possível conectar ao servidor.');
    err.code = 'network';
    throw err;
  }
  let data = null;
  try { data = await response.json(); } catch { /* resposta sem corpo */ }
  if (!response.ok) {
    const err = new Error(data?.error?.message || `Erro ${response.status}`);
    err.status = response.status;
    err.code = data?.error?.code;
    err.details = data?.error?.details;
    throw err;
  }
  return data;
}

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: 'POST', body }),
  patch: (path, body) => request(path, { method: 'PATCH', body }),
  delete: (path) => request(path, { method: 'DELETE' }),
  upload: (path, formData) => request(path, { method: 'POST', body: formData, form: true }),
};
