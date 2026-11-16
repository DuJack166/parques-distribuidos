# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_web_curve_geometry.py – Fichas dentro de las cuñas de las 4 curvas
# del cliente web (client_web/board_geometry.js + render.js, ejecutados con node).
"""Comprueba que cada casilla curva (1-6, 18-23, 35-40, 52-57):

* tiene su ficha en el ángulo medio entre sus dos líneas negras y en el
  radio medio entre el arco interior y el exterior;
* con 1 a 4 fichas, todas quedan dentro del área blanca (a distancia de
  las líneas divisorias y de los arcos) y apiladas sobre el eje radial,
  sin solaparse.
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
    cells[sq] = {x, y, o, pi: g.pi, po: g.po, edges: g.edges};
    stacks[sq] = [1, 2, 3, 4].map(n => curveSlots(g, n));
  }
  return {count: TRACK.filter(Boolean).length, cells, stacks,
          clear: LINE_CLEAR, curves: CURVES.length};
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


def test_68_squares_and_4_curves(geo):
    assert geo["count"] == 68 and geo["curves"] == 4


@pytest.mark.parametrize("sq", CURVE_SQUARES)
def test_single_token_at_mid_angle_and_mid_radius(geo, sq):
    c = geo["cells"][str(sq)]
    assert c["o"] == "c"
    mid = [(c["pi"][0] + c["po"][0]) / 2, (c["pi"][1] + c["po"][1]) / 2]
    assert math.dist(mid, (c["x"], c["y"])) < 1e-6
    a, b = c["edges"]
    # entre las dos líneas negras (lados opuestos) y a la misma distancia ±2 px
    assert _cross(a, mid) * _cross(b, mid) < 0
    assert abs(_line_dist(mid, a) - _line_dist(mid, b)) < 2.0
    x, y, r = geo["stacks"][str(sq)][0][0]
    assert (x, y) == pytest.approx(mid) and r >= 16


@pytest.mark.parametrize("sq", CURVE_SQUARES)
@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_stacked_tokens_stay_inside_white_wedge(geo, sq, n):
    c, slots = geo["cells"][str(sq)], geo["stacks"][str(sq)][n - 1]
    pi, po, clear = c["pi"], c["po"], geo["clear"]
    length = math.dist(pi, po)
    assert len(slots) == n
    for x, y, r in slots:
        for edge in c["edges"]:                     # no tocan las divisiones
            assert _line_dist((x, y), edge) >= r + clear - 1e-6
        # sobre el eje radial, sin salirse de los arcos
        assert _line_dist((x, y), (pi, po)) < 1e-6
        assert math.dist((x, y), pi) >= r + clear - 1e-6
        assert math.dist((x, y), po) >= r + clear - 1e-6
        assert math.dist((x, y), pi) + math.dist((x, y), po) == pytest.approx(length)
    for (x1, y1, r1), (x2, y2, r2) in zip(slots, slots[1:]):
        assert math.dist((x1, y1), (x2, y2)) >= r1 + r2   # no se solapan


@pytest.mark.parametrize("first", [1, 18, 35, 52])
def test_curve_squares_follow_the_track_order(geo, first):
    cells = [geo["cells"][str(first + k)] for k in range(6)]
    for a, b in zip(cells, cells[1:]):              # casillas vecinas contiguas
        assert 30 < math.dist((a["x"], a["y"]), (b["x"], b["y"])) < 60
