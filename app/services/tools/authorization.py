""" Autorização explícita para uso de ferramentas externas.

A IA nunca age em segundo plano: a pesquisa só é executada quando o usuário
marca a opção na interface ou escreve um pedido inequívoco na mensagem.
"""

from __future__ import annotations

import re

_PATTERNS = [
    r"\bpesquis(?:e|ar|e na internet|e na web)\b",
    r"\bbusc(?:e|ar)\b.{0,24}\b(internet|web|online|google)\b",
    r"\bprocure\b.{0,24}\b(internet|web|online)\b",
    r"\bverifique\b.{0,24}\b(internet|web|online)\b",
    r"\bsearch\s+(the\s+)?web\b",
    r"\bgoogle\b",
    r"\bsites?\s+oficiais?\b",
    r"\bnot[íi]cias?\s+(recentes|de hoje|de agora)\b",
    r"\binforma[çc][oõ]es?\s+(atualizadas|em tempo real)\b",
]


def is_web_search_authorized(message: str, explicit_flag: bool = False) -> bool:
    if explicit_flag:
        return True
    normalized = " ".join(message.lower().split())
    return any(re.search(pattern, normalized) for pattern in _PATTERNS)
