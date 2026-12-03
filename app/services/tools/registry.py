"""Definições de ferramentas no formato aceito pela API do OpenRouter."""

from __future__ import annotations

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": (
                "Consulta a internet e retorna títulos, URLs e trechos de fontes reais. "
                "Use somente quando o usuário pediu ou autorizou explicitamente nesta mensagem. "
                "Se não houver autorização, pergunte antes de usar."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Consulta objetiva em português ou no idioma da pergunta.",
                    }
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_memory",
            "description": (
                "Salva um fato duradouro e relevante sobre o usuário (preferências, contexto "
                "de estudos ou trabalho, projetos). Não use para segredos ou dados sensíveis."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Título curto e identificável."},
                    "content": {"type": "string", "description": "Informação a lembrar."},
                    "category": {
                        "type": "string",
                        "description": "Categoria: geral, trabalho, estudos, preferencias, projeto.",
                    },
                    "importance": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 10,
                        "description": "Relevância de 1 a 10.",
                    },
                },
                "required": ["title", "content", "category", "importance"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_memory",
            "description": (
                "Atualiza uma memória existente do usuário quando a informação mudou. "
                "Requer o ID da memória e os campos a alterar."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "memory_id": {"type": "integer", "description": "ID da memória."},
                    "content": {"type": "string", "description": "Novo conteúdo."},
                    "importance": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 10,
                    },
                },
                "required": ["memory_id", "content", "importance"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": (
                "Lê o conteúdo completo de um arquivo já uploadado pelo usuário. "
                "Útil para analisar código, configurar projetos ou revisar arquivos."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "file_id": {"type": "integer", "description": "ID do arquivo uploadado"}
                },
                "required": ["file_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_user_files",
            "description": (
                "Lista arquivos do usuário, opcionalmente filtrados por conversa. "
                "Útil para entender a estrutura do projeto."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "conversation_id": {"type": "integer", "description": "Filtrar por conversa (opcional)"}
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "analyze_code",
            "description": (
                "Análise estática de código: extrai imports, funções, classes, detecta erros de sintaxe. "
                "Suporta Python (AST completo), JavaScript e TypeScript (heurísticas)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "file_id": {"type": "integer", "description": "ID do arquivo para analisar"},
                    "language": {"type": "string", "description": "Linguagem: python, javascript, typescript, etc."}
                },
                "required": ["file_id", "language"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_code",
            "description": (
                "Busca padrões (regex/string) nos arquivos do usuário. "
                "Útil para encontrar funções, variáveis, imports ou trechos específicos."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Padrão de busca (regex)"},
                    "language": {"type": "string", "description": "Filtrar por linguagem (opcional)"},
                    "conversation_id": {"type": "integer", "description": "Filtrar por conversa (opcional)"}
                },
                "required": ["pattern"],
                "additionalProperties": False,
            },
        },
    },
]


TOOL_NAMES = {tool["function"]["name"] for tool in TOOL_DEFINITIONS}
