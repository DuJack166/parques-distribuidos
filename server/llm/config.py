# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/llm/config.py – Configuración de la IA generativa por variables de entorno.
"""Variables: ``AI_PROVIDER`` (``gemini`` | ``openai`` | ``none`` | ``auto``),
``AI_MODEL``, ``GEMINI_API_KEY``, ``OPENAI_API_KEY`` y, opcionales,
``AI_TIMEOUT_S``, ``AI_MAX_CALLS`` (por partida) y ``AI_THINKING``.

Con ``auto`` (valor por defecto) se usa Gemini si hay ``GEMINI_API_KEY``;
si no, OpenAI si hay ``OPENAI_API_KEY``; si no hay claves, la IA
generativa queda desactivada y se usan los textos del motor.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

# Modelos vigentes (verificados en la documentación oficial, nov. 2026):
# rápidos y económicos, suficientes para redactar una o dos frases.
DEFAULT_MODELS = {"gemini": "gemini-3.5-flash-lite", "openai": "gpt-6-luna"}
_KEY_VARS = {"gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY"}


@dataclass(frozen=True)
class LLMConfig:
    provider: str = "none"                       # gemini | openai | none
    model: str = ""
    api_key: str = field(default="", repr=False)  # nunca se imprime
    timeout_s: float = 6.0
    max_calls: int = 80                           # por partida
    thinking: str = "minimal"

    @property
    def enabled(self) -> bool:
        return self.provider != "none" and bool(self.api_key)


def _thinking_for(model: str, env: dict) -> str:
    """Nivel de razonamiento mínimo que admite el modelo (menor latencia)."""
    if env.get("AI_THINKING"):
        return env["AI_THINKING"].strip().lower()
    return "minimal" if "lite" in model or "3.6-flash" in model else "low"


def load_config(env: dict | None = None) -> LLMConfig:
    env = os.environ if env is None else env
    wanted = (env.get("AI_PROVIDER") or "auto").strip().lower()
    keys = {name: (env.get(var) or "").strip() for name, var in _KEY_VARS.items()}
    if wanted == "auto":
        provider = next((n for n in ("gemini", "openai") if keys[n]), "none")
    elif wanted in keys and keys[wanted]:
        provider = wanted
    else:
        provider = "none"
    if provider == "none":
        return LLMConfig()
    model = (env.get("AI_MODEL") or "").strip() or DEFAULT_MODELS[provider]

    def number(var: str, default: float) -> float:
        try:
            return float(env.get(var) or default)
        except ValueError:
            return default

    return LLMConfig(provider, model, keys[provider],
                     number("AI_TIMEOUT_S", 6.0),
                     int(number("AI_MAX_CALLS", 80)),
                     _thinking_for(model, env))
