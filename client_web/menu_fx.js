// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/menu_fx.js – Parqués Cósmico: capa canvas de la portada y los menús, entre
// el cielo (cosmos.js) y las pantallas.  Sin sesión: agujero negro con disco de acreción,
// lente gravitacional, partículas en espiral y su campo gravitacional (menu_gravity.js:
// naves y planetas que traga, y algún dado-meteorito ocasional).  Con sesión (menú y «Jugar»): lluvia de
// dados-meteorito (menu_dice.js).  Un solo requestAnimationFrame que se detiene en las
// demás vistas, en la partida y con la pestaña oculta; `pointer-events: none` en CSS.
"use strict";

const MenuFX = {
  cv: null, c: null, W: 0, H: 0, dpr: 1, mode: null, raf: 0, last: 0, t: 0, dt: 0, reduced: false, typing: false,
  // Sin sesión: agujero negro.  Con sesión: la misma lluvia de dados en todo el menú (no se corta al navegar).
  MODES: {landing: "hole", register: "hole", login: "hole", menu: "dice", play: "dice", public: "dice",
    private: "dice", room: "dice", instructions: "dice", options: "dice"},

  init() {
    this.cv = document.getElementById("menu-fx");
    this.c = this.cv.getContext("2d");
    this.reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    // Un cambio de tamaño reconstruye sprites y lienzos de pantalla completa: se hace UNA vez,
    // cuando el tamaño se asienta (el teclado del celular dispara decenas de eventos seguidos).
    let rt = 0;
    addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => this.refit(), 220); });
    document.addEventListener("visibilitychange", () => this.wake());
    document.getElementById("shell").addEventListener("scroll", e => { Hole.scroll = e.target.scrollTop; }, {passive: true});
    this.resize();
    this.view(Nav.current);
  },

  /** Solo si cambió el tamaño; con el teclado abierto (escribiendo) el alto no cuenta. */
  refit() {
    if (innerWidth === this.W && (innerHeight === this.H || this.typing)) return;
    this.resize(); if (this.reduced) this.frame(0);
  },

  resize() {
    this.dpr = Math.min(LITE ? 1 : 1.25, devicePixelRatio || 1);   // nítido y liviano (pantalla completa)
    this.W = innerWidth; this.H = innerHeight;
    this.cv.width = Math.round(this.W * this.dpr); this.cv.height = Math.round(this.H * this.dpr);
    Hole.build(this); Dice.build(this); Gravity.build(this);
  },

  /** Lo llama Nav.go en cada cambio de pantalla. */
  view(name) {
    document.body.dataset.view = name;
    this.mode = this.MODES[name] || null;
    this.cv.dataset.mode = this.mode || "off";
    if (this.mode === "hole") Hole.place(this);
    this.wake();
  },

  live() { return this.mode && !document.hidden && !document.getElementById("shell").hidden; },

  wake() {
    cancelAnimationFrame(this.raf); this.raf = 0;
    if (!this.live()) { this.c.setTransform(1, 0, 0, 1, 0, 0); this.c.clearRect(0, 0, this.cv.width, this.cv.height); return; }
    if (this.reduced) { this.frame(0); return; }   // un cuadro quieto
    this.last = performance.now(); this.dt = 0;
    this.raf = requestAnimationFrame(t => this.tick(t));
  },

  tick(now) {
    if (this.typing) { this.raf = 0; return; }   // escribiendo en el celular: cuadro quieto (mobile.js)
    if (!this.live()) return this.wake();
    // dt suavizado: el jitter del rAF no se nota como tirones en la velocidad.
    const raw = Math.min(0.05, (now - this.last) / 1000);
    this.dt = this.dt ? this.dt + (raw - this.dt) * 0.25 : raw;
    this.last = now; this.frame(Math.min(raw * 1.5, this.dt));
    this.raf = requestAnimationFrame(t => this.tick(t));
  },

  frame(dt) {
    const {c, dpr} = this;
    this.t += dt;
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.clearRect(0, 0, this.cv.width, this.cv.height);
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (this.mode === "hole") { Hole.draw(this, dt); Gravity.draw(this, dt); } else Dice.draw(this, dt);
    Burst.draw(this);                              // ondas de las transiciones (menu_transitions.js)
  },
};

/** Sprite radial (brillo) pintado una vez y reutilizado con drawImage. */
function glowSprite(r, stops) {
  const [cv, c] = makeCanvas(r * 2, r * 2), g = c.createRadialGradient(r, r, 0, r, r, r);
  stops.forEach(([o, col]) => g.addColorStop(o, col));
  c.fillStyle = g; c.fillRect(0, 0, r * 2, r * 2);
  return cv;
}

// ── Agujero negro ──────────────────────────────────────────────────
const Hole = {
  R: 0, cx: 0, cy: 0, y0: 0, scroll: 0, TILT: 0.26, disk: null, halo: null, parts: [], glow: 0,

  /** Algo cruzó el horizonte: el disco se enciende ~300 ms (menu_gravity.js). */
  flash(k = 1) { this.glow = Math.min(1.6, this.glow + k); },

  build(fx) {
    const {W, H} = fx;
    this.R = W < 640 ? Math.max(54, W * 0.15) : Math.max(34, Math.min(W, H) * 0.105);
    this.place(fx);
    const R = this.R, out = R * 4.4, rnd = seeded(77);
    // Disco: anillos y vetas de plasma (violeta afuera → cian → ámbar junto al horizonte).
    const [cv, c] = makeCanvas(out * 2, out * 2);
    c.translate(out, out); c.globalCompositeOperation = "lighter";
    const base = c.createRadialGradient(0, 0, R * 1.15, 0, 0, out);
    [[0, "rgba(255,214,140,.95)"], [.12, "rgba(255,150,70,.7)"], [.3, "rgba(56,189,248,.45)"],
      [.6, "rgba(139,92,246,.28)"], [1, "rgba(80,40,160,0)"]].forEach(([o, s]) => base.addColorStop(o, s));
    c.fillStyle = base; c.beginPath(); c.arc(0, 0, out, 0, Math.PI * 2); c.moveTo(R * 1.15, 0); c.arc(0, 0, R * 1.15, Math.PI * 2, 0, true); c.fill();
    for (let i = 0; i < 520; i++) {
      const f = rnd() ** 1.7, r = R * 1.2 + f * (out - R * 1.25), a0 = rnd() * 7, len = 0.3 + rnd() * 1.6;
      const col = f < .16 ? "255,226,170" : f < .42 ? "125,211,252" : f < .7 ? "167,139,250" : "196,120,255";
      c.strokeStyle = `rgba(${col},${(0.05 + rnd() * 0.22) * (1.2 - f)})`; c.lineWidth = 0.6 + rnd() * 2.2 * (1 - f);
      c.beginPath(); c.arc(0, 0, r, a0, a0 + len); c.stroke();
    }
    this.disk = cv; this.out = out;
    this.halo = glowSprite(Math.round(R * 3.4), [[0, "rgba(130,90,255,.34)"], [.45, "rgba(56,140,248,.1)"], [.85, "rgba(20,10,60,0)"], [1, "rgba(20,10,60,0)"]]);
    this.parts = Array.from({length: W < 640 ? 120 : 230}, () => this.spawn(true));
    Absorb.build(R);                              // jirones, anillo de fotones y chorros (menu_absorb.js)
  },

  /** En la portada ocupa su hueco sobre el título (.hole-anchor); en los formularios, el centro. */
  place(fx) {
    const anchor = document.querySelector("#view-landing:not([hidden]) .hole-anchor");
    const r = anchor && anchor.getBoundingClientRect();
    this.scroll = document.getElementById("shell").scrollTop;
    this.cx = r && r.width ? r.left + r.width / 2 : fx.W / 2;
    this.y0 = (r && r.width ? r.top + r.height / 2 : fx.H / 2) + this.scroll;
  },

  spawn(anywhere) {
    const R = this.R, r = anywhere ? R * (1.4 + Math.random() * 6.5) : R * (5.5 + Math.random() * 2.5);
    return {r, a: Math.random() * Math.PI * 2, s: 0.6 + Math.random() * 1.6, h: Math.random()};
  },

  /** Partículas en espiral: giran más rápido cerca del horizonte y caen hacia él. */
  particles(fx, dt, front) {
    const {c} = fx, R = this.R;
    c.globalCompositeOperation = "lighter";
    for (const p of this.parts) {
      const sin = Math.sin(p.a);
      if ((sin > 0) !== front) continue;
      const w = 1.9 * (R / p.r) ** 1.5;
      const x0 = this.cx + p.r * Math.cos(p.a), y0 = this.cy + p.r * sin * this.TILT;
      if (front) { p.a += w * dt; p.r -= (R * 0.22 + R * 2.2 / p.r * R * 0.18) * dt * p.s; }
      const x1 = this.cx + p.r * Math.cos(p.a), y1 = this.cy + p.r * Math.sin(p.a) * this.TILT;
      const k = Math.min(1, (p.r - R) / (R * 6)), hot = 1 - k;
      c.strokeStyle = hot > .72 ? `rgba(255,220,160,${.5 + hot * .5})`
        : p.h < .5 ? `rgba(125,211,252,${.35 + hot * .5})` : `rgba(192,132,252,${.35 + hot * .5})`;
      c.lineWidth = 0.7 + hot * 1.4;
      c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1 + (x1 - x0) * 2, y1 + (y1 - y0) * 2); c.stroke();
      if (p.r < R * 1.08) Object.assign(p, this.spawn(false));
    }
    // las partículas de la mitad trasera también avanzan (sin pintarse dos veces)
    if (!front) for (const p of this.parts) if (Math.sin(p.a) <= 0) {
      p.a += 1.9 * (R / p.r) ** 1.5 * dt; p.r -= (R * 0.22 + R * 2.2 / p.r * R * 0.18) * dt * p.s;
    }
    c.globalCompositeOperation = "source-over";
  },

  diskHalf(fx, upper) {
    const {c} = fx, o = this.out;
    c.save(); c.beginPath();
    c.rect(this.cx - o, upper ? this.cy - o : this.cy, o * 2, o);
    c.clip();
    c.translate(this.cx, this.cy); c.scale(1, this.TILT); c.rotate(fx.t * 0.16);
    c.globalCompositeOperation = "lighter";
    c.drawImage(this.disk, -o, -o, o * 2, o * 2);
    c.restore();
  },

  draw(fx, dt) {
    this.cy = this.y0 - this.scroll;
    const {c} = fx, R = this.R, {cx, cy} = this;
    if (cy < -this.out * 0.6) return;            // fuera de la vista al bajar a «Acerca del Juego»
    const hr = this.halo.width / 2;
    c.globalCompositeOperation = "lighter";
    c.drawImage(this.halo, cx - hr, cy - hr);
    c.globalCompositeOperation = "source-over";
    // Lente gravitacional: la luz del disco trasero se curva por encima y por debajo del horizonte.
    const pulse = 0.85 + 0.15 * Math.sin(fx.t * 1.3);
    for (const [ry, a, col] of [[1.62, .55, "255,196,120"], [1.38, .4, "125,211,252"], [1.2, .7, "255,238,200"]]) {
      c.save(); c.translate(cx, cy); c.rotate(Math.sin(fx.t * 0.2) * 0.02);
      c.strokeStyle = `rgba(${col},${a * pulse})`; c.lineWidth = R * (ry > 1.5 ? 0.16 : 0.07);
      c.beginPath(); c.ellipse(0, -R * 0.02, R * ry, R * ry * 0.94, 0, Math.PI * 1.02, Math.PI * 1.98); c.stroke();
      c.globalAlpha = 0.45;
      c.beginPath(); c.ellipse(0, R * 0.02, R * ry * 0.98, R * ry * 0.62, 0, Math.PI * 0.08, Math.PI * 0.92); c.stroke();
      c.restore();
    }
    this.diskHalf(fx, true);
    this.particles(fx, dt, false);
    Absorb.debris(fx, dt, false);
    // Horizonte de sucesos: negro absoluto con el anillo de fotones encendido.
    const g = c.createRadialGradient(cx, cy, R * 0.7, cx, cy, R * 1.12);
    g.addColorStop(0, "#000"); g.addColorStop(0.86, "#000"); g.addColorStop(0.93, "rgba(255,226,180,.95)");
    g.addColorStop(1, "rgba(255,180,90,0)");
    c.fillStyle = g; c.beginPath(); c.arc(cx, cy, R * 1.12, 0, Math.PI * 2); c.fill();
    this.diskHalf(fx, false);
    this.particles(fx, dt, true);
    Absorb.debris(fx, dt, true);
    Absorb.draw(fx, dt);
    if (this.glow > 0) {                          // destello de energía en el disco de acreción
      const k = Math.min(1, this.glow), hr2 = hr * (1.05 + 0.25 * (1 - k));
      c.globalCompositeOperation = "lighter"; c.globalAlpha = k * 0.9;
      c.drawImage(this.halo, cx - hr2, cy - hr2 * this.TILT * 2.4, hr2 * 2, hr2 * 2 * this.TILT * 2.4);
      c.strokeStyle = `rgba(255,226,180,${k * 0.8})`; c.lineWidth = R * 0.08 * k;
      c.beginPath(); c.ellipse(cx, cy, R * (1.2 + (1 - k) * 1.6), R * (1.2 + (1 - k) * 1.6) * this.TILT * 1.6, 0, 0, Math.PI * 2); c.stroke();
      c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
      this.glow = Math.max(0, this.glow - dt / 0.3);
    }
  },
};

document.addEventListener("DOMContentLoaded", () => MenuFX.init());
