// Telas de login, cadastro, verificação e recuperação de senha.
import { api } from './api.js';
import { state, setUser, resetState } from './state.js';
import { errorMessage, escapeHtml, setBusy, showScreen, toast } from './ui.js';

const $ = (id) => document.getElementById(id);

function setAuthMessage(text, isError = false) {
  const node = $('auth-message');
  node.textContent = text || '';
  node.classList.toggle('error', isError);
}

function selectTab(name) {
  document.querySelectorAll('[data-auth-tab]').forEach((tab) => {
    tab.classList.toggle('active', tab.dataset.authTab === name);
  });
  $('login-form').classList.toggle('hidden', name !== 'login');
  $('register-form').classList.toggle('hidden', name !== 'register');
  setAuthMessage('');
}

async function handleLogin(event) {
  event.preventDefault();
  console.log('[Auth] Login form submitted');
  const button = event.target.querySelector('button[type=submit]');
  setBusy(button, true, 'Entrando...');
  setAuthMessage('');
  try {
    const email = $('login-email').value;
    const password = $('login-password').value;
    console.log('[Auth] Attempting login for:', email);
    const data = await api.post('/api/auth/login', { email, password });
    console.log('[Auth] Login successful:', data.user?.email);
    setUser(data.user);
    state.user = data.user;
    await routeAfterAuth();
  } catch (error) {
    console.error('[Auth] Login error:', error);
    setAuthMessage(errorMessage(error), true);
    if (error.code === 'email_not_verified') {
      toast('Verifique seu e-mail. Em desenvolvimento, o link aparece no cadastro e em dev-mailbox.log.', 'info', 8000);
    }
  } finally {
    setBusy(button, false, 'Acessar');
  }
}

async function handleRegister(event) {
  event.preventDefault();
  console.log('[Auth] Register form submitted');
  const button = event.target.querySelector('button[type=submit]');
  setBusy(button, true, 'Criando...');
  setAuthMessage('');
  try {
    const payload = {
      email: $('register-email').value,
      password: $('register-password').value,
    };
    const name = $('register-name').value.trim();
    if (name) payload.display_name = name;
    console.log('[Auth] Attempting registration for:', payload.email);
    const data = await api.post('/api/auth/register', payload);
    console.log('[Auth] Registration successful:', data);
    let message = data.message;
    if (data.dev_verification_link) {
      message += ' Link de verificação (desenvolvimento):';
      setAuthMessage(message);
      const link = document.createElement('a');
      link.className = 'dev-link';
      link.href = data.dev_verification_link;
      link.textContent = data.dev_verification_link;
      $('auth-message').appendChild(link);
    } else {
      setAuthMessage(message);
    }
    selectTab('login');
    $('login-email').value = payload.email;
  } catch (error) {
    console.error('[Auth] Registration error:', error);
    setAuthMessage(errorMessage(error), true);
  } finally {
    setBusy(button, false, 'Criar conta');
  }
}

function openResetModal() {
  const root = document.getElementById('modal-root');
  const backdrop = document.createElement('div');
  backdrop.className = 'modal-backdrop';
  backdrop.innerHTML = `
    <div class="modal" role="dialog" aria-modal="true">
      <h3 class="display-title" style="font-size:20px">Recuperar senha</h3>
      <p class="muted">Enviaremos um link para o e-mail da sua conta.</p>
      <form id="reset-request-form">
        <label for="reset-email">E-mail</label>
        <input id="reset-email" type="email" required autocomplete="email">
        <div class="form-actions"><button class="btn btn-primary" type="submit">Enviar link</button>
        <button class="btn btn-ghost" type="button" data-close>Cancelar</button></div>
      </form>
      <div id="reset-result" class="auth-message"></div>
    </div>`;
  root.appendChild(backdrop);
  const close = () => backdrop.remove();
  backdrop.querySelector('[data-close]').onclick = close;
  backdrop.onclick = (e) => { if (e.target === backdrop) close(); };
  backdrop.querySelector('#reset-request-form').onsubmit = async (event) => {
    event.preventDefault();
    const button = event.target.querySelector('button[type=submit]');
    setBusy(button, true, 'Enviando...');
    try {
      const data = await api.post('/api/auth/request-password-reset', { email: $('reset-email').value });
      const result = backdrop.querySelector('#reset-result');
      result.textContent = data.message;
      if (data.dev_reset_link) {
        const link = document.createElement('a');
        link.className = 'dev-link';
        link.href = data.dev_reset_link;
        link.textContent = data.dev_reset_link;
        result.appendChild(link);
      }
    } catch (error) {
      backdrop.querySelector('#reset-result').textContent = errorMessage(error);
    } finally {
      setBusy(button, false, 'Enviar link');
    }
  };
}

export async function routeAfterAuth() {
  if (!state.user) {
    showScreen('auth-screen');
    return;
  }
  if (!state.user.onboarding_completed) {
    showScreen('onboarding-screen');
    const { ensureOnboarding } = await import('./onboarding.js');
    ensureOnboarding();
    return;
  }
  showScreen('main-screen');
  const { enterApplication } = await import('./app.js');
  await enterApplication();
}

export async function logout() {
  try { await api.post('/api/auth/logout', {}); } catch { /* sessão pode já estar inválida */ }
  resetState();
  document.getElementById('messages').innerHTML = '';
  document.getElementById('conversation-list').innerHTML = '';
  showScreen('auth-screen');
}

export function initAuth() {
  console.log('[Auth] initAuth called');
  
  const loginForm = $('login-form');
  const registerForm = $('register-form');
  console.log('[Auth] login-form found:', !!loginForm);
  console.log('[Auth] register-form found:', !!registerForm);
  
  document.querySelectorAll('[data-auth-tab]').forEach((tab) => {
    tab.onclick = () => selectTab(tab.dataset.authTab);
  });
  
  if (loginForm) {
    loginForm.onsubmit = handleLogin;
    console.log('[Auth] login-form onsubmit attached');
  } else {
    console.error('[Auth] login-form NOT found in DOM!');
  }
  
  if (registerForm) {
    registerForm.onsubmit = handleRegister;
    console.log('[Auth] register-form onsubmit attached');
  } else {
    console.error('[Auth] register-form NOT found in DOM!');
  }
  
  const resetLink = document.querySelector('[data-open="reset"]');
  if (resetLink) resetLink.onclick = openResetModal;
  
  const logoutBtn = $('logout-btn');
  if (logoutBtn) logoutBtn.onclick = logout;
  
  const onboardingLogout = $('onboarding-logout');
  if (onboardingLogout) onboardingLogout.onclick = logout;

  const params = new URLSearchParams(location.search);
  if (params.get('verified') === '1') {
    setAuthMessage('E-mail confirmado. Você pode entrar agora.');
    selectTab('login');
  }
  const token = params.get('reset_token') || params.get('token');
  if (token && location.pathname.includes('reset-password')) {
    showResetPasswordForm(token);
  }
}

function showResetPasswordForm(token) {
  const root = document.getElementById('modal-root');
  const backdrop = document.createElement('div');
  backdrop.className = 'modal-backdrop';
  backdrop.innerHTML = `
    <div class="modal" role="dialog" aria-modal="true">
      <h3 class="display-title" style="font-size:20px">Nova senha</h3>
      <form id="new-password-form">
        <label for="new-password">Nova senha</label>
        <input id="new-password" type="password" minlength="8" required>
        <div class="form-actions"><button class="btn btn-primary" type="submit">Salvar senha</button></div>
      </form>
      <div class="auth-message" id="new-password-result"></div>
    </div>`;
  root.appendChild(backdrop);
  backdrop.querySelector('#new-password-form').onsubmit = async (event) => {
    event.preventDefault();
    try {
      await api.post('/api/auth/reset-password', { token, new_password: $('new-password').value });
      backdrop.querySelector('#new-password-result').textContent = 'Senha alterada. Você pode entrar agora.';
      setTimeout(() => backdrop.remove(), 1800);
    } catch (error) {
      backdrop.querySelector('#new-password-result').textContent = errorMessage(error);
    }
  };
}
