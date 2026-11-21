// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/ship_art.js – Parqués Cósmico: arte SVG de la nave nodriza que sostiene
// el tablero (casco, proa, alas por trozos desprendibles, motores, grietas).
// Coordenadas en píxeles de board_bg.png: el tablero ocupa (0,0)–(1257,1176) y la
// nave lo rodea (SHIP).  Solo genera texto SVG; ship.js lo monta y lo anima.
"use strict";

const SHIP = {SX: -190, SY: -110, SW: 1637, SH: 1436};
const svgPath = pts => "M" + pts.map(p => p.join(" ")).join("L") + "Z";
const mirrorX = pts => pts.map(([x, y]) => [1257 - x, y]);

// Ala izquierda; la derecha es su espejo.  J = costura dentada con el ala interior.
const WING_J = [[-90, 330], [-104, 450], [-96, 540], [-108, 640], [-100, 760], [-114, 880],
  [-104, 1000], [-112, 1080], [-96, 1150]];
const WING = {
  inner: [[-40, 250], ...WING_J, [-40, 1150]],
  A: [[-90, 330], [-120, 380], [-176, 560], [-178, 756], [-150, 772], [-130, 748],
      ...WING_J.slice(1, 5).reverse()],
  B: [[-178, 756], [-182, 960], [-170, 1060], [-150, 1120], [-96, 1150],
      ...WING_J.slice(4, 8).reverse(), [-130, 748], [-150, 772]],
};
const FRAME = [[30, -36], [1227, -36], [1297, 34], [1297, 1142], [1227, 1212], [30, 1212],
  [-40, 1142], [-40, 34]];
const NOSE = [[250, -36], [400, -98], [857, -98], [1007, -36]];
const BELLS = [458, 628, 798];                       // toberas centrales (x)

/** Trozos desprendibles: ala (A delantero, B trasero con su motor) y lado. */
const CHUNKS = [
  {id: "LA", pts: WING.A}, {id: "LB", pts: WING.B},
  {id: "RA", pts: mirrorX(WING.A)}, {id: "RB", pts: mirrorX(WING.B)},
];
function bboxOf(pts, pad = 14) {
  const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
  const x = Math.min(...xs) - pad, y = Math.min(...ys) - pad;
  return [x, y, Math.max(...xs) + pad - x, Math.max(...ys) + pad - y];
}

const SHIP_DEFS = `<defs>
  <linearGradient id="shpMetal" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#46546f"/><stop offset=".45" stop-color="#2a3349"/><stop offset="1" stop-color="#181e2d"/></linearGradient>
  <linearGradient id="shpFrame" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#3d4a66"/><stop offset=".5" stop-color="#242d42"/><stop offset="1" stop-color="#303c55"/></linearGradient>
  <linearGradient id="shpNose" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#55647f"/><stop offset="1" stop-color="#28314a"/></linearGradient>
  <radialGradient id="shpBell" cx=".5" cy=".9" r=".75">
    <stop offset="0" stop-color="#9eeaff"/><stop offset=".25" stop-color="#2c6dd6"/><stop offset=".6" stop-color="#121a2c"/><stop offset="1" stop-color="#3a465f"/></radialGradient>
  <radialGradient id="shpScorch"><stop offset="0" stop-color="#05060a" stop-opacity=".9"/>
    <stop offset=".55" stop-color="#1a1210" stop-opacity=".55"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
  <pattern id="shpPlate" width="84" height="84" patternUnits="userSpaceOnUse">
    <rect width="84" height="84" fill="#141b2b"/><path d="M0 .5H84M.5 0V84" stroke="#2a3550" stroke-width="1"/>
    <circle cx="6" cy="6" r="1.6" fill="#33405c"/><circle cx="78" cy="78" r="1.6" fill="#0b0f19"/></pattern>
  <pattern id="shpHazard" width="22" height="22" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
    <rect width="22" height="22" fill="#1b1f29"/><rect width="11" height="22" fill="#d99a1e" opacity=".75"/></pattern>
</defs>`;

/** Grieta: trazo oscuro con un hilo incandescente adentro. */
function crack(pts, cls) {
  const d = "M" + pts.map(p => p.join(" ")).join("L");
  return `<g class="${cls}"><path d="${d}" stroke="#ff6a2a" stroke-width="13" stroke-opacity=".22" fill="none" stroke-linejoin="round"/>
    <path d="${d}" stroke="#07090f" stroke-width="7" fill="none" stroke-linejoin="round"/>
    <path d="${d}" stroke="#ffb067" stroke-width="2.6" fill="none"/></g>`;
}
const vents = (x, y, n, dx, dy) => Array.from({length: n}, (_, k) =>
  `<rect x="${x + k * dx}" y="${y + k * dy}" width="16" height="5" rx="2" fill="#0d121e"/>`).join("");

/** Paneles y detalles de un trozo de ala (mismo dibujo en ambos lados). */
function wingSkin(pts, mirrored) {
  const m = x => (mirrored ? 1257 - x : x);
  const edge = pts.slice(0, 3).map(([x, y]) => `${x} ${y}`).join(" L");
  return `<path d="${svgPath(pts)}" fill="url(#shpMetal)" stroke="#11161f" stroke-width="3"/>
    <path d="M${edge}" stroke="#8fa3c8" stroke-opacity=".45" stroke-width="3" fill="none"/>
    <path d="M${m(-120)} 470L${m(-150)} 610M${m(-140)} 660L${m(-160)} 900" stroke="#0f141f" stroke-width="2" opacity=".7"/>`;
}

function chunkSvg(ch) {
  const [x, y, w, h] = bboxOf(ch.pts), mir = ch.id[0] === "R", m = v => (mir ? 1257 - v : v);
  let extra = "";
  if (ch.id[1] === "A") {
    extra = crack([[m(-160), 600], [m(-140), 628], [m(-150), 662], [m(-128), 700]], "crk crk1") +
      crack([[m(-118), 430], [m(-132), 470], [m(-126), 520]], "crk crk2") + vents(m(mir ? -146 : -162), 470, 4, 0, 14);
  } else {
    extra = `<rect x="${m(mir ? -118 : -168)}" y="960" width="50" height="152" rx="22" fill="#232c40" stroke="#0e131d" stroke-width="3"/>
      <rect x="${m(mir ? -126 : -160)}" y="972" width="34" height="26" rx="8" fill="#0b101a"/>
      <path d="M${m(-162)} 1110L${m(-124)} 1110L${m(-118)} 1134L${m(-168)} 1134Z" fill="url(#shpBell)" stroke="#0b0f18" stroke-width="2"/>` +
      crack([[m(-176), 800], [m(-154), 836], [m(-166), 872]], "crk crk2") + vents(m(mir ? -150 : -166), 1020, 3, 0, 16);
  }
  return `<svg viewBox="${x} ${y} ${w} ${h}" preserveAspectRatio="none">${wingSkin(ch.pts, mir)}${extra}</svg>`;
}

/** Casco fijo: alas interiores, marco del tablero, cubierta, proa y motores. */
function hullSvg() {
  const {SX, SY, SW, SH} = SHIP;
  const rivets = [];
  for (let x = 60; x <= 1200; x += 48) rivets.push([x, -22], [x, 1198]);
  for (let y = 70; y <= 1110; y += 48) rivets.push([-26, y], [1283, y]);
  const bells = BELLS.map(x => `<path d="M${x - 30} 1210L${x + 30} 1210L${x + 38} 1240L${x - 38} 1240Z"
    fill="url(#shpBell)" stroke="#0b0f18" stroke-width="2.5"/>`).join("");
  const windows = Array.from({length: 8}, (_, k) =>
    `<rect x="${556 + k * 20}" y="-95" width="12" height="7" rx="2" fill="#7fe7ff" opacity="${k % 3 ? .9 : .5}"/>`).join("");
  return `<svg class="hull" viewBox="${SX} ${SY} ${SW} ${SH}" preserveAspectRatio="none">${SHIP_DEFS}
    ${wingSkin(WING.inner, false)}${wingSkin(mirrorX(WING.inner), true)}
    ${vents(-82, 420, 6, 0, 18)}${vents(1323, 420, 6, 0, 18)}
    <path d="${svgPath(NOSE)}" fill="url(#shpNose)" stroke="#11161f" stroke-width="3"/>
    <path d="M400 -98L857 -98" stroke="#a9bbdd" stroke-opacity=".5" stroke-width="3"/>
    <rect x="536" y="-106" width="185" height="40" rx="10" fill="#151c2c" stroke="#56688a" stroke-width="2"/>${windows}
    <text x="628" y="-48" text-anchor="middle" fill="#9fb2d6" fill-opacity=".55" font-family="Orbitron, Inter, sans-serif" font-size="15" font-weight="700" letter-spacing="6">UTP · NODRIZA</text>
    <path d="${svgPath(FRAME)}" fill="url(#shpFrame)" stroke="#0e131d" stroke-width="4"/>
    <path d="M30 -36L1227 -36" stroke="#9db0d4" stroke-opacity=".4" stroke-width="2.5"/>
    <rect x="300" y="1186" width="657" height="16" rx="4" fill="url(#shpHazard)" opacity=".8"/>
    ${rivets.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="3.2" fill="#56658a" stroke="#0f141f" stroke-width="1"/>`).join("")}
    <rect x="0" y="0" width="1257" height="1176" fill="url(#shpPlate)"/>
    <rect x="-3" y="-3" width="1263" height="1182" fill="none" stroke="#0a0e17" stroke-width="6"/>
    <rect x="2" y="2" width="1253" height="1172" fill="none" stroke="#6f84ad" stroke-opacity=".35" stroke-width="2"/>
    ${bells}
    ${crack([[1120, -36], [1150, -12], [1142, 12], [1176, 28]], "crk crk1")}
    ${crack([[-40, 980], [-18, 1004], [-30, 1040], [-6, 1072]], "crk crk2")}
    ${crack([[700, -98], [690, -76], [712, -60], [700, -40]], "crk crk2")}
    ${crack([[1297, 700], [1275, 726], [1286, 760], [1262, 800]], "crk crk3")}
    <g class="scorch"><circle cx="1180" cy="10" r="70" fill="url(#shpScorch)"/><circle cx="-10" cy="1060" r="80" fill="url(#shpScorch)"/>
      <circle cx="1290" cy="760" r="64" fill="url(#shpScorch)"/><circle cx="560" cy="1215" r="58" fill="url(#shpScorch)"/></g>
    ${["L", "R"].map(s => {
      const J = s === "L" ? WING_J : mirrorX(WING_J);
      const seg = (a, b) => "M" + J.slice(a, b).map(p => p.join(" ")).join("L");
      return `<path class="brk brk-${s}A" d="${seg(0, 5)}" stroke="#ff7a2e" stroke-width="4" fill="none"/>
        <path class="brk brk-${s}B" d="${seg(4, 9)}" stroke="#ff7a2e" stroke-width="4" fill="none"/>`;
    }).join("")}
  </svg>`;
}
