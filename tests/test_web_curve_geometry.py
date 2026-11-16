# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_web_curve_geometry.py – Fichas dentro de las cuñas de las 4 curvas
# del cliente web (client_web/board_geometry.js + render.js, ejecutados con node).
"""Comprueba que en cada casilla curva (1-6, 18-23, 35-40, 52-57):

* la ficha va sobre el eje radial (ángulo medio entre sus dos líneas
  negras), del radio medio hacia el arco exterior, donde la cuña es ancha;
* con 1 a 4 fichas, todas quedan rodeadas de blanco: el borde de la ficha
  guarda una holgura mínima con las dos divisiones y con los dos arcos
  (nunca toca ni queda pegada a una línea negra) y no se solapan;
* las casillas rectas dejan margen entre la ficha y sus líneas.
Se omite si ``node`` no está instalado.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent / "client_web"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node no disponible")
CURVE_SQUARES = [*range(1, 7), *range(18, 24), *range(35, 41), *range(52, 58)]

_SCRIPT = """
globalThis.Image = class {};
const fs = require("fs");
const src = ["board_geometry.js", "render.js"]
  .map(f => fs.readFileSync(process.argv[1] + "/" + f, "utf8")).join("\\n");
const out = eval(src + `;(() => {
  const cells = {}, stacks = {};
  for (const sq of %s) {
    const [x, y, o, g] = TRACK[sq];
    cells[sq] = {x, y, o, pi: g.pi, po: g.po, edges: g.edges,
                 inner: g.inner, outer: g.outer};
    stacks[sq] = [1, 2, 3, 4].map(n => curveSlots(g, n));
  }
  const pos = {red: [2, 2, 10, 10], blue: [20, 64, 64, 64]};
  return {count: TRACK.filter(Boolean).length, cells, stacks,
          gap: CURVE_GAP, stackGap: STACK_GAP, lineHalf: LINE_HALF,
          tokenR: TOKEN_R, curves: CURVES.length, layout: layoutTokens(pos)};
})()`);
process.stdout.write(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def geo() -> dict:
    script = _SCRIPT % json.dumps(CURVE_SQUARES)
    res = subprocess.run([NODE, "-e", script, str(ROOT)], capture_output=True,
                         text=True, timeout=30, check=True)
    return json.loads(res.stdout)


def _line_dist(pt, seg) -> float:
    (px, py), (qx, qy) = seg
    dx, dy = qx - px, qy - py
    return abs(dy * (pt[0] - px) - dx * (pt[1] - py)) / math.hypot(dx, dy)


def _cross(seg, pt) -> float:
    (px, py), (qx, qy) = seg
    return (qx - px) * (pt[1] - py) - (qy - py) * (pt[0] - px)


def _white_around(cell, pt, line_half) -> float:
    """Blanco libre alrededor de *pt*: distancia a la línea negra más cercana."""
    (ix, iy, ir), (ox, oy, orad) = cell["inner"], cell["outer"]
    return min(math.dist(pt, (ix, iy)) - ir, orad - math.dist(pt, (ox, oy)),
               *(_line_dist(pt, e) - line_half for e in cell["edges"]))


def test_68_squares_and_4_curves(geo):
    assert geo["count"] == 68 and geo["curves"] == 4


@pytest.mark.parametrize("sq", CURVE_SQUARES)
def test_single_token_is_surrounded_by_white(geo, sq):
    c = geo["cells"][str(sq)]
    assert c["o"] == "c"
    x, y, r = geo["stacks"][str(sq)][0][0]
    assert (x, y) == pytest.approx((c["x"], c["y"]))   # centro de la casilla
    a, b = c["edges"]
    # sobre el eje radial, entre las dos líneas negras y equidistante (±2 px)
    assert _line_dist((x, y), (c["pi"], c["po"])) < 1e-6
    assert _cross(a, (x, y)) * _cross(b, (x, y)) < 0
    assert abs(_line_dist((x, y), a) - _line_dist((x, y), b)) < 2.0
    # del radio medio hacia afuera, sin pegarse al arco exterior
    s = math.dist((x, y), c["pi"]) / math.dist(c["pi"], c["po"])
    assert 0.5 <= s <= 0.75
    # ficha de buen tamaño y con blanco visible alrededor
    assert r >= 16
    assert _white_around(c, (x, y), geo["lineHalf"]) >= r + geo["gap"] - 1e-6


@pytest.mark.parametrize("sq", CURVE_SQUARES)
@pytest.mark.parametrize("n", [2, 3, 4])
def test_stacked_tokens_stay_inside_white_wedge(geo, sq, n):
    c, slots = geo["cells"][str(sq)], geo["stacks"][str(sq)][n - 1]
    assert len(slots) == n
    for x, y, r in slots:
        assert r >= 11
        assert _line_dist((x, y), (c["pi"], c["po"])) < 1e-6   # eje radial
        assert _white_around(c, (x, y), geo["lineHalf"]) \
            >= r + geo["stackGap"] - 1e-6
    for (x1, y1, r1), (x2, y2, r2) in zip(slots, slots[1:]):
        assert math.dist((x1, y1), (x2, y2)) >= r1 + r2   # no se solapan


@pytest.mark.parametrize("first", [1, 18, 35, 52])
def test_curve_squares_follow_the_track_order(geo, first):
    cells = [geo["cells"][str(first + k)] for k in range(6)]
    for a, b in zip(cells, cells[1:]):              # casillas vecinas contiguas
        assert 30 < math.dist((a["x"], a["y"]), (b["x"], b["y"])) < 60


def test_layout_uses_wedge_slots_and_margins_in_straight_cells(geo):
    by = {(t["col"], t["idx"]): t for t in geo["layout"]}
    two = geo["stacks"]["2"][1]                     # 2 fichas en la casilla 2
    assert [[by[("red", i)][k] for k in ("x", "y", "r")] for i in (0, 1)] == two
    one = geo["stacks"]["20"][0][0]
    assert [by[("blue", 0)][k] for k in ("x", "y", "r")] == one
    # casillas rectas (≈48 px de alto): la ficha no llena la casilla
    assert geo["tokenR"] <= 20
    assert all(by[("red", i)]["r"] <= 16 for i in (2, 3))        # 2 en fila
    assert all(by[("blue", i)]["r"] <= 16 for i in (1, 2, 3))    # 3 en fila
