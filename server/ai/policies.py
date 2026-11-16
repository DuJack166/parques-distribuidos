# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/ai/policies.py – Políticas de decisión de los Bots.
"""Dos niveles de dificultad sobre el mismo generador de planes legales.

* ``NormalPolicy`` (oportunista): mira solo el resultado inmediato de
  cada plan: captura evidente > coronar > llegar a seguro > avanzar la
  ficha más adelantada, evitando quedar expuesta.  Con probabilidad
  20 % juega la segunda mejor opción, si existe.
* ``HardPolicy``: búsqueda Expecti-Maxⁿ (``search``).

Ninguna conoce información oculta: reciben el estado público y los
dados ya lanzados, y usan su propio ``random.Random`` (no el del
servidor).
"""
from __future__ import annotations

import random

from server.ai.evaluate import evaluate, state_threat
from server.ai.search import search
from server.ai.state import GameState, Plan, crown, turn_plans
from server.board_rules import _ALL_SAFE, COMMON_TRACK, GOAL, progress_ratio

NORMAL, HARD = "normal", "hard"
DIFFICULTIES: tuple[str, ...] = (NORMAL, HARD)
SECOND_BEST_RATE: float = 0.20


def opportunist_score(color: str, plan: Plan) -> float:
    """Puntaje inmediato de un plan para el Bot Normal."""
    after = plan.state.of(color)
    score = 0.0
    for m in plan.moves:
        score += 50.0 * len(m.captured)
        if m.dest == GOAL:
            score += 40.0
        elif m.dest >= COMMON_TRACK or m.dest in _ALL_SAFE:
            score += 15.0
    for token in {m.token for m in plan.moves}:
        pos = after[token]
        score += 10.0 * progress_ratio(color, pos)      # la más adelantada
        score -= 30.0 * state_threat(plan.state, color, pos)
    return score


class NormalPolicy:
    """Jugador oportunista con un 20 % de segundas mejores jugadas."""
    difficulty = NORMAL

    def __init__(self, rng: random.Random | None = None,
                 second_best_rate: float = SECOND_BEST_RATE) -> None:
        self.rng = rng or random.Random()
        self.second_best_rate = second_best_rate

    def ranked(self, state: GameState, color: str, dice,
               remaining=None) -> list[Plan]:
        plans = turn_plans(state, color, dice, remaining)
        return sorted(plans, key=lambda p: opportunist_score(color, p),
                      reverse=True)

    def choose(self, state: GameState, color: str, dice,
               remaining=None) -> Plan | None:
        plans = self.ranked(state, color, dice, remaining)
        if not plans:
            return None
        if len(plans) > 1 and self.rng.random() < self.second_best_rate:
            return plans[1]
        return plans[0]

    def choose_crown(self, state: GameState, color: str, crownable) -> int:
        """Premio de 3 pares: corona la ficha que más recorrido ahorra."""
        toks = state.of(color)
        return min(crownable, key=lambda i: progress_ratio(color, toks[i]))


class HardPolicy:
    """Jugador estratégico: Expecti-Maxⁿ con presupuesto de tiempo."""
    difficulty = HARD

    def __init__(self, budget_ms: float | None = None) -> None:
        self.budget_ms = budget_ms
        self.last = None    # último SearchResult (diagnóstico)

    def choose(self, state: GameState, color: str, dice,
               remaining=None) -> Plan | None:
        self.last = search(state, color, dice, remaining, self.budget_ms)
        return self.last.best if self.last else None

    def choose_crown(self, state: GameState, color: str, crownable) -> int:
        return max(crownable,
                   key=lambda i: evaluate(crown(state, color, i), color))


def make_policy(difficulty: str, rng: random.Random | None = None,
                budget_ms: float | None = None):
    if difficulty == HARD:
        return HardPolicy(budget_ms)
    return NormalPolicy(rng)
