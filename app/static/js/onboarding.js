// Primeiro acesso: o usuário escolhe livremente o nome da assistente.
import { api } from './api.js';
import { setUser } from './state.js';
import { errorMessage, setBusy, showScreen, toast } from './ui.js';

export function ensureOnboarding() {
  const form = document.getElementById('onboarding-form');
  if (!form || form.dataset.bound === '1') return;
  form.dataset.bound = '1';
  form.onsubmit = async (event) => {
    event.preventDefault();
    const button = form.querySelector('button[type=submit]');
    setBusy(button, true, 'Salvando...');
    try {
      const payload = {
        assistant_name: document.getElementById('assistant-name').value.trim(),
      };
      const context = document.getElementById('personal-context').value.trim();
      if (context) payload.personal_context = context;
      const data = await api.post('/api/onboarding/complete', payload);
      setUser(data.user);
      showScreen('main-screen');
      const { enterApplication } = await import('./app.js');
      await enterApplication();
      toast(`${payload.assistant_name} está pronta. Bem-vindo.`, 'success');
    } catch (error) {
      toast(errorMessage(error), 'error');
    } finally {
      setBusy(button, false, 'Salvar e entrar');
    }
  };
}
