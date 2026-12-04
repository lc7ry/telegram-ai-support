"""Provider-agnostic LLM client.

The rest of the system only ever calls :func:`get_provider` and then either
``complete()`` (plain text) or ``complete_json()`` (structured). Swapping
OpenAI ⇄ OpenRouter ⇄ Ollama ⇄ Azure is a one-line change in ``.env``.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any, Dict, List, Optional, Protocol, Sequence

import httpx

from config.settings import settings

Message = Dict[str, str]


class ProviderError(RuntimeError):
    """Raised when the LLM cannot be reached or returns an unusable payload."""


class LLMProvider(Protocol):
    name: str

    async def complete(
        self,
        messages: Sequence[Message],
        *,
        json_mode: bool = False,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str: ...


def _extract_json(text: str) -> Dict[str, Any]:
    """Pull a JSON object out of a model reply (tolerates ``` fences)."""
    if not text:
        raise ProviderError("empty model response")
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:  # pragma: no cover - defensive
        raise ProviderError(f"invalid JSON from model: {exc}") from exc
    if not isinstance(data, dict):
        raise ProviderError("model did not return a JSON object")
    return data


# ─────────────────────────────────────────────────────────── OpenAI-compatible
class OpenAICompatibleProvider:
    """Works for OpenAI, OpenRouter, Azure OpenAI and any compatible gateway."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout: int,
        max_tokens: int,
        temperature: float,
        name: str = "openai",
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.extra_headers = extra_headers or {}

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        headers.update(self.extra_headers)
        return headers

    async def complete(
        self,
        messages: Sequence[Message],
        *,
        json_mode: bool = False,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": list(messages),
            "temperature": self.temperature if temperature is None else temperature,
            "max_tokens": self.max_tokens if max_tokens is None else max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        url = f"{self.base_url}/chat/completions"
        last_error: Optional[Exception] = None
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(url, json=payload, headers=self._headers())
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"] or ""
            except Exception as exc:  # noqa: BLE001 - normalise to ProviderError
                last_error = exc
                if attempt == 0:
                    continue
        raise ProviderError(f"{self.name} request failed: {last_error}")

    async def complete_json(
        self,
        messages: Sequence[Message],
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        raw = await self.complete(
            messages, json_mode=True, temperature=temperature, max_tokens=max_tokens
        )
        return _extract_json(raw)


# ─────────────────────────────────────────────────────────── Ollama (local)
class OllamaProvider:
    name = "ollama"

    def __init__(self, *, base_url: str, model: str, timeout: int, temperature: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.temperature = temperature

    async def complete(
        self,
        messages: Sequence[Message],
        *,
        json_mode: bool = False,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": list(messages),
            "stream": False,
            "options": {"temperature": self.temperature if temperature is None else temperature},
        }
        if max_tokens is not None:
            payload["options"]["num_predict"] = max_tokens
        if json_mode:
            payload["format"] = "json"

        url = f"{self.base_url}/api/chat"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, json=payload)
            response.raise_for_status()
            return response.json().get("message", {}).get("content", "") or ""
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"ollama request failed: {exc}") from exc

    async def complete_json(
        self,
        messages: Sequence[Message],
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        raw = await self.complete(
            messages, json_mode=True, temperature=temperature, max_tokens=max_tokens
        )
        return _extract_json(raw)


# ─────────────────────────────────────────────────────────── factory
_DEFAULT_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "azure": "",
    "ollama": "http://localhost:11434",
}


@lru_cache
def get_provider() -> Optional[LLMProvider]:
    """Return the configured provider, or ``None`` when AI is disabled."""
    if not settings.ai_enabled:
        return None

    provider = settings.ai_provider.lower()
    base_url = settings.ai_base_url or _DEFAULT_BASE_URLS.get(provider, "")

    if provider == "ollama":
        return OllamaProvider(
            base_url=base_url or _DEFAULT_BASE_URLS["ollama"],
            model=settings.ai_model,
            timeout=settings.ai_timeout,
            temperature=settings.ai_temperature,
        )

    if provider in {"openai", "openrouter", "azure"}:
        extra: Dict[str, str] = {}
        if provider == "openrouter":
            # Optional but recommended by OpenRouter.
            extra["HTTP-Referer"] = "https://localhost/support-system"
            extra["X-Title"] = settings.app_name
        return OpenAICompatibleProvider(
            base_url=base_url,
            api_key=settings.ai_api_key,
            model=settings.ai_model,
            timeout=settings.ai_timeout,
            max_tokens=settings.ai_max_tokens,
            temperature=settings.ai_temperature,
            name=provider,
            extra_headers=extra,
        )

    return None
