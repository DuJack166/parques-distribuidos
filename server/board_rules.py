# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/board_rules.py – Constantes geométricas y cálculo canónico de destino.
"""
Geometría del tablero (SPEC.md §1): 68 casillas perimetrales (0-67)
+ 4 pasillos de 7 casillas = 96 casillas.  Cárcel = -1, Meta = 100.

Codificación interna de pasillos: ``base + offset`` con offset 1..7
(rojo 201-207, verde 301-307, amarillo 401-407, azul 501-507).
"""
from __future__ import annotations

JAIL: int = -1
GOAL: int = 100

COMMON_TRACK: int = 68
HALLWAY_LEN: int = 7
TOKENS_PER_PLAYER: int = 4

# Casillas de Salida por color
_EXITS: dict[str, int] = {"red": 0, "yellow": 17, "blue": 34, "green": 51}

# Seguros intermedios (sin contar salidas)
_SAFES: frozenset[int] = frozenset({7, 12, 24, 29, 41, 46, 58, 63})

# Todas las casillas protegidas del circuito (12 seguros + 4 salidas)
_ALL_SAFE: frozenset[int] = _SAFES | frozenset(_EXITS.values())

# Casilla perimetral tras la cual el color gira hacia su pasillo
_HALLWAY_ENTRY: dict[str, int] = {
    "red": 63, "yellow": 12, "blue": 29, "green": 46,
}

# Base interna para codificar posiciones de pasillo
_HALLWAY_BASE: dict[str, int] = {
    "red": 200, "green": 300, "yellow": 400, "blue": 500,
}

VALID_COLORS: tuple[str, ...] = ("red", "yellow", "blue", "green")


def _hallway_step(color: str, steps: int) -> int | None:
    """Destino al avanzar *steps* casillas dentro del pasillo."""
    if steps == HALLWAY_LEN + 1:
        return GOAL
    if steps > HALLWAY_LEN + 1:
        return None
    return _HALLWAY_BASE[color] + steps


def compute_destination(color: str, origin: int, dice_value: int) -> int | None:
    """Calcula la casilla destino respetando pasillo y meta.

    Devuelve ``None`` si el movimiento es inválido (se pasa de la
    meta, o la ficha está en meta/cárcel).
    """
    if origin == JAIL or origin == GOAL or dice_value <= 0:
        return None

    # Ficha dentro de su pasillo
    if origin >= 200:
        return _hallway_step(color, origin % 100 + dice_value)

    steps_to_entry = (_HALLWAY_ENTRY[color] - origin) % COMMON_TRACK
    if steps_to_entry == 0:
        # Está justo en la casilla de entrada → gira al pasillo
        return _hallway_step(color, dice_value)
    if steps_to_entry < dice_value:
        # Cruza la entrada: el sobrante entra al pasillo
        return _hallway_step(color, dice_value - steps_to_entry)

    return (origin + dice_value) % COMMON_TRACK


def jail_release_count(jailed: int, pair_value: int) -> int:
    """Fichas que salen obligatoriamente de la cárcel con un par (toda la
    partida, también la primera salida): 1-1 y 6-6 sacan todas; 2-2…5-5
    sacan máximo 2."""
    return jailed if pair_value in (1, 6) else min(2, jailed)


def is_protected(color: str, position: int) -> bool:
    """¿Una ficha de *color* en *position* es inmune a capturas?"""
    return position in _ALL_SAFE or position == GOAL \
        or is_hallway_of(color, position)


def is_hallway_of(color: str, position: int) -> bool:
    """¿*position* pertenece al pasillo propio de *color*?"""
    base = _HALLWAY_BASE.get(color, -999)
    return base < position <= base + HALLWAY_LEN


# Recorrido total de una ficha: Salida → entrada (63) + pasillo (7) + Meta (1)
TOTAL_PATH: int = (_HALLWAY_ENTRY["red"] - _EXITS["red"]) + HALLWAY_LEN + 1  # 71


def progress_ratio(color: str, position: int) -> float:
    """Fracción del recorrido completada (0.0 cárcel → 1.0 meta),
    medida desde la Salida propia de *color*."""
    if position == JAIL:
        return 0.0
    if position == GOAL:
        return 1.0
    entry_steps = (_HALLWAY_ENTRY[color] - _EXITS[color]) % COMMON_TRACK
    if position >= 200:
        return (entry_steps + position % 100) / TOTAL_PATH
    return ((position - _EXITS[color]) % COMMON_TRACK) / TOTAL_PATH


# Regla del último tramo (SPEC §3): con 3 fichas en la Meta y la 4.ª en juego
# a 6 casillas o menos de coronar, el jugador lanza UN solo dado.
SINGLE_DIE_STEPS: int = 6


def steps_to_goal(color: str, position: int) -> int | None:
    """Casillas que le faltan a una ficha para llegar a la Meta (``None`` en la
    cárcel, 0 en la Meta).  Desde la Salida son ``TOTAL_PATH`` (71)."""
    if position == JAIL:
        return None
    if position == GOAL:
        return 0
    if position >= 200:
        return HALLWAY_LEN + 1 - position % 100
    to_entry = (_HALLWAY_ENTRY[color] - position) % COMMON_TRACK
    return to_entry + HALLWAY_LEN + 1


def single_die_turn(color: str, positions: list[int]) -> bool:
    """¿Este turno se lanza con un solo dado?  Solo si 3 fichas están en la
    Meta y la última, ya en juego, está a ``SINGLE_DIE_STEPS`` o menos."""
    if positions.count(GOAL) != TOKENS_PER_PLAYER - 1:
        return False
    last = next(p for p in positions if p != GOAL)
    left = steps_to_goal(color, last)
    return left is not None and left <= SINGLE_DIE_STEPS
