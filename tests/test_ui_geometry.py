# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_ui_geometry.py – Tests unitarios para la geometría del tablero UI.
"""
Verifica que las coordenadas del tablero, casillas especiales,
pasillos y cárceles cumplan las invariantes del juego.
"""
from __future__ import annotations

import math
import pytest

from client.ui_constants import (
    PERIMETER, EXITS, SAFES, ALL_SAFE, HALLWAY_BASE,
    JAIL, GOAL, hallway_coords, jail_rect, jail_center, pos_to_px,
    _CX, _CY, _S, COLOR_MAP,
)


class TestPerimeter:
    """Verificación de las 68 casillas perimetrales."""

    def test_count(self):
        assert len(PERIMETER) == 68

    def test_no_duplicates(self):
        assert len(set(PERIMETER)) == 68

    def test_all_coordinates_positive(self):
        for x, y in PERIMETER:
            assert x > 0 and y > 0

    def test_exits_within_range(self):
        for color, idx in EXITS.items():
            assert 0 <= idx < 68
            assert PERIMETER[idx] is not None

    def test_exits_spacing(self):
        """Cada salida está separada por 17 casillas."""
        indices = sorted(EXITS.values())
        assert indices == [0, 17, 34, 51]

    def test_safes_within_range(self):
        for s in SAFES:
            assert 0 <= s < 68

    def test_safes_count(self):
        assert len(SAFES) == 8

    def test_all_safe_includes_exits(self):
        for idx in EXITS.values():
            assert idx in ALL_SAFE

    def test_adjacent_cells_reasonable_distance(self):
        """Celdas consecutivas no deben estar demasiado lejos."""
        max_dist = _S * 3
        for i in range(68):
            p1 = PERIMETER[i]
            p2 = PERIMETER[(i + 1) % 68]
            d = math.dist(p1, p2)
            assert d < max_dist, f"Cells {i}→{(i+1)%68}: dist={d:.0f}"


class TestHallways:
    """Verificación de los pasillos de color."""

    def test_hallway_length(self):
        for color in ("red", "green", "yellow", "blue"):
            hw = hallway_coords(color)
            assert len(hw) == 7, f"{color}: {len(hw)} ≠ 7"

    def test_hallways_converge_to_center(self):
        """La última casilla del pasillo debe estar cerca del centro."""
        for color in ("red", "green", "yellow", "blue"):
            hw = hallway_coords(color)
            last = hw[-1]
            d = math.dist(last, (_CX, _CY))
            assert d < _S * 3, f"{color}: last hallway cell too far from center"

    def test_hallway_cells_no_overlap_perimeter(self):
        perim_set = set(PERIMETER)
        for color in ("red", "green", "yellow", "blue"):
            for cell in hallway_coords(color):
                assert cell not in perim_set, f"{color} hallway overlaps perimeter"


class TestJails:
    """Verificación de las cárceles."""

    def test_jail_rects_no_overlap(self):
        rects = []
        for color in ("red", "green", "yellow", "blue"):
            rects.append(jail_rect(color))
        for i in range(len(rects)):
            for j in range(i + 1, len(rects)):
                ri = rects[i]
                rj = rects[j]
                # Verificar no-overlap usando límites
                no_x = ri[0] + ri[2] <= rj[0] or rj[0] + rj[2] <= ri[0]
                no_y = ri[1] + ri[3] <= rj[1] or rj[1] + rj[3] <= ri[1]
                assert no_x or no_y, f"Jails overlap: {i} vs {j}"

    def test_jail_centers_inside_rect(self):
        for color in ("red", "green", "yellow", "blue"):
            jx, jy, jw, jh = jail_rect(color)
            for idx in range(4):
                cx, cy = jail_center(color, idx)
                assert jx <= cx <= jx + jw
                assert jy <= cy <= jy + jh


class TestPosToPixel:
    """Verificación de la conversión posición→píxel."""

    def test_jail_position(self):
        for color in COLOR_MAP:
            px = pos_to_px(color, JAIL, 0)
            assert px != (round(_CX), round(_CY)), "Jail ≠ center"

    def test_goal_at_center(self):
        for color in COLOR_MAP:
            px = pos_to_px(color, GOAL)
            assert px == (round(_CX), round(_CY))

    def test_perimeter_positions(self):
        for pos in range(68):
            px = pos_to_px("red", pos)
            assert px == PERIMETER[pos]

    def test_hallway_positions(self):
        for color in COLOR_MAP:
            base = HALLWAY_BASE[color]
            hw = hallway_coords(color)
            for i in range(7):
                px = pos_to_px(color, base + i + 1)
                assert px == hw[i], f"{color} hall {i}: {px} ≠ {hw[i]}"

