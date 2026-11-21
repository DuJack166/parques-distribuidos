// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/deck_art.js – Parqués Cósmico: arte SVG sobre el tablero: la nave de
// escape (la Meta) con sus 4 escaleras y las grietas por donde el tablero se
// parte en la victoria.  Las compuertas coinciden con GOAL_XY (board_geometry.js),
// así las fichas coronadas quedan justo encima.
"use strict";

// ── Nave de escape: viewBox 400×400 con el centro (200,200) en ESCAPE_C ──
// Cada lado es el mismo grupo «norte» girado: escalera (pie junto al pasillo,
// y = 200 − LADDER_FOOT; tope en y=40), bahía de la compuerta (donde esperan las fichas
// coronadas, GOAL_XY a y=82) y la puerta que se cierra al despegar.
const ESCAPE_SIDES = [["red", 0], ["green", 90], ["blue", 180], ["yellow", 270]];
const ESCAPE_BOX = [ESCAPE_C[0] - 200, ESCAPE_C[1] - 200, 400, 400];

function escapeSide(col, deg) {
  const c = COLORS[col], y0 = 200 - LADDER_FOOT[col];        // pie de la escalera
  // Corrimiento lateral (en el marco «norte» girado) para seguir el eje del pasillo
  const a = -deg * Math.PI / 180, [sx, sy] = LADDER_SHIFT[col];
  const lx = (sx * Math.cos(a) - sy * Math.sin(a)).toFixed(2);
  const rungs = [];
  for (let y = 36; y > y0 + 3; y -= 8.5) rungs.push(`<path d="M188 ${y}H212" stroke="${c}" stroke-width="3" stroke-linecap="round"/>`);
  return `<g class="esc-side esc-${col}" style="transform:rotate(${deg}deg)">
    <g transform="translate(${lx} 0)"><g class="esc-ladder">
      <path d="M189 ${y0 + 3}V44M215 ${y0 + 3}V44" stroke="#000" stroke-opacity=".45" stroke-width="4"/>
      <path d="M187 ${y0}V44M213 ${y0}V44" stroke="#d6dfef" stroke-width="3.4" stroke-linecap="round"/>${rungs.join("")}
    </g></g>
    <rect x="160" y="38" width="80" height="88" rx="12" fill="#081020" stroke="#1a2440" stroke-width="3"/>
    <rect class="esc-bay" x="165" y="43" width="70" height="78" rx="9" fill="${c}" fill-opacity=".22" stroke="${c}" stroke-width="2.5"/>
    <path d="M168 46H232" stroke="${c}" stroke-width="3" stroke-opacity=".9"/>
    <g class="esc-door"><rect x="161" y="39" width="78" height="86" rx="11" fill="url(#escDoor)" stroke="${c}" stroke-width="2"/>
      <path d="M170 60H230M170 82H230M170 104H230" stroke="#0e1424" stroke-width="3" stroke-opacity=".6"/></g>
  </g>`;
}

function escapeSvg() {
  const ports = [45, 135, 225, 315].map(a => {
    const r = Math.PI * a / 180, x = 200 + 86 * Math.cos(r), y = 200 + 86 * Math.sin(r);
    return `<circle cx="${x}" cy="${y}" r="12" fill="#0b1324" stroke="#5fd6ff" stroke-width="2"/>
      <circle class="esc-port" cx="${x}" cy="${y}" r="6.5" fill="#7fe7ff"/>`;
  }).join("");
  return `<svg class="escape" viewBox="0 0 400 400" aria-hidden="true">
    <defs><radialGradient id="escHull" cx=".38" cy=".32" r=".75">
        <stop offset="0" stop-color="#eef3fb"/><stop offset=".45" stop-color="#a6b4cf"/><stop offset="1" stop-color="#4b5875"/></radialGradient>
      <radialGradient id="escDome" cx=".36" cy=".3" r=".8">
        <stop offset="0" stop-color="#d9fbff"/><stop offset=".4" stop-color="#43b7e6"/><stop offset="1" stop-color="#0b2f54"/></radialGradient>
      <linearGradient id="escDoor" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#c3cde0"/><stop offset="1" stop-color="#6d7b98"/></linearGradient></defs>
    <circle cx="206" cy="208" r="110" fill="#000" fill-opacity=".35"/>
    <circle cx="200" cy="200" r="106" fill="url(#escHull)" stroke="#1d2740" stroke-width="3"/>
    <circle cx="200" cy="200" r="94" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width="1.5"/>
    <circle cx="200" cy="200" r="66" fill="none" stroke="#2a3552" stroke-opacity=".45" stroke-width="2"/>
    ${ports}${ESCAPE_SIDES.map(([col, deg]) => escapeSide(col, deg)).join("")}
    <circle cx="200" cy="200" r="46" fill="url(#escDome)" stroke="#a5ecff" stroke-width="2.5"/>
    <ellipse cx="186" cy="184" rx="18" ry="10" fill="#fff" fill-opacity=".55" transform="rotate(-30 186 184)"/>
    <circle cx="200" cy="200" r="54" fill="none" stroke="#1d2740" stroke-width="3"/>
  </svg>`;
}

// ── Victoria: el tablero se parte en 4 trozos por costuras dentadas ──
// (en % del tablero; cada costura va del borde al centro)
const SEAMS = {
  top: [[50, 0], [47, 12], [52, 25], [48, 38], [50, 50]],
  right: [[100, 50], [88, 47], [76, 53], [62, 48], [50, 50]],
  bottom: [[50, 100], [53, 88], [47, 75], [52, 62], [50, 50]],
  left: [[0, 50], [12, 53], [24, 47], [38, 52], [50, 50]],
};
const rev = a => [...a].reverse();
const BOARD_PIECES = [
  [[0, 0], ...SEAMS.top, ...rev(SEAMS.left)],
  [[100, 0], [100, 50], ...SEAMS.right, ...rev(SEAMS.top)],
  [[100, 100], [50, 100], ...SEAMS.bottom, ...rev(SEAMS.right)],
  [[0, 100], [0, 50], ...SEAMS.left, ...rev(SEAMS.bottom)],
];
function seamsSvg() {
  const d = Object.values(SEAMS).map(pts => "M" + pts.map(p => p.join(" ")).join("L")).join("");
  return `<svg class="seams" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
    <path d="${d}" stroke="#05070d" stroke-width="7" fill="none" vector-effect="non-scaling-stroke"/>
    <path d="${d}" stroke="#ff9a4a" stroke-width="2.5" fill="none" vector-effect="non-scaling-stroke"/></svg>`;
}
