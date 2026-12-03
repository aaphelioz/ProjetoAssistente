# Plano de Implementação: Modo de Programação Avançado da Nina

## Estado Atual (Já Implementado)

✅ **Base sólida existente:**
- Chat com histórico persistido (MySQL)
- Sistema de ferramentas (web_search, save_memory, update_memory)
- Upload de arquivos com extração de texto (20k chars)
- Persona com competências de programação definidas
- Isolamento multi-usuário
- Testes de integração funcionando

## O que Implementar

### 1. Novas Ferramentas de Análise de Código

**Arquivos a criar/modificar:**
- `app/services/tools/code_tools.py` - Novas ferramentas
- `app/services/tools/registry.py` - Registrar novas ferramentas
- `app/services/tools/authorization.py` - Autorização para ferramentas de código

**Ferramentas novas:**
| Ferramenta | Descrição |
|------------|-----------|
| `read_file` | Lê arquivo do usuário (já uploadado) |
| `list_files` | Lista arquivos do usuário/projeto |
| `analyze_code` | Análise estática básica (sintaxe, imports, funções, classes) |
| `search_code` | Busca por padrões no código do usuário |

### 2. Serviço de Análise de Projetos

**Arquivo:** `app/services/code_analysis.py`

**Funcionalidades:**
- Parse de arquivos Python/JS/TS (AST)
- Extração de: imports, funções, classes, dependências
- Detecção de erros de sintaxe
- Mapeamento de estrutura de diretórios
- Identificação de frameworks/bibliotecas

### 3. Roteamento Inteligente de Modelos

**Arquivo:** `app/services/model_router.py`

**Lógica:**
- Detectar se a mensagem é sobre programação
- Selecionar modelo otimizado (ex: `openai/gpt-4o`, `anthropic/claude-3.5-sonnet`, `deepseek/deepseek-coder`)
- Fallback para modelo padrão se indisponível
- Configurável por usuário nas settings

### 4. Integração no Chat Service

**Modificações em:** `app/services/chat_service.py`
- Injetar contexto de código quando relevante
- Usar model_router para selecionar modelo
- Passar arquivos anexados como contexto de código

### 5. Frontend - Melhorias na Interface

**Modificações em:** `app/static/js/chat.js`, `app/static/index.html`
- Indicador visual de "modo programação"
- Melhor renderização de blocos de código (copy button já existe)
- Opção de anexar múltiplos arquivos como contexto de projeto

### 6. Testes Obrigatórios

**Arquivos:** `tests/test_programming.py`
- Identificação de erros de sintaxe
- Correção de bugs
- Geração de funções
- Análise de projetos multi-arquivo
- Explicação de algoritmos
- Preservação de funcionalidades durante correções

---

## Detalhamento Técnico

### 1. Novas Ferramentas (code_tools.py)

```python
# Ferramentas para o modelo usar
TOOL_DEFINITIONS_CODE = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Lê o conteúdo completo de um arquivo já uploadado pelo usuário",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_id": {"type": "integer", "description": "ID do arquivo uploadado"}
                },
                "required": ["file_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_user_files",
            "description": "Lista arquivos do usuário, opcionalmente filtrados por conversa",
            "parameters": {
                "type": "object",
                "properties": {
                    "conversation_id": {"type": "integer", "description": "Filtrar por conversa (opcional)"}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "analyze_code",
            "description": "Análise estática de código: extrai imports, funções, classes, detecta erros de sintaxe",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_id": {"type": "integer", "description": "ID do arquivo para analisar"},
                    "language": {"type": "string", "description": "Linguagem: python, javascript, typescript, etc."}
                },
                "required": ["file_id", "language"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_code",
            "description": "Busca padrões (regex/string) nos arquivos do usuário",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Padrão de busca"},
                    "language": {"type": "string", "description": "Filtrar por linguagem (opcional)"},
                    "conversation_id": {"type": "integer", "description": "Filtrar por conversa (opcional)"}
                },
                "required": ["pattern"]
            }
        }
    }
]
```

### 2. Serviço de Análise (code_analysis.py)

```python
# Usa AST nativo do Python para análise
# Para JS/TS: usa regex + heurísticas (ou futuramente tree-sitter via subprocesso)
# Retorna estrutura padronizada:
{
    "language": "python",
    "imports": ["os", "sys", "requests"],
    "functions": [{"name": "main", "line": 10, "args": [], "docstring": "..."}],
    "classes": [{"name": "User", "line": 20, "methods": [...], "bases": []}],
    "syntax_errors": [],
    "complexity": {"lines": 150, "functions": 5, "classes": 2}
}
```

### 3. Model Router (model_router.py)

```python
PROGRAMMING_MODELS = [
    "anthropic/claude-3.5-sonnet",
    "openai/gpt-4o",
    "deepseek/deepseek-coder",
    "google/gemini-2.0-flash-exp",
    "meta-llama/llama-3.1-405b-instruct",
]

def select_model_for_task(user: User, task_type: str, content: str) -> str:
    """Seleciona melhor modelo baseado no tipo de tarefa."""
    if task_type == "programming":
        # Verifica se usuário tem modelo preferido para código
        if user.user_settings and user.user_settings.code_model_id:
            return user.user_settings.code_model_id
        # Senão usa o primeiro disponível da lista
        return PROGRAMMING_MODELS[0]
    return user.user_settings.model_id if user.user_settings else settings.default_model_id
```

### 4. Integração no Chat

No `handle_chat`:
1. Detectar se mensagem é sobre código (keywords, arquivos anexados)
2. Se sim, usar `model_router.select_model_for_task()`
3. Adicionar ferramentas de código ao `TOOL_DEFINITIONS`
4. Injetar análise de arquivos anexados no system prompt

---

## Ordem de Implementação

### Fase 1: Fundação (Ferramentas + Análise)
1. ✅ Criar `code_tools.py` com ferramentas básicas
2. ✅ Atualizar `registry.py` 
3. ✅ Criar `code_analysis.py` (AST Python + regex JS/TS)
4. ✅ Testes unitários das ferramentas

### Fase 2: Roteamento de Modelos
1. ✅ Criar `model_router.py`
2. ✅ Adicionar campo `code_model_id` em `user_settings` (migration)
3. ✅ Integrar no `chat_service.py`

### Fase 3: Integração Completa
1. ✅ Modificar `chat_service.py` para usar novas ferramentas
2. ✅ Atualizar system prompt para incluir contexto de código
3. ✅ Frontend: melhorias visuais

### Fase 4: Testes
1. ✅ `tests/test_programming.py` com todos os casos obrigatórios
2. ✅ Rodar suite completa

---

## Migration Necessária

```sql
-- Adicionar à tabela user_settings
ALTER TABLE user_settings ADD COLUMN code_model_id VARCHAR(160) NULL;
```

---

## Segurança

- Todas as ferramentas validam `user_id` (isolamento total)
- Arquivos só podem ser lidos se pertencem ao usuário
- Análise estática roda no processo Python (sem execução de código)
- Futura execução de testes: apenas em container isolado (fora do escopo inicial)

---

## Estimativa

| Fase | Esforço |
|------|---------|
| Fase 1 | 2-3 horas |
| Fase 2 | 1-2 horas |
| Fase 3 | 1-2 horas |
| Fase 4 | 1-2 horas |
| **Total** | **5-9 horas** |

---

## Próximos Passos

1. Criar branch/arquivos de implementação
2. Implementar Fase 1 completa
3. Testar ferramentas isoladamente
4. Integrar Fase 2 e 3
5. Criar e rodar testes
6. Validar com smoke test