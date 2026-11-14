# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# client/ui_helpers.py – Utilidades UX: destinos válidos, botón IA, números de casilla.
"""
Funciones auxiliares para la interfaz de juego: cálculo de destinos
válidos para resaltado, botón de jugada recomendada y numeración
de casillas en el tablero.

El cliente solo usa ``compute_destination`` como función pura de
geometría para pre-visualización; toda validación real la hace
``server/board_engine.py``.
"""
from __future__ import annotations

import pygame

from server.board_engine import compute_destination, JAIL, GOAL
from client.ui_constants import (
    PANEL_X, WIN_H, PERIMETER,
    BTN_CLR, BTN_HOV, BTN_DIS, WHITE, DGRAY,
    COLOR_MAP, EXITS,
    pos_to_px,
)

# ── Constantes de layout ───────────────────────────────────────────

_CELL_R = 14
IA_BTN_RECT = (PANEL_X + 20, WIN_H - 178, 170, 28)


# ── Cálculo de destinos válidos ────────────────────────────────────

def compute_valid_dests(
    color: str,
    positions: list[int],
    remaining_dice: list[int],
) -> list[tuple[int, int]]:
    """Coordenadas (px) de TODOS los destinos validos del jugador."""
    if not remaining_dice:
        return []
    dice_vals = list(set(remaining_dice))
    if len(remaining_dice) == 2:
        dice_vals.append(remaining_dice[0] + remaining_dice[1])
    seen: set[int] = set()
    coords: list[tuple[int, int]] = []
    for pos in positions:
        if pos in (JAIL, GOAL):
            continue
        for dv in dice_vals:
            dest = compute_destination(color, pos, dv)
            if dest is not None and dest not in seen:
                seen.add(dest)
                coords.append(pos_to_px(color, dest, 0))
    return coords


def compute_token_dests(
    color: str,
    origin: int,
    remaining_dice: list[int],
) -> list[tuple[int, int]]:
    """Destinos validos (px) para UNA ficha especifica (durante drag)."""
    if origin in (JAIL, GOAL) or not remaining_dice:
        return []
    dice_vals = list(set(remaining_dice))
    if len(remaining_dice) == 2:
        dice_vals.append(remaining_dice[0] + remaining_dice[1])
    coords: list[tuple[int, int]] = []
    seen: set[int] = set()
    for dv in dice_vals:
        dest = compute_destination(color, origin, dv)
        if dest is not None and dest not in seen:
            seen.add(dest)
            coords.append(pos_to_px(color, dest, 0))
    return coords


# ── Dibujo: halos de destinos válidos ──────────────────────────────

def draw_highlights(
    surface: pygame.Surface,
    destinations: list[tuple[int, int]],
) -> None:
    """Dibuja halos verde brillante en destinos validos."""
    halo = (50, 220, 100)
    for x, y in destinations:
        pygame.draw.circle(surface, halo, (x, y), _CELL_R + 4, 3)


# ── Dibujo: números de casilla 0-67 ───────────────────────────────

def draw_cell_numbers(surface: pygame.Surface) -> None:
    """Dibuja numeros 0-67 junto a cada casilla perimetral."""
    font = pygame.font.SysFont("arial", 8)
    for i, (cx, cy) in enumerate(PERIMETER):
        lbl = font.render(str(i), True, DGRAY)
        surface.blit(lbl, (cx - lbl.get_width() // 2,
                           cy + _CELL_R + 2))


# ── Dibujo: flechas de sentido en salidas ──────────────────────────

def draw_exit_arrows(surface: pygame.Surface) -> None:
    """Dibuja flechas indicando sentido de giro en las 4 salidas."""
    font = pygame.font.SysFont("arial", 10, bold=True)
    for color, cell in EXITS.items():
        cx, cy = PERIMETER[cell]
        lbl = font.render(">>", True, COLOR_MAP.get(color, DGRAY))
        surface.blit(lbl, (cx + _CELL_R + 3, cy - 5))


# ── Dibujo: botón [IA] Jugada Recomendada ──────────────────────────

def draw_ia_button(
    surface: pygame.Surface,
    active: bool,
) -> None:
    """Dibuja el boton [IA] Hacer Jugada Recomendada."""
    bx, by, bw, bh = IA_BTN_RECT
    mx, my = pygame.mouse.get_pos()
    rect = pygame.Rect(bx, by, bw, bh)
    hov = rect.collidepoint(mx, my) and active
    fill = BTN_HOV if hov else (BTN_CLR if active else BTN_DIS)
    pygame.draw.rect(surface, fill, rect, border_radius=6)
    f = pygame.font.SysFont("arial", 11, bold=True)
    lbl = f.render("[IA] Jugada Recomendada", True, WHITE)
    surface.blit(lbl, (bx + bw // 2 - lbl.get_width() // 2,
                       by + bh // 2 - lbl.get_height() // 2))

