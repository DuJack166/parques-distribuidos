// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/ship_fx.js – Parqués Cósmico: efectos de daño de la nave nodriza.
// Chispas, fragmentos metálicos, sacudidas y trozos de ala que se desprenden.
// Cada pieza es un elemento propio animado SOLO con transform/opacity (Web
// Animations, compositor) y se borra al terminar; hay un tope de piezas vivas.
"use strict";

const FX_MAX = LITE ? 36 : 70;                     // tope de chispas/fragmentos a la vez
const rand = (a, b) => a + Math.random() * (b - a);

const Fx = {
  layer: null, live: 0, shakeAnim: null,
  reduced: matchMedia("(prefers-reduced-motion: reduce)").matches,

  /** Px de pantalla por px de la imagen del tablero. */
  unit() { return (this.layer.clientWidth || SHIP.SW) / SHIP.SW; },

  /** Elemento efímero en (x, y) de la nave; se borra al terminar su animación. */
  spawn(cls, x, y, frames, opts, html = "") {
    if (this.live >= FX_MAX || this.reduced || document.hidden) return null;
    const el = document.createElement("i");
    el.className = cls; el.innerHTML = html;
    el.style.left = `${(x - SHIP.SX) / SHIP.SW * 100}%`;
    el.style.top = `${(y - SHIP.SY) / SHIP.SH * 100}%`;
    this.layer.append(el); this.live++;
    const a = el.animate(frames, opts);
    a.onfinish = a.oncancel = () => { el.remove(); this.live--; };
    return a;
  },

  /** Sacudida física (intensidad k ≈ 0.4–1.4); interrumpe la anterior. */
  shake(k) {
    const el = document.getElementById("ship-shake");
    if (!el || this.reduced) return;
    if (this.shakeAnim) this.shakeAnim.cancel();
    const a = 10 * k, f = (x, y) => ({transform: `translate(${x * a}px,${y * a}px)`});
    this.shakeAnim = el.animate([f(0, 0), f(-1, 0.6), f(0.9, -0.7), f(-0.6, 0.5), f(0.4, -0.3), f(-0.15, 0.1), f(0, 0)],
      {duration: 380 + 140 * k, easing: "cubic-bezier(.2,.7,.3,1)"});
  },

  /** Cortocircuito: destello + chispas que saltan y caen hacia atrás. */
  sparks(x, y, n = 8) {
    const u = this.unit();
    this.spawn("fx-flash", x, y, [{transform: "translate(-50%,-50%) scale(.2)", opacity: 1},
      {transform: "translate(-50%,-50%) scale(1.5)", opacity: 0}], {duration: 260, easing: "ease-out"});
    for (let i = 0; i < n; i++) {
      const ang = rand(-Math.PI, Math.PI);
      let dx = Math.cos(ang), dy = Math.sin(ang);
      if (x < 0) dx = -Math.abs(dx); else if (x > BOARD_W) dx = Math.abs(dx);   // lejos del tablero
      if (y > BOARD_H) dy = Math.abs(dy);
      const d = rand(22, 70) * u, deg = Math.atan2(dy, dx) * 180 / Math.PI + 90;
      dx *= d; dy = dy * d + rand(10, 40) * u;
      this.spawn("fx-spark", x, y, [
        {transform: `translate(-50%,-50%) rotate(${deg}deg) scaleY(1)`, opacity: 1},
        {transform: `translate(calc(-50% + ${dx}px),calc(-50% + ${dy}px)) rotate(${deg}deg) scaleY(.35)`, opacity: 0}],
        {duration: rand(380, 720), easing: "cubic-bezier(.15,.6,.4,1)"});
    }
  },

  /** Fragmentos metálicos que se desprenden y caen hacia atrás girando. */
  debris(x, y, n = 6) {
    const u = this.unit();
    for (let i = 0; i < n; i++) {
      const s = rand(7, 20), pts = Array.from({length: 4 + (i % 2)}, (_, k) => {
        const a = k / (4 + (i % 2)) * Math.PI * 2, r = s * rand(0.55, 1);
        return `${(s + Math.cos(a) * r).toFixed(1)},${(s + Math.sin(a) * r).toFixed(1)}`;
      }).join(" ");
      const svg = `<svg viewBox="0 0 ${2 * s} ${2 * s}"><polygon points="${pts}" fill="#4d5c7b" stroke="#141a27" stroke-width="1.5"/>
        <polyline points="${pts.split(" ").slice(0, 2).join(" ")}" stroke="#a9bbdd" stroke-width="1.2" fill="none"/></svg>`;
      const out = x < 0 ? -1 : x > BOARD_W ? 1 : Math.sign(x - BOARD_W / 2) || 1;   // siempre hacia afuera
      const dx = out * rand(20, 160) * u, dy = rand(240, 520) * u, spin = rand(-540, 540);
      const a = this.spawn("fx-debris", x + rand(-20, 20), y + rand(-20, 20), [
        {transform: "translate(-50%,-50%) rotate(0deg) scale(1)", opacity: 1},
        {transform: `translate(calc(-50% + ${dx * 0.25}px),calc(-50% + ${dy * 0.15}px)) rotate(${spin * 0.3}deg) scale(1)`, opacity: 1, offset: 0.3},
        {transform: `translate(calc(-50% + ${dx}px),calc(-50% + ${dy}px)) rotate(${spin}deg) scale(.55)`, opacity: 0}],
        {duration: rand(1500, 2500), easing: "cubic-bezier(.35,.05,.8,.6)"}, svg);
      if (a) a.effect.target.style.width = a.effect.target.style.height = `${2 * s * u}px`;
    }
  },

  /** Un trozo de ala se suelta: chispas en la costura, sacudida y cae girando al vacío. */
  detach(chunk, quick = false) {
    if (!chunk || chunk.lost) return;
    chunk.lost = true;
    const side = chunk.id[0] === "L" ? -1 : 1, u = this.unit();
    document.getElementById("ship-float").classList.add(`lost-${chunk.id}`);
    chunk.seam.forEach(([x, y], k) => setTimeout(() => this.sparks(x, y, 7), k * 90));
    this.debris(...chunk.seam[1], quick ? 4 : 7);
    this.shake(quick ? 0.8 : 1.25);
    if (this.reduced) { chunk.el.style.opacity = 0; return; }
    chunk.el.style.transformOrigin = side < 0 ? "100% 50%" : "0% 50%";
    chunk.anim = chunk.el.animate([
      {transform: "translate(0,0) rotate(0deg)", opacity: 1},
      {transform: `translate(${side * 14 * u}px,${18 * u}px) rotate(${side * 5}deg)`, opacity: 1, offset: 0.14},
      {transform: `translate(${side * rand(200, 320) * u}px,${rand(760, 980) * u}px) rotate(${side * rand(70, 140)}deg) scale(.72)`, opacity: 0}],
      {duration: quick ? 3000 : 4600, easing: "cubic-bezier(.45,.02,.85,.55)", fill: "forwards"});
  },
};
