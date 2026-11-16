# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/llm/providers.py – Adaptadores asíncronos de Gemini y OpenAI.
"""Un adaptador por proveedor con la misma interfaz::

    await provider.generate(system, prompt, max_tokens) -> str

* Gemini: SDK oficial ``google-genai`` (Interactions API, cliente
  asíncrono ``client.aio``).  Los modelos actuales ignoran
  ``temperature``; se fija el nivel de razonamiento más bajo.
* OpenAI: SDK oficial ``openai`` (``AsyncOpenAI``, Responses API).

Los SDK se importan solo al crear el adaptador: si la librería no
está instalada, el servicio queda desactivado y se usa el respaldo.
"""
from __future__ import annotations

from server.llm.config import LLMConfig


class GeminiProvider:
    name = "gemini"

    def __init__(self, cfg: LLMConfig) -> None:
        from google import genai
        self._cfg = cfg
        self._client = genai.Client(api_key=cfg.api_key)

    async def generate(self, system: str, prompt: str, max_tokens: int) -> str:
        interaction = await self._client.aio.interactions.create(
            model=self._cfg.model,
            system_instruction=system,
            input=prompt,
            generation_config={"thinking_level": self._cfg.thinking,
                               "max_output_tokens": max_tokens},
            timeout=self._cfg.timeout_s,
        )
        return interaction.output_text or ""


class OpenAIProvider:
    name = "openai"

    def __init__(self, cfg: LLMConfig) -> None:
        from openai import AsyncOpenAI
        self._cfg = cfg
        self._client = AsyncOpenAI(api_key=cfg.api_key, timeout=cfg.timeout_s,
                                   max_retries=0)

    async def generate(self, system: str, prompt: str, max_tokens: int) -> str:
        response = await self._client.responses.create(
            model=self._cfg.model,
            instructions=system,
            input=prompt,
            max_output_tokens=max_tokens,
            reasoning={"effort": "low"},
            store=False,
        )
        return response.output_text or ""


_PROVIDERS = {"gemini": GeminiProvider, "openai": OpenAIProvider}


def make_provider(cfg: LLMConfig):
    """Adaptador del proveedor configurado (``None`` si está desactivado)."""
    if not cfg.enabled:
        return None
    return _PROVIDERS[cfg.provider](cfg)
