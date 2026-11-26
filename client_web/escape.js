// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/escape.js – Parqués Cósmico, fase 4: al llegar GAME_OVER con ganador, las
// fichas abordan la nave de escape, sus escaleras se recogen y las puertas se
// cierran, el tablero se agrieta y se parte, la nodriza colapsa y la nave de
// escape despega hacia la pantalla; luego aparece el ganador y se vuelve al menú
// como siempre (mismo manejador GAME_OVER de app.js, solo que unos segundos después).
// Si ganó porque los demás abandonaron, antes sus fichas huyen a la nave (victory_rush.js).
"use strict";

// Línea de tiempo (ms desde GAME_OVER)
const CINE = {seams: 0, doors: 0, ignite: 700, breakup: 950, lift: 1150, title: 3300, end: 6400};

const Escape = {
  running: false, timers: [], anims: [], done: null,

  at(ms, fn) { this.timers.push(setTimeout(fn, ms)); },
  svg() { return document.querySelector(".escape"); },

  /** Vuelve todo a su sitio (nueva partida o fin de la secuencia). */
  reset() {
    this.timers.forEach(clearTimeout); this.anims.forEach(a => a.cancel());
    this.timers = []; this.anims = []; this.running = false;
    const svg = this.svg(), deck = $("deck");
    if (svg && svg.parentElement !== deck) deck.prepend(svg);
    if (svg) svg.classList.remove("closing", "ignite");
    deck.classList.remove("breaking");
    document.querySelectorAll(".piece").forEach(el => el.remove());
    $("board-wrap").classList.remove("broken");
    $("cine").hidden = true; $("cine").className = "";
    $("panel").classList.remove("dimmed");
    TokenAnim.goalFadeAt = 0;
    if (typeof Rush !== "undefined") Rush.reset();
  },

  play(p, done) {
    this.reset();
    this.running = true; this.done = done;
    const cine = $("cine"), boat = $("cine-ship"), svg = this.svg();
    $("cine-winner").textContent = p.winner;
    cine.style.setProperty("--c", COLORS[p.color] || "#7fe7ff");
    $("cine-sub").textContent = p.reason === "abandono"
      ? "ganó la partida: los demás abandonaron la nave" : "llegó a la nave de escape con sus 4 fichas";
    cine.hidden = false;
    $("panel").classList.add("dimmed");
    if (Fx.reduced) {                                  // sin movimiento: solo el ganador
      cine.classList.add("show-title");
      return this.at(2400, () => this.finish());
    }
    // La nave de escape sale del tablero a una capa propia, en el mismo sitio.
    const r = svg.getBoundingClientRect();
    Object.assign(boat.style, {left: `${r.left}px`, top: `${r.top}px`, width: `${r.width}px`, height: `${r.height}px`});
    boat.append(svg);
    TokenAnim.goalFadeAt = performance.now();         // las fichas coronadas abordan
    this.at(CINE.doors, () => svg.classList.add("closing"));
    this.at(CINE.seams, () => { $("deck").classList.add("breaking"); Ship.collapse(); });
    this.at(CINE.ignite, () => { svg.classList.add("ignite"); cine.classList.add("ignite"); });
    this.at(CINE.breakup, () => this.breakBoard());
    this.at(CINE.lift, () => {
      Cosmos.setRate(3.2);
      this.anims.push(boat.animate([
        {transform: "translate(0,0) scale(1)", opacity: 1, easing: "cubic-bezier(.2,.6,.35,1)"},
        {transform: "translate(0,-3vh) scale(1.1)", opacity: 1, offset: 0.28, easing: "cubic-bezier(.55,0,.85,.35)"},
        {transform: "translate(0,-12vh) scale(3.6)", opacity: 1, offset: 0.82},
        {transform: "translate(0,-16vh) scale(4.6)", opacity: 0}], {duration: 2700, fill: "forwards"}));
    });
    this.at(CINE.title, () => cine.classList.add("show-title"));
    this.at(CINE.end, () => this.finish());
    this.at(700, () => { cine.onclick = () => this.finish(); });   // clic: saltar
  },

  /** El tablero se parte en 4 trozos que se separan y caen con la nodriza. */
  breakBoard() {
    const wrap = $("board-wrap"), skin = $("board-skin"), toks = $("board-canvas");
    const w = Math.round(BOARD_W * 0.75), h = Math.round(BOARD_H * 0.75), u = wrap.clientWidth / BOARD_W;
    BOARD_PIECES.forEach((poly, k) => {
      const el = document.createElement("div"), cv = document.createElement("canvas");
      cv.width = w; cv.height = h;
      const c = cv.getContext("2d");
      c.drawImage(skin, 0, 0, w, h); c.drawImage(toks, 0, 0, w, h);
      el.className = "piece"; el.append(cv);
      el.style.clipPath = `polygon(${poly.map(([x, y]) => `${x}% ${y}%`).join(",")})`;
      const cx = poly.reduce((a, q) => a + q[0], 0) / poly.length, cy = poly.reduce((a, q) => a + q[1], 0) / poly.length;
      el.style.transformOrigin = `${cx}% ${cy}%`;
      wrap.append(el);
      const sx = Math.sign(cx - 50), sy = Math.sign(cy - 50), spin = (k % 2 ? 1 : -1) * rand(9, 18);
      this.anims.push(el.animate([
        {transform: "translate(0,0) rotate(0deg)", opacity: 1},
        {transform: `translate(${sx * 26 * u}px,${(sy * 18 + 30) * u}px) rotate(${spin * 0.25}deg)`, opacity: 1, offset: 0.25},
        {transform: `translate(${sx * 150 * u}px,${(sy * 60 + 520) * u}px) rotate(${spin}deg) scale(.8)`, opacity: 0}],
        {duration: 3000 + 180 * k, easing: "cubic-bezier(.4,0,.85,.6)", fill: "forwards"}));
    });
    wrap.classList.add("broken");                    // oculta el tablero entero, quedan los trozos
    this.anims.push($("ship-float").animate([          // la nodriza se hunde y se pierde atrás
      {transform: "translate3d(0,0,0) scale(1) rotate(0deg)", opacity: 1},
      {transform: "translate3d(0,3%,0) scale(.97) rotate(-.6deg)", opacity: 1, offset: 0.3},
      {transform: "translate3d(0,30%,0) scale(.78) rotate(-4deg)", opacity: 0}],
      {duration: 3800, easing: "cubic-bezier(.45,0,.85,.5)", fill: "forwards"}));
  },

  finish() {
    if (!this.running) return;
    const done = this.done, alive = !$("game").hidden;
    this.running = false; this.done = null;
    $("cine").onclick = null;
    if (alive && done) done();                       // GAME_OVER de app.js: menú + resumen
    Ship.reset();
  },
};

// ── Gancho: GAME_OVER con ganador espera a que termine la secuencia ──
(() => {
  const over = App.handlers.GAME_OVER;
  App.handlers.GAME_OVER = p => {
    if (!S.registered || !p.winner || $("game").hidden || Escape.running) return over(p);
    S.positions = p.positions || S.positions;          // tablero final; nadie más puede jugar
    Object.assign(S, {playing: false, initialPhase: false, currentTurn: "", remaining: [],
      pendingCrown: false, crownable: [], turnDeadline: 0});
    const escape = () => Escape.play(p, () => over(p));
    if (p.reason !== "abandono") return escape();
    Escape.running = true;                              // los demás abandonaron: primero huyen sus fichas
    $("panel").classList.add("dimmed");
    Rush.run(p, escape);                                // victory_rush.js
  };
})();
