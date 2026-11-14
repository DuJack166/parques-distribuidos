# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# client/ui_renderer.py – Funciones de dibujo del tablero Pygame.
"""
Dibuja el tablero de Parqués: casillas perimetrales (resaltando
seguros y salidas), cárceles, pasillos de color, meta central y
fichas en sus posiciones según el estado recibido del servidor.
"""
from __future__ import annotations

import pygame

from client.ui_constants import (
    WIN_W, WIN_H, TOKEN_R, PANEL_X, PANEL_W,
    WHITE, BLACK, GRAY, DGRAY, BG, BOARD_BG, SAFE_CLR,
    META_CLR, OUTLINE, COLOR_MAP, COLOR_LIGHT, COLOR_NAMES,
    EXITS, SAFES, ALL_SAFE, PERIMETER, JAIL, GOAL,
    hallway_coords, jail_rect, pos_to_px, _CX, _CY, _S,
    stacking_offset, STACKED_TOKEN_R,
)

_CELL_R = 14  # radio visual de casilla


def draw_board(surface: pygame.Surface) -> None:
    """Dibuja tablero estático (casillas, cárceles, pasillos, meta)."""
    surface.fill(BG)
    _draw_jails(surface)
    _draw_hallways(surface)
    _draw_meta(surface)
    _draw_perimeter(surface)


def _draw_perimeter(surface: pygame.Surface) -> None:
    """Dibuja las 68 casillas perimetrales con líneas de conexión."""
    # Líneas de conexión
    for i in range(68):
        p1 = PERIMETER[i]
        p2 = PERIMETER[(i + 1) % 68]
        pygame.draw.line(surface, DGRAY, p1, p2, 2)
    # Casillas
    exit_set = set(EXITS.values())
    exit_color = {v: k for k, v in EXITS.items()}
    for i, (cx, cy) in enumerate(PERIMETER):
        if i in exit_set:
            col = COLOR_MAP[exit_color[i]]
            pygame.draw.circle(surface, col, (cx, cy), _CELL_R + 2)
            pygame.draw.circle(surface, WHITE, (cx, cy), _CELL_R)
            pygame.draw.circle(surface, col, (cx, cy), _CELL_R, 2)
        elif i in SAFES:
            pygame.draw.circle(surface, SAFE_CLR, (cx, cy), _CELL_R)
            pygame.draw.circle(surface, OUTLINE, (cx, cy), _CELL_R, 1)
            _draw_star(surface, cx, cy, 5, DGRAY)
        else:
            pygame.draw.circle(surface, WHITE, (cx, cy), _CELL_R)
            pygame.draw.circle(surface, OUTLINE, (cx, cy), _CELL_R, 1)


def _draw_star(s: pygame.Surface, x: int, y: int, r: int, c: tuple) -> None:
    """Estrella pequeña para casillas seguro."""
    for dx, dy in [(-r, 0), (r, 0), (0, -r), (0, r)]:
        pygame.draw.line(s, c, (x, y), (x + dx, y + dy), 1)


def _draw_jails(surface: pygame.Surface) -> None:
    """Dibuja las 4 cárceles en las esquinas."""
    for color in ("red", "green", "yellow", "blue"):
        jx, jy, jw, jh = jail_rect(color)
        rect = pygame.Rect(jx, jy, jw, jh)
        pygame.draw.rect(surface, COLOR_LIGHT[color], rect, border_radius=8)
        pygame.draw.rect(surface, COLOR_MAP[color], rect, 2, border_radius=8)
        font = pygame.font.SysFont("arial", 13, bold=True)
        lbl = font.render(COLOR_NAMES[color], True, COLOR_MAP[color])
        surface.blit(lbl, (jx + jw // 2 - lbl.get_width() // 2, jy + 6))


def _draw_hallways(surface: pygame.Surface) -> None:
    """Dibuja los 4 pasillos de color (7 casillas cada uno)."""
    for color in ("red", "green", "yellow", "blue"):
        hw = hallway_coords(color)
        col = COLOR_LIGHT[color]
        out = COLOR_MAP[color]
        for i in range(len(hw) - 1):
            pygame.draw.line(surface, out, hw[i], hw[i + 1], 2)
        for cx, cy in hw:
            pygame.draw.circle(surface, col, (cx, cy), _CELL_R - 2)
            pygame.draw.circle(surface, out, (cx, cy), _CELL_R - 2, 1)


def _draw_meta(surface: pygame.Surface) -> None:
    """Dibuja la meta central."""
    cx, cy = round(_CX), round(_CY)
    pygame.draw.circle(surface, META_CLR, (cx, cy), 22)
    pygame.draw.circle(surface, OUTLINE, (cx, cy), 22, 2)
    font = pygame.font.SysFont("arial", 11, bold=True)
    lbl = font.render("META", True, DGRAY)
    surface.blit(lbl, (cx - lbl.get_width() // 2, cy - lbl.get_height() // 2))


# ── Fichas ──────────────────────────────────────────────────────────

def draw_tokens(
    surface: pygame.Surface,
    positions: dict[str, list[int]],
    drag_info: dict | None = None,
) -> None:
    """Dibuja las fichas de todos los jugadores en sus posiciones.

    Cuando varias fichas coinciden en la misma casilla se desplazan
    en una mini-cuadrícula (±7 px) con radio reducido para que
    todas sean visibles y clicables.
    """
    # Mapa de apilamiento: (color, pos) -> [idx, ...]
    stack_map: dict[tuple[str, int], list[int]] = {}
    for color, pos_list in positions.items():
        for idx, pos in enumerate(pos_list):
            stack_map.setdefault((color, pos), []).append(idx)
    for color, pos_list in positions.items():
        rgb = COLOR_MAP.get(color, BLACK)
        for idx, pos in enumerate(pos_list):
            if drag_info and drag_info.get("color") == color \
                    and drag_info.get("idx") == idx:
                continue
            key = (color, pos)
            stack = stack_map.get(key, [idx])
            si = stack.index(idx) if idx in stack else 0
            count = len(stack)
            dx, dy = stacking_offset(count, si)
            cx, cy = pos_to_px(color, pos, idx)
            r = STACKED_TOKEN_R if count > 1 else TOKEN_R
            _draw_single_token(surface, cx + dx, cy + dy, rgb, idx,
                               radius=r)
    # Ficha arrastrada (encima de todo)
    if drag_info and "mx" in drag_info:
        rgb = COLOR_MAP.get(drag_info["color"], BLACK)
        _draw_single_token(surface, drag_info["mx"], drag_info["my"],
                           rgb, drag_info["idx"], shadow=True)


def _draw_single_token(
    surface: pygame.Surface, x: int, y: int,
    rgb: tuple, idx: int, shadow: bool = False,
    radius: int = TOKEN_R,
) -> None:
    if shadow:
        pygame.draw.circle(surface, (0, 0, 0, 80), (x + 2, y + 2), radius + 1)
    pygame.draw.circle(surface, rgb, (x, y), radius)
    pygame.draw.circle(surface, WHITE, (x, y), radius, 2)
    font = pygame.font.SysFont("arial", 11, bold=True)
    lbl = font.render(str(idx), True, WHITE)
    surface.blit(lbl, (x - lbl.get_width() // 2, y - lbl.get_height() // 2))


# ── Panel lateral ───────────────────────────────────────────────────

def draw_panel(
    surface: pygame.Surface,
    my_color: str,
    current_turn: str,
    is_my_turn: bool,
    dice: dict | None,
    recommendation: dict | None,
    players: list[dict],
    message: str = "",
    stats_response: dict | None = None,
) -> None:
    """Dibuja el panel de información a la derecha del tablero."""
    x, w = PANEL_X, PANEL_W
    pygame.draw.rect(surface, WHITE, (x, 50, w, WIN_H - 60), border_radius=6)
    pygame.draw.rect(surface, GRAY, (x, 50, w, WIN_H - 60), 1, border_radius=6)
    y = 60
    _panel_text(surface, "PARQUES DISTRIBUIDO", x + 10, y, 16, True, DGRAY)
    y += 30
    # Turno
    turn_name = COLOR_NAMES.get(current_turn, "?")
    turn_rgb = COLOR_MAP.get(current_turn, DGRAY)
    _panel_text(surface, f"Turno: {turn_name}", x + 10, y, 14, True, turn_rgb)
    y += 25
    if is_my_turn:
        _panel_text(surface, "Es tu turno!", x + 10, y, 13, True, COLOR_MAP.get(my_color, BLACK))
    else:
        _panel_text(surface, "Esperando...", x + 10, y, 13, False, DGRAY)
    y += 30
    # Dados – Bug-3: emojis reemplazados por texto ASCII
    if dice:
        d = dice.get("dice", [0, 0])
        _panel_text(surface, f"Dados: [{d[0]}] [{d[1]}]", x + 10, y, 15, True, BLACK)
        y += 22
        if dice.get("extra_roll"):
            _panel_text(surface, "Pares! Lanza de nuevo", x + 10, y, 12, False, (180, 120, 0))
            y += 18
    y += 10
    # Bug-4: Recomendación IA con word-wrap
    if recommendation and is_my_turn:
        _panel_text(surface, ">> Recomendacion IA:", x + 10, y, 13, True, DGRAY)
        y += 20
        reason = recommendation.get("reason", "")
        y = _panel_wrap(surface, reason, x + 10, y, w - 20, 12, BLACK)
        y += 10
    # Jugadores
    _panel_text(surface, "Jugadores:", x + 10, y, 13, True, DGRAY)
    y += 20
    for p in players:
        pc = p.get("color", "")
        pn = p.get("username", "?")
        rgb = COLOR_MAP.get(pc, DGRAY)
        pygame.draw.circle(surface, rgb, (x + 20, y + 6), 6)
        _panel_text(surface, pn, x + 32, y, 12, False, BLACK)
        y += 18
    # Bug-4: panel de estadísticas
    if stats_response:
        y += 10
        _panel_text(surface, "-- Estadisticas --", x + 10, y, 13, True, DGRAY)
        y += 18
        user = stats_response.get("username", "?")
        total = stats_response.get("total_matches", 0)
        wins = stats_response.get("wins", 0)
        rate = stats_response.get("win_rate", 0.0)
        _panel_text(surface, f"Jugador: {user}", x + 10, y, 12, False, BLACK)
        y += 16
        _panel_text(surface, f"Partidas: {total}  Victorias: {wins}", x + 10, y, 12, False, BLACK)
        y += 16
        _panel_text(surface, f"Tasa: {rate:.0%}", x + 10, y, 12, False, BLACK)
        y += 16
    # Mensaje
    if message:
        y += 10
        _panel_wrap(surface, message, x + 10, y, w - 20, 12, (150, 30, 30))


def _panel_text(s, txt, x, y, sz, bold, col):
    f = pygame.font.SysFont("arial", sz, bold=bold)
    s.blit(f.render(txt, True, col), (x, y))


def _panel_wrap(s, txt, x, y, max_w, sz, col):
    f = pygame.font.SysFont("arial", sz)
    words = txt.split()
    line = ""
    for w in words:
        test = f"{line} {w}".strip()
        if f.size(test)[0] > max_w and line:
            s.blit(f.render(line, True, col), (x, y))
            y += f.get_height() + 2
            line = w
        else:
            line = test
    if line:
        s.blit(f.render(line, True, col), (x, y))
        y += f.get_height() + 2
    return y

