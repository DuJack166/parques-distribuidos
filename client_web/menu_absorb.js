// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/menu_absorb.js – Parqués Cósmico: lo que el agujero negro de la portada se come.
// Mientras algo cae (menu_gravity.js), la marea le arranca jirones de su color que se suman
// al disco en espiral y se calientan a blanco-ámbar junto al horizonte; el objeto se
// enrojece al acercarse.  Al cruzar el horizonte: el anillo de fotones se enciende, una onda
// de choque recorre el plano del disco y dos chorros relativistas salen por el eje.
// Pools fijos (sin objetos nuevos por cuadro); lo dibuja Hole.draw (menu_fx.js).
"use strict";

const Absorb = {
  bits: [], events: [], jet: null, red: null, R: 0,
  N_BITS: 180, N_EVENTS: 4,

  build(R) {
    this.R = R;
    this.bits = Array.from({length: this.N_BITS}, () => ({on: false, r: 0, a: 0, s: 1, w: 0, rgb: null, life: 0}));
    this.events = Array.from({length: this.N_EVENTS}, () => ({on: false, t: 0, k: 1, rgb: null}));
    // Chorro: haz vertical que nace brillante en el centro y se abre y apaga hacia la punta.
    const [cv, c] = makeCanvas(64, 256), g = c.createLinearGradient(0, 256, 0, 0);
    g.addColorStop(0, "rgba(255,255,255,.95)"); g.addColorStop(.15, "rgba(165,243,252,.75)");
    g.addColorStop(.55, "rgba(139,92,246,.3)"); g.addColorStop(1, "rgba(80,40,160,0)");
    c.fillStyle = g;
    c.beginPath(); c.moveTo(30, 256); c.lineTo(34, 256); c.lineTo(52, 0); c.lineTo(12, 0); c.closePath(); c.fill();
    c.globalCompositeOperation = "lighter"; c.fillStyle = "rgba(255,255,255,.5)";
    c.beginPath(); c.moveTo(31, 256); c.lineTo(33, 256); c.lineTo(36, 40); c.lineTo(28, 40); c.closePath(); c.fill();
    this.jet = cv;
    this.red = glowSprite(32, [[0, "rgba(255,120,80,.85)"], [.4, "rgba(255,60,40,.35)"], [1, "rgba(120,0,0,0)"]]);
  },

  /** Jirón arrancado por la marea en (x, y): entra a la espiral del disco. */
  shed(x, y, rgb) {
    if (MenuFX.reduced) return;
    const b = this.bits.find(p => !p.on);
    if (!b) return;
    const dx = x - Hole.cx, dy = y - Hole.cy;
    b.on = true; b.r = Math.max(this.R * 1.2, Math.hypot(dx, dy)); b.a = Math.atan2(dy, dx);
    b.s = 1; b.w = 0.7 + Math.random() * 0.6; b.rgb = rgb; b.life = 0;
  },

  /** Brillo rojizo sobre un objeto que cae (corrimiento al rojo): `k` 0..1. */
  redshift(c, x, y, size, k) {
    if (k <= 0) return;
    c.globalCompositeOperation = "lighter"; c.globalAlpha = Math.min(1, k) * 0.7;
    const h = size * (1 + k);
    c.drawImage(this.red, x - h, y - h, h * 2, h * 2);
    c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
  },

  /** El horizonte se tragó algo de masa `k` (planeta 1.4, dado 1, nave 0.7, roca 0.5). */
  swallow(rgb, k) {
    Hole.flash(Math.min(1.2, 0.4 + k * 0.5));
    if (MenuFX.reduced) return;
    const e = this.events.find(v => !v.on) || this.events.reduce((m, v) => (v.t > m.t ? v : m));
    e.on = true; e.t = 0; e.k = k; e.rgb = rgb;
  },

  /** Jirones en espiral: misma partición delante/detrás del horizonte que Hole.particles. */
  debris(fx, dt, front) {
    const {c} = fx, R = this.R, T = Hole.TILT;
    c.globalCompositeOperation = "lighter"; c.lineCap = "round";
    for (const b of this.bits) {
      if (!b.on || (Math.sin(b.a) > 0) !== front) continue;
      const sq = T + (1 - T) * b.s;                    // nace en pantalla y se aplana al disco
      const x0 = Hole.cx + b.r * Math.cos(b.a), y0 = Hole.cy + b.r * Math.sin(b.a) * sq;
      b.life += dt; b.s = Math.max(0, b.s - dt * 1.6);
      b.a += 2.1 * (R / b.r) ** 1.5 * dt * b.w;
      b.r -= (R * 0.35 + R * R * 0.9 / b.r) * dt * b.w;
      if (b.r < R * 1.06) { b.on = false; continue; }
      const x1 = Hole.cx + b.r * Math.cos(b.a), y1 = Hole.cy + b.r * Math.sin(b.a) * (T + (1 - T) * b.s);
      const hot = Math.max(0, Math.min(1, 1 - (b.r - R) / (R * 2.2))), fade = Math.min(1, b.life * 6);
      const [r, g, bl] = b.rgb;
      c.strokeStyle = `rgb(${r + (255 - r) * hot | 0},${g + (226 - g) * hot | 0},${bl + (170 - bl) * hot | 0})`;
      c.globalAlpha = (0.45 + 0.5 * hot) * fade;
      c.lineWidth = 0.8 + hot * 1.8;
      c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1 + (x1 - x0) * 1.5, y1 + (y1 - y0) * 1.5); c.stroke();
    }
    c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
  },

  /** Anillo de fotones, onda de choque en el plano del disco y chorros por el eje. */
  draw(fx, dt) {
    const {c} = fx, R = this.R, {cx, cy, TILT} = Hole;
    const out = u => 1 - (1 - u) ** 3;
    c.globalCompositeOperation = "lighter";
    for (const e of this.events) {
      if (!e.on) continue;
      e.t += dt;
      const [r, g, b] = e.rgb, k = e.k;
      // 1) Anillo de fotones (≈0.6 s): se enciende sobre el horizonte y se apaga suave.
      const u1 = Math.min(1, e.t / 0.6), a1 = (1 - out(u1)) * Math.min(1, e.t * 20);
      if (a1 > 0) {
        c.globalAlpha = a1 * 0.85;
        c.strokeStyle = "rgb(255,236,200)"; c.lineWidth = R * (0.05 + 0.07 * k) * (1 - u1 * 0.5);
        c.beginPath(); c.arc(cx, cy, R * (1.1 + 0.06 * u1), 0, Math.PI * 2); c.stroke();
        c.globalAlpha = a1 * 0.5; c.strokeStyle = `rgb(${r},${g},${b})`; c.lineWidth = R * 0.2 * k * (1 - u1);
        c.beginPath(); c.arc(cx, cy, R * 1.22, 0, Math.PI * 2); c.stroke();
      }
      // 2) Onda de choque (≈1.1 s) que recorre el disco inclinado.
      const u2 = Math.min(1, e.t / 1.1), rw = R * (1.25 + 3.2 * out(u2));
      if (u2 < 1) {
        c.globalAlpha = (1 - u2) ** 1.6 * 0.55 * Math.min(1, k);
        c.strokeStyle = `rgb(${r + 255 >> 1},${g + 255 >> 1},${b + 255 >> 1})`; c.lineWidth = R * 0.07 * (1 - u2) + 1;
        c.beginPath(); c.ellipse(cx, cy, rw, rw * TILT * 1.15, 0, 0, Math.PI * 2); c.stroke();
      }
      // 3) Chorros relativistas (≈0.7 s): crecen rápido y se apagan.
      const u3 = Math.min(1, e.t / 0.7);
      if (u3 < 1) {
        const len = R * (1.0 + 1.4 * k) * out(Math.min(1, u3 * 2.2)), w = R * (0.42 + 0.16 * k);
        c.globalAlpha = (1 - u3) ** 1.4 * Math.min(1, 0.35 + 0.45 * k);
        const y0 = R * 0.92;                                   // nacen en los polos, sin tapar el horizonte
        c.drawImage(this.jet, cx - w / 2, cy - y0 - len, w, len);
        c.save(); c.translate(cx, cy); c.scale(1, -1); c.drawImage(this.jet, -w / 2, -y0 - len, w, len); c.restore();
      }
      if (e.t > 1.1) e.on = false;
    }
    c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
  },
};
