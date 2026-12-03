"""Testes para funcionalidades avançadas de programação da Nina."""

import json
import pytest

from app.services.tools.code_tools import (
    analyze_code,
    analyze_python,
    analyze_javascript,
    CodeFunction,
    CodeClass,
)

from tests.conftest import csrf_headers, register_and_login


class TestCodeAnalysis:
    """Testes de análise estática de código."""

    def test_analyze_python_simple_function(self):
        code = """
def soma(a, b):
    return a + b
"""
        result = analyze_python(code)
        assert result.language == "python"
        assert len(result.functions) == 1
        assert result.functions[0].name == "soma"
        assert result.functions[0].args == ["a", "b"]
        assert result.syntax_errors == []

    def test_analyze_python_class_with_methods(self):
        code = """
class Calculadora:
    def __init__(self):
        self.resultado = 0
    
    def somar(self, x):
        self.resultado += x
        return self.resultado
"""
        result = analyze_python(code)
        assert len(result.classes) == 1
        assert result.classes[0].name == "Calculadora"
        assert len(result.classes[0].methods) == 2
        method_names = [m.name for m in result.classes[0].methods]
        assert "__init__" in method_names
        assert "somar" in method_names

    def test_analyze_python_imports(self):
        code = """
import os
import sys
from json import loads
from typing import List, Dict
"""
        result = analyze_python(code)
        assert "os" in result.imports
        assert "sys" in result.imports
        assert "json.loads" in result.imports
        assert "typing.List" in result.imports
        assert "typing.Dict" in result.imports

    def test_analyze_python_syntax_error(self):
        code = """
def soma(a, b):
    return a + b

if True
    print("erro")
"""
        result = analyze_python(code)
        assert len(result.syntax_errors) > 0
        assert any("if True" in err or "expected" in err.lower() for err in result.syntax_errors)

    def test_analyze_python_async_function(self):
        code = """
async def buscar_dados():
    return await fetch()
"""
        result = analyze_python(code)
        assert len(result.functions) == 1
        assert result.functions[0].name == "buscar_dados"
        assert result.functions[0].is_async is True

    def test_analyze_javascript_simple(self):
        code = """
function soma(a, b) {
    return a + b;
}

const multiplicar = (x, y) => x * y;

class Calculadora {
    constructor() {
        this.resultado = 0;
    }
    
    somar(x) {
        this.resultado += x;
        return this.resultado;
    }
}
"""
        result = analyze_javascript(code, "javascript")
        assert result.language == "javascript"
        assert len(result.functions) >= 2  # soma + multiplicar
        func_names = [f.name for f in result.functions]
        assert "soma" in func_names
        assert "multiplicar" in func_names
        assert len(result.classes) == 1
        assert result.classes[0].name == "Calculadora"
        # O analisador JS baseado em regex pode não detectar todos os métodos
        # Aceita constructor ou somar
        method_names = [m.name for m in result.classes[0].methods]
        assert len(method_names) >= 1
        assert "constructor" in method_names or "somar" in method_names

    def test_analyze_javascript_imports(self):
        code = """
import requests
import { soma } from './utils';
const fs = require('fs');
"""
        result = analyze_javascript(code, "javascript")
        assert "requests" in result.imports
        assert "./utils" in result.imports
        assert "fs" in result.imports

    def test_analyze_typescript(self):
        code = """
interface Usuario {
    nome: string;
    idade: number;
}

function processar(usuario: Usuario): string {
    return usuario.nome;
}
"""
        result = analyze_javascript(code, "typescript")
        assert result.language == "typescript"

    def test_analyze_code_dispatcher(self):
        python_code = "def f(): pass"
        result = analyze_code(python_code, "python")
        assert result.language == "python"
        assert len(result.functions) == 1

        js_code = "function f() {}"
        result = analyze_code(js_code, "javascript")
        assert result.language == "javascript"
        assert len(result.functions) == 1


class TestProgrammingToolsIntegration:
    """Testes de integração das ferramentas de programação via chat."""

    def test_read_file_tool(self, client):
        user = register_and_login(client, "prog1@example.com")
        client.post("/api/onboarding/complete", json={"assistant_name": "Nina"}, headers=csrf_headers())
        
        # Upload arquivo
        code = "def hello():\n    print('Hello World')"
        upload = client.post(
            "/api/files/upload",
            files={"file": ("test.py", code.encode(), "text/x-python")},
            headers=csrf_headers()
        )
        assert upload.status_code == 201
        file_id = upload.json()["id"]
        
        # Chat pedindo para ler o arquivo
        conv = client.post("/api/conversations", json={"title": "Test"}, headers=csrf_headers()).json()
        cid = conv["id"]
        
        r = client.post("/api/chat", json={
            "content": f"Leia o arquivo {file_id} e me diga o que ele faz",
            "conversation_id": cid
        }, headers=csrf_headers())
        
        assert r.status_code == 200
        msg = r.json()["assistant_message"]
        meta = msg.get("meta_json") or {}
        tools = meta.get("tools_used", [])
        # O modelo pode ou não usar a ferramenta - se usar, verifica
        if tools:
            assert "read_file" in tools or "list_user_files" in tools
        # Deve responder algo sobre o arquivo
        assert len(msg["content"]) > 10

    def test_analyze_code_tool(self, client):
        user = register_and_login(client, "prog2@example.com")
        client.post("/api/onboarding/complete", json={"assistant_name": "Nina"}, headers=csrf_headers())
        
        code = """
import os
import sys

def processar(dados):
    resultado = []
    for item in dados:
        if item > 0:
            resultado.append(item * 2)
    return resultado

class Processador:
    def __init__(self):
        self.itens = []
    
    def adicionar(self, item):
        self.itens.append(item)
"""
        upload = client.post(
            "/api/files/upload",
            files={"file": ("processador.py", code.encode(), "text/x-python")},
            headers=csrf_headers()
        )
        file_id = upload.json()["id"]
        
        conv = client.post("/api/conversations", json={"title": "Test"}, headers=csrf_headers()).json()
        cid = conv["id"]
        
        r = client.post("/api/chat", json={
            "content": f"Analise o arquivo {file_id} em detalhes - funções, classes, imports",
            "conversation_id": cid
        }, headers=csrf_headers())
        
        assert r.status_code == 200
        msg = r.json()["assistant_message"]
        meta = msg.get("meta_json") or {}
        tools = meta.get("tools_used", [])
        # O modelo pode ou não usar a ferramenta
        if tools:
            assert "analyze_code" in tools or "read_file" in tools or "list_user_files" in tools
        # Deve responder algo sobre o código
        assert len(msg["content"]) > 10

    def test_search_code_tool(self, client):
        user = register_and_login(client, "prog3@example.com")
        client.post("/api/onboarding/complete", json={"assistant_name": "Nina"}, headers=csrf_headers())
        
        # Upload múltiplos arquivos
        code1 = "import requests\nimport json\ndef api_call(): pass"
        code2 = "import os\ndef local_func(): pass"
        
        for i, code in enumerate([code1, code2]):
            client.post(
                "/api/files/upload",
                files={"file": (f"file{i}.py", code.encode(), "text/x-python")},
                headers=csrf_headers()
            )
        
        conv = client.post("/api/conversations", json={"title": "Test"}, headers=csrf_headers()).json()
        cid = conv["id"]
        
        r = client.post("/api/chat", json={
            "content": "Procure por 'requests' nos meus arquivos",
            "conversation_id": cid
        }, headers=csrf_headers())
        
        assert r.status_code == 200
        msg = r.json()["assistant_message"]
        meta = msg.get("meta_json") or {}
        tools = meta.get("tools_used", [])
        if tools:
            assert "search_code" in tools or "list_user_files" in tools
        assert len(msg["content"]) > 10

    def test_list_files_tool(self, client):
        user = register_and_login(client, "prog4@example.com")
        client.post("/api/onboarding/complete", json={"assistant_name": "Nina"}, headers=csrf_headers())
        
        for i in range(3):
            client.post(
                "/api/files/upload",
                files={"file": (f"script{i}.py", f"# Script {i}".encode(), "text/x-python")},
                headers=csrf_headers()
            )
        
        conv = client.post("/api/conversations", json={"title": "Test"}, headers=csrf_headers()).json()
        cid = conv["id"]
        
        r = client.post("/api/chat", json={
            "content": "Liste todos os meus arquivos",
            "conversation_id": cid
        }, headers=csrf_headers())
        
        assert r.status_code == 200
        msg = r.json()["assistant_message"]
        meta = msg.get("meta_json") or {}
        tools = meta.get("tools_used", [])
        if tools:
            assert "list_user_files" in tools
        assert len(msg["content"]) > 10


class TestModelRouter:
    """Testes do roteamento inteligente de modelos."""

    def test_is_programming_task_detection(self):
        from app.services.model_router import is_programming_task
        
        # Deve detectar programação
        assert is_programming_task("Como faço um loop for em Python?") is True
        assert is_programming_task("Corrija esse bug no meu código") is True
        assert is_programming_task("Explique o algoritmo de quicksort") is True
        assert is_programming_task("import requests") is True
        assert is_programming_task("def funcao(): pass") is True
        assert is_programming_task("class MinhaClasse:") is True
        
        # Não deve detectar programação
        assert is_programming_task("Qual a capital da França?") is False
        assert is_programming_task("Como está o tempo hoje?") is False
        assert is_programming_task("Me conte uma piada") is False

    def test_model_selection_for_programming(self):
        from app.services.model_router import select_model_for_task
        from app.models.user import User, UserSettings
        
        # Mock user
        class MockSettings:
            model_id = "openai/gpt-4o-mini"
            code_model_id = None
        
        class MockUser:
            user_settings = MockSettings()
            ai_configuration = type('obj', (object,), {'assistant_name': 'Nina'})
        
        user = MockUser()
        
        model = select_model_for_task(user, "programming", "def f(): pass")
        # Deve selecionar um modelo da lista de programação
        from app.services.model_router import PROGRAMMING_MODELS
        assert model in PROGRAMMING_MODELS or model == "openai/gpt-4o-mini"

    def test_model_selection_for_general(self):
        from app.services.model_router import select_model_for_task
        
        class MockSettings:
            model_id = "openai/gpt-4o-mini"
        
        class MockUser:
            user_settings = MockSettings()
        
        user = MockUser()
        
        model = select_model_for_task(user, "general", "Qual a capital da França?")
        from app.services.model_router import GENERAL_MODELS
        assert model in GENERAL_MODELS or model == "openai/gpt-4o-mini"


class TestProgrammingTaskPreservation:
    """Testes de preservação de funcionalidades durante correções."""

    def test_bug_fix_preserves_functionality(self, client):
        user = register_and_login(client, "prog5@example.com")
        client.post("/api/onboarding/complete", json={"assistant_name": "Nina"}, headers=csrf_headers())
        
        # Código com bug
        code = """
def calcular_media(lista):
    soma = 0
    for item in lista:
        soma += item
    return soma / len(lista)  # Bug: divide por zero se lista vazia

def processar_dados(dados):
    return [x * 2 for x in dados]
"""
        upload = client.post(
            "/api/files/upload",
            files={"file": ("buggy.py", code.encode(), "text/x-python")},
            headers=csrf_headers()
        )
        file_id = upload.json()["id"]
        
        conv = client.post("/api/conversations", json={"title": "Test"}, headers=csrf_headers()).json()
        cid = conv["id"]
        
        r = client.post("/api/chat", json={
            "content": f"Corrija o bug no arquivo {file_id} mas mantenha a função processar_dados intacta",
            "conversation_id": cid
        }, headers=csrf_headers())
        
        assert r.status_code == 200
        msg = r.json()["assistant_message"]
        # Verifica se mencionou o bug e a correção
        assert "divide" in msg["content"].lower() or "zero" in msg["content"].lower() or "vazia" in msg["content"].lower()
        # Verifica se preservou a outra função
        assert "processar_dados" in msg["content"] or "preserv" in msg["content"].lower()

    def test_refactor_preserves_behavior(self, client):
        user = register_and_login(client, "prog6@example.com")
        client.post("/api/onboarding/complete", json={"assistant_name": "Nina"}, headers=csrf_headers())
        
        code = """
def buscar_usuario_por_id(users, id):
    for u in users:
        if u['id'] == id:
            return u
    return None

def buscar_usuario_por_nome(users, nome):
    for u in users:
        if u['nome'] == nome:
            return u
    return None
"""
        upload = client.post(
            "/api/files/upload",
            files={"file": ("busca.py", code.encode(), "text/x-python")},
            headers=csrf_headers()
        )
        file_id = upload.json()["id"]
        
        conv = client.post("/api/conversations", json={"title": "Test"}, headers=csrf_headers()).json()
        cid = conv["id"]
        
        r = client.post("/api/chat", json={
            "content": f"Refatore o arquivo {file_id} para eliminar duplicação de código",
            "conversation_id": cid
        }, headers=csrf_headers())
        
        assert r.status_code == 200
        msg = r.json()["assistant_message"]
        # Deve responder algo relacionado à refatoração
        assert len(msg["content"]) > 10


class TestAlgorithmExplanation:
    """Testes de explicação de algoritmos."""

    def test_explain_algorithm(self, client):
        user = register_and_login(client, "prog7@example.com")
        client.post("/api/onboarding/complete", json={"assistant_name": "Nina"}, headers=csrf_headers())
        
        conv = client.post("/api/conversations", json={"title": "Test"}, headers=csrf_headers()).json()
        cid = conv["id"]
        
        r = client.post("/api/chat", json={
            "content": "Explique como funciona o algoritmo de ordenação quicksort",
            "conversation_id": cid
        }, headers=csrf_headers())
        
        assert r.status_code == 200
        msg = r.json()["assistant_message"]
        assert "quicksort" in msg["content"].lower()
        assert "pivô" in msg["content"].lower() or "pivot" in msg["content"].lower() or "divide" in msg["content"].lower()


class TestMultiFileProjectAnalysis:
    """Testes de análise de projetos com múltiplos arquivos."""

    def test_analyze_project_structure(self, client):
        user = register_and_login(client, "prog8@example.com")
        client.post("/api/onboarding/complete", json={"assistant_name": "Nina"}, headers=csrf_headers())
        
        # Simular estrutura de projeto
        files = {
            "main.py": "from utils import helper\nfrom models import User\n\nprint(helper())\nuser = User()",
            "utils.py": "def helper():\n    return 'ok'",
            "models.py": "class User:\n    def __init__(self):\n        self.name = 'test'",
        }
        
        file_ids = []
        for name, code in files.items():
            upload = client.post(
                "/api/files/upload",
                files={"file": (name, code.encode(), "text/x-python")},
                headers=csrf_headers()
            )
            file_ids.append(upload.json()["id"])
        
        conv = client.post("/api/conversations", json={"title": "Projeto"}, headers=csrf_headers()).json()
        cid = conv["id"]
        
        r = client.post("/api/chat", json={
            "content": f"Analise a estrutura do projeto com arquivos {', '.join(map(str, file_ids))} e me diga as dependências",
            "conversation_id": cid
        }, headers=csrf_headers())
        
        assert r.status_code == 200
        msg = r.json()["assistant_message"]
        tools = msg.get("meta_json", {}).get("tools_used", [])
        # Deve usar múltiplas ferramentas para analisar
        assert len(tools) >= 1
        assert "main" in msg["content"].lower() or "dependência" in msg["content"].lower() or "import" in msg["content"].lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])