# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# client/ui_constants.py – Constantes visuales y geometría del tablero Pygame.
"""
Centraliza paleta de colores, dimensiones y coordenadas (x, y) en
píxeles de las 68 casillas perimetrales, pasillos, cárceles y meta.

La ruta perimetral se distribuye sobre un polígono en forma de cruz
con 12 aristas: 8 aristas de 7 celdas (bordes de brazo) y 4 aristas
de 3 celdas (puntas de brazo).  Total = 8×7 + 4×3 = 68. ✓
"""
from __future__ import annotations

# ── Ventana ─────────────────────────────────────────────────────────

WIN_W, WIN_H = 1060, 720
FPS = 30
TOKEN_R = 12
PANEL_X = 640          # Inicio del panel lateral derecho
PANEL_W = WIN_W - PANEL_X - 10

# ── Paleta RGB ──────────────────────────────────────────────────────

WHITE, BLACK = (255, 255, 255), (0, 0, 0)
GRAY, DGRAY  = (200, 200, 200), (100, 100, 100)
BG       = (235, 232, 222)
BOARD_BG = (248, 244, 228)
SAFE_CLR = (255, 245, 157)
META_CLR = (210, 210, 230)
BTN_CLR  = (70, 130, 240)
BTN_HOV  = (50, 110, 220)
BTN_DIS  = (160, 160, 160)
OUTLINE  = (80, 80, 80)

COLOR_MAP = {
    "red": (215, 48, 39), "green": (46, 160, 67),
    "yellow": (220, 190, 30), "blue": (55, 80, 220),
}
COLOR_LIGHT = {
    "red": (255, 190, 190), "green": (185, 245, 185),
    "yellow": (255, 255, 185), "blue": (185, 200, 255),
}
COLOR_NAMES = {
    "red": "Rojo", "green": "Verde", "yellow": "Amarillo", "blue": "Azul",
}

# ── Casillas especiales (lógicas) ──────────────────────────────────

EXITS  = {"red": 0, "yellow": 17, "blue": 34, "green": 51}
SAFES: frozenset[int] = frozenset({7, 12, 24, 29, 41, 46, 58, 63})
ALL_SAFE = SAFES | frozenset(EXITS.values())
HALLWAY_BASE = {"red": 200, "green": 300, "yellow": 400, "blue": 500}
JAIL, GOAL = -1, 100

# ── Geometría del tablero (polígono cruz) ──────────────────────────

_S  = 35            # Espaciado entre celdas (px)
_CX, _CY = 318, 360  # Centro del tablero
_W  = 1.5 * _S       # Medio-ancho del brazo  (52.5)
_L  = 8.5 * _S       # Medio-largo del brazo (297.5)

# 12 vértices del polígono cruz (sentido anti-horario de recorrido)
_V = [
    (_CX - _W, _CY - _W),  # 0  junct sup-izq  (RED exit)
    (_CX - _L, _CY - _W),  # 1  brazo-izq arr-izq
    (_CX - _L, _CY + _W),  # 2  brazo-izq abj-izq
    (_CX - _W, _CY + _W),  # 3  junct inf-izq   (YELLOW exit)
    (_CX - _W, _CY + _L),  # 4  brazo-inf abj-izq
    (_CX + _W, _CY + _L),  # 5  brazo-inf abj-der
    (_CX + _W, _CY + _W),  # 6  junct inf-der   (BLUE exit)
    (_CX + _L, _CY + _W),  # 7  brazo-der abj-der
    (_CX + _L, _CY - _W),  # 8  brazo-der arr-der
    (_CX + _W, _CY - _W),  # 9  junct sup-der   (GREEN exit)
    (_CX + _W, _CY - _L),  # 10 brazo-sup arr-der
    (_CX - _W, _CY - _L),  # 11 brazo-sup arr-izq
]

_EDGES = [
    (_V[0],  _V[1],  7),   #  0- 6  borde sup brazo izq  (→ izq)
    (_V[1],  _V[2],  3),   #  7- 9  punta izquierda      (↓)
    (_V[2],  _V[3],  7),   # 10-16  borde inf brazo izq  (→ der)
    (_V[3],  _V[4],  7),   # 17-23  borde izq brazo inf  (↓)
    (_V[4],  _V[5],  3),   # 24-26  punta inferior       (→ der)
    (_V[5],  _V[6],  7),   # 27-33  borde der brazo inf  (↑)
    (_V[6],  _V[7],  7),   # 34-40  borde inf brazo der  (→ der)
    (_V[7],  _V[8],  3),   # 41-43  punta derecha        (↑)
    (_V[8],  _V[9],  7),   # 44-50  borde sup brazo der  (→ izq)
    (_V[9],  _V[10], 7),   # 51-57  borde der brazo sup  (↑)
    (_V[10], _V[11], 3),   # 58-60  punta superior       (→ izq)
    (_V[11], _V[0],  7),   # 61-67  borde izq brazo sup  (↓)
]


def _build_perimeter() -> list[tuple[int, int]]:
    """68 coordenadas (px) del perímetro del tablero."""
    coords: list[tuple[int, int]] = []
    for (x1, y1), (x2, y2), n in _EDGES:
        for i in range(n):
            t = (i + 0.5) / n
            coords.append((round(x1 + (x2 - x1) * t),
                            round(y1 + (y2 - y1) * t)))
    return coords


PERIMETER: list[tuple[int, int]] = _build_perimeter()


def hallway_coords(color: str) -> list[tuple[int, int]]:
    """7 coordenadas del pasillo de *color* (casilla interna 1..7)."""
    cx, cy = _CX, _CY
    margin = _S * 0.8
    if color == "red":
        return [(round(cx), round(cy - _L + margin + i * (_L - _W - margin) / 7))
                for i in range(1, 8)]
    if color == "yellow":
        return [(round(cx - _L + margin + i * (_L - _W - margin) / 7), round(cy))
                for i in range(1, 8)]
    if color == "blue":
        return [(round(cx), round(cy + _L - margin - i * (_L - _W - margin) / 7))
                for i in range(1, 8)]
    return [(round(cx + _L - margin - i * (_L - _W - margin) / 7), round(cy))
            for i in range(1, 8)]


def jail_rect(color: str) -> tuple[int, int, int, int]:
    """(x, y, w, h) de la zona visual de la cárcel."""
    s = round(_L - _W - _S * 0.5)
    jx = round(_CX - _L)
    jy = round(_CY - _L)
    if color == "red":    return (jx, jy, s, s)
    if color == "yellow":  return (jx, round(_CY + _W + _S * 0.5), s, s)
    if color == "blue":
        return (round(_CX + _W + _S * 0.5),
                round(_CY + _W + _S * 0.5), s, s)
    return (round(_CX + _W + _S * 0.5), jy, s, s)


def jail_center(color: str, idx: int) -> tuple[int, int]:
    """Centro (px) de la ficha *idx* en la cárcel de *color*."""
    jx, jy, jw, jh = jail_rect(color)
    off = [(jw // 3, jh // 3), (2 * jw // 3, jh // 3),
           (jw // 3, 2 * jh // 3), (2 * jw // 3, 2 * jh // 3)]
    ox, oy = off[idx % 4]
    return (jx + ox, jy + oy)


def pos_to_px(color: str, pos: int, idx: int = 0) -> tuple[int, int]:
    """Posición lógica del engine → coordenada píxel en pantalla."""
    if pos == JAIL:
        return jail_center(color, idx)
    if pos == GOAL:
        return (round(_CX), round(_CY))
    if pos >= 200:
        offset = pos % 100
        hw = hallway_coords(color)
        if 1 <= offset <= 7:
            return hw[offset - 1]
        return (round(_CX), round(_CY))
    if 0 <= pos < 68:
        return PERIMETER[pos]
    return (round(_CX), round(_CY))


def stacking_offset(count: int, stack_idx: int) -> tuple[int, int]:
    """Desplazamiento (dx, dy) para desapilar fichas en la misma casilla.

    Distribuye hasta 4 fichas en una mini-cuadrícula 2x2 con ±7 px.
    """
    if count <= 1:
        return (0, 0)
    _GRID = [(-7, -7), (7, -7), (-7, 7), (7, 7)]
    return _GRID[stack_idx % 4]


STACKED_TOKEN_R = TOKEN_R - 2
