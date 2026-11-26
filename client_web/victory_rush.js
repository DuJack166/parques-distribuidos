// Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
// client_web/victory_rush.js – Victoria por abandono: «¡A la nave de escape!».
// Si los demás salen de la partida y queda un solo jugador (GAME_OVER reason «abandono»), antes de
// la secuencia de escape (escape.js) la nodriza entra en alerta roja y empieza a romperse, y las 4
// fichas del ganador —desde donde estén, incluso en la cárcel o antes del dado inicial, cuando aún
// no se ven— aparecen y recorren el mapa a toda velocidad por su camino real (casilla a casilla,
// pasillo de su color y escalera) hasta abordar la nave de escape.  Luego sigue escape.js: la
// nodriza colapsa, la nave de escape despega y aparece la victoria.  Solo visual: la partida ya
// terminó en el servidor.  Con «reducir movimiento» se salta (va directo al ganador).
"use strict";

const RUSH = {
  START: {red: 0, yellow: 17, blue: 34, green: 51},   // casilla de Salida (docs/SPEC.md)
  STAGGER_MS: 170,       // cada ficha arranca un poco después de la anterior
  OUT_MS: 420,           // cárcel → Salida (salto)
  RUN_MS: [700, 2300],   // recorrido por las casillas: rápido, pero se ve el camino
  CLIMB_MS: 230,         // escalera → compuerta
  TAIL_MS: 380,          // pausa tras abordar la última, antes del despegue
};

/** Casillas que recorre una ficha desde `pos` hasta la Meta (la Salida primero si está en la cárcel). */
function rushRoute(color, pos) {
  if (pos === GOAL) return [];
  const out = [];
  let cur = pos === JAIL ? RUSH.START[color] : pos;
  if (pos === JAIL) out.push(cur);
  for (let k = 0; k < 120 && cur !== GOAL && cur !== null; k++) { cur = computeDest(color, cur, 1); if (cur !== null) out.push(cur); }
  return out;
}

const Rush = {
  timers: [],

  /** Lanza la huida de las fichas de `p.color` y llama a `done` cuando todas abordaron. */
  run(p, done) {
    const color = p.color, before = ((p.positions || {})[color] || [JAIL, JAIL, JAIL, JAIL]).slice();
    if (Fx.reduced || before.every(v => v === GOAL)) return done();
    const now = performance.now();
    // Puntos de partida: donde se ven ahora (o la cuna de la cárcel si aún no se pintaban)
    const start = {};
    for (const tk of layoutTokens({[color]: before})) {
      const s = TokenAnim.st.get(`${color}:${tk.idx}`);
      start[tk.idx] = s ? TokenAnim.pose(s, now).slice(0, 2) : [tk.x, tk.y];
    }
    S.positions = {...(p.positions || {}), [color]: [GOAL, GOAL, GOAL, GOAL]};   // todas a bordo
    let end = 0, order = 0;
    for (const tk of layoutTokens({[color]: S.positions[color]})) {
      const key = `${color}:${tk.idx}`, from = before[tk.idx];
      let s = TokenAnim.st.get(key);
      if (!s) { s = {pos: from, tx: tk.x, ty: tk.y, segs: [], hold: null}; TokenAnim.st.set(key, s); }
      s.pos = GOAL; s.tx = tk.x; s.ty = tk.y;                       // TokenAnim no vuelve a planear
      if (from === GOAL) continue;
      const route = rushRoute(color, from), cells = route.filter(v => v !== GOAL);
      const runMs = Math.min(RUSH.RUN_MS[1], Math.max(RUSH.RUN_MS[0], cells.length * 34));
      const hop = runMs / Math.max(1, cells.length - (from === JAIL ? 1 : 0)), legs = [];
      route.forEach((pos, i) => {
        if (pos === GOAL) {
          const {foot, top} = ladderOf(color);
          legs.push({p: foot, kind: "hop", ms: hop}, {p: top, kind: "climb", ms: RUSH.CLIMB_MS},
            {p: [tk.x, tk.y], kind: "climb", ms: RUSH.CLIMB_MS});
        } else if (i === 0 && from === JAIL) {
          legs.push({p: cellOf(color, pos, 0).slice(0, 2), kind: "fly", ms: RUSH.OUT_MS});
        } else legs.push({p: cellOf(color, pos, 0).slice(0, 2), kind: "hop", ms: hop});
      });
      const t0 = now + RUSH.STAGGER_MS * order++;
      TokenAnim.plan(s, start[tk.idx] || [tk.x, tk.y], legs, t0);
      end = Math.max(end, t0 - now + legs.reduce((a, l) => a + l.ms, 0));
    }
    this.alarm(end);
    this.later(end + RUSH.TAIL_MS, done);
  },

  /** La nodriza se rompe mientras huyen: alerta roja, sacudidas, chispas y fragmentos. */
  alarm(ms) {
    Ship.setDamage(Math.max(Ship.damage, 0.97));
    Ship.hit();
    for (let t = 650; t < ms; t += 650) this.later(t, () => Ship.hit());
  },

  later(ms, fn) { this.timers.push(setTimeout(fn, ms)); },
  reset() { this.timers.forEach(clearTimeout); this.timers = []; },
};
