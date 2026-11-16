# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/llm/guard.py – Validación de las respuestas del modelo de lenguaje.
"""Filtros para que la IA generativa no altere los cálculos del motor.

* ``check_explanation``: acepta el texto solo si **todas** sus cifras
  aparecen en los datos enviados por el motor y no habla de números de
  casilla ni porcentajes; si no, queda el consejo del motor.
* ``clean_chat``: recorta y limpia mensajes de chat.
"""
from __future__ import annotations

import json
import re

_NUM = re.compile(r"\d+(?:[.,]\d+)?")
_SPACES = re.compile(r"\s+")
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_URL = re.compile(r"https?://\S+|www\.\S+", re.I)
_SQUARE = re.compile(r"casilla\s*(?:n[.º°o]*\s*)?\d|%", re.I)  # casillas o porcentajes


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
    if len(clean) < 12 or _SQUARE.search(clean):
        return None
    allowed = numbers_in(json.dumps(facts, ensure_ascii=False))
    used = numbers_in(clean)
    tokens = {str(m["ficha"]) for m in facts.get("fichas_y_dados", [])}
    if not used <= allowed or not tokens <= used:   # inventa o omite fichas
        return None
    return clean


def clean_chat(text: str, max_chars: int = 200) -> str | None:
    """Mensaje de chat en una línea (sin enlaces) o ``None`` si queda vacío."""
    clean = clean_text(_URL.sub("", str(text or "")), max_chars, 3)
    return clean or None

