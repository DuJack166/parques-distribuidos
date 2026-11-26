// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/ship.js – Parqués Cósmico: monta la nave nodriza alrededor del tablero
// y la va destruyendo según el avance real de la partida (cosmic_state.js):
//   fase 1 (0–25 %) intacta · fase 2 (25–60 %) grietas, humo y chispas ·
//   fase 3 (60–99 %) trozos de ala al vacío, turbinas fallando, alarma ·
//   fase 4 (victoria) escape.js.
// Al iniciar la partida la nodriza llega desde el fondo del espacio con los motores a tope,
// frena sobre el terreno de juego, se asienta con un pequeño rebote y luego aparece el HUD.
// Solo escucha los mensajes que ya recibe el cliente: no toca la lógica del juego.
"use strict";

// Emisores en px del tablero: [x, y, trozo dueño | null, fase mínima]
const SMOKE = [[-140, 610, "LA", 2], [1284, 150, null, 2], [1404, 930, "RB", 3], [130, 1204, null, 3]];
const FIRES = [[-150, 905, "LB", 3], [1397, 640, "RA", 3]];
const FLAMES = [[-143, 1134, "LB", "pod"], [1400, 1134, "RB", "pod"], [458, 1240, null, ""],
  [628, 1240, null, "main"], [798, 1240, null, ""]];
const BEACONS = [[-176, 560, "LA", "nav-red"], [1433, 560, "RA", "nav-green"], [628, -106, null, "strobe"],
  [-24, -20, null, "alarm"], [1281, -20, null, "alarm"], [-24, 1196, null, "alarm"], [1281, 1196, null, "alarm"]];
// Chispas y fragmentos nacen fuera del tablero y caen hacia afuera: nunca tapan el mapa.
const SPARK_AT = [[-150, 520, "LA"], [-120, 700, "LA"], [-160, 860, "LB"], [1407, 520, "RA"], [1377, 700, "RA"],
  [1417, 860, "RB"], [1280, 300, null], [-22, 1000, null], [300, 1196, null], [1282, 760, null], [940, 1198, null]];
const CHUNK_AT = {LA: 0.66, RA: 0.74, LB: 0.83, RB: 0.92};
const CRACK_AT = [[0.25, "d-crk1"], [0.40, "d-crk2"], [0.52, "d-crk3"], [0.60, "d-scorch"]];

const Ship = {
  root: null, chunks: {}, damage: 0, phase: 1, over: false, ambientT: 0, gen: 0,

  build() {
    this.root = $("ship-float");
    const hull = $("ship"), box = [SHIP.SX, SHIP.SY, SHIP.SW, SHIP.SH];
    hull.innerHTML = hullSvg();
    Fx.layer = $("ship-fx");
    for (const ch of CHUNKS) {
      const b = bboxOf(ch.pts), el = document.createElement("div");
      el.className = `chunk chunk-${ch.id}`; el.innerHTML = chunkSvg(ch);
      this.place(el, b, box, true);
      hull.append(el);
      const J = ch.id[0] === "L" ? WING_J : mirrorX(WING_J);
      this.chunks[ch.id] = {id: ch.id, el, box: b, lost: false, anim: null,
        seam: ch.id[1] === "A" ? [J[1], J[2], J[3]] : [J[5], J[6], J[7]]};
    }
    const owner = id => (id ? [this.chunks[id].el, this.chunks[id].box] : [hull, box]);
    const add = (id, x, y, cls, html = "") => {
      const [parent, pbox] = owner(id), el = document.createElement("i");
      el.className = cls; el.innerHTML = html;
      this.place(el, [x, y, 0, 0], pbox, false); parent.append(el);
    };
    SMOKE.forEach(([x, y, id, ph]) => add(id, x, y, `smoke p${ph}`, "<b></b><b></b><b></b><b></b>"));
    FIRES.forEach(([x, y, id, ph]) => add(id, x, y, `fire p${ph}`, "<b></b><b></b>"));
    FLAMES.forEach(([x, y, id, kind]) => add(id, x, y, `flame ${kind}`, "<b></b>"));
    BEACONS.forEach(([x, y, id, kind]) => add(id, x, y, `beacon ${kind}`));
    $("deck").innerHTML = escapeSvg() + seamsSvg();
    BoardSkin.build($("board-skin"));
  },

  /** Posiciona `el` (caja [x,y,w,h] en px del tablero) en % de la caja padre. */
  place(el, [x, y, w, h], [px, py, pw, ph], sized) {
    el.style.left = `${(x - px) / pw * 100}%`; el.style.top = `${(y - py) / ph * 100}%`;
    if (sized) { el.style.width = `${w / pw * 100}%`; el.style.height = `${h / ph * 100}%`; }
  },

  /** Nueva partida: nave intacta. */
  reset() {
    this.over = false; this.damage = -1; this.phase = 0; this.gen++;
    this.root.className = "floating";
    for (const ch of Object.values(this.chunks)) {
      if (ch.anim) ch.anim.cancel();
      Object.assign(ch, {lost: false, anim: null, pending: false}); ch.el.style.opacity = "";
    }
    if (Fx.shakeAnim) Fx.shakeAnim.cancel();
    TokenAnim.reset(); Escape.reset();
    this.setDamage(0);
  },

  /** Llegada de la nave con el mapa (GAME_STARTED): ≈2.4 s, solo transform/opacity. */
  arrive() {
    const col = $("board-col"), hud = $("panel");
    if (Fx.reduced) {
      [col, hud].forEach(el => el.animate([{opacity: 0}, {opacity: 1}], {duration: 300}));
      return;
    }
    this.root.classList.add("arriving");
    const a = col.animate([
      // Cada tramo con su curva: largo frenado al bajar, rebote corto al asentarse.
      {transform: "translate3d(0,-115vh,0) scale(.22) rotate(-7deg)", opacity: 0, offset: 0, easing: "cubic-bezier(.16,.5,.28,1)"},
      {transform: "translate3d(0,5vh,0) scale(1.035) rotate(.8deg)", opacity: 1, offset: 0.68, easing: "cubic-bezier(.4,0,.4,1)"},
      {transform: "translate3d(0,-1.2vh,0) scale(.995) rotate(-.2deg)", offset: 0.86, easing: "cubic-bezier(.4,0,.2,1)"},
      {transform: "none", opacity: 1, offset: 1}], {duration: 2400, easing: "linear"});
    hud.animate([{opacity: 0}, {opacity: 0, offset: 0.6}, {opacity: 1}], {duration: 2700, easing: "ease-out"});
    this.later(() => Fx.shake(0.9), 1630);        // toca el terreno: un golpe seco
    a.onfinish = () => this.root.classList.remove("arriving");
  },

  /** Tras cada mensaje del servidor: el daño solo crece (la nave no se repara). */
  sync() {
    if (this.over || $("game").hidden) return;
    const d = gameProgress(S.positions);
    if (d > this.damage + 1e-6) this.setDamage(d);
  },

  setDamage(d) {
    this.damage = d;
    const ph = Math.min(3, phaseOf(d)), cl = this.root.classList;
    cl.toggle("dmg2", ph >= 2); cl.toggle("dmg3", ph >= 3);
    CRACK_AT.forEach(([at, c]) => cl.toggle(c, d >= at));
    let k = 0;                          // trozos grandes: uno tras otro, nunca todos juntos
    for (const [id, at] of Object.entries(CHUNK_AT)) {
      const ch = this.chunks[id];
      if (d < at || ch.lost || ch.pending) continue;
      ch.pending = true;
      this.later(() => Fx.detach(ch), 900 * k++);
    }
    if (ph !== this.phase) {
      this.phase = ph;
      $("alarm").hidden = ph < 3;
      Cosmos.setRate(ph >= 3 ? 2.4 : ph === 2 ? 1.35 : 1);
      this.ambient();
    }
  },

  /** setTimeout que se anula si empieza otra partida. */
  later(fn, ms) { const g = this.gen; setTimeout(() => { if (g === this.gen) fn(); }, ms); },

  /** Cortocircuitos al azar en las fases 2 y 3 (más seguidos en la 3). */
  ambient() {
    clearTimeout(this.ambientT);
    if (this.phase < 2 || this.over) return;
    const [lo, hi] = this.phase >= 3 ? [700, 1900] : [1700, 4000];
    this.ambientT = setTimeout(() => {
      if (!$("game").hidden && !document.hidden) {
        const pts = SPARK_AT.filter(([, , id]) => !id || !this.chunks[id].lost);
        const [x, y] = pts[Math.floor(Math.random() * pts.length)];
        Fx.sparks(x, y, this.phase >= 3 ? 9 : 6);
        if (this.phase >= 3 && Math.random() < 0.35) Fx.debris(x, y, 2);
      }
      this.ambient();
    }, rand(lo, hi));
  },

  /** Captura: sacudida física; desde la fase 2 se desprenden fragmentos. */
  hit() {
    const ph = this.phase;
    Fx.shake(ph >= 3 ? 1.1 : ph === 2 ? 0.8 : 0.45);
    if (ph < 2) return;
    const pts = SPARK_AT.filter(([, , id]) => !id || !this.chunks[id].lost);
    for (let i = 0; i < (ph >= 3 ? 3 : 2); i++) {
      const [x, y] = pts[Math.floor(Math.random() * pts.length)];
      Fx.debris(x, y, ph >= 3 ? 5 : 4); Fx.sparks(x, y, 6);
    }
  },

  /** Fase 4: la nodriza termina de colapsar (la nave de escape ya despegó). */
  collapse() {
    this.over = true; clearTimeout(this.ambientT);
    this.root.classList.add("dmg2", "dmg3", "dmg4", "d-crk1", "d-crk2", "d-crk3", "d-scorch");
    this.root.classList.remove("floating");
    $("alarm").hidden = false;
    Object.values(this.chunks).filter(c => !c.lost).forEach((c, k) => this.later(() => Fx.detach(c, true), 260 * k));
  },
};

// ── Ganchos: solo observan los mensajes que ya maneja app.js ─────────
(() => {
  const H = App.handlers, after = (type, fn) => {
    const prev = H[type];
    H[type] = p => { if (prev) prev(p); fn(p); };
  };
  after("GAME_STARTED", () => { Ship.reset(); Ship.arrive(); });
  after("MOVE_OK", p => { if (p.captured) Ship.hit(); });
  after("MOVE_FAIL", () => TokenAnim.releaseHolds());
  after("ERROR", () => TokenAnim.releaseHolds());
  const handle = App.handle;
  App.handle = msg => { handle(msg); Ship.sync(); };
})();

document.addEventListener("DOMContentLoaded", () => { Ship.build(); Ship.reset(); });
