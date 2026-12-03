"""Ferramentas de análise de código para a Nina."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import BadRequest, NotFound, ServiceUnavailable
from app.models.file import StoredFile
from app.models.user import User
from app.services.file_service import _safe_path


# ============================================================
# Estruturas de dados para análise
# ============================================================

@dataclass
class CodeFunction:
    name: str
    line: int
    args: list[str]
    docstring: str | None
    is_async: bool = False
    is_method: bool = False
    class_name: str | None = None


@dataclass
class CodeClass:
    name: str
    line: int
    bases: list[str]
    methods: list[CodeFunction]
    docstring: str | None


@dataclass
class CodeAnalysisResult:
    language: str
    imports: list[str]
    functions: list[CodeFunction]
    classes: list[CodeClass]
    syntax_errors: list[str]
    complexity: dict[str, int]
    raw_text: str


# ============================================================
# Análise de Python (AST nativo)
# ============================================================

class PythonAnalyzer(ast.NodeVisitor):
    def __init__(self, source: str):
        self.source = source
        self.lines = source.splitlines()
        self.imports: list[str] = []
        self.functions: list[CodeFunction] = []
        self.classes: list[CodeClass] = []
        self.current_class: str | None = None

    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            self.imports.append(alias.name)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom):
        module = node.module or ""
        for alias in node.names:
            self.imports.append(f"{module}.{alias.name}" if module else alias.name)
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef):
        self._process_function(node, is_async=False)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        self._process_function(node, is_async=True)
        self.generic_visit(node)

    def _process_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef, is_async: bool):
        args = [arg.arg for arg in node.args.args]
        docstring = ast.get_docstring(node)
        func = CodeFunction(
            name=node.name,
            line=node.lineno,
            args=args,
            docstring=docstring,
            is_async=is_async,
            is_method=self.current_class is not None,
            class_name=self.current_class,
        )
        if self.current_class:
            # Adicionar à classe atual
            for cls in self.classes:
                if cls.name == self.current_class:
                    cls.methods.append(func)
                    break
        else:
            self.functions.append(func)

    def visit_ClassDef(self, node: ast.ClassDef):
        bases = []
        for base in node.bases:
            if isinstance(base, ast.Name):
                bases.append(base.id)
            elif isinstance(base, ast.Attribute):
                bases.append(base.attr)
        docstring = ast.get_docstring(node)
        cls = CodeClass(
            name=node.name,
            line=node.lineno,
            bases=bases,
            methods=[],
            docstring=docstring,
        )
        self.classes.append(cls)
        old_class = self.current_class
        self.current_class = node.name
        self.generic_visit(node)
        self.current_class = old_class


def analyze_python(source: str) -> CodeAnalysisResult:
    """Analisa código Python usando AST."""
    syntax_errors: list[str] = []
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        syntax_errors.append(f"Linha {e.lineno}: {e.msg}")
        # Tentar analisar mesmo com erro
        tree = ast.parse(source, mode="exec", type_comments=True) if False else ast.Module(body=[], type_ignores=[])
    
    analyzer = PythonAnalyzer(source)
    if not syntax_errors:
        analyzer.visit(tree)
    
    return CodeAnalysisResult(
        language="python",
        imports=analyzer.imports,
        functions=analyzer.functions,
        classes=analyzer.classes,
        syntax_errors=syntax_errors,
        complexity={
            "lines": len(source.splitlines()),
            "functions": len(analyzer.functions),
            "classes": len(analyzer.classes),
            "imports": len(analyzer.imports),
        },
        raw_text=source,
    )


# ============================================================
# Análise de JavaScript/TypeScript (regex + heurísticas)
# ============================================================

def analyze_javascript(source: str, language: str = "javascript") -> CodeAnalysisResult:
    """Análise básica de JS/TS via regex."""
    imports: list[str] = []
    functions: list[CodeFunction] = []
    classes: list[CodeClass] = []
    syntax_errors: list[str] = []
    
    lines = source.splitlines()
    
    # Imports (ES6 + CommonJS)
    import_patterns = [
        r'^import\s+.*\s+from\s+[\'"]([^\'"]+)[\'"]',  # import ... from 'x'
        r'^import\s+[\'"]([^\'"]+)[\'"]',               # import 'x'
        r'^const\s+\w+\s*=\s*require\([\'"]([^\'"]+)[\'"]\)',  # const x = require('x')
        r'^import\s+(\w+)',  # import requests
    ]
    
    for i, line in enumerate(lines):
        stripped = line.strip()
        for pattern in import_patterns:
            match = re.search(pattern, stripped)
            if match:
                imports.append(match.group(1))
    
    # Funções
    func_patterns = [
        r'^(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)',  # function name(args)
        r'^(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?\(([^)]*)\)\s*=>',  # const name = (args) =>
        r'^(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?function\s*\(([^)]*)\)',  # const name = function(args)
    ]
    
    for i, line in enumerate(lines):
        stripped = line.strip()
        for pattern in func_patterns:
            match = re.search(pattern, stripped)
            if match:
                name = match.group(1)
                args_str = match.group(2).strip() if match.group(2) else ""
                args = [a.strip() for a in args_str.split(",") if a.strip()] if args_str else []
                functions.append(CodeFunction(
                    name=name,
                    line=i + 1,
                    args=args,
                    docstring=None,
                    is_async="async" in stripped,
                ))
    
    # Classes - detectar classes e seus métodos
    class_pattern = r'^class\s+(\w+)(?:\s+extends\s+(\w+))?'
    current_class_idx = -1
    
    for i, line in enumerate(lines):
        stripped = line.strip()
        match = re.search(class_pattern, stripped)
        if match:
            name = match.group(1)
            base = match.group(2) if match.group(2) else None
            classes.append(CodeClass(
                name=name,
                line=i + 1,
                bases=[base] if base else [],
                methods=[],
                docstring=None,
            ))
            current_class_idx = len(classes) - 1
        elif current_class_idx >= 0:
            # Tentar detectar métodos dentro da classe
            method_match = re.search(r'(?:async\s+)?(\w+)\s*\(([^)]*)\)\s*\{', stripped)
            if method_match and not stripped.startswith("//") and not stripped.startswith("/*"):
                method_name = method_match.group(1)
                args_str = method_match.group(2).strip() if method_match.group(2) else ""
                args = [a.strip() for a in args_str.split(",") if a.strip()] if args_str else []
                classes[current_class_idx].methods.append(CodeFunction(
                    name=method_name,
                    line=i + 1,
                    args=args,
                    docstring=None,
                    is_async="async" in stripped,
                    is_method=True,
                    class_name=classes[current_class_idx].name,
                ))
            # Fechar classe se encontrar apenas '}' 
            if stripped == "}" or stripped.startswith("} "):
                current_class_idx = -1
    
    return CodeAnalysisResult(
        language=language,
        imports=list(dict.fromkeys(imports)),  # deduplicar mantendo ordem
        functions=functions,
        classes=classes,
        syntax_errors=syntax_errors,
        complexity={
            "lines": len(lines),
            "functions": len(functions),
            "classes": len(classes),
            "imports": len(imports),
        },
        raw_text=source,
    )


# ============================================================
# Dispatcher de análise
# ============================================================

def analyze_code(source: str, language: str) -> CodeAnalysisResult:
    """Analisa código baseado na linguagem."""
    language = language.lower()
    if language in ("python", "py"):
        return analyze_python(source)
    elif language in ("javascript", "js", "typescript", "ts", "jsx", "tsx"):
        return analyze_javascript(source, language)
    else:
        # Análise genérica para outras linguagens
        return CodeAnalysisResult(
            language=language,
            imports=[],
            functions=[],
            classes=[],
            syntax_errors=[f"Análise detalhada não disponível para {language}"],
            complexity={"lines": len(source.splitlines())},
            raw_text=source,
        )


# ============================================================
# Ferramentas para o modelo usar
# ============================================================

async def tool_read_file(
    db: Session,
    user: User,
    file_id: int,
) -> dict[str, Any]:
    """Lê o conteúdo completo de um arquivo do usuário."""
    file = db.execute(
        select(StoredFile).where(StoredFile.id == file_id, StoredFile.user_id == user.id)
    ).scalar_one_or_none()
    
    if file is None:
        raise NotFound("Arquivo não encontrado ou não pertence a esta conta")
    
    path = _safe_path(file)
    if not path.exists():
        raise NotFound("Arquivo físico não encontrado no servidor")
    
    try:
        content = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise BadRequest("Arquivo não é texto legível (binário)")
    
    return {
        "file_id": file.id,
        "original_name": file.original_name,
        "mime_type": file.mime_type,
        "size_bytes": file.size_bytes,
        "content": content,
    }


async def tool_list_files(
    db: Session,
    user: User,
    conversation_id: int | None = None,
) -> dict[str, Any]:
    """Lista arquivos do usuário."""
    query = select(StoredFile).where(StoredFile.user_id == user.id)
    if conversation_id is not None:
        query = query.where(StoredFile.conversation_id == conversation_id)
    query = query.order_by(StoredFile.created_at.desc()).limit(100)
    
    files = db.execute(query).scalars().all()
    
    return {
        "files": [
            {
                "id": f.id,
                "original_name": f.original_name,
                "mime_type": f.mime_type,
                "size_bytes": f.size_bytes,
                "conversation_id": f.conversation_id,
                "created_at": f.created_at.isoformat() if f.created_at else None,
                "has_text_excerpt": f.text_excerpt is not None,
            }
            for f in files
        ]
    }


async def tool_analyze_code(
    db: Session,
    user: User,
    file_id: int,
    language: str,
) -> dict[str, Any]:
    """Analisa código de um arquivo."""
    file = db.execute(
        select(StoredFile).where(StoredFile.id == file_id, StoredFile.user_id == user.id)
    ).scalar_one_or_none()
    
    if file is None:
        raise NotFound("Arquivo não encontrado ou não pertence a esta conta")
    
    path = _safe_path(file)
    if not path.exists():
        raise NotFound("Arquivo físico não encontrado no servidor")
    
    try:
        content = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise BadRequest("Arquivo não é texto legível")
    
    result = analyze_code(content, language)
    
    return {
        "file_id": file.id,
        "original_name": file.original_name,
        "language": result.language,
        "imports": result.imports,
        "functions": [
            {
                "name": f.name,
                "line": f.line,
                "args": f.args,
                "docstring": f.docstring,
                "is_async": f.is_async,
                "is_method": f.is_method,
                "class_name": f.class_name,
            }
            for f in result.functions
        ],
        "classes": [
            {
                "name": c.name,
                "line": c.line,
                "bases": c.bases,
                "methods": [
                    {
                        "name": m.name,
                        "line": m.line,
                        "args": m.args,
                        "docstring": m.docstring,
                        "is_async": m.is_async,
                    }
                    for m in c.methods
                ],
                "docstring": c.docstring,
            }
            for c in result.classes
        ],
        "syntax_errors": result.syntax_errors,
        "complexity": result.complexity,
    }


async def tool_search_code(
    db: Session,
    user: User,
    pattern: str,
    language: str | None = None,
    conversation_id: int | None = None,
) -> dict[str, Any]:
    """Busca padrão nos arquivos do usuário."""
    query = select(StoredFile).where(StoredFile.user_id == user.id)
    if conversation_id is not None:
        query = query.where(StoredFile.conversation_id == conversation_id)
    
    files = db.execute(query).scalars().all()
    
    # Filtrar por linguagem se especificado
    if language:
        lang_extensions = {
            "python": [".py"],
            "javascript": [".js", ".jsx"],
            "typescript": [".ts", ".tsx"],
        }
        exts = lang_extensions.get(language.lower(), [])
        if exts:
            files = [f for f in files if Path(f.original_name).suffix.lower() in exts]
    
    results = []
    regex = re.compile(pattern)
    
    for file in files:
        if not file.text_excerpt:
            continue
        matches = []
        for i, line in enumerate(file.text_excerpt.splitlines()):
            if regex.search(line):
                matches.append({"line": i + 1, "content": line.strip()})
        if matches:
            results.append({
                "file_id": file.id,
                "original_name": file.original_name,
                "matches": matches[:20],  # limitar
            })
    
    return {
        "pattern": pattern,
        "language_filter": language,
        "results": results,
        "total_files_searched": len(files),
        "files_with_matches": len(results),
    }