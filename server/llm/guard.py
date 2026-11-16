# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/llm/guard.py – Validación de las respuestas del modelo de lenguaje.
"""Filtros para que la IA generativa no altere los cálculos del motor.

* ``check_explanation``: acepta el texto solo si **todas** sus cifras
  aparecen en los datos enviados por el motor; si inventa un número se
  descarta y se usa la explicación técnica.
* ``clean_chat``: recorta y limpia mensajes de chat.
* ``check_chat``: respuesta de un Bot sin cifras ajenas al contexto.
"""
from __future__ import annotations

import json
import re

_NUM = re.compile(r"\d+(?:[.,]\d+)?")
_SPACES = re.compile(r"\s+")
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_URL = re.compile(r"https?://\S+|www\.\S+", re.I)


def _norm(number: str) -> str:
    text = number.replace(",", ".")
    return text.rstrip("0").rstrip(".") if "." in text else text.lstrip("0") or "0"


def numbers_in(text: str) -> set[str]:
    return {_norm(n) for n in _NUM.findall(text)}


def clean_text(text: str, max_chars: int = 320, max_sentences: int = 2) -> str:
    """Una sola línea, sin formato, con tope de frases y caracteres."""
    text = _CONTROL.sub(" ", str(text or "")).replace("*", "").replace("`", "")
    text = _SPACES.sub(" ", text).strip().strip('"«»')
    sentences = _SENTENCE_END.split(text)
    text = " ".join(sentences[:max_sentences]).strip()
    if len(text) > max_chars:
        text = text[:max_chars].rsplit(" ", 1)[0].rstrip(",;: ") + "…"
    return text


def check_explanation(text: str, facts: dict) -> str | None:
    """Explicación limpia o ``None`` si es vacía o trae cifras ajenas."""
    clean = clean_text(text)
    if len(clean) < 12:
        return None
    allowed = numbers_in(json.dumps(facts, ensure_ascii=False))
    if not numbers_in(clean) <= allowed:
        return None
    return clean


def clean_chat(text: str, max_chars: int = 200) -> str | None:
    """Mensaje de chat en una línea (sin enlaces) o ``None`` si queda vacío."""
    clean = clean_text(_URL.sub("", str(text or "")), max_chars, 3)
    return clean or None


def check_chat(text: str, context: dict, max_chars: int = 200) -> str | None:
    """Respuesta de chat limpia o ``None`` si inventa cifras (p. ej. «89 %»)."""
    clean = clean_chat(text, max_chars)
    if not clean:
        return None
    allowed = numbers_in(json.dumps(context, ensure_ascii=False))
    return clean if numbers_in(clean) <= allowed else None
