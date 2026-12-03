"""Catálogo dinâmico de modelos gratuitos do OpenRouter."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

from app.core.config import settings
from app.core.errors import ServiceUnavailable
from app.services.openrouter_client import openrouter_client

logger = logging.getLogger(__name__)


@dataclass
class ModelInfo:
    """Informações de um modelo do catálogo."""
    id: str
    name: str
    provider: str
    context_length: int | None
    prompt_price: str | None
    completion_price: str | None
    is_free: bool
    capabilities: list[str] = field(default_factory=list)
    is_recommended: bool = False
    availability: str = "available"  # available, limited, unavailable
    modality: str = "text"  # text, image, multimodal

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "provider": self.provider,
            "context_length": self.context_length,
            "prompt_price": self.prompt_price,
            "completion_price": self.completion_price,
            "is_free": self.is_free,
            "capabilities": self.capabilities,
            "is_recommended": self.is_recommended,
            "availability": self.availability,
            "modality": self.modality,
        }


class ModelCatalog:
    """
    Catálogo de modelos gratuitos com cache e atualização periódica.
    
    Busca modelos do OpenRouter, filtra apenas os gratuitos,
    categoriza como recomendados e todos, e mantém cache em memória.
    """

    # Modelos recomendados pela aplicação (prefixos de IDs que costumam ser gratuitos)
    # O matching é feito por prefixo (startswith) para cobrir variantes como :free, -preview, etc.
    RECOMMENDED_MODEL_PREFIXES = [
        # Google - Gemini models
        "google/gemini-2.0-flash",
        "google/gemini-1.5-flash",
        "google/gemma-2-",
        "google/gemma-",
        "google/lyria-",
        # Meta - Llama models
        "meta-llama/llama-3.2-",
        "meta-llama/llama-3.1-",
        # Microsoft - Phi models
        "microsoft/phi-3",
        "microsoft/phi-4",
        # Qwen models
        "qwen/qwen-2.5-",
        "qwen/qwen2.5-",
        # Mistral
        "mistralai/mistral-7b",
        "mistralai/mistral-nemo",
        # DeepSeek
        "deepseek/deepseek-chat",
        "deepseek/deepseek-r1",
        # NVIDIA Nemotron
        "nvidia/nemotron-",
        # Baidu
        "baidu/ernie-",
        # Recursive
        "recursive/flint-",
        # Outros modelos de qualidade
        "nousresearch/hermes-",
        "gryphe/mythomist-",
        "openchat/openchat-",
        "cognitivecomputations/dolphin-",
    ]

    def _is_recommended(self, model_id: str) -> bool:
        """Verifica se modelo é recomendado baseado em prefixos."""
        for prefix in self.RECOMMENDED_MODEL_PREFIXES:
            if model_id.startswith(prefix):
                return True
        return False

    def __init__(self) -> None:
        self._cache: list[ModelInfo] = []
        self._free_models: list[ModelInfo] = []
        self._recommended_models: list[ModelInfo] = []
        self._all_models_raw: list[dict[str, Any]] = []
        self._last_update: float = 0
        self._cache_ttl: int = 3600  # 1 hora
        self._providers: set[str] = set()

    def _is_model_free(self, pricing: dict[str, Any]) -> bool:
        """Verifica se um modelo é gratuito baseado no pricing."""
        prompt = pricing.get("prompt")
        completion = pricing.get("completion")
        
        # Considera gratuito se ambos forem 0, "0", None ou ausentes
        def is_zero_or_none(value: Any) -> bool:
            if value is None:
                return True
            if isinstance(value, (int, float)):
                return value == 0
            if isinstance(value, str):
                return value.strip() in ("0", "0.0", "0.00", "")
            return False
        
        return is_zero_or_none(prompt) and is_zero_or_none(completion)

    def _extract_capabilities(self, item: dict[str, Any]) -> list[str]:
        """Extrai capacidades do modelo baseado nos metadados."""
        capabilities = []
        architecture = item.get("architecture", {})
        
        # Modalidades
        modalities = architecture.get("input_modalities", [])
        if "text" in modalities:
            capabilities.append("text")
        if "image" in modalities:
            capabilities.append("vision")
        
        output_modalities = architecture.get("output_modalities", [])
        if "text" in output_modalities:
            capabilities.append("text-generation")
        if "image" in output_modalities:
            capabilities.append("image-generation")
        
        # Context length
        context = item.get("context_length")
        if context and context > 32000:
            capabilities.append("long-context")
        elif context and context > 8000:
            capabilities.append("medium-context")
        
        return capabilities

    def _determine_availability(self, item: dict[str, Any]) -> str:
        """Determina status de disponibilidade do modelo."""
        # OpenRouter pode retornar metadados de disponibilidade
        if item.get("is_deprecated"):
            return "unavailable"
        if item.get("is_moderated"):
            return "limited"
        return "available"

    def _parse_model(self, item: dict[str, Any]) -> ModelInfo | None:
        """Converte item bruto do OpenRouter para ModelInfo."""
        model_id = str(item.get("id", ""))
        if not model_id:
            return None

        pricing = item.get("pricing") or {}
        prompt = pricing.get("prompt")
        completion = pricing.get("completion")
        is_free = self._is_model_free(pricing)

        if not is_free:
            return None  # Só processa modelos gratuitos

        provider = model_id.split("/")[0] if "/" in model_id else "outros"
        self._providers.add(provider)

        capabilities = self._extract_capabilities(item)
        availability = self._determine_availability(item)
        is_recommended = self._is_recommended(model_id)

        return ModelInfo(
            id=model_id,
            name=str(item.get("name") or model_id),
            provider=provider,
            context_length=item.get("context_length"),
            prompt_price=str(prompt) if prompt is not None else None,
            completion_price=str(completion) if completion is not None else None,
            is_free=True,
            capabilities=capabilities,
            is_recommended=is_recommended,
            availability=availability,
            modality="multimodal" if "vision" in capabilities else "text",
        )

    async def refresh(self) -> None:
        """Atualiza o catálogo buscando do OpenRouter."""
        try:
            data = await openrouter_client.list_models()
            self._all_models_raw = data.get("data", []) if isinstance(data, dict) else data
            
            self._free_models = []
            self._recommended_models = []
            self._providers = set()

            for item in self._all_models_raw:
                model = self._parse_model(item)
                if model:
                    self._free_models.append(model)
                    if model.is_recommended:
                        self._recommended_models.append(model)

            # Ordenar: recomendados primeiro, depois por provedor e nome
            self._free_models.sort(key=lambda m: (not m.is_recommended, m.provider, m.name))
            self._recommended_models.sort(key=lambda m: (m.provider, m.name))

            self._last_update = time.time()
            logger.info("Catálogo atualizado: %d modelos gratuitos (%d recomendados)", 
                       len(self._free_models), len(self._recommended_models))

        except Exception as exc:
            logger.warning("Falha ao atualizar catálogo: %s", exc)
            raise ServiceUnavailable("Não foi possível atualizar o catálogo de modelos.") from exc

    def get_all_free(self, *, search: str | None = None, provider: str | None = None) -> list[ModelInfo]:
        """Retorna todos os modelos gratuitos com filtros opcionais."""
        self._ensure_fresh()
        
        models = self._free_models
        
        if search:
            search_lower = search.lower()
            models = [m for m in models if search_lower in m.name.lower() or search_lower in m.id.lower()]
        
        if provider:
            models = [m for m in models if m.provider.lower() == provider.lower()]
        
        return models

    def get_recommended(self) -> list[ModelInfo]:
        """Retorna apenas modelos recomendados."""
        self._ensure_fresh()
        return self._recommended_models

    def get_providers(self) -> list[str]:
        """Retorna lista de provedores disponíveis."""
        self._ensure_fresh()
        return sorted(self._providers)

    def get_model_by_id(self, model_id: str) -> ModelInfo | None:
        """Busca modelo por ID."""
        self._ensure_fresh()
        for model in self._free_models:
            if model.id == model_id:
                return model
        return None

    def _ensure_fresh(self) -> None:
        """Garante que o cache está atualizado."""
        if time.time() - self._last_update > self._cache_ttl:
            # Atualização assíncrona não-bloqueante seria ideal, mas aqui fazemos síncrono
            # Em produção, usar background task
            import asyncio
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # Se já está rodando, não bloquear
                    return
            except RuntimeError:
                pass
            # Forçar atualização na próxima chamada
            self._last_update = 0

    def get_stats(self) -> dict[str, Any]:
        """Retorna estatísticas do catálogo."""
        self._ensure_fresh()
        return {
            "total_free": len(self._free_models),
            "recommended": len(self._recommended_models),
            "providers": len(self._providers),
            "last_update": self._last_update,
            "cache_age_seconds": time.time() - self._last_update if self._last_update else None,
        }


# Instância global do catálogo
model_catalog = ModelCatalog()