// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/menu_dice.js – Parqués Cósmico: lluvia de dados-meteorito del menú principal
// (solo con sesión).  Cubos 3D proyectados que giran mostrando caras con puntos luminosos
// rojos, verdes, azules y amarillos, en tres profundidades (parallax), con estela de plasma
// y chispas.  Las estelas y brillos se pintan una vez (sprites); por cuadro solo hay
// polígonos y drawImage.  Lo dibuja MenuFX (menu_fx.js).
"use strict";

const Dice = {
  list: [], sparks: [], trails: {}, heads: {}, ANG: 0.52, shot: null, nextShot: 4,
  COLORS: {red: [255, 77, 94], green: [52, 211, 120], blue: [80, 160, 255], yellow: [255, 207, 64]},
  // Caras: normal, ejes (u, v) y valor (opuestas suman 7).
  FACES: [[[0, 0, 1], [1, 0, 0], [0, 1, 0], 1], [[0, 0, -1], [-1, 0, 0], [0, 1, 0], 6],
    [[1, 0, 0], [0, 0, -1], [0, 1, 0], 2], [[-1, 0, 0], [0, 0, 1], [0, 1, 0], 5],
    [[0, 1, 0], [1, 0, 0], [0, 0, -1], 3], [[0, -1, 0], [1, 0, 0], [0, 0, 1], 4]],
  PIPS: {1: [[0, 0]], 2: [[-.5, -.5], [.5, .5]], 3: [[-.5, -.5], [0, 0], [.5, .5]],
    4: [[-.5, -.5], [.5, -.5], [-.5, .5], [.5, .5]], 5: [[-.5, -.5], [.5, -.5], [0, 0], [-.5, .5], [.5, .5]],
    6: [[-.5, -.5], [.5, -.5], [-.5, 0], [.5, 0], [-.5, .5], [.5, .5]]},
  L: (() => { const v = [-0.45, -0.6, 0.66], n = Math.hypot(...v); return v.map(x => x / n); })(),

  build(fx) {
    const names = Object.keys(this.COLORS);
    for (const k of names) {
      const [r, g, b] = this.COLORS[k];
      this.trails[k] = this.trailSprite(r, g, b);
      this.heads[k] = glowSprite(48, [[0, "rgba(255,255,255,.9)"], [.25, `rgba(${r},${g},${b},.55)`], [1, `rgba(${r},${g},${b},0)`]]);
    }
    const n = Math.round(Math.min(44, Math.max(14, fx.W * fx.H / 26000)));
    this.list = Array.from({length: n}, (_, i) => this.spawn(fx, names[i % 4], true)).sort((a, b) => a.z - b.z);
    this.sparks.length = 0; this.shot = null;
  },

  /** Estela: cuña que se afina, de blanco incandescente a plasma del color del dado. */
  trailSprite(r, g, b) {
    const [cv, c] = makeCanvas(256, 48), lg = c.createLinearGradient(0, 0, 256, 0);
    lg.addColorStop(0, "rgba(255,250,235,.95)"); lg.addColorStop(.12, "rgba(255,190,110,.75)");
    lg.addColorStop(.38, `rgba(${r},${g},${b},.45)`); lg.addColorStop(1, `rgba(${r},${g},${b},0)`);
    c.globalCompositeOperation = "lighter";
    for (const [w, a] of [[22, .35], [12, .6], [5, 1]]) {
      c.globalAlpha = a; c.fillStyle = lg;
      c.beginPath(); c.moveTo(0, 24 - w); c.quadraticCurveTo(90, 24 - w * 0.45, 256, 24);
      c.quadraticCurveTo(90, 24 + w * 0.45, 0, 24 + w); c.closePath(); c.fill();
    }
    return cv;
  },

  spawn(fx, color, anywhere) {
    const z = Math.random() ** 1.3, {W, H} = fx;
    const d = {z, color, s: 5 + z * 15, v: 35 + z * 140, rx: Math.random() * 6, ry: Math.random() * 6, rz: Math.random() * 6,
      wx: (Math.random() - .5) * 1.7, wy: (Math.random() - .5) * 1.7, wz: (Math.random() - .5) * 0.9, spark: 0};
    if (anywhere) { d.x = Math.random() * (W + H * 0.6); d.y = Math.random() * H; }
    else if (Math.random() < W / (W + H)) { d.x = Math.random() * (W + H * 0.6); d.y = -60; }
    else { d.x = W + 60 + Math.random() * H * 0.3; d.y = Math.random() * H * 0.7; }
    return d;
  },

  /** Matriz de rotación (Euler X·Y·Z) aplicada a un vector. */
  rot(d) {
    const [a, b, c] = [d.rx, d.ry, d.rz], ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b),
      cc = Math.cos(c), sc = Math.sin(c);
    return ([x, y, z]) => {
      let y1 = y * ca - z * sa, z1 = y * sa + z * ca;          // X
      let x2 = x * cb + z1 * sb, z2 = -x * sb + z1 * cb;       // Y
      return [x2 * cc - y1 * sc, x2 * sc + y1 * cc, z2];       // Z
    };
  },

  draw(fx, dt) {
    const {c} = fx, sin = Math.sin(this.ANG), cos = Math.cos(this.ANG), ang = Math.atan2(-cos, sin);
    for (let i = 0; i < this.list.length; i++) {
      const d = this.list[i];
      d.x -= sin * d.v * dt; d.y += cos * d.v * dt;
      d.rx += d.wx * dt; d.ry += d.wy * dt; d.rz += d.wz * dt;
      if (d.y > fx.H + 80 || d.x < -120) { this.list[i] = Object.assign(this.spawn(fx, d.color, false), {z: d.z, s: d.s, v: d.v}); continue; }
      this.meteor(fx, d, ang);
      if (d.z > 0.35 && (d.spark += dt * (2 + d.z * 9)) > 1) { d.spark = 0; this.emit(d, sin, cos); }
    }
    this.shooting(fx, dt, sin, cos, ang);
    this.drawSparks(c, dt);
  },

  /** De vez en cuando (6–14 s) cruza un dado «estrella fugaz» muy rápido; no se repite al salir. */
  shooting(fx, dt, sin, cos, ang) {
    if (!this.shot && (this.nextShot -= dt) <= 0) {
      const names = Object.keys(this.COLORS);
      this.shot = Object.assign(this.spawn(fx, names[Math.random() * 4 | 0], false),
        {z: 1, s: 15, v: 1250 + Math.random() * 350, shoot: true, wx: 9, wy: 7});
      this.nextShot = 6 + Math.random() * 8;
    }
    const d = this.shot;
    if (!d) return;
    d.x -= sin * d.v * dt; d.y += cos * d.v * dt; d.rx += d.wx * dt; d.ry += d.wy * dt;
    if (d.y > fx.H + 400 || d.x < -400) { this.shot = null; return; }
    this.meteor(fx, d, ang);
    if ((d.spark += dt * 40) > 1) { d.spark = 0; this.emit(d, sin, cos); }
  },

  meteor(fx, d, ang) {
    const {c, dpr} = fx, a = d.shoot ? 1 : 0.4 + d.z * 0.6, [r, g, b] = this.COLORS[d.color];
    // Estela y brillo del frente (aditivos), detrás del cubo; la fugaz deja una estela 4× más larga.
    const len = d.s * (5 + d.z * 7) * (d.shoot ? 4.2 : 1), w = d.s * (d.shoot ? 3.4 : 2.4);
    c.globalCompositeOperation = "lighter"; c.globalAlpha = a * 0.9;
    if (d.shoot) { c.save(); c.translate(d.x, d.y); c.rotate(ang); c.drawImage(this.trails[d.color], 0, -w / 4, len * 0.8, w / 2); c.restore(); }
    c.save(); c.translate(d.x, d.y); c.rotate(ang);
    c.drawImage(this.trails[d.color], -d.s * 0.4, -w / 2, len, w);
    c.restore();
    const hs = d.s * (d.shoot ? 5 : 3.2); c.globalAlpha = a * (d.shoot ? 0.9 : 0.55);
    c.drawImage(this.heads[d.color], d.x - hs, d.y - hs, hs * 2, hs * 2);
    // Cuerpo del dado: caras visibles con luz direccional y aristas encendidas.
    c.globalCompositeOperation = "source-over"; c.globalAlpha = a;
    const R = this.rot(d), s = d.s;
    for (let f = 0; f < 6; f++) {
      const [n0, u0, v0, val] = this.FACES[f], n = R(n0);
      if (n[2] <= 0.02) continue;
      const u = R(u0), v = R(v0), cx = d.x + n[0] * s, cy = d.y + n[1] * s;
      const lit = 0.32 + 0.68 * Math.max(0, n[0] * this.L[0] + n[1] * this.L[1] + n[2] * this.L[2]);
      c.setTransform(dpr * u[0] * s, dpr * u[1] * s, dpr * v[0] * s, dpr * v[1] * s, dpr * cx, dpr * cy);
      c.fillStyle = `rgb(${18 + lit * 70 + r * .12 * lit | 0},${20 + lit * 72 + g * .12 * lit | 0},${36 + lit * 92 + b * .12 * lit | 0})`;
      c.strokeStyle = `rgba(${r},${g},${b},.9)`; c.lineWidth = 0.09;
      c.beginPath(); c.rect(-1, -1, 2, 2); c.fill(); c.stroke();
      // Puntos luminosos: cada cara toma un color del juego (al girar se ven los cuatro).
      const pc = this.COLORS[Object.keys(this.COLORS)[(f + d.color.length) % 4]];
      c.globalCompositeOperation = "lighter";
      c.fillStyle = `rgba(${pc[0]},${pc[1]},${pc[2]},${0.35 * n[2]})`;
      c.beginPath(); for (const [x, y] of this.PIPS[val]) { c.moveTo(x + .3, y); c.arc(x, y, .3, 0, 6.3); } c.fill();
      c.fillStyle = `rgba(${pc[0] + 255 >> 1},${pc[1] + 255 >> 1},${pc[2] + 255 >> 1},${0.55 + 0.45 * n[2]})`;
      c.beginPath(); for (const [x, y] of this.PIPS[val]) { c.moveTo(x + .16, y); c.arc(x, y, .16, 0, 6.3); } c.fill();
      c.globalCompositeOperation = "source-over";
      c.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    c.globalAlpha = 1;
  },

  emit(d, sin, cos) {
    if (this.sparks.length > 360) return;
    const k = 1 + (d.z * 3 | 0);
    for (let i = 0; i < k; i++) {
      const spread = (Math.random() - .5) * 90 * d.z;
      this.sparks.push({x: d.x + (Math.random() - .5) * d.s, y: d.y + (Math.random() - .5) * d.s,
        vx: -sin * d.v * 0.25 + cos * spread, vy: cos * d.v * 0.25 + sin * spread,
        life: 0, max: 0.35 + Math.random() * 0.55, col: this.COLORS[d.color], z: d.z});
    }
  },

  drawSparks(c, dt) {
    c.globalCompositeOperation = "lighter"; c.lineCap = "round";
    let j = 0;
    for (const p of this.sparks) {
      p.life += dt;
      if (p.life >= p.max) continue;
      p.x += p.vx * dt; p.y += p.vy * dt; p.vx *= 0.97; p.vy *= 0.97;
      const k = 1 - p.life / p.max, hot = k > .6;
      c.strokeStyle = hot ? `rgba(255,226,170,${k})` : `rgba(${p.col[0]},${p.col[1]},${p.col[2]},${k})`;
      c.lineWidth = 0.6 + p.z * 1.4 * k;
      c.beginPath(); c.moveTo(p.x, p.y); c.lineTo(p.x - p.vx * 0.05, p.y - p.vy * 0.05); c.stroke();
      this.sparks[j++] = p;
    }
    this.sparks.length = j;
    c.globalCompositeOperation = "source-over";
  },
};
