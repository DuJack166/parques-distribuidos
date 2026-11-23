// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/token_anim.js – Parqués Cósmico: movimiento visual de las fichas.
// Solo cambia DÓNDE se pinta cada ficha mientras viaja; la posición lógica es
// siempre la del servidor (S.positions) y el destino final es el mismo que
// calcula layoutTokens (render.js).  Las casillas seguidas forman UNA curva
// continua (Catmull-Rom no uniforme por el centro de cada casilla) que se recorre
// por longitud de arco: arranca y frena suave, va pareja en medio y da un pequeño
// salto en cada casilla.  Vuelo a la cárcel al ser capturada y subida por la
// escalera de la nave de escape.  Sin arrays nuevos por fotograma.
"use strict";

const HOP_MS = 120, HOPS_MAX_MS = 1250, CLIMB_MS = 210, FLY_MS = 620, GLIDE_MS = 190;
const HOLD_MS = 1500, GOAL_FADE_MS = 450, PATH_MIN_MS = 180, PATH_SUB = 10, RAMP = 0.18;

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
function routeLegs(color, route, target, from) {
  // Vuelo directo: salir de la cárcel, volver a ella o coronar.  Una sola casilla es un paso.
  const to = route[route.length - 1];
  const direct = route.length === 1 && (from === undefined || from === JAIL || to === JAIL || from === GOAL || to === GOAL), legs = [];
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

/** Perfil de recorrido 0..1: rampa suave (velocidad en smoothstep) al arrancar y al
 *  frenar, y velocidad constante en medio: los pasos caen casi a ritmo parejo. */
function travel(u) {
  const a = RAMP, v = 1 / (1 - a);
  const up = x => v * a * (x * x * x - x * x * x * x / 2);
  if (u <= 0) return 0;
  if (u >= 1) return 1;
  if (u < a) return up(u / a);
  if (u > 1 - a) return 1 - up((1 - u) / a);
  return v * (a / 2 + u - a);
}

/** Curva por los puntos `pts` (Hermite con tangentes Catmull-Rom escaladas por la
 *  longitud de cada tramo: no se pasa de largo en las cuñas cortas), muestreada y
 *  con longitudes acumuladas para recorrerla a velocidad pareja. */
function buildPath(pts) {
  const n = pts.length - 1, N = n * PATH_SUB + 1;
  const xs = new Float32Array(N), ys = new Float32Array(N), cum = new Float32Array(N), node = new Float32Array(n + 1);
  const d = i => (i < 0 || i >= n ? 0 : Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]));
  const tan = (i, k, len) => {                       // tangente en el punto i, escalada al tramo
    const a = pts[Math.max(0, i - 1)], b = pts[Math.min(n, i + 1)], den = d(i - 1) + d(i) || 1;
    return (b[k] - a[k]) / den * len;
  };
  let j = 0;
  for (let i = 0; i < n; i++) {
    const P = pts[i], Q = pts[i + 1], len = d(i);
    const m0x = tan(i, 0, len), m0y = tan(i, 1, len), m1x = tan(i + 1, 0, len), m1y = tan(i + 1, 1, len);
    for (let q = i ? 1 : 0; q <= PATH_SUB; q++) {
      const t = q / PATH_SUB, t2 = t * t, t3 = t2 * t;
      const h00 = 2 * t3 - 3 * t2 + 1, h10 = t3 - 2 * t2 + t, h01 = -2 * t3 + 3 * t2, h11 = t3 - t2;
      xs[j] = h00 * P[0] + h10 * m0x + h01 * Q[0] + h11 * m1x;
      ys[j] = h00 * P[1] + h10 * m0y + h01 * Q[1] + h11 * m1y;
      cum[j] = j ? cum[j - 1] + Math.hypot(xs[j] - xs[j - 1], ys[j] - ys[j - 1]) : 0;
      j++;
    }
    node[i + 1] = cum[j - 1];
  }
  return {xs, ys, cum, node, total: cum[N - 1] || 1, k: 0, c: 0};
}

const POSE = [0, 0, 1];                              // resultado reutilizado de TokenAnim.pose
function setPose(x, y, k) { POSE[0] = x; POSE[1] = y; POSE[2] = k; return POSE; }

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
    for (let i = 0; i < legs.length; i++) {
      if (legs[i].kind === "hop") {                  // casillas seguidas: una sola curva continua
        const pts = [p0];
        let ms = 0;
        for (; i < legs.length && legs[i].kind === "hop"; i++) { pts.push(legs[i].p); ms += legs[i].ms; }
        i--;
        ms = Math.max(PATH_MIN_MS, ms);
        const p1 = pts[pts.length - 1];
        s.segs.push({p0, p1, t0, ms, kind: "path", path: buildPath(pts)});
        t0 += ms; p0 = p1;
        continue;
      }
      const leg = legs[i];
      s.segs.push({p0, p1: leg.p, t0, ms: leg.ms, kind: leg.kind});
      t0 += leg.ms; p0 = leg.p;
    }
  },

  /** Punto de la curva a la fracción `u` del tiempo, con salto en cada casilla. */
  walk(g, u) {
    const P = g.path, dist = travel(u) * P.total, {xs, ys, cum, node} = P;
    while (P.k < cum.length - 2 && cum[P.k + 1] < dist) P.k++;
    while (P.c < node.length - 2 && node[P.c + 1] < dist) P.c++;
    const a = P.k, span = cum[a + 1] - cum[a] || 1, f = Math.min(1, Math.max(0, (dist - cum[a]) / span));
    const cell = (dist - node[P.c]) / ((node[P.c + 1] - node[P.c]) || 1);
    return setPose(xs[a] + (xs[a + 1] - xs[a]) * f, ys[a] + (ys[a + 1] - ys[a]) * f, 1 + 0.12 * Math.sin(Math.PI * Math.min(1, cell)));
  },

  /** Punto donde se ve la ficha ahora: [x, y, escala]. */
  pose(s, now) {
    if (s.hold) {
      if (now < s.hold.until) return setPose(s.hold.x, s.hold.y, 1);
      this.plan(s, [s.hold.x, s.hold.y], [{p: [s.tx, s.ty], kind: "glide", ms: GLIDE_MS}], now);
    }
    while (s.segs.length && now >= s.segs[0].t0 + s.segs[0].ms) s.segs.shift();
    const g = s.segs[0];
    if (!g || now < g.t0) return g ? setPose(g.p0[0], g.p0[1], 1) : setPose(s.tx, s.ty, 1);
    const u = (now - g.t0) / g.ms;
    if (g.kind === "path") return this.walk(g, u);
    const e = g.kind === "climb" ? u : ease(u);
    let x = g.p0[0] + (g.p1[0] - g.p0[0]) * e, y = g.p0[1] + (g.p1[1] - g.p0[1]) * e;
    const bump = Math.sin(Math.PI * u);
    if (g.kind === "fly") {                   // arco y escala: la ficha «salta» por el aire
      const dx = g.p1[0] - g.p0[0], dy = g.p1[1] - g.p0[1], L = Math.hypot(dx, dy) || 1;
      const h = Math.min(90, L * 0.22) * bump;
      x += -dy / L * h; y += dx / L * h;
      return setPose(x, y, 1 + 0.3 * bump);
    }
    return setPose(x, y, g.kind === "hop" ? 1 + 0.16 * bump : 1);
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
          : routeLegs(tk.col, tokenRoute(tk.col, s.pos, tk.pos), target, s.pos);
        s.pos = tk.pos; s.tx = tk.x; s.ty = tk.y;
        this.plan(s, [cx, cy], legs, now);
      }
      const [x, y, k] = this.pose(s, now);
      let a;
      if (this.goalFadeAt && tk.pos === GOAL) a = Math.max(0, 1 - (now - this.goalFadeAt) / GOAL_FADE_MS);
      out.push({...tk, x, y, r: tk.r * k, r0: tk.r, a});
    }
    for (const key of [...this.st.keys()]) if (!seen.has(key)) this.st.delete(key);
    return out;
  },
};
