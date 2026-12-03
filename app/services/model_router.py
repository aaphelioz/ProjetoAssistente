"""Roteamento inteligente de modelos para diferentes tipos de tarefa."""

from __future__ import annotations

import re
from typing import Any

from app.core.config import settings
from app.models.user import User


# Modelos otimizados para programação (ordem de preferência)
PROGRAMMING_MODELS = [
    "anthropic/claude-3.5-sonnet",
    "openai/gpt-4o",
    "deepseek/deepseek-coder",
    "google/gemini-2.0-flash-exp",
    "meta-llama/llama-3.1-405b-instruct",
    "openai/gpt-4o-mini",
]

# Modelos para tarefas gerais
GENERAL_MODELS = [
    "openai/gpt-4o-mini",
    "google/gemini-1.5-flash",
    "meta-llama/llama-3.1-8b-instruct",
]

# Palavras-chave que indicam tarefa de programação
PROGRAMMING_KEYWORDS = [
    # Ações
    "código", "code", "program", "script", "função", "function", "método", "method",
    "classe", "class", "variável", "variable", "import", "biblioteca", "library",
    "framework", "api", "endpoint", "banco de dados", "database", "sql", "query",
    "debug", "erro", "error", "bug", "corrigir", "fix", "refatorar", "refactor",
    "otimizar", "optimize", "teste", "test", "unit test", "integração",
    "deploy", "docker", "kubernetes", "ci/cd", "pipeline",
    # Linguagens
    "python", "javascript", "typescript", "java", "c++", "cpp", "c#", "csharp",
    "go", "rust", "php", "ruby", "swift", "kotlin", "scala", " r ", "matlab",
    # Web
    "html", "css", "react", "vue", "angular", "nextjs", "nuxt", "svelte",
    "node", "express", "fastapi", "django", "flask", "spring", "laravel",
    # Conceitos
    "algoritmo", "algorithm", "estrutura de dados", "data structure",
    "complexidade", "big o", "design pattern", "padrão de projeto",
    "arquitetura", "architecture", "microserviços", "microservices",
    "async", "await", "promise", "callback", "thread", "processo",
    # Ferramentas
    "git", "github", "gitlab", "vscode", "ide", "lint", "formatter",
    "webpack", "vite", "babel", "eslint", "prettier", "pytest", "jest",
]

# Palavras que NÃO indicam programação (para evitar falsos positivos)
NON_PROGRAMMING_KEYWORDS = [
    "capital", "país", "países", "cidade", "cidades", "país da",
    "tempo", "clima", "temperatura", "previsão",
    "piada", "história", "conto", "fábula",
    "receita", "cozinhar", "ingrediente",
    "filme", "série", "ator", "diretor",
    "música", "banda", "cantor", "álbum",
    "esporte", "time", "jogo", "campeonato",
    "notícia", "política", "eleição", "governo",
    "saúde", "doença", "remédio", "hospital",
    "finança", "bolsa", "ação", "investimento",
]


def is_programming_task(content: str, attached_files: list[dict[str, Any]] | None = None) -> bool:
    """Detecta se a mensagem é sobre programação."""
    content_lower = content.lower()
    
    # Verificar palavras que NÃO indicam programação (evitar falsos positivos)
    for keyword in NON_PROGRAMMING_KEYWORDS:
        if keyword in content_lower:
            return False
    
    # Verificar palavras-chave de programação
    for keyword in PROGRAMMING_KEYWORDS:
        if keyword in content_lower:
            return True
    
    # Verificar anexos de código
    if attached_files:
        code_extensions = {
            ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".cpp", ".cc", ".cxx",
            ".c", ".h", ".hpp", ".cs", ".go", ".rs", ".php", ".rb", ".swift",
            ".kt", ".scala", ".r", ".m", ".sql", ".html", ".css", ".scss",
            ".json", ".xml", ".yaml", ".yml", ".toml", ".ini", ".cfg",
            ".sh", ".bash", ".zsh", ".ps1", ".bat", ".cmd",
            ".dockerfile", ".dockerignore", ".gitignore", ".env",
        }
        for file in attached_files:
            name = file.get("original_name", "").lower()
            if any(name.endswith(ext) for ext in code_extensions):
                return True
    
    # Padrões de código na mensagem
    code_patterns = [
        r"```\w*\n",  # blocos markdown
        r"def\s+\w+\s*\(",  # funções python
        r"function\s+\w+\s*\(",  # funções js
        r"class\s+\w+",  # classes
        r"import\s+\w+",  # imports
        r"from\s+\w+\s+import",  # from imports
        r"const\s+\w+\s*=",  # const js
        r"let\s+\w+\s*=",  # let js
        r"var\s+\w+\s*=",  # var js
        r"public\s+(?:class|interface|void|static)",  # java
        r"#include\s*<",  # c/c++
        r"using\s+\w+;",  # c#
    ]
    
    for pattern in code_patterns:
        if re.search(pattern, content, re.IGNORECASE):
            return True
    
    return False


def select_model_for_task(
    user: User,
    task_type: str,
    content: str = "",
    attached_files: list[dict[str, Any]] | None = None,
) -> str:
    """
    Seleciona o melhor modelo baseado no tipo de tarefa.
    
    Args:
        user: Usuário autenticado
        task_type: "programming" | "general" | "auto"
        content: Conteúdo da mensagem para detecção automática
        attached_files: Arquivos anexados
    
    Returns:
        ID do modelo a ser usado
    """
    # Se task_type é explícito, usar
    if task_type == "programming":
        return _get_preferred_model(user, PROGRAMMING_MODELS)
    elif task_type == "general":
        return _get_preferred_model(user, GENERAL_MODELS)
    
    # Auto-detectar
    if is_programming_task(content, attached_files):
        return _get_preferred_model(user, PROGRAMMING_MODELS)
    
    return _get_preferred_model(user, GENERAL_MODELS)


def _get_preferred_model(user: User, model_list: list[str]) -> str:
    """Retorna o modelo preferido do usuário ou o primeiro da lista."""
    # 1. Modelo específico para código configurado pelo usuário
    if model_list is PROGRAMMING_MODELS:
        if user.user_settings and getattr(user.user_settings, "code_model_id", None):
            return user.user_settings.code_model_id
    else:
        if user.user_settings and user.user_settings.model_id:
            return user.user_settings.model_id
    
    # 2. Modelo padrão do usuário
    if user.user_settings and user.user_settings.model_id:
        # Se o modelo do usuário está na lista preferida, usar ele
        if user.user_settings.model_id in model_list:
            return user.user_settings.model_id
    
    # 3. Primeiro da lista (fallback)
    return model_list[0]


def get_available_models_for_task(task_type: str) -> list[str]:
    """Retorna lista de modelos recomendados para um tipo de tarefa."""
    if task_type == "programming":
        return PROGRAMMING_MODELS
    return GENERAL_MODELS


def format_model_list_for_prompt(models: list[str]) -> str:
    """Formata lista de modelos para exibição no prompt."""
    return ", ".join(models)