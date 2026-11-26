# Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
# tests/test_web_victory_rush.py – Victoria por abandono: las fichas huyen a la nave (victory_rush.js).
"""Cuando los demás abandonan y queda un solo jugador (``GAME_OVER`` con
``reason: "abandono"``), antes de la secuencia de escape las 4 fichas del
ganador recorren el mapa —desde donde estén, incluso la cárcel o antes del
dado inicial— hasta la nave de escape.  Verificación visual hecha en Chrome
(abandono real durante el dado inicial y fichas repartidas por el tablero)."""
from __future__ import annotations

from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "client_web"


def _read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


def test_rush_runs_before_the_escape_only_on_abandon():
    esc = _read("escape.js")
    assert 'if (p.reason !== "abandono") return escape();' in esc
    assert "Rush.run(p, escape)" in esc and "Rush.reset()" in esc
    html = _read("index.html")
    assert html.index("/static/escape.js") < html.index("/static/victory_rush.js")


def test_route_covers_the_whole_board_from_jail_to_goal():
    js = _read("victory_rush.js")
    assert "START: {red: 0, yellow: 17, blue: 34, green: 51}" in js   # Salidas del SPEC
    assert "computeDest(color, cur, 1)" in js and "ladderOf(color)" in js
    assert "Fx.reduced" in js                       # «reducir movimiento»: directo al ganador
    assert "[GOAL, GOAL, GOAL, GOAL]" in js
    assert len(js.splitlines()) < 250
