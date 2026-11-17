# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_web_stack_layout.py – 5 a 8 fichas en una misma casilla del cliente web
# (client_web/render.js: layoutTokens, ejecutado con node).
"""Solo en Seguros y Salidas pueden coincidir más de 4 fichas.  Hasta 4
se mantiene la fila de siempre; desde la 5.ª, las 4 primeras se corren
hacia adelante (sentido del recorrido) y las demás forman una fila
detrás, centrada.  Ninguna se sale del blanco de la casilla (≈166×45 px
en la más estrecha, la Salida roja) ni se solapa con otra.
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
SAFE = [0, 17, 34, 51, 7, 12, 24, 29, 41, 46, 58, 63]
COLORS = ["red", "yellow", "blue", "green"]
STROKE = 1.25          # media línea blanca del borde de la ficha

_SCRIPT = """
globalThis.Image = class {};
const fs = require("fs");
const src = ["board_geometry.js", "render.js"]
  .map(f => fs.readFileSync(process.argv[1] + "/" + f, "utf8")).join("\\n");
const out = eval(src + `;(() => {
  const res = {};
  for (const sq of %s) for (let n = 1; n <= 8; n++) {
    const pos = {red: [], yellow: [], blue: [], green: []};
    for (let k = 0; k < n; k++) pos[["red", "yellow", "blue", "green"][k %% 4]].push(sq);
    res[sq + ":" + n] = {cell: TRACK[sq].slice(0, 3), fwd: forwardSign(sq, TRACK[sq][2]),
                         toks: layoutTokens(pos)};
  }
  return res;
})()`);
process.stdout.write(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def layout():
    out = subprocess.run([NODE, "-e", _SCRIPT % json.dumps(SAFE), str(ROOT)],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def axes(cell, tok):
    """(a lo largo de la celda, transversal) relativo al centro."""
    x, y, o = cell
    dx, dy = tok["x"] - x, tok["y"] - y
    return (dx, dy) if o == "h" else (dy, dx)


@pytest.mark.parametrize("sq", SAFE)
@pytest.mark.parametrize("n", range(5, 9))
def test_tokens_stay_inside_and_apart(layout, sq, n):
    data = layout[f"{sq}:{n}"]
    toks = data["toks"]
    assert len(toks) == n
    for t in toks:
        along, across = axes(data["cell"], t)
        assert abs(across) + t["r"] + STROKE <= 22.5 - 1     # alto blanco ≈45
        assert abs(along) + t["r"] + STROKE <= 83 - 2        # ancho blanco ≈166
    for i, a in enumerate(toks):
        for b in toks[i + 1:]:
            gap = math.hypot(a["x"] - b["x"], a["y"] - b["y"]) - a["r"] - b["r"]
            assert gap >= 2 * STROKE - 0.01


@pytest.mark.parametrize("sq", SAFE)
@pytest.mark.parametrize("n", range(5, 9))
def test_first_four_ahead_and_the_rest_behind_centered(layout, sq, n):
    data = layout[f"{sq}:{n}"]
    fwd = data["fwd"]
    rows = [axes(data["cell"], t) for t in data["toks"]]
    front, back = rows[:4], rows[4:]
    assert all(across * fwd > 0 for _, across in front)
    assert all(across * fwd < 0 for _, across in back)
    assert [round(a) for a, _ in front] == [-54, -18, 18, 54]
    assert abs(sum(a for a, _ in back)) < 1e-6              # fila trasera centrada
    alongs = sorted(a for a, _ in back)
    assert all(abs(q - p - 36) < 1e-6 for p, q in zip(alongs, alongs[1:]))


@pytest.mark.parametrize("sq", SAFE)
def test_up_to_four_keeps_the_single_row(layout, sq):
    for n in range(2, 5):
        data = layout[f"{sq}:{n}"]
        assert all(abs(axes(data["cell"], t)[1]) < 1e-6 and t["r"] == 16
                   for t in data["toks"])


def test_forward_follows_the_track(layout):
    assert layout["0:5"]["fwd"] == 1          # Salida roja: el recorrido baja
    assert layout["63:5"]["fwd"] == 1         # seguro de giro: hacia el centro
