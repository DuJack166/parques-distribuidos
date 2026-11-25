# Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
# tools/check_gemini.py – Prueba real de la IA generativa con la clave del entorno.
"""Hace UNA llamada real al proveedor configurado (Gemini u OpenAI).

    GEMINI_API_KEY=... python tools/check_gemini.py

Usa la misma configuración que el servidor (``server/llm``): si aquí
funciona, el Recomendador mostrará «Redactado por Gemini».  Nunca
imprime la clave.  Código de salida 0 = funciona, 1 = no funciona.
"""
from __future__ import annotations

import asyncio
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from server.llm.config import load_config  # noqa: E402
from server.llm.providers import make_provider  # noqa: E402

SYSTEM = "Eres un asistente de un juego de Parqués. Responde en español, en una frase."
PROMPT = "Reescribe este consejo de forma amable: Usa el 3 con la ficha 1 para llevarla al seguro."


def main() -> int:
    cfg = load_config()
    if not cfg.enabled:
        print("IA generativa DESACTIVADA: no hay GEMINI_API_KEY ni OPENAI_API_KEY "
              f"(AI_PROVIDER={os.getenv('AI_PROVIDER', 'auto')}).")
        return 1
    print(f"Proveedor: {cfg.provider} | modelo: {cfg.model} | tiempo máx.: {cfg.timeout_s}s")
    try:
        provider = make_provider(cfg)
    except Exception as exc:  # SDK no instalado
        print(f"No se pudo crear el cliente: {type(exc).__name__}: {exc}")
        return 1
    start = time.monotonic()
    try:
        text = asyncio.run(asyncio.wait_for(
            provider.generate(SYSTEM, PROMPT, 256), timeout=cfg.timeout_s * 2))
    except Exception as exc:  # clave inválida, cuota, modelo inexistente, red…
        detail = str(exc).replace(cfg.api_key, "***")[:400]
        print(f"FALLÓ tras {time.monotonic() - start:.1f}s: {type(exc).__name__}: {detail}")
        return 1
    print(f"OK en {time.monotonic() - start:.1f}s -> {text.strip()!r}")
    return 0 if text.strip() else 1


if __name__ == "__main__":
    sys.exit(main())
