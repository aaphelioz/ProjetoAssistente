"""Pesquisa externa real. Nunca simula resultados."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings
from app.core.errors import ServiceUnavailable

logger = logging.getLogger(__name__)

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def _clean_ddg_url(href: str) -> str:
    if href.startswith("//"):
        href = "https:" + href
    parsed = urlparse(href)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        target = parse_qs(parsed.query).get("uddg", [None])[0]
        if target:
            return unquote(target)
    return href


async def _duckduckgo(client: httpx.AsyncClient, query: str, limit: int) -> list[dict[str, Any]]:
    response = await client.get(
        "https://html.duckduckgo.com/html/",
        params={"q": query},
        headers={"User-Agent": UA},
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    results: list[dict[str, Any]] = []
    for block in soup.select("div.result")[:limit]:
        link = block.select_one("a.result__a")
        if not link:
            continue
        url = _clean_ddg_url(link.get("href", ""))
        snippet_node = block.select_one("a.result__snippet") or block.select_one(".result__snippet")
        if not url.startswith(("http://", "https://")):
            continue
        results.append(
            {
                "title": link.get_text(" ", strip=True),
                "url": url,
                "snippet": snippet_node.get_text(" ", strip=True) if snippet_node else "",
                "source": "DuckDuckGo",
            }
        )
    return results


async def _brave(client: httpx.AsyncClient, query: str, limit: int) -> list[dict[str, Any]]:
    if not settings.brave_api_key:
        raise ServiceUnavailable("BRAVE_API_KEY não configurada")
    response = await client.get(
        "https://api.search.brave.com/res/v1/web/search",
        params={"q": query, "count": limit},
        headers={
            "X-Subscription-Token": settings.brave_api_key,
            "Accept": "application/json",
        },
    )
    response.raise_for_status()
    items = response.json().get("web", {}).get("results", [])
    return [
        {
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "snippet": item.get("description", ""),
            "source": "Brave Search",
        }
        for item in items[:limit]
    ]


async def _tavily(client: httpx.AsyncClient, query: str, limit: int) -> list[dict[str, Any]]:
    if not settings.tavily_api_key:
        raise ServiceUnavailable("TAVILY_API_KEY não configurada")
    response = await client.post(
        "https://api.tavily.com/search",
        json={"api_key": settings.tavily_api_key, "query": query, "max_results": limit},
    )
    response.raise_for_status()
    return [
        {
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "snippet": item.get("content", ""),
            "source": "Tavily",
        }
        for item in response.json().get("results", [])[:limit]
    ]


async def web_search(query: str, *, provider: str | None = None) -> list[dict[str, Any]]:
    provider = (provider or settings.search_provider).lower()
    limit = settings.search_max_results
    query = query.strip()[:300]
    if not query:
        raise ServiceUnavailable("Consulta de pesquisa vazia")

    async with httpx.AsyncClient(
        timeout=settings.search_timeout_seconds, follow_redirects=True
    ) as client:
        try:
            if provider == "brave":
                results = await _brave(client, query, limit)
            elif provider == "tavily":
                results = await _tavily(client, query, limit)
            else:
                results = await _duckduckgo(client, query, limit)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Falha na pesquisa (%s): %s", provider, exc)
            raise ServiceUnavailable(
                "Não foi possível realizar a pesquisa externa agora. "
                "Tente novamente ou desative a pesquisa."
            ) from exc
    if not results:
        raise ServiceUnavailable("A pesquisa não retornou resultados verificáveis")
    return results
