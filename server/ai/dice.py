# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/ai/dice.py – 36 combinaciones de dos dados y probabilidades exactas.
"""Probabilidades de captura calculadas con movimientos legales reales.

Cada tiro ordenado ``(d1, d2)`` es un bit (0..35).  Para una ficha de
*color* en la casilla *origen*, ``reach`` da, por cada casilla común,
la máscara de los tiros con los que esa ficha puede **terminar un
movimiento** allí usando ``d1``, ``d2`` o ``d1 + d2`` (las tres formas
que permite el servidor).  Usa ``compute_destination``: respeta el giro
al pasillo propio y que nadie recorre pasillos ajenos.

``P(captura) = popcount(máscara) / 36`` es exacta para el primer tiro;
el re-tiro por pares y la salida de la cárcel se añaden como términos
explícitos (ver ``capture_prob``).
"""
from __future__ import annotations

from functools import lru_cache

from server.board_rules import (_EXITS, COMMON_TRACK, GOAL, JAIL,
                                compute_destination)

# Los 36 tiros ordenados y los 21 resultados distintos con su peso
ROLLS: tuple[tuple[int, int], ...] = tuple(
    (a, b) for a in range(1, 7) for b in range(1, 7))
OUTCOMES: tuple[tuple[tuple[int, int], int], ...] = tuple(
    ((a, b), 1 if a == b else 2) for a in range(1, 7) for b in range(a, 7))
TOTAL: int = len(ROLLS)  # 36
PAIR_MASK: int = sum(1 << i for i, (a, b) in enumerate(ROLLS) if a == b)
P_PAIR: float = 6 / TOTAL
P_PAIR_3_TRIES: float = 1 - (1 - P_PAIR) ** 3  # 3 intentos de cárcel


@lru_cache(maxsize=None)
def reach(color: str, origin: int) -> tuple[int, ...]:
    """Máscaras de tiros por casilla común (0..67) para una ficha de
    *color* en *origin* (casilla común)."""
    masks = [0] * COMMON_TRACK
    for bit, (a, b) in enumerate(ROLLS):
        for dv in {a, b, a + b}:
            dest = compute_destination(color, origin, dv)
            if dest is not None and 0 <= dest < COMMON_TRACK:
                masks[dest] |= 1 << bit
    return tuple(masks)


def hit_mask(color: str, positions, square: int) -> int:
    """Tiros con los que alguna ficha de *color* cae en *square*."""
    mask = 0
    for pos in positions:
        if 0 <= pos < COMMON_TRACK:
            mask |= reach(color, pos)[square]
    return mask


def hits(color: str, positions, square: int) -> int:
    """Número de tiros (de 36) con los que *color* cae en *square*."""
    return hit_mask(color, positions, square).bit_count()


def capture_prob(color: str, positions, square: int) -> float:
    """P(*color* captura en su próximo turno una ficha en *square*).

    *square* debe ser una casilla común no protegida.  Suma:
    * el primer tiro (exacto: tiros favorables / 36);
    * el tiro extra cuando saca un par que no captura (se aproxima con
      las mismas posiciones);
    * si tiene fichas en la cárcel: sacar par (1 tiro, o 3 intentos si
      no tiene fichas en juego) y capturar desde su Salida al relanzar.
    """
    mask = hit_mask(color, positions, square)
    p = mask.bit_count() / TOTAL
    p += ((PAIR_MASK & ~mask).bit_count() / TOTAL) * p
    if JAIL in positions:
        from_exit = reach(color, _EXITS[color])[square].bit_count() / TOTAL
        if from_exit:
            idle = all(q in (JAIL, GOAL) for q in positions)
            release = P_PAIR_3_TRIES if idle else P_PAIR
            p = 1 - (1 - p) * (1 - release * from_exit)
    return min(1.0, p)


def combine(probabilities) -> float:
    """P(al menos un suceso) para sucesos independientes."""
    miss = 1.0
    for p in probabilities:
        miss *= 1.0 - p
    return 1.0 - miss
