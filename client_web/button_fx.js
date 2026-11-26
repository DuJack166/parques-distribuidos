// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/button_fx.js – Parqués Cósmico: efectos de «Registrarse» e «Iniciar Sesión»,
// sutiles: halo suave que sigue al cursor (CSS --mx/--my), un realce fino de 1 px que se abre
// ~10 px al hacer clic y la entrada del formulario (BtnFX.reveal, ≈280 ms).  El realce va en un
// canvas de pantalla completa por encima de las pantallas (#fx-burst, pointer-events none):
// nunca lo recorta el botón ni su contenedor, y el canvas solo anima mientras hay efectos.
"use strict";

const BtnFX = {
  cv: null, c: null, dpr: 1, raf: 0, fx: [], reduced: false,
  EASE: "cubic-bezier(.22, 1, .36, 1)",
  TINT: {register: [196, 181, 253], login: [103, 232, 249]},

  init() {
    this.cv = document.getElementById("fx-burst");
    this.c = this.cv.getContext("2d");
    this.reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let rt = 0;   // un solo ajuste cuando el tamaño se asienta (teclado del celular)
    this.resize(); addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => this.resize(), 220); });
    document.addEventListener("pointermove", e => {         // halo que sigue al cursor
      const b = e.target.closest && e.target.closest(".tac-btn");
      if (!b) return;
      const r = b.getBoundingClientRect();
      b.style.setProperty("--mx", `${e.clientX - r.left}px`);
      b.style.setProperty("--my", `${e.clientY - r.top}px`);
    }, {passive: true});
  },

  resize() {
    this.dpr = Math.min(LITE ? 1.5 : 2, devicePixelRatio || 1);
    if (this.cv.width === Math.round(innerWidth * this.dpr) && this.cv.height === Math.round(innerHeight * this.dpr)) return;
    this.cv.width = Math.round(innerWidth * this.dpr); this.cv.height = Math.round(innerHeight * this.dpr);
  },

  tint(b) { return this.TINT[b.dataset.go] || this.TINT.login; },

  /** Clic: realce fino de 1 px que se abre ~10 px alrededor del botón y se apaga (240 ms). */
  burst(b) {
    if (this.reduced) return;
    this.fx.push({t0: performance.now(), ms: 240, r: b.getBoundingClientRect(), col: this.tint(b)});
    this.run();
  },

  run() { if (!this.raf) this.raf = requestAnimationFrame(t => this.tick(t)); },

  tick(now) {
    const {c, dpr} = this;
    c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, this.cv.width, this.cv.height);
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.fx = this.fx.filter(f => this.wave(f, now));
    this.raf = this.fx.length ? requestAnimationFrame(t => this.tick(t)) : 0;
  },

  /** Contorno biselado del botón que crece y se desvanece. */
  wave(f, now) {
    const k = (now - f.t0) / f.ms;
    if (k >= 1) return false;
    const {c} = this, e = 1 - (1 - k) ** 3, [r, g, b] = f.col, grow = e * 10;
    const {left, top, width, height} = f.r, x0 = left - grow, y0 = top - grow, w = width + grow * 2, h = height + grow * 2;
    const cut = 16 + grow * 0.4;
    c.lineWidth = 1; c.strokeStyle = `rgba(${r},${g},${b},${0.8 * (1 - k)})`;
    c.beginPath();
    c.moveTo(x0 + cut, y0); c.lineTo(x0 + w, y0); c.lineTo(x0 + w, y0 + h - cut);
    c.lineTo(x0 + w - cut, y0 + h); c.lineTo(x0, y0 + h); c.lineTo(x0, y0 + cut); c.closePath(); c.stroke();
    return true;
  },

  /** El formulario aparece: opacidad, escala .98→1 y 6 px de subida (≈280 ms, interrumpible). */
  reveal(panel) {
    (panel._fx || []).forEach(a => a.cancel());
    panel._fx = [panel.animate(
      [{opacity: 0, transform: "translateY(6px) scale(.98)"}, {opacity: 1, transform: "none"}],
      {duration: 280, easing: this.EASE})];
  },
};

document.addEventListener("DOMContentLoaded", () => BtnFX.init());
