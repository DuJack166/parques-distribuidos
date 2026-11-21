# Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
# tests/test_web_cosmic.py – Parqués Cósmico (client_web/cosmic_state.js,
# token_anim.js, board_skin.js y deck_art.js, ejecutados con node).
"""El arte nuevo no mueve ninguna ficha:

* las fases de destrucción salen del avance real de la partida (0–25 %,
  25–60 %, 60–99 %, 100 % = victoria) y el avance es el del líder;
* las fichas viajan casilla a casilla por la misma ruta que el servidor y
  suben por la escalera de su color hasta la compuerta de la Meta;
* los letreros SALIDA/SEGURO, las cápsulas de cárcel y las compuertas de la
  nave de escape coinciden con las coordenadas de board_geometry.js.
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
COLORS = ["red", "yellow", "blue", "green"]

_SCRIPT = """
const fs = require("fs");
const src = ["board_geometry.js", "cosmic_state.js", "render.js", "token_anim.js", "board_skin.js", "deck_art.js"]
  .map(f => fs.readFileSync(process.argv[1] + "/" + f, "utf8")).join("\\n");
const out = eval(src + `;(() => {
  const P = pos => gameProgress(pos);
  const goal4 = {}; for (const c of SEATS) goal4[c] = [GOAL, GOAL, GOAL, GOAL];
  return {
    progress: {
      jail: P({red: [-1, -1, -1, -1], blue: [-1, -1, -1, -1]}),
      exit: tokenProgress("yellow", 17), hall7: tokenProgress("green", 307), goal: tokenProgress("blue", GOAL),
      before: tokenProgress("red", 63), leader: P({red: [GOAL, GOAL, -1, -1], blue: [GOAL, 34, 34, 34]}),
      won: P({green: [GOAL, GOAL, GOAL, GOAL], red: [-1, -1, -1, -1]}),
    },
    phases: [0, 0.249, 0.25, 0.59, 0.6, 0.99, 1].map(phaseOf),
    routes: {
      walk: tokenRoute("red", 0, 5), corner: tokenRoute("red", 62, 202), goal: tokenRoute("red", 205, GOAL),
      out: tokenRoute("blue", JAIL, 34), caught: tokenRoute("blue", 40, JAIL), crown: tokenRoute("green", 10, GOAL),
      wrap: tokenRoute("green", 66, 3),
    },
    legs: Object.fromEntries(SEATS.map(c => [c, routeLegs(c, [206, 207, GOAL], [1, 2])])),
    ladders: Object.fromEntries(SEATS.map(c => [c, ladderOf(c)])),
    hall7: Object.fromEntries(SEATS.map(c => [c, HALL[c][6].slice(0, 2)])),
    goalSlots: Object.fromEntries(SEATS.map(c => [c, layoutTokens(goal4).filter(t => t.col === c)])),
    labels: LABELS.map(([pos, text, col, x0, y0, x1, y1]) => ({pos, text, col, rect: [x0, y0, x1, y1], cell: TRACK[pos]})),
    jails: JAILS, tf: CAPSULE_TF, curves: CURVE_DEFS, center: ESCAPE_C, box: ESCAPE_BOX,
    sides: ESCAPE_SIDES, goalXY: GOAL_XY,
  };
})()`);
process.stdout.write(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def cosmic() -> dict:
    res = subprocess.run([NODE, "-e", _SCRIPT, str(ROOT)], capture_output=True,
                         text=True, timeout=30, check=True)
    return json.loads(res.stdout)


def test_progress_follows_the_leading_player(cosmic):
    p = cosmic["progress"]
    assert p["jail"] == 0 and p["exit"] == 0 and p["goal"] == 1
    assert p["before"] == pytest.approx(63 / 71) and p["hall7"] == pytest.approx(70 / 71)
    assert p["leader"] == pytest.approx(0.5)          # 2 de 4 fichas en la Meta
    assert p["won"] == 1


def test_destruction_phases_match_the_spec(cosmic):
    assert cosmic["phases"] == [1, 1, 2, 2, 3, 3, 4]


def test_tokens_hop_square_by_square_like_the_server(cosmic):
    r = cosmic["routes"]
    assert r["walk"] == [1, 2, 3, 4, 5]
    assert r["corner"] == [63, 201, 202]                # entra a su pasillo tras su seguro
    assert r["goal"] == [206, 207, 100]
    assert r["wrap"] == [67, 0, 1, 2, 3]
    assert r["out"] == [34] and r["caught"] == [-1] and r["crown"] == [100]   # vuelos directos


@pytest.mark.parametrize("color", COLORS)
def test_goal_entry_climbs_its_own_ladder(cosmic, color):
    legs, lad = cosmic["legs"][color], cosmic["ladders"][color]
    assert [lg["kind"] for lg in legs] == ["hop", "hop", "hop", "climb", "climb"]
    assert legs[2]["p"] == lad["foot"] and legs[3]["p"] == lad["top"] and legs[4]["p"] == [1, 2]


@pytest.mark.parametrize("color", COLORS)
def test_ladder_joins_the_hall_with_the_goal_hatch(cosmic, color):
    lad, hall, (gx, gy) = cosmic["ladders"][color], cosmic["hall7"][color], cosmic["goalXY"][color]
    cx, cy = cosmic["center"]
    r = lambda p: math.dist(p, (cx, cy))
    assert r(hall) > r(lad["foot"]) > r(lad["top"]) > r((gx, gy))   # pasillo → escalera → compuerta
    assert r(hall) - r(lad["foot"]) <= 28                            # el pie toca la última casilla
    for p in (lad["foot"], lad["top"]):                              # escalera sobre el eje del pasillo
        assert min(abs(p[0] - hall[0]), abs(p[1] - hall[1])) <= 0.5
    assert min(abs(gx - hall[0]), abs(gy - hall[1])) <= 5            # la compuerta (GOAL_XY), casi


def _to_north(color, sides, x, y):
    """Lleva un punto del tablero al lado «norte» de la nave de escape (viewBox 400)."""
    deg = dict(sides)[color]
    a = -math.radians(deg)
    return 200 + x * math.cos(a) - y * math.sin(a), 200 + x * math.sin(a) + y * math.cos(a)


@pytest.mark.parametrize("color", COLORS)
def test_crowned_tokens_sit_inside_their_hatch(cosmic, color):
    cx, cy = cosmic["center"]
    assert cosmic["box"] == [cx - 200, cy - 200, 400, 400]
    for t in cosmic["goalSlots"][color]:
        x, y = _to_north(color, cosmic["sides"], t["x"] - cx, t["y"] - cy)
        assert 165 <= x - t["r"] and x + t["r"] <= 235, (color, t)   # bahía: x 165–235
        assert 43 <= y - t["r"] and y + t["r"] <= 121, (color, t)    # y 43–121


def test_labels_cover_their_real_squares(cosmic):
    assert sorted(lb["pos"] for lb in cosmic["labels"]) == sorted([0, 17, 34, 51, 7, 12, 24, 29, 41, 46, 58, 63])
    for lb in cosmic["labels"]:
        x0, y0, x1, y1 = lb["rect"]
        x, y = lb["cell"][:2]
        assert x0 < x < x1 and y0 < y < y1, lb
        assert lb["text"] == ("SALIDA" if lb["pos"] in (0, 17, 34, 51) else "SEGURO")


@pytest.mark.parametrize("k,color", enumerate(["red", "yellow", "blue", "green"]))
def test_jail_capsules_hold_the_cradles_and_clear_the_track(cosmic, k, color):
    a, b, c, d, e, f = cosmic["tf"][color]             # espejo: es su propia inversa
    back = lambda x, y: ((x - e) / a, (y - f) / d)
    for jx, jy in cosmic["jails"][color]:
        x, y, ring = *back(jx, jy), 47                  # anillo exterior de la cuna
        margin = min(x - 14, 352 - x, y - 14, 329 - y)  # bordes rectos de la cápsula
        if x + ring > 260 and y + ring > 237:           # esquina interior: el arco
            margin = min(margin, 92 - math.dist((x, y), (260, 237)))
        assert margin >= ring, (color, jx, jy)
    ix, iy, ir = cosmic["curves"][k]["inner"]           # el abanico de esa esquina
    lx, ly = back(ix, iy)
    assert ir - (math.dist((lx, ly), (260, 237)) + 92) >= 4
