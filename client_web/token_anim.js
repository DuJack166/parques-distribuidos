// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/token_anim.js – Parqués Cósmico: movimiento visual de las fichas.
// Solo cambia DÓNDE se pinta cada ficha mientras viaja; la posición lógica es
// siempre la del servidor (S.positions) y el destino final es el mismo que
// calcula layoutTokens (render.js).  Saltos casilla a casilla, vuelo a la
// cárcel al ser capturada y subida por la escalera de la nave de escape.
"use strict";

const HOP_MS = 120, HOPS_MAX_MS = 1250, CLIMB_MS = 210, FLY_MS = 620, GLIDE_MS = 190;
const HOLD_MS = 1500, GOAL_FADE_MS = 450;

/** Casillas que pisa una ficha de `from` a `to` (sin el origen; la última es
 *  `to`).  Salir de la cárcel, volver a ella o coronar de un salto: directo. */
function tokenRoute(color, from, to) {
  if (from === to) return [];
  if (from === JAIL || to === JAIL || from === GOAL) return [to];
  const out = [];
  let cur = from;
  for (let k = 0; k < 16 && cur !== to && cur !== null; k++) { cur = computeDest(color, cur, 1); out.push(cur); }
  return cur === to ? out : [to];
}

/** Tramos [{p, kind, ms}] desde el punto actual hasta `target` ([x, y] final). */
function routeLegs(color, route, target) {
  const direct = route.length === 1, legs = [];
  const hops = route.filter(p => p !== GOAL).length;
  const hopMs = Math.min(HOP_MS, HOPS_MAX_MS / Math.max(1, hops));
  route.forEach((pos, i) => {
    const last = i === route.length - 1;
    if (pos === GOAL) {                       // pie de la escalera → compuerta → su sitio
      const {foot, top} = ladderOf(color);
      legs.push({p: foot, kind: direct ? "fly" : "hop", ms: direct ? FLY_MS : hopMs},
        {p: top, kind: "climb", ms: CLIMB_MS}, {p: target, kind: "climb", ms: CLIMB_MS});
    } else {
      const p = last ? target : cellOf(color, pos, 0).slice(0, 2);
      legs.push(direct ? {p, kind: "fly", ms: FLY_MS} : {p, kind: "hop", ms: hopMs});
    }
  });
  return legs;
}

const ease = t => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);

const TokenAnim = {
  st: new Map(),        // "color:idx" → {pos, tx, ty, segs, hold}
  goalFadeAt: 0,        // victoria: las fichas en la Meta abordan la nave (se desvanecen)

  reset() { this.st.clear(); this.goalFadeAt = 0; },

  /** Ficha soltada en (x, y): con `keep` espera ahí la respuesta del servidor;
   *  si no, vuelve deslizándose a su casilla. */
  dropAt(col, idx, x, y, keep) {
    const s = this.st.get(`${col}:${idx}`);
    if (!s) return;
    const now = performance.now();
    if (keep) { s.hold = {x, y, until: now + HOLD_MS}; s.segs = []; }
    else this.plan(s, [x, y], [{p: [s.tx, s.ty], kind: "glide", ms: GLIDE_MS}], now);
  },
  releaseHolds() { for (const s of this.st.values()) if (s.hold) s.hold.until = 0; },

  plan(s, from, legs, now) {
    s.segs = []; s.hold = null;
    let t0 = now, p0 = from;
    for (const leg of legs) {
      s.segs.push({p0, p1: leg.p, t0, ms: leg.ms, kind: leg.kind});
      t0 += leg.ms; p0 = leg.p;
    }
  },

  /** Punto donde se ve la ficha ahora: [x, y, escala]. */
  pose(s, now) {
    if (s.hold) {
      if (now < s.hold.until) return [s.hold.x, s.hold.y, 1];
      this.plan(s, [s.hold.x, s.hold.y], [{p: [s.tx, s.ty], kind: "glide", ms: GLIDE_MS}], now);
    }
    while (s.segs.length && now >= s.segs[0].t0 + s.segs[0].ms) s.segs.shift();
    const g = s.segs[0];
    if (!g || now < g.t0) return g ? [...g.p0, 1] : [s.tx, s.ty, 1];
    const u = (now - g.t0) / g.ms, e = g.kind === "climb" ? u : ease(u);
    let x = g.p0[0] + (g.p1[0] - g.p0[0]) * e, y = g.p0[1] + (g.p1[1] - g.p0[1]) * e;
    const bump = Math.sin(Math.PI * u);
    if (g.kind === "fly") {                   // arco y escala: la ficha «salta» por el aire
      const dx = g.p1[0] - g.p0[0], dy = g.p1[1] - g.p0[1], L = Math.hypot(dx, dy) || 1;
      const h = Math.min(90, L * 0.22) * bump;
      x += -dy / L * h; y += dx / L * h;
      return [x, y, 1 + 0.3 * bump];
    }
    return [x, y, g.kind === "hop" ? 1 + 0.16 * bump : 1];
  },

  /** Recibe las fichas de layoutTokens y devuelve dónde pintarlas este fotograma. */
  frame(toks, now) {
    const seen = new Set(), out = [];
    for (const tk of toks) {
      const key = `${tk.col}:${tk.idx}`;
      let s = this.st.get(key);
      seen.add(key);
      if (!s) { s = {pos: tk.pos, tx: tk.x, ty: tk.y, segs: [], hold: null}; this.st.set(key, s); }
      if (s.pos !== tk.pos || s.tx !== tk.x || s.ty !== tk.y) {
        const [cx, cy] = this.pose(s, now), target = [tk.x, tk.y];
        const legs = s.pos === tk.pos || s.hold
          ? [{p: target, kind: "glide", ms: GLIDE_MS}]         // reacomodo en la casilla o ficha soltada
          : routeLegs(tk.col, tokenRoute(tk.col, s.pos, tk.pos), target);
        s.pos = tk.pos; s.tx = tk.x; s.ty = tk.y;
        this.plan(s, [cx, cy], legs, now);
      }
      const [x, y, k] = this.pose(s, now);
      let a;
      if (this.goalFadeAt && tk.pos === GOAL) a = Math.max(0, 1 - (now - this.goalFadeAt) / GOAL_FADE_MS);
      out.push({...tk, x, y, r: tk.r * k, a});
    }
    for (const key of [...this.st.keys()]) if (!seen.has(key)) this.st.delete(key);
    return out;
  },
};
