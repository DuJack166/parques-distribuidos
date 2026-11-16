# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/advisor_risk.py – Riesgo de captura (fachada sobre server/ai/dice.py).
"""Compatibilidad con el recomendador anterior.

El riesgo ya no se estima con distancias (1..12 casillas): se calcula
con los 36 tiros reales de cada rival (``server.ai.dice.reach``), que
respetan el giro al pasillo propio, los seguros y la Meta.
"""
from __future__ import annotations

from server.ai.dice import reach
from server.board_rules import COMMON_TRACK


def threat_at(engine, color: str, square: int) -> int:
    """Número de fichas rivales que pueden caer en *square* con su
    próximo tiro (0 si la casilla es protegida para *color*)."""
    if not 0 <= square < COMMON_TRACK or engine.is_safe_position(color, square):
        return 0
    return sum(1 for rival, positions in engine.get_all_positions().items()
               if rival != color
               for pos in positions
               if 0 <= pos < COMMON_TRACK and reach(rival, pos)[square])


def escapes_threat(engine, color: str, origin: int, destination: int) -> bool:
    """¿La ficha sale de una casilla amenazada hacia una sin amenaza?"""
    return threat_at(engine, color, origin) > 0 and \
        threat_at(engine, color, destination) == 0


def rivals_at(engine, color: str, square: int) -> list[str]:
    """Colores rivales con fichas en *square* (candidatos a captura)."""
    return [rival for rival, positions in engine.get_all_positions().items()
            if rival != color and square in positions]
