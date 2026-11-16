// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/board_geometry.js – Coordenadas calibradas sobre board_bg.png (1257×1176).
// Las medidas se tomaron de las líneas negras de la imagen (script de muestreo de
// píxeles). Numeración idéntica a server/board_rules.py (SPEC.md §1).
"use strict";

const BOARD_W = 1257, BOARD_H = 1176;
const JAIL = -1, GOAL = 100;
const COLORS = {red: "#e0352b", yellow: "#f2cf1d", blue: "#2f4fe0", green: "#22a447"};
const COLOR_ES = {red: "Rojo", yellow: "Amarillo", blue: "Azul", green: "Verde"};
const SEATS = ["red", "yellow", "blue", "green"];
const EXITS = {red: 0, yellow: 17, blue: 34, green: 51};
const HENTRY = {red: 63, yellow: 12, blue: 29, green: 46};
const HBASE = {red: 200, green: 300, yellow: 400, blue: 500};
const SAFE_SQUARES = new Set([0, 17, 34, 51, 7, 12, 24, 29, 41, 46, 58, 63]);

// ── Ejes medidos ────────────────────────────────────────────────────
const XL = 447.5, XM = 627.5, XR = 808;          // carriles de brazos verticales
const YT = 418, YM = 583.5, YB = 750.5;          // carriles de brazos horizontales
const ROW_TOP = [27, 78, 127, 175, 223];          // brazo superior, de afuera hacia adentro
const ROW_BOT = [1149.5, 1097.5, 1047.5, 999, 949.5];
const COL_LEFT = [28, 77.5, 126.5, 176, 230];     // brazo izquierdo, de afuera hacia adentro
const COL_RIGHT = [1228, 1179, 1130.5, 1081, 1026];

// ── Curvas (abanicos entre Salida y Seguro) ──────────────────────────
// Cada abanico es la franja blanca entre dos circunferencias no concéntricas
// (borde blanco interior y exterior, ajustadas por mínimos cuadrados sobre los
// píxeles de board_bg.png; error < 1 px) y los dos bordes rectos negros
// (by = línea horizontal, bx = línea vertical).  La imagen trae 5 cuñas, pero
// el SPEC exige 6 casillas entre Salida y Seguro: render.js redibuja cada
// abanico con 6 cuñas iguales y cada ficha va dentro del blanco de la suya,
// separada de las líneas negras (curveSlots).
const CURVE_DEFS = [
  // first: 1.ª casilla; rev: numeración desde el borde vertical; s = signos
  {first: 1,  rev: false, sx: 1,  sy: 1,  bx: 260, by: 247,
   inner: [259.8, 236.7, 106.6], outer: [278.8, 240.0, 250.3]},
  {first: 18, rev: true,  sx: 1,  sy: -1, bx: 260, by: 924,
   inner: [260.3, 932.9, 105.8], outer: [279.5, 924.9, 249.1]},
  {first: 35, rev: false, sx: -1, sy: -1, bx: 996, by: 924,
   inner: [995.6, 933.1, 105.9], outer: [979.0, 929.7, 252.8]},
  {first: 52, rev: true,  sx: -1, sy: 1,  bx: 996, by: 247,
   inner: [996.2, 237.1, 106.2], outer: [977.5, 239.5, 250.9]},
];
const CURVE_CELLS = 6;

/** Punto del arco [cx, cy, r] en el ángulo local phi (0 = borde by). */
function arcPt(arc, d, phi) {
  return [arc[0] + d.sx * arc[2] * Math.cos(phi), arc[1] + d.sy * arc[2] * Math.sin(phi)];
}
/** Ángulos [inicio, fin] del arco entre los bordes rectos (inset px hacia adentro). */
function arcSpan(arc, d, inset = 0) {
  const s0 = d.sy * (d.by + d.sy * inset - arc[1]) / arc[2];
  const c1 = d.sx * (d.bx + d.sx * inset - arc[0]) / arc[2];
  return [Math.asin(s0), Math.acos(c1)];
}
const lerp = (p, q, t) => [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t];

// ── Fichas dentro de una cuña ────────────────────────────────────────
const TOKEN_R = 19;      // ficha sola en una casilla recta
const CURVE_R = 17;      // ficha sola en una cuña (más estrecha)
const LINE_HALF = 2;     // media línea negra divisoria
const CURVE_GAP = 7;     // blanco mínimo entre la ficha y cualquier línea
const STACK_GAP = 5;     // ídem cuando varias fichas comparten la cuña

/** Distancia de un punto a la recta que pasa por el segmento [p, q]. */
function lineDist(pt, [p, q]) {
  const dx = q[0] - p[0], dy = q[1] - p[1];
  return Math.abs(dy * (pt[0] - p[0]) - dx * (pt[1] - p[1])) / Math.hypot(dx, dy);
}

/** Blanco libre alrededor del punto s del eje radial de la cuña (0 = arco
 *  interior, 1 = exterior): distancia a la línea negra más cercana (los dos
 *  arcos y las dos divisiones). */
function wedgeClear(geo, s) {
  const pt = lerp(geo.pi, geo.po, s);
  const dc = a => Math.hypot(pt[0] - a[0], pt[1] - a[1]);
  return Math.min(dc(geo.inner) - geo.inner[2], geo.outer[2] - dc(geo.outer),
    ...geo.edges.map(e => lineDist(pt, e) - LINE_HALF));
}

/** [x, y, radio] de n fichas en una cuña, sobre su eje radial (ángulo medio
 *  entre las dos divisiones).  La cuña se ensancha hacia el arco exterior:
 *  una ficha sola va desde el radio medio hacia afuera hasta quedar rodeada
 *  de blanco; varias se apilan donde más holgura tienen.  Nunca tocan una
 *  línea negra. */
function curveSlots(geo, n) {
  const L = Math.hypot(geo.po[0] - geo.pi[0], geo.po[1] - geo.pi[1]);
  const at = (s, r) => [...lerp(geo.pi, geo.po, s), r];
  const gap = n === 1 ? CURVE_GAP : STACK_GAP;
  for (let r = n === 1 ? CURVE_R : 15; r >= 8; r--) {
    const step = (2 * r + 3) / L;
    let best = null, room = r + gap;
    for (let s = 0.5; s <= 1; s += 0.005) {      // s = ficha más exterior
      const ss = Array.from({length: n}, (_, k) => s - k * step);
      const clear = Math.min(...ss.map(v => wedgeClear(geo, v)));
      if (n === 1 && clear >= room) return [at(s, r)];
      if (clear >= room) { best = ss; room = clear; }
    }
    if (best) return best.map(v => at(v, r));
  }
  return Array.from({length: n}, (_, k) => at(0.85 - 0.6 * k / Math.max(1, n - 1), 8));
}

/** Geometría de un abanico: casillas (centro, eje radial, bordes) y dibujo. */
function buildCurve(d) {
  const [i0, i1] = arcSpan(d.inner, d), [o0, o1] = arcSpan(d.outer, d);
  const ang = (a0, a1, t) => a0 + (a1 - a0) * t / CURVE_CELLS;
  // Línea k (0..6): del arco interior al exterior; 0 y 6 son los bordes rectos
  const edge = k => [arcPt(d.inner, d, ang(i0, i1, k)), arcPt(d.outer, d, ang(o0, o1, k))];
  const cells = [];
  for (let k = 0; k < CURVE_CELLS; k++) {
    // Eje radial: ángulo medio entre las dos líneas, del arco interior al exterior
    const pi = arcPt(d.inner, d, ang(i0, i1, k + 0.5));
    const po = arcPt(d.outer, d, ang(o0, o1, k + 0.5));
    const geo = {pi, po, edges: [edge(k), edge(k + 1)], inner: d.inner, outer: d.outer};
    const [x, y] = curveSlots(geo, 1)[0];        // centro = ficha sola
    cells.push([x, y, "c", geo]);
  }
  // Relleno blanco (sin tocar los bordes negros) y las 5 divisiones internas
  const [fi0, fi1] = arcSpan(d.inner, d, 6), [fo0, fo1] = arcSpan(d.outer, d, 6);
  const fill = [];
  for (let t = 0; t <= 40; t++) fill.push(arcPt([...d.inner.slice(0, 2), d.inner[2] - 0.5], d, fi0 + (fi1 - fi0) * t / 40));
  for (let t = 40; t >= 0; t--) fill.push(arcPt([...d.outer.slice(0, 2), d.outer[2] + 1], d, fo0 + (fo1 - fo0) * t / 40));
  const dividers = [];
  for (let k = 1; k < CURVE_CELLS; k++) {
    const [p, q] = edge(k);
    dividers.push([lerp(q, p, 1 + 3 / Math.hypot(q[0] - p[0], q[1] - p[1])),
                   lerp(p, q, 1 + 3 / Math.hypot(q[0] - p[0], q[1] - p[1]))]);
  }
  return {cells: d.rev ? cells.reverse() : cells, fill, dividers};
}
const CURVES = CURVE_DEFS.map(d => ({...buildCurve(d), first: d.first}));

// ── 68 casillas perimetrales [x, y, orientación] ────────────────────
// 'h' = celda ancha (fichas apiladas en fila), 'v' = celda alta,
// 'c' = cuña de curva (4.º elemento: eje radial y bordes, ver buildCurve)
function buildTrack() {
  const T = new Array(68);
  const put = (i, x, y, o) => { T[i] = [x, y, o]; };
  // Rojo: 64-67 bajando por el carril izq. del brazo superior, 0 = SALIDA
  [64, 65, 66, 67, 0].forEach((p, k) => put(p, XL, ROW_TOP[k], "h"));
  [7, 8, 9, 10, 11].forEach((p, k) => put(p, COL_LEFT[4 - k], YT, "v"));
  put(12, 27.5, YM, "v");                                   // seguro amarillo
  [13, 14, 15, 16, 17].forEach((p, k) => put(p, COL_LEFT[k], YB, "v"));
  [24, 25, 26, 27, 28].forEach((p, k) => put(p, XL, ROW_BOT[4 - k], "h"));
  put(29, XM, 1149.5, "h");                                 // seguro azul
  [30, 31, 32, 33, 34].forEach((p, k) => put(p, XR, ROW_BOT[k], "h"));
  [41, 42, 43, 44, 45].forEach((p, k) => put(p, COL_RIGHT[4 - k], YB, "v"));
  put(46, 1228, YM, "v");                                   // seguro verde
  [47, 48, 49, 50, 51].forEach((p, k) => put(p, COL_RIGHT[k], YT, "v"));
  [58, 59, 60, 61, 62].forEach((p, k) => put(p, XR, ROW_TOP[4 - k], "h"));
  put(63, XM, 27, "h");                                     // seguro rojo
  for (const cv of CURVES) cv.cells.forEach((cell, k) => { T[cv.first + k] = cell; });
  return T;
}
const TRACK = buildTrack();

// ── Pasillos de color (offset 1..7, desde la entrada hacia el centro) ──
const HALL = {
  red:    [78, 127.5, 176, 224, 271, 318, 367].map(y => [XM, y, "h"]),
  blue:   [1097.5, 1047.5, 999, 949.5, 900.5, 854.5, 807.5].map(y => [XM, y, "h"]),
  yellow: [77, 126, 176, 230, 285, 337, 391.5].map(x => [x, YM, "v"]),
  green:  [1178.5, 1130.5, 1080.5, 1025.5, 970, 917.5, 863].map(x => [x, YM, "v"]),
};

// ── Cárceles (centro de cada círculo, una ficha por círculo) ────────
const JAILS = {
  red:    [[91, 94], [248, 94], [89, 243], [248, 243]],
  green:  [[1007, 94], [1163, 94], [1007, 243], [1164, 243]],
  yellow: [[89, 934], [248, 934], [89, 1087], [248, 1087]],
  blue:   [[1008, 934], [1164, 934], [1006, 1085], [1164, 1085]],
};

// ── Meta: círculo UTP central (627, 588); un grupo por color ─────────
const GOAL_XY = {red: [627, 470], yellow: [510, 588], blue: [627, 706], green: [744, 588]};

/** Celda [x, y, orientación] donde se dibuja la ficha `idx` de `color`. */
function cellOf(color, pos, idx) {
  if (pos === JAIL) return [...JAILS[color][idx], "j"];
  if (pos === GOAL) return [...GOAL_XY[color], "g"];
  if (pos >= 200) {
    const o = pos % 100;
    return o >= 1 && o <= 7 ? HALL[color][o - 1] : [627, 588, "g"];
  }
  return TRACK[pos] || [627, 588, "g"];
}

/** Espejo exacto de board_rules.compute_destination (solo para la UI). */
function computeDest(color, origin, dv) {
  if (origin === JAIL || origin === GOAL || dv <= 0) return null;
  const step = s => (s === 8 ? GOAL : s > 8 ? null : HBASE[color] + s);
  if (origin >= 200) return step(origin % 100 + dv);
  const s2e = (HENTRY[color] - origin + 68) % 68;
  if (s2e === 0) return step(dv);
  if (s2e < dv) return step(dv - s2e);
  return (origin + dv) % 68;
}

/** Jugadas posibles {dest, dv} para una ficha con los dados pendientes. */
function legalDestsFor(color, pos, remaining) {
  const out = [];
  if (!remaining || !remaining.length) return out;
  // Las fichas salen de la cárcel automáticamente al sacar pares (servidor)
  if (pos === JAIL || pos === GOAL) return out;
  const values = [...new Set(remaining)];
  if (remaining.length === 2) values.push(remaining[0] + remaining[1]);
  for (const dv of values) {
    const dest = computeDest(color, pos, dv);
    if (dest !== null && !out.some(o => o.dest === dest)) out.push({dest, dv});
  }
  return out;
}
