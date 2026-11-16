# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/ai/evaluate.py – Evaluación posicional (vector Maxⁿ).
"""Valor de una posición para **cada** jugador (vector) y utilidad.

Puntaje de un color = suma, por ficha, de su valor de carrera
descontado por la pérdida esperada si la capturan en el próximo turno
de los rivales::

    valor(ficha) * (1 - P(captura))        P exacta: ver ``dice``

Al evaluar a todos los jugadores con la misma función, las amenazas
propias aparecen como riesgo del rival: capturar, amenazar, proteger
y avanzar quedan en una sola escala.  La utilidad de un jugador es su
puntaje menos una mezcla del rival más fuerte y el promedio de rivales
(cada jugador maximiza la suya: Maxⁿ).
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from server.ai.dice import capture_prob, combine
from server.ai.state import GameState
from server.board_rules import (_ALL_SAFE, COMMON_TRACK, GOAL, JAIL,
                                progress_ratio)


@dataclass(frozen=True)
class Weights:
    out: float = 20.0        # estar fuera de la cárcel (cuesta un par)
    progress: float = 62.0   # recorrido completado (0..1)
    hallway: float = 10.0    # pasillo propio: ya nadie la captura
    goal: float = 100.0      # ficha coronada
    safe: float = 2.0        # casilla protegida (flexibilidad)
    risk: float = 1.0        # peso de la pérdida esperada por captura
    leader: float = 0.5      # peso del rival más fuerte (resto: promedio)


W = Weights()
WIN: float = 1_000.0         # ganar la partida domina cualquier suma


@lru_cache(maxsize=None)
def token_value(color: str, pos: int) -> float:
    """Valor de carrera de una ficha (sin riesgo)."""
    if pos == JAIL:
        return 0.0
    if pos == GOAL:
        return W.goal
    value = W.out + W.progress * progress_ratio(color, pos)
    if pos >= COMMON_TRACK:
        return value + W.hallway
    return value + (W.safe if pos in _ALL_SAFE else 0.0)


_cached_capture = lru_cache(maxsize=200_000)(capture_prob)


def threat(order, tokens, color: str, square: int) -> float:
    """P(algún rival captura una ficha de *color* en *square*) en la
    próxima ronda (0 en casillas protegidas, pasillo, cárcel o Meta)."""
    if not 0 <= square < COMMON_TRACK or square in _ALL_SAFE:
        return 0.0
    return combine(_cached_capture(rival, toks, square)
                   for rival, toks in zip(order, tokens) if rival != color)


@lru_cache(maxsize=300_000)
def _scores(order: tuple, tokens: tuple) -> tuple[float, ...]:
    out = []
    for color, toks in zip(order, tokens):
        total = 0.0
        for pos in toks:
            value = token_value(color, pos)
            if 0 <= pos < COMMON_TRACK and pos not in _ALL_SAFE:
                value *= 1.0 - W.risk * threat(order, tokens, color, pos)
            total += value
        if all(p == GOAL for p in toks):
            total += WIN
        out.append(total)
    return tuple(out)


def scores(state: GameState) -> tuple[float, ...]:
    """Puntaje de cada jugador, alineado con ``state.order``."""
    return _scores(state.order, state.tokens)


def utility(vec: tuple[float, ...], index: int) -> float:
    """Utilidad Maxⁿ del jugador *index* dentro del vector."""
    rivals = [v for k, v in enumerate(vec) if k != index]
    if not rivals:
        return vec[index]
    return vec[index] - (W.leader * max(rivals)
                         + (1 - W.leader) * sum(rivals) / len(rivals))


def evaluate(state: GameState, color: str) -> float:
    return utility(scores(state), state.order.index(color))


def state_threat(state: GameState, color: str, square: int) -> float:
    return threat(state.order, state.tokens, color, square)
