# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/advisor_ai.py – Recomendador de jugadas para Parqués.
"""
Evalúa todas las jugadas legales dado el estado del tablero y los
dados actuales, y devuelve la mejor jugada junto con una justificación
en español.

Prioridad de jugadas (según SPEC.md §5):
  1. Coronar ficha (llegar a la Meta).
  2. Capturar ficha rival.
  3. Llegar a una casilla segura (incluye entrar al pasillo propio).
  4. Salir de la cárcel.
  5. Avanzar la ficha más adelantada **sin arriesgar**.

Dentro de cada categoría se resta una penalización por riesgo (rivales
que alcanzan la casilla destino, ver ``advisor_risk``) y se premia
escapar de una casilla amenazada.  La penalización está acotada para
que nunca cambie el orden entre categorías.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

from server.advisor_risk import escapes_threat, rivals_at, threat_at
from server.board_engine import (
    GOAL,
    JAIL,
    _ALL_SAFE,
    _EXITS,
    BoardEngine,
    compute_destination,
)
from server.board_rules import progress_ratio

# Prioridades base (mayor = mejor); separadas por 20 puntos
_PRIO = {"crown": 100, "capture": 80, "safe": 60, "jail": 40, "advance": 20}
_RISK_STEP, _RISK_CAP, _ESCAPE_BONUS = 5, 15, 5

CATEGORY_LABEL = {"crown": "Coronar", "capture": "Captura", "safe": "Seguro",
                  "jail": "Salir de cárcel", "advance": "Avanzar"}
_WHY = {
    "crown": "coronar es la máxima prioridad: acerca la victoria",
    "capture": "capturar va antes que asegurar o avanzar y retrasa al rival",
    "safe": "no hay coronación ni captura disponible y la ficha queda "
            "protegida",
    "jail": "no hay jugadas de mayor prioridad y sacar fichas te da más "
            "opciones de juego",
    "advance": "no hay capturas, seguros ni salidas; se adelanta la ficha "
               "más avanzada con el menor riesgo",
}
_COLOR_ES = {"red": "Rojo", "green": "Verde", "blue": "Azul",
             "yellow": "Amarillo"}

# _compute_destination es el mismo cálculo del validador (board_rules)
# para garantizar sincronización 100% entre recomendador y servidor.
_compute_destination = compute_destination


@dataclass
class Move:
    """Jugada candidata."""
    token_index: int
    origin: int
    destination: int
    dice_value: int
    priority: int
    reason: str
    category: str = "advance"
    risk: int = 0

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


def _classify(engine: BoardEngine, color: str, idx: int, origin: int,
              dest: int, dv: int) -> Move:
    """Construye la jugada con su categoría, riesgo y razón."""
    n = idx + 1
    if dest == GOAL:
        return Move(idx, origin, dest, dv, _PRIO["crown"],
                    f"Coronar ficha {n}: llega a la Meta con el dado {dv}.",
                    "crown")
    risk = threat_at(engine, color, dest)
    penalty = min(_RISK_CAP, _RISK_STEP * risk)
    bonus = _ESCAPE_BONUS if escapes_threat(engine, color, origin, dest) else 0
    victims = [] if engine.is_safe_position(color, dest) \
        else rivals_at(engine, color, dest)
    if victims:
        names = ", ".join(_COLOR_ES.get(c, c) for c in victims)
        return Move(idx, origin, dest, dv, _PRIO["capture"] - penalty,
                    f"Capturar: la ficha {n} cae en la casilla {dest} con el "
                    f"dado {dv} y envía a {names} a la cárcel.",
                    "capture", risk)
    if dest >= 200:
        return Move(idx, origin, dest, dv, _PRIO["safe"] + bonus,
                    f"Mover la ficha {n} a su pasillo de llegada (dado {dv}): "
                    "allí ningún rival puede capturarla.", "safe")
    if dest in _ALL_SAFE:
        return Move(idx, origin, dest, dv, _PRIO["safe"] + bonus,
                    f"Mover la ficha {n} a la casilla segura {dest} "
                    f"(dado {dv}): queda protegida de capturas.", "safe")
    progress = progress_ratio(color, dest)
    prio = _PRIO["advance"] + int(progress * 10) + bonus - penalty
    escape = " y sale de una casilla amenazada" if bonus else ""
    return Move(idx, origin, dest, dv, prio,
                f"Avanzar ficha {n} de {origin} a {dest} (dado {dv}){escape}. "
                f"Progreso: {progress:.0%}.", "advance", risk)


def evaluate_moves(engine: BoardEngine, color: str, dice: tuple[int, int],
                   remaining: list[int] | None = None) -> list[Move]:
    """Genera y prioriza todas las jugadas legales (mejor primero).

    *remaining*: dados aún sin consumir en el turno (``None`` = ambos).
    """
    positions = engine.get_positions(color)
    both_left = remaining is None or len(remaining) == 2
    candidates: list[Move] = []
    for idx, origin in enumerate(positions):
        if origin in (GOAL, JAIL):
            continue
        for dv in _usable_values(dice, remaining):
            dest = _compute_destination(color, origin, dv)
            if dest is not None:
                candidates.append(_classify(engine, color, idx, origin,
                                            dest, dv))

    # Salida de cárcel: fichas en cárcel y pares sin usar
    jail_tokens = [i for i, p in enumerate(positions) if p == JAIL]
    if jail_tokens and dice[0] == dice[1] and both_left:
        i = jail_tokens[0]
        candidates.append(Move(
            i, JAIL, _EXITS[color], dice[0] + dice[1], _PRIO["jail"],
            f"Sacar ficha {i + 1} de la cárcel a la casilla de salida "
            f"{_EXITS[color]} con pares ({dice[0]},{dice[1]}).", "jail"))

    # Desempate estable: prioridad, luego ficha más adelantada
    candidates.sort(key=lambda m: (m.priority,
                                   progress_ratio(color, m.origin)
                                   if m.origin != JAIL else -1.0),
                    reverse=True)
    return candidates


def _risk_text(move: Move) -> str:
    if move.category in ("crown", "safe", "jail"):
        return "Sin riesgo: la casilla destino es protegida."
    if move.risk == 0:
        return "Sin riesgo: ningún rival la alcanza con su próximo tiro."
    return (f"Riesgo: queda al alcance de {move.risk} ficha(s) rival(es); "
            "aun así es la mejor opción disponible.")


def best_move(engine: BoardEngine, color: str, dice: tuple[int, int],
              remaining: list[int] | None = None) -> dict | None:
    """Mejor jugada con justificación en español (``None`` si no hay
    jugadas posibles con los dados pendientes)."""
    moves = evaluate_moves(engine, color, dice, remaining)
    if not moves:
        return None
    top = moves[0]
    n = len(moves)
    why = ("Es la única jugada legal." if n == 1 else
           f"Es la mejor de {n} jugadas legales porque {_WHY[top.category]}.")
    return {
        "token_index": top.token_index,
        "origin": top.origin,
        "destination": top.destination,
        "dice_value": top.dice_value,
        "reason": f"{top.reason} {why} {_risk_text(top)}",
        "summary": top.reason,
        "category": top.category,
        "label": CATEGORY_LABEL[top.category],
        "risk": top.risk,
        "alternatives": n,
    }
