// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/cosmic_state.js – Parqués Cósmico: avance de la partida → fase de
// destrucción de la nave nodriza, y geometría de las escaleras de la nave de escape.
// Funciones puras (sin DOM): las prueba tests/test_web_cosmic.py con node.
"use strict";

/** Pasos de una ficha de su Salida a la Meta: 63 casillas hasta la entrada
 *  de su pasillo, 7 del pasillo y 1 para coronar (board_rules.py). */
const PATH_LEN = 71;
/** Fase 1: 0–25 %, fase 2: 25–60 %, fase 3: 60–99 %, fase 4: victoria. */
const PHASE_EDGES = [0.25, 0.60];

/** Avance de una ficha entre 0 (cárcel o Salida) y 1 (Meta). */
function tokenProgress(color, pos) {
  if (pos === JAIL || pos === undefined || pos === null) return 0;
  if (pos === GOAL) return 1;
  if (pos >= 200) return Math.min(1, (63 + pos % 100) / PATH_LEN);
  return ((pos - EXITS[color] + 68) % 68) / PATH_LEN;
}

/** Avance de un jugador: promedio de sus 4 fichas. */
function playerProgress(color, list) {
  if (!list || !list.length) return 0;
  return list.reduce((acc, pos) => acc + tokenProgress(color, pos), 0) / list.length;
}

/** Avance de la partida = el del jugador que va adelante (la nave llega
 *  al 100 % justo cuando alguien mete sus 4 fichas). */
function gameProgress(positions) {
  let best = 0;
  for (const [color, list] of Object.entries(positions || {}))
    if (EXITS[color] !== undefined) best = Math.max(best, playerProgress(color, list));
  return best;
}

function phaseOf(damage) {
  if (damage >= 1) return 4;
  if (damage >= PHASE_EDGES[1]) return 3;
  return damage >= PHASE_EDGES[0] ? 2 : 1;
}

// ── Nave de escape (Meta) ──────────────────────────────────────────
// Centro del círculo central; cada color llega por su pasillo y sube por
// una escalera hasta la compuerta donde se dibujan sus fichas coronadas
// (GOAL_XY, a 118 px del centro).
const ESCAPE_C = [627, 588];
const ESCAPE_DIR = {red: [0, -1], yellow: [-1, 0], blue: [0, 1], green: [1, 0]};
// Distancia al centro (px de la imagen).  El círculo de la imagen no está
// centrado del todo: los pasillos horizontales terminan ~12 px más lejos.
const LADDER_FOOT = {red: 196, blue: 196, yellow: 208, green: 209}, LADDER_TOP = 152;
// …y van sobre y = 583.5 (YM), 4.5 px por encima del centro: la escalera se alinea con su pasillo.
const LADDER_SHIFT = {red: [0.5, 0], blue: [0.5, 0], yellow: [0, -4.5], green: [0, -4.5]};

/** Puntos de la escalera de un color: pie (junto al pasillo) y tope (compuerta). */
function ladderOf(color) {
  const [dx, dy] = ESCAPE_DIR[color], [cx, cy] = ESCAPE_C;
  const f = LADDER_FOOT[color], [sx, sy] = LADDER_SHIFT[color];
  return {foot: [cx + sx + dx * f, cy + sy + dy * f],
          top: [cx + sx + dx * LADDER_TOP, cy + sy + dy * LADDER_TOP]};
}
