# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/ai/search.py – Expecti-Maxⁿ «anytime» (Bot Difícil y recomendador).
"""Búsqueda estratégica con azar y varios jugadores.

Raíz (MAX): todos los planes del tiro (``state.turn_plans``).
Nivel 1: por cada rival, en orden de turno, un nodo de **azar** sobre
los 21 resultados de los dados (pesos 1/36 y 2/36) y debajo su mejor
respuesta **Maxⁿ** (maximiza su propia utilidad).  El efecto de cada
rival se suma de forma independiente sobre el estado tras mi jugada.
Nivel 2 (si queda tiempo): mi siguiente tiro para los mejores planes.

Es *anytime*: se profundiza por niveles (top 3, top 8, seguimiento) y,
si se agota el presupuesto, se conserva el último nivel completo.  No
usa el generador aleatorio del servidor: los dados se enumeran.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field

from server.ai.dice import OUTCOMES, P_PAIR_3_TRIES, TOTAL
from server.ai.evaluate import scores, utility
from server.ai.state import (GameState, Plan, none_on_board, release,
                             turn_plans)
from server.board_rules import GOAL, JAIL

DEFAULT_BUDGET_MS: float = float(os.getenv("AI_SEARCH_MS", "300"))
_TIERS: tuple[int, ...] = (3, 8)
_FOLLOW_TOP: int = 3
_FOLLOW_WEIGHT: float = 0.35   # mi próximo tiro llega tras los rivales


@dataclass
class Option:
    plan: Plan
    value: float            # utilidad esperada (último nivel completo)
    static: float           # utilidad inmediata del estado resultante
    searched: bool = False


@dataclass
class SearchResult:
    options: list[Option]   # mejor primero
    depth: int = 0          # 0 estática, 1 respuestas rivales, 2 seguimiento
    nodes: int = 0
    elapsed_ms: float = 0.0
    timed_out: bool = False
    stats: dict = field(default_factory=dict)

    @property
    def best(self) -> Plan:
        return self.options[0].plan


class _Timeout(Exception):
    pass


class _Clock:
    def __init__(self, budget_ms: float) -> None:
        self.deadline = time.perf_counter() + budget_ms / 1000.0
        self.nodes = 0

    def tick(self) -> None:
        self.nodes += 1
        if time.perf_counter() > self.deadline:
            raise _Timeout


def _rival_reply(state: GameState, rival: str, me: int, base: float,
                 clock: _Clock) -> float:
    """Utilidad esperada (para mí) tras el turno de *rival*."""
    toks = state.of(rival)
    if all(p == GOAL for p in toks):
        return base
    if none_on_board(toks):  # 3 intentos de sacar par
        acc = sum(utility(scores(release(state, rival, pair)[0]), me)
                  for pair in range(1, 7))
        return (1 - P_PAIR_3_TRIES) * base + P_PAIR_3_TRIES * acc / 6
    jailed, k = JAIL in toks, state.order.index(rival)
    acc = 0.0
    for dice, weight in OUTCOMES:
        clock.tick()
        if jailed and dice[0] == dice[1]:   # salida obligatoria con par
            value = utility(scores(release(state, rival, dice[0])[0]), me)
        else:
            best_vec, best_u = None, None
            for plan in turn_plans(state, rival, dice):
                vec = scores(plan.state)
                u = utility(vec, k)
                if best_u is None or u > best_u:
                    best_vec, best_u = vec, u
            value = base if best_vec is None else utility(best_vec, me)
        acc += weight * value
    return acc / TOTAL


def _after_rivals(state: GameState, color: str, clock: _Clock) -> float:
    me = state.order.index(color)
    base = utility(scores(state), me)
    return base + sum(_rival_reply(state, rival, me, base, clock) - base
                      for rival in state.rivals_after(color))


def _follow_up(state: GameState, color: str, clock: _Clock) -> float:
    """Ganancia esperada con mi siguiente tiro (política voraz)."""
    me = state.order.index(color)
    base = utility(scores(state), me)
    jailed = JAIL in state.of(color)
    acc = 0.0
    for dice, weight in OUTCOMES:
        clock.tick()
        if jailed and dice[0] == dice[1]:
            value = utility(scores(release(state, color, dice[0])[0]), me)
        else:
            vals = [utility(scores(p.state), me)
                    for p in turn_plans(state, color, dice)]
            value = max(vals) if vals else base
        acc += weight * value
    return acc / TOTAL - base


def search(state: GameState, color: str, dice, remaining=None,
           budget_ms: float | None = None) -> SearchResult | None:
    """Mejor plan para *color* con los dados dados (``None`` sin jugadas)."""
    start = time.perf_counter()
    plans = turn_plans(state, color, dice, remaining)
    if not plans:
        return None
    me = state.order.index(color)
    options = [Option(p, 0.0, utility(scores(p.state), me)) for p in plans]
    for o in options:
        o.value = o.static
    options.sort(key=lambda o: o.static, reverse=True)
    result = SearchResult(options)
    if len(options) > 1 and not options[0].plan.state.has_won(color):
        clock = _Clock(DEFAULT_BUDGET_MS if budget_ms is None else budget_ms)
        _deepen(result, color, dice, remaining, clock)
        result.nodes = clock.nodes
    result.elapsed_ms = (time.perf_counter() - start) * 1000.0
    return result


def _deepen(result: SearchResult, color: str, dice, remaining,
            clock: _Clock) -> None:
    opts = result.options
    try:
        for tier in _TIERS:
            batch = [o for o in opts[:tier] if not o.searched]
            values = [_after_rivals(o.plan.state, color, clock) for o in batch]
            for o, v in zip(batch, values):     # el nivel terminó completo
                o.value, o.searched = v, True
            result.depth = 1
            _rank(result)
            if tier >= len(opts):
                break
        top = [o for o in opts if o.searched][:_FOLLOW_TOP]
        pair = len(dice) == 2 and dice[0] == dice[1]
        weight = 1.0 if pair else _FOLLOW_WEIGHT    # con par relanzo ya
        gains = [_follow_up(o.plan.state, color, clock) for o in top]
        for o, g in zip(top, gains):
            o.value += weight * g
        result.depth = 2
        _rank(result)
    except _Timeout:
        result.timed_out = True


def _rank(result: SearchResult) -> None:
    """Planes analizados primero (por valor); el resto, por valor estático."""
    result.options.sort(key=lambda o: (o.searched, o.value if o.searched
                                       else o.static), reverse=True)
