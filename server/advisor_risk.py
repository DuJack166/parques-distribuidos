# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/advisor_risk.py – Evaluación de riesgo de captura para el recomendador.
"""
Mide cuántas fichas rivales podrían capturar una ficha en una casilla
con su próximo tiro (un dado o la suma: 1..12 casillas detrás).

Usa ``compute_destination`` del rival para respetar que los rivales
giran hacia su propio pasillo y nunca recorren pasillos ajenos.  Una
casilla de Seguro, Salida, el pasillo propio o la Meta tienen riesgo 0.
"""
from __future__ import annotations

from server.board_rules import COMMON_TRACK, GOAL, JAIL, compute_destination

_MAX_REACH: int = 12  # 6 + 6


def threat_at(engine, color: str, square: int) -> int:
    """Número de fichas rivales que alcanzan *square* con un tiro."""
    if square in (JAIL, GOAL) or square >= COMMON_TRACK \
            or engine.is_safe_position(color, square):
        return 0
    threats = 0
    for rival, positions in engine.get_all_positions().items():
        if rival == color:
            continue
        for pos in positions:
            if pos == JAIL or pos == GOAL or pos >= COMMON_TRACK:
                continue
            dist = (square - pos) % COMMON_TRACK
            if 1 <= dist <= _MAX_REACH and \
                    compute_destination(rival, pos, dist) == square:
                threats += 1
    return threats


def escapes_threat(engine, color: str, origin: int, destination: int) -> bool:
    """¿La ficha sale de una casilla amenazada hacia una sin amenaza?"""
    return threat_at(engine, color, origin) > 0 and \
        threat_at(engine, color, destination) == 0


def rivals_at(engine, color: str, square: int) -> list[str]:
    """Colores rivales con fichas en *square* (candidatos a captura)."""
    return [rival for rival, positions in engine.get_all_positions().items()
            if rival != color and square in positions]
