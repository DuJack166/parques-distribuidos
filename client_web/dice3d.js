// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/dice3d.js – Parqués Cósmico: los dos dados de la partida como cubos CSS 3D
// (preserve-3d) flotando en gravedad cero.  Al pulsar «Lanzar» aceleran hasta un giro
// rápido; cuando llega el resultado del SERVIDOR (UI.dice → Dice3D.show) frenan sin saltos
// sobre la cara exacta de ese valor: una curva de Hermite quíntica parte del ángulo y la
// velocidad que lleva el cubo y llega con velocidad y aceleración cero.  Un solo
// requestAnimationFrame que corre solo mientras algún dado se mueve; solo cambia `transform`.
// Último tramo (SPEC §3, `count = 1`): el segundo cubo se recoge con una transición y solo gira,
// aterriza y suena el primero, centrado.
"use strict";

const Dice3D = {
  // Orientación del cubo [rotateX, rotateY] que deja al frente la cara con ese valor.
  ORIENT: {1: [0, 0], 2: [0, -90], 3: [-90, 0], 4: [90, 0], 5: [0, 90], 6: [0, 180]},
  // Caras: valor y transformación que la coloca en el cubo.
  FACES: [[1, "rotateY(0deg)"], [6, "rotateY(180deg)"], [2, "rotateY(90deg)"],
    [5, "rotateY(-90deg)"], [3, "rotateX(90deg)"], [4, "rotateX(-90deg)"]],
  PIPS: {1: [4], 2: [0, 8], 3: [0, 4, 8], 4: [0, 2, 6, 8], 5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8]},
  SPIN: [[560, 430], [610, 390]],          // giro de «lanzando» (°/s en X y Y)
  rot: [[0, 0], [0, 0]],
  st: [null, null],                        // {mode: "spin"|"land", v, t, from, to, ms, v0}
  raf: 0, last: 0, els: [null, null], count: 2,
  reduced: matchMedia("(prefers-reduced-motion: reduce)").matches,

  build() {
    ["die1", "die2"].forEach((id, k) => {
      const faces = this.FACES.map(([v, tf]) =>
        `<div class="face f${v}" style="transform:${tf} translateZ(calc(var(--d) / 2))">${
          Array.from({length: 9}, (_, i) => `<i class="${this.PIPS[v].includes(i) ? "on" : ""}"></i>`).join("")}</div>`).join("");
      const el = document.getElementById(id);
      el.innerHTML = `<div class="tilt"><div class="cube">${faces}</div></div><span class="burst"></span>`;
      el.style.setProperty("--float-delay", `${-k * 2.3}s`);
      this.els[k] = el.querySelector(".cube");
      this.set(k, this.rot[k], 0);
    });
  },

  cube(k) { return this.els[k] || document.querySelector(`#die${k + 1} .cube`); },

  paint(k) {
    const c = this.cube(k), [rx, ry] = this.rot[k];
    if (c) c.style.transform = `rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg)`;
  },

  /** Orientación inmediata (sin animación). */
  set(k, [rx, ry]) {
    this.rot[k] = [rx, ry]; this.st[k] = null;
    const c = this.cube(k);
    if (c) c.style.transition = "none";
    this.paint(k);
  },

  /** Primer número ≥ `from` congruente con `base` (mod 360). */
  ahead(from, base) { return base + 360 * Math.ceil((from - base) / 360); },

  /** Velocidad angular actual [°/s, °/s] del dado k. */
  vel(k) {
    const s = this.st[k];
    if (!s) return [0, 0];
    if (s.mode === "spin") return s.v.slice();
    const u = Math.min(1, s.t / s.ms), d1 = 1 - 18 * u * u + 32 * u ** 3 - 15 * u ** 4, d5 = 30 * u * u * (1 - u) ** 2;
    return [0, 1].map(i => (s.v0[i] * s.ms / 1000 * d1 + (s.to[i] - s.from[i]) * d5) / (s.ms / 1000));
  },

  loop() {
    if (this.raf) return;
    this.last = performance.now();
    const tick = now => {
      const dt = Math.min(0.05, (now - this.last) / 1000); this.last = now;
      let busy = false;
      for (let k = 0; k < 2; k++) busy = this.advance(k, dt) || busy;
      this.raf = busy ? requestAnimationFrame(tick) : 0;
    };
    this.raf = requestAnimationFrame(tick);
  },

  advance(k, dt) {
    const s = this.st[k];
    if (!s) return false;
    s.t += dt * 1000;
    if (s.mode === "spin") {
      // Acelera suave hasta el giro; si el servidor no responde en 3 s, se detiene despacio.
      const goal = s.t < 3000 ? this.SPIN[k] : [0, 0], f = 1 - Math.exp(-dt * (s.t < 3000 ? 7 : 2.5));
      for (const i of [0, 1]) { s.v[i] += (goal[i] - s.v[i]) * f; this.rot[k][i] += s.v[i] * dt; }
      this.paint(k);
      if (s.t > 3000 && Math.abs(s.v[0]) + Math.abs(s.v[1]) < 4) { this.st[k] = null; return false; }
      return true;
    }
    const u = Math.min(1, s.t / s.ms), T = s.ms / 1000;
    const h0 = 1 - 10 * u ** 3 + 15 * u ** 4 - 6 * u ** 5, h1 = u - 6 * u ** 3 + 8 * u ** 4 - 3 * u ** 5, h5 = 1 - h0;
    for (const i of [0, 1]) this.rot[k][i] = s.from[i] * h0 + s.v0[i] * T * h1 + s.to[i] * h5;
    this.paint(k);
    if (u >= 1) { this.rot[k] = s.to.slice(); this.st[k] = null; return false; }
    return true;
  },

  /** Uno o dos dados: el segundo se recoge (o vuelve) con una transición de la fila. */
  setCount(n) {
    if (n === this.count) return;
    this.count = n;
    const row = document.querySelector(".dice-row"), d2 = document.getElementById("die2");
    row.classList.toggle("single", n === 1);
    d2.setAttribute("aria-hidden", String(n === 1));
    if (n === 1) { this.st[1] = null; d2.classList.remove("rolling", "landed"); }
  },

  /** Giro rápido mientras el servidor responde (sigue sin cortes cuando llega el valor). */
  tumble() {
    if (this.reduced) return;
    [0, 1].slice(0, this.count).forEach(k => {
      this.st[k] = {mode: "spin", v: this.vel(k), t: 0};
      document.getElementById(`die${k + 1}`).classList.add("rolling");
    });
    this.loop();
  },

  /** Muestra el resultado real del servidor; con `animate` aterriza girando. */
  show(values, animate = true) {
    this.setCount(values.length === 1 ? 1 : 2);
    [0, 1].slice(0, this.count).forEach(k => {
      const v = values[k], el = document.getElementById(`die${k + 1}`);
      el.classList.remove("rolling");
      if (!this.ORIENT[v]) { el.dataset.value = ""; el.classList.add("idle"); return; }
      el.classList.remove("idle");
      el.dataset.value = v;
      const [bx, by] = this.ORIENT[v], [rx, ry] = this.rot[k];
      if (!animate || this.reduced) return this.set(k, [this.ahead(rx, bx), this.ahead(ry, by)]);
      // Al menos dos vueltas más desde donde va el cubo, frenando sobre la cara del servidor.
      const v0 = this.vel(k), ms = 950 + k * 120;
      const to = [this.ahead(rx + 720 + k * 90 + v0[0] * 0.3, bx), this.ahead(ry + 540 + k * 180 + v0[1] * 0.3, by)];
      this.st[k] = {mode: "land", t: 0, ms, from: [rx, ry], to, v0};
      el.classList.remove("landed"); void el.offsetWidth; el.classList.add("landed");
    });
    this.loop();
  },
};

// El botón y la tecla Espacio llaman a App.roll: si de verdad se envió la tirada, giran.
{
  const roll = App.roll;
  App.roll = () => {
    const before = S.rollInFlight;
    roll();
    if (!before && S.rollInFlight) Dice3D.tumble();
  };
}
document.addEventListener("DOMContentLoaded", () => Dice3D.build());
