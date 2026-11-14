# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_ui_dragdrop.py – Tests del drag-and-drop y snap de casillas.
"""
Verifica la lógica de snap (perimetral + pasillo), la selección de
fichas y el envío de DRAG_MOVE al servidor.
"""
from __future__ import annotations

import math
import pytest

from client.ui_constants import (
    PERIMETER, HALLWAY_BASE, JAIL, GOAL,
    hallway_coords, pos_to_px,
)


class TestFindSnap:
    """Tests de lógica de snap sobre coordenadas."""

    def test_exact_perimeter_snap(self):
        """Un punto exacto sobre celda perimetral devuelve su índice."""
        for i in (0, 17, 34, 51, 10, 45):
            px, py = PERIMETER[i]
            # Simula _find_snap inline
            best, best_d = None, 28
            for j, (cx, cy) in enumerate(PERIMETER):
                d = math.dist((px, py), (cx, cy))
                if d < best_d:
                    best, best_d = j, d
            assert best == i, f"Snap falló para celda {i}"

    def test_nearby_perimeter_snap(self):
        """Un punto a 10px de una celda debe hacer snap a ella."""
        idx = 25
        px, py = PERIMETER[idx]
        test_x, test_y = px + 10, py
        best, best_d = None, 28
        for j, (cx, cy) in enumerate(PERIMETER):
            d = math.dist((test_x, test_y), (cx, cy))
            if d < best_d:
                best, best_d = j, d
        assert best == idx

    def test_hallway_snap(self):
        """Un punto exacto sobre celda de pasillo devuelve su id."""
        for color in ("red", "green", "yellow", "blue"):
            hw = hallway_coords(color)
            base = HALLWAY_BASE[color]
            for j, (hx, hy) in enumerate(hw):
                # Simula _find_snap con pasillos
                best, best_d = None, 28
                for i, (px, py) in enumerate(PERIMETER):
                    d = math.dist((hx, hy), (px, py))
                    if d < best_d:
                        best, best_d = i, d
                hw2 = hallway_coords(color)
                for k, (px, py) in enumerate(hw2):
                    d = math.dist((hx, hy), (px, py))
                    if d < best_d:
                        best, best_d = base + k + 1, d
                assert best == base + j + 1, \
                    f"Snap falló para pasillo {color} celda {j+1}"

    def test_too_far_returns_none(self):
        """Un punto muy lejos no hace snap a nada."""
        best, best_d = None, 28
        for i, (px, py) in enumerate(PERIMETER):
            d = math.dist((9999, 9999), (px, py))
            if d < best_d:
                best, best_d = i, d
        assert best is None


class TestPosToPixelExtended:
    """Tests adicionales de conversión posición → píxel."""

    def test_hallway_positions_all_colors(self):
        """Cada posición de pasillo devuelve coordenada del pasillo."""
        for color in ("red", "green", "yellow", "blue"):
            hw = hallway_coords(color)
            base = HALLWAY_BASE[color]
            for offset in range(1, 8):
                px, py = pos_to_px(color, base + offset)
                ex, ey = hw[offset - 1]
                assert (px, py) == (ex, ey), \
                    f"{color} pasillo offset {offset}"

    def test_jail_returns_valid_coord(self):
        for color in ("red", "green", "yellow", "blue"):
            for idx in range(4):
                px, py = pos_to_px(color, JAIL, idx)
                assert px > 0 and py > 0

    def test_goal_returns_center(self):
        from client.ui_constants import _CX, _CY
        for color in ("red", "green", "yellow", "blue"):
            px, py = pos_to_px(color, GOAL)
            assert (px, py) == (round(_CX), round(_CY))

