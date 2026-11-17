# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/advisor_ai.py – Recomendador de jugadas (fachada del motor estratégico).
"""API histórica del recomendador sobre el motor nuevo (``server/ai``).

* ``best_move`` devuelve la recomendación del motor **Difícil**
  (Expecti-Maxⁿ con probabilidades exactas sobre los 36 tiros); las
  claves ``token_index, origin, destination, dice_value, reason…``
  describen la primera jugada del plan recomendado.
* ``evaluate_moves`` lista las jugadas legales sueltas (un dado o la
  suma) con su categoría; se usa para validar la sincronía con
  ``BoardEngine``.

La salida de la cárcel no es una jugada: con pares es obligatoria y
automática (``BoardEngine.release_from_jail``).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

from server.advisor_risk import rivals_at, threat_at
from server.ai import explain
from server.ai.recommender import recommend
from server.ai.state import Move as PlanMove
from server.ai.state import from_engine
from server.board_engine import GOAL, JAIL, BoardEngine, compute_destination
from server.board_rules import progress_ratio

# Orden de categorías para listar jugadas sueltas (mayor = primero)
_PRIO = {"crown": 100, "capture": 80, "safe": 60, "advance": 20}
CATEGORY_LABEL = explain.CATEGORY_LABEL


@dataclass
class Move:
    """Jugada legal suelta."""
    token_index: int
    origin: int
    destination: int
    dice_value: int
    priority: int
    reason: str
    category: str = "advance"
    risk: int = 0   # fichas rivales que la alcanzan con su próximo tiro

    def to_dict(self) -> dict:
        return asdict(self)


def _usable_values(dice: tuple[int, int],
                   remaining: list[int] | None) -> list[int]:
    """Cada dado pendiente y, si quedan los dos, su suma."""
    if remaining is None:
        remaining = [dice[0], dice[1]]
    values = list(dict.fromkeys(remaining))
    if len(remaining) == 2:
        values.append(remaining[0] + remaining[1])
    return values


def evaluate_moves(engine: BoardEngine, color: str, dice: tuple[int, int],
                   remaining: list[int] | None = None) -> list[Move]:
    """Jugadas legales sueltas, ordenadas por categoría y avance."""
    out: list[Move] = []
    for idx, origin in enumerate(engine.get_positions(color)):
        if origin in (GOAL, JAIL) or engine.locked_token(color) == idx:
            continue
        for dv in _usable_values(dice, remaining):
            dest = compute_destination(color, origin, dv)
            if dest is None:
                continue
            victims = () if engine.is_safe_position(color, dest) \
                else tuple(rivals_at(engine, color, dest))
            pm = PlanMove(idx, origin, dest, dv, victims)
            cat = explain.category_of((pm,))
            risk = threat_at(engine, color, dest)
            out.append(Move(idx, origin, dest, dv, _PRIO[cat] - min(15, 5 * risk),
                            explain.short_option((pm,), dice) + ".", cat, risk))
    out.sort(key=lambda m: (m.priority, progress_ratio(color, m.origin)),
             reverse=True)
    return out


def best_move(engine: BoardEngine, color: str, dice: tuple[int, int],
              remaining: list[int] | None = None, order=None,
              budget_ms: float | None = None) -> dict | None:
    """Recomendación del motor estratégico (``None`` sin jugadas)."""
    return recommend(from_engine(engine, order), color, dice, remaining,
                     budget_ms)
