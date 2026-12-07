<<<<<<< HEAD
# ProjetoNina — Assistente de IA Web Multi-usuário

Plataforma conversacional completa com **FastAPI + MySQL + OpenRouter** e interface em **HTML/CSS/JavaScript puro**. Cada conta possui nome próprio para a IA, histórico, memórias, arquivos, preferências e sessões **completamente isolados**.

> **Importante:** não existe SQLite em nenhum caminho do projeto — nem fallback, nem testes, nem desenvolvimento. Toda persistência é MySQL através de SQLAlchemy + Alembic.

---

## 1. Arquitetura

```
app/
├── main.py                  # app FastAPI, middlewares, handlers, SPA
├── core/
│   ├── config.py            # variáveis de ambiente (Pydantic Settings)
│   ├── security.py          # Argon2id, tokens opacos, SHA-256, CSRF
│   ├── errors.py            # erros de domínio + handlers JSON
│   ├── rate_limit.py        # limitador de tentativas de login
│   └── email.py             # SMTP (produção) / caixa de dev
├── db/
│   ├── base.py              # Base declarativa + convenções de FK/índice
│   └── session.py           # engine MySQL, SessionLocal, get_db
├── models/                  # users, settings, ai_configurations, sessions,
│                            # conversations, messages, memories, files,
│                            # message_attachments, usage_logs, email_tokens
├── schemas/                 # validação Pydantic de entrada/saída
├── api/
│   ├── deps.py              # autenticação, onboarding e CSRF
│   └── routes/              # auth, onboarding, conversations, messages,
│                            # memories, settings, files, health
├── services/
│   ├── auth_service.py      # cadastro, login, sessões, recuperação
│   ├── user_service.py      # onboarding e perfil
│   ├── conversation_service.py
│   ├── chat_service.py      # orquestração: histórico + IA + ferramentas
│   ├── memory_service.py    # deduplicação e recuperação por relevância
│   ├── memory_extractor.py  # extração de memórias durante o chat
│   ├── persona.py           # personalidade central e fixa
│   ├── openrouter_client.py # cliente HTTP da API externa
│   ├── file_service.py
│   ├── settings_service.py
│   └── tools/               # web_search, registry, authorization
└── static/                  # SPA (index.html, css/, js/, assets/)
migrations/versions/0001_initial_schema.py
tests/                       # integração real contra MySQL de teste
scripts/smoke_test.py        # verificação contra servidor em execução
```

### Modelo de dados (MySQL)

| Tabela | Finalidade |
|---|---|
| `users` | e-mail único, hash Argon2id, verificação, perfil |
| `user_settings` | modelo, temperatura, tema, idioma, pesquisa, memória automática, contexto pessoal |
| `ai_configurations` | **nome escolhido pelo usuário**, status do onboarding, versão da persona |
| `sessions` | token em hash SHA-256, expiração, revogação, IP/User-Agent |
| `email_tokens` | verificação e recuperação (hash, expiração, consumo) |
| `conversations` | conversas por usuário, exclusão lógica |
| `messages` | mensagens com papel, modelo, tokens e metadados (fontes/ferramentas) |
| `message_attachments` | vínculo many-to-many entre mensagens e arquivos |
| `memories` | memórias de longo prazo com categoria, importância e reforço |
| `files` | arquivos com dono, hash, mime e trecho textual |
| `usage_logs` | histórico de utilização por modelo (inclui extração de memória) |

Todas as tabelas de conteúdo têm `user_id` com `FOREIGN KEY ... ON DELETE CASCADE`, índices e verificações de propriedade no backend. O ID do usuário **nunca** vem do navegador: ele é obtido da sessão validada no cookie.

---

## 2. Pré-requisitos

- Python 3.11+ (testado em 3.15)
- MySQL 8.0+ (testado em 8.4)
- Conta no [OpenRouter](https://openrouter.ai/) com chave de API
- Opcional: servidor SMTP para e-mails reais

---

## 3. Instalação

### 3.1 Ambiente Python

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 3.2 MySQL

Crie dois databases e um usuário dedicado:

```sql
CREATE DATABASE projeto_nina CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE projeto_nina_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'nina'@'%' IDENTIFIED BY 'senha-forte-aqui';
GRANT ALL PRIVILEGES ON projeto_nina.* TO 'nina'@'%';
GRANT ALL PRIVILEGES ON projeto_nina_test.* TO 'nina'@'%';
FLUSH PRIVILEGES;
```

### 3.3 Variáveis de ambiente

```powershell
Copy-Item .env.example .env
```

Edite `.env` no mínimo:

```dotenv
SECRET_KEY=uma-chave-aleatoria-de-32-mais-caracteres
DB_PASSWORD=senha-forte-aqui
OPENROUTER_API_KEY=sk-or-v1-...
```

**Nunca** versionar `.env` e nunca enviar a chave do OpenRouter para o navegador.

#### OpenRouter

A chave fica apenas no backend (`OPENROUTER_API_KEY`). O modelo padrão de contas novas é `DEFAULT_MODEL_ID`; cada usuário pode trocar em **Configurações → Modelo**. A listagem dinâmica vem de `GET https://openrouter.ai/api/v1/models`; se a consulta falhar, a interface mostra uma lista local de referência e sinaliza a origem.

#### E-mail

- **Produção:** configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`. A aplicação **exige** SMTP em produção.
- **Desenvolvimento:** sem SMTP, os links aparecem na resposta da API e são gravados em `dev-mailbox.log`. Isso permite testar cadastro e recuperação sem servidor de e-mail.

#### Pesquisa externa

`SEARCH_PROVIDER` aceita `duckduckgo` (padrão, sem chave), `brave` (`BRAVE_API_KEY`) ou `tavily` (`TAVILY_API_KEY`). A pesquisa é executada de verdade; se falhar, a IA recebe o erro e informa ao usuário — **nunca** são inventados resultados.

### 3.4 Migrations

```powershell
python -m alembic upgrade head
```

Para o database de testes:

```powershell
$env:DATABASE_URL='mysql+pymysql://nina:senha@127.0.0.1:3306/projeto_nina_test?charset=utf8mb4'
python -m alembic upgrade head
Remove-Item Env:\DATABASE_URL
```

### 3.5 Servidor

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Acesse `http://127.0.0.1:8000`. Documentação interativa (modo debug): `/api/docs`.

Em produção, use HTTPS via reverse proxy (nginx/Caddy) e configure:

```dotenv
ENVIRONMENT=production
SECURE_COOKIES=true
DEBUG=false
```

---

## 4. Fluxo de utilização

1. Cadastro → e-mail de verificação (link real via SMTP ou link dev).
2. Login → sessão opaca no cookie `HttpOnly` + token CSRF.
3. Se for o primeiro acesso: tela de configuração inicial com **campo livre, sem nome padrão**.
4. Nome salvo em `ai_configurations` vinculado apenas àquela conta.
5. Chat com modelo escolhido, histórico do MySQL e memórias relevantes recuperadas por contexto.
6. Logout/entrada em outro dispositivo: dados preservados; sessões podem ser revogadas individualmente em Configurações.

**Personalidade:** `app/services/persona.py` contém instruções fixas e compartilhadas. O nome escolhido entra apenas como identidade local; trocar de modelo ou de nome não altera os traços de personalidade.

**Autonomia:** a IA não executa ações externas por conta própria. `web_search` só roda se o usuário marcar “Pesquisar” ou pedir explicitamente; o backend impõe essa checagem mesmo que o modelo tente chamar a ferramenta. Extração de memória é uma etapa interna do chat, controlada por `auto_save_memories`, e nunca roda em segundo plano fora de uma mensagem.

---

## 5. Segurança

- Senhas com **Argon2id** (`argon2-cffi`), nunca em texto puro.
- Tokens de sessão e de e-mail armazenados apenas como **SHA-256**.
- **CSRF double-submit** em todas as requisições que alteram estado.
- Rate limit de login por IP e por conta; mensagens de erro genéricas.
- SQL parametrizado via SQLAlchemy — nenhuma concatenação de SQL com entrada do usuário.
- Propriedade validada em toda consulta/alteração (`WHERE id = ? AND user_id = ?`).
- Uploads com limite de tamanho, extensões bloqueadas e caminho confinado ao diretório do usuário.
- Chaves e credenciais somente no `.env`; `X-Frame-Options`, `X-Content-Type-Options` e `Referrer-Policy` aplicados.
- `SECURE_COOKIES` obrigatório em produção (HTTPS).

---

## 6. Testes

```powershell
python -m pytest -q
python scripts/smoke_test.py
```

Os testes usam `projeto_nina_test` (MySQL) e cobrem: cadastro/verificação/login/logout, bloqueio de chat antes do onboarding, troca de nome, **isolamento entre duas contas**, CSRF, persistência e recuperação de histórico, autorização de pesquisa, ausência de persistência quando o provedor falha, CRUD de memórias e deduplicação, upload/download com dono, gerenciamento de sessões e validação de senha.

> Sem `OPENROUTER_API_KEY`, o endpoint `/api/chat` responde `503` com mensagem explicativa. A integração está implementada; basta preencher a chave no `.env` e reiniciar para respostas reais. Os testes de chat usam mocks **apenas para verificar contrato e regras de autorização** — a aplicação em execução não simula respostas.

---

## 7. Solução de problemas

| Sintoma | Causa provável | Ação |
|---|---|---|
| `OPENROUTER_API_KEY não configurada` | `.env` sem chave | Preencher chave e reiniciar servidor |
| `Acesso negado` em POST | CSRF ausente | Recarregar página para o middleware emitir o cookie |
| `Confirme seu e-mail` | Usuário não verificado | Usar link do cadastro, `dev-mailbox.log` ou SMTP |
| `onboarding_required` | Nome da IA não escolhido | Completar a tela inicial |
| Erro de conexão MySQL | Serviço parado ou senha errada | Verificar `DB_*` e `mysql -u nina -p` |
| Modelos “de referência” | API do OpenRouter indisponível | Tentar novamente; a seleção continua funcional |
=======
# ProjetoAssistente
>>>>>>> c9543f3aaaac37522a166c57dfffada45ee3c39b
