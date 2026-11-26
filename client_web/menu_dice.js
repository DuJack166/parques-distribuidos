// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/menu_dice.js – Parqués Cósmico: lluvia de dados-meteorito del menú principal
// (solo con sesión).  Cubos 3D proyectados que giran mostrando caras con puntos luminosos
// rojos, verdes, azules y amarillos, en tres profundidades (parallax), con estela de plasma
// y chispas.  Las estelas, brillos, colores y trazados de los puntos se preparan una vez;
// por cuadro solo hay transformaciones, fill/stroke de Path2D y drawImage, sin arrays,
// closures ni strings nuevos (el recolector de basura no interrumpe la animación).
// Lo dibuja MenuFX (menu_fx.js).
"use strict";

const Dice = {
  list: [], sparks: [], nSparks: 0, MAX_SPARKS: LITE ? 160 : 360, trails: {}, heads: {}, ANG: 0.52, shot: null, nextShot: 4,
  COLORS: {red: [255, 77, 94], green: [52, 211, 120], blue: [80, 160, 255], yellow: [255, 207, 64]},
  NAMES: ["red", "green", "blue", "yellow"],
  M: new Float32Array(9),                       // rotación del dado actual (columnas = ejes girados)
  style: {}, SQUARE: null, PIP_OUT: {}, PIP_IN: {}, LIT_STEPS: 32,
  // Caras: normal, ejes (u, v) y valor (opuestas suman 7).
  FACES: [[[0, 0, 1], [1, 0, 0], [0, 1, 0], 1], [[0, 0, -1], [-1, 0, 0], [0, 1, 0], 6],
    [[1, 0, 0], [0, 0, -1], [0, 1, 0], 2], [[-1, 0, 0], [0, 0, 1], [0, 1, 0], 5],
    [[0, 1, 0], [1, 0, 0], [0, 0, -1], 3], [[0, -1, 0], [1, 0, 0], [0, 0, 1], 4]],
  PIPS: {1: [[0, 0]], 2: [[-.5, -.5], [.5, .5]], 3: [[-.5, -.5], [0, 0], [.5, .5]],
    4: [[-.5, -.5], [.5, -.5], [-.5, .5], [.5, .5]], 5: [[-.5, -.5], [.5, -.5], [0, 0], [-.5, .5], [.5, .5]],
    6: [[-.5, -.5], [.5, -.5], [-.5, 0], [.5, 0], [-.5, .5], [.5, .5]]},
  L: (() => { const v = [-0.45, -0.6, 0.66], n = Math.hypot(...v); return v.map(x => x / n); })(),

  build(fx) {
    const names = this.NAMES;
    for (const k of names) {
      const [r, g, b] = this.COLORS[k];
      this.trails[k] = this.trailSprite(r, g, b);
      this.heads[k] = glowSprite(48, [[0, "rgba(255,255,255,.9)"], [.25, `rgba(${r},${g},${b},.55)`], [1, `rgba(${r},${g},${b},0)`]]);
      // Relleno de cara por nivel de luz, arista y puntos (el alfa va por globalAlpha).
      const fill = [];
      for (let i = 0; i < this.LIT_STEPS; i++) {
        const lit = 0.32 + 0.68 * i / (this.LIT_STEPS - 1);
        fill.push(`rgb(${18 + lit * 70 + r * .12 * lit | 0},${20 + lit * 72 + g * .12 * lit | 0},${36 + lit * 92 + b * .12 * lit | 0})`);
      }
      this.style[k] = {fill, stroke: `rgba(${r},${g},${b},.9)`, pipOut: `rgb(${r},${g},${b})`,
        pipIn: `rgb(${r + 255 >> 1},${g + 255 >> 1},${b + 255 >> 1})`, spark: `rgb(${r},${g},${b})`};
    }
    if (!this.SQUARE) {
      this.SQUARE = new Path2D(); this.SQUARE.rect(-1, -1, 2, 2);
      for (const v in this.PIPS) {
        const o = new Path2D(), n = new Path2D();
        for (const [x, y] of this.PIPS[v]) { o.moveTo(x + .3, y); o.arc(x, y, .3, 0, 6.3); n.moveTo(x + .16, y); n.arc(x, y, .16, 0, 6.3); }
        this.PIP_OUT[v] = o; this.PIP_IN[v] = n;
      }
      this.sparks = Array.from({length: this.MAX_SPARKS}, () => ({x: 0, y: 0, vx: 0, vy: 0, life: 0, max: 1, col: "", z: 0}));
    }
    const n = Math.round(Math.min(LITE ? 14 : 30, Math.max(LITE ? 8 : 12, fx.W * fx.H / 34000)));
    this.list = Array.from({length: n}, (_, i) => this.spawn(fx, names[i % 4], true)).sort((a, b) => a.z - b.z);
    this.nSparks = 0; this.shot = null;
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
    const z = Math.random() ** 1.3;
    const d = {z, color, s: 5 + z * 15, v: 35 + z * 140, rx: 0, ry: 0, rz: 0, wx: 0, wy: 0, wz: 0, spark: 0, x: 0, y: 0};
    return this.place(d, fx, anywhere);
  },

  /** Reubica un dado (el mismo objeto, sin crear otro) con giro nuevo. */
  place(d, fx, anywhere) {
    const {W, H} = fx;
    d.rx = Math.random() * 6; d.ry = Math.random() * 6; d.rz = Math.random() * 6;
    d.wx = (Math.random() - .5) * 1.7; d.wy = (Math.random() - .5) * 1.7; d.wz = (Math.random() - .5) * 0.9; d.spark = 0;
    if (anywhere) { d.x = Math.random() * (W + H * 0.6); d.y = Math.random() * H; }
    else if (Math.random() < W / (W + H)) { d.x = Math.random() * (W + H * 0.6); d.y = -60; }
    else { d.x = W + 60 + Math.random() * H * 0.3; d.y = Math.random() * H * 0.7; }
    return d;
  },

  /** Matriz de rotación (Euler X·Y·Z) del dado en this.M; columna i = eje i girado. */
  rot(d) {
    const ca = Math.cos(d.rx), sa = Math.sin(d.rx), cb = Math.cos(d.ry), sb = Math.sin(d.ry),
      cc = Math.cos(d.rz), sc = Math.sin(d.rz), M = this.M;
    // e1 = (1,0,0)
    M[0] = cb * cc; M[1] = cb * sc; M[2] = -sb;
    // e2 = (0,1,0)
    M[3] = sb * sa * cc - ca * sc; M[4] = sb * sa * sc + ca * cc; M[5] = cb * sa;
    // e3 = (0,0,1)
    M[6] = sb * ca * cc + sa * sc; M[7] = sb * ca * sc - sa * cc; M[8] = cb * ca;
  },

  draw(fx, dt) {
    const {c} = fx, sin = Math.sin(this.ANG), cos = Math.cos(this.ANG), ang = Math.atan2(-cos, sin);
    for (let i = 0; i < this.list.length; i++) {
      const d = this.list[i];
      d.x -= sin * d.v * dt; d.y += cos * d.v * dt;
      d.rx += d.wx * dt; d.ry += d.wy * dt; d.rz += d.wz * dt;
      if (d.y > fx.H + 80 || d.x < -120) { this.place(d, fx, false); continue; }
      this.meteor(fx, d, ang);
      if (d.z > 0.35 && (d.spark += dt * (2 + d.z * 9)) > 1) { d.spark = 0; this.emit(d, sin, cos); }
    }
    this.shooting(fx, dt, sin, cos, ang);
    this.drawSparks(c, dt);
  },

  /** De vez en cuando (6–14 s) cruza un dado «estrella fugaz» muy rápido; no se repite al salir. */
  shooting(fx, dt, sin, cos, ang) {
    if (!this.shot && (this.nextShot -= dt) <= 0) {
      this.shot = Object.assign(this.spawn(fx, this.NAMES[Math.random() * 4 | 0], false),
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
    const {c, dpr} = fx, a = (d.shoot ? 1 : 0.4 + d.z * 0.6) * (d.fade ?? 1), st = this.style[d.color];
    if (a <= 0.003) return;
    const s = d.s * (d.k ?? 1);                      // k < 1: el agujero negro lo encoge (menu_gravity.js)
    // Estela y brillo del frente (aditivos), detrás del cubo; la fugaz deja una estela 4× más larga.
    const len = s * (5 + d.z * 7) * (d.shoot ? 4.2 : 1), w = s * (d.shoot ? 3.4 : 2.4);
    const ca = Math.cos(ang) * dpr, sa = Math.sin(ang) * dpr;
    c.globalCompositeOperation = "lighter"; c.globalAlpha = a * 0.9;
    c.setTransform(ca, sa, -sa, ca, dpr * d.x, dpr * d.y);
    if (d.shoot) c.drawImage(this.trails[d.color], 0, -w / 4, len * 0.8, w / 2);
    c.drawImage(this.trails[d.color], -s * 0.4, -w / 2, len, w);
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    const hs = s * (d.shoot ? 5 : 3.2); c.globalAlpha = a * (d.shoot ? 0.9 : 0.55);
    c.drawImage(this.heads[d.color], d.x - hs, d.y - hs, hs * 2, hs * 2);
    // Cuerpo del dado: caras visibles con luz direccional y aristas encendidas.
    this.rot(d);
    const M = this.M, L = this.L, steps = this.LIT_STEPS - 1, off = d.color.length;
    c.lineWidth = 0.09; c.strokeStyle = st.stroke;
    for (let f = 0; f < 6; f++) {
      const F = this.FACES[f], nv = F[0], uv = F[1], vv = F[2];
      // Los vectores de las caras son ejes (±e_i): la columna de M es su rotación.
      const ni = nv[0] ? 0 : nv[1] ? 3 : 6, ns = nv[0] + nv[1] + nv[2];
      const nz = M[ni + 2] * ns;
      if (nz <= 0.02) continue;
      const nx = M[ni] * ns, ny = M[ni + 1] * ns;
      const ui = uv[0] ? 0 : uv[1] ? 3 : 6, us = uv[0] + uv[1] + uv[2];
      const vi = vv[0] ? 0 : vv[1] ? 3 : 6, vs = vv[0] + vv[1] + vv[2];
      const cx = d.x + nx * s, cy = d.y + ny * s;
      const lit = Math.max(0, nx * L[0] + ny * L[1] + nz * L[2]);
      c.setTransform(dpr * M[ui] * us * s, dpr * M[ui + 1] * us * s, dpr * M[vi] * vs * s, dpr * M[vi + 1] * vs * s, dpr * cx, dpr * cy);
      c.globalCompositeOperation = "source-over"; c.globalAlpha = a;
      c.fillStyle = st.fill[Math.round(lit * steps)];
      c.fill(this.SQUARE); c.stroke(this.SQUARE);
      // Puntos luminosos: cada cara toma un color del juego (al girar se ven los cuatro).
      const ps = this.style[this.NAMES[(f + off) % 4]];
      c.globalCompositeOperation = "lighter";
      c.globalAlpha = a * 0.35 * nz; c.fillStyle = ps.pipOut; c.fill(this.PIP_OUT[F[3]]);
      c.globalAlpha = a * (0.55 + 0.45 * nz); c.fillStyle = ps.pipIn; c.fill(this.PIP_IN[F[3]]);
    }
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    c.globalCompositeOperation = "source-over"; c.globalAlpha = 1;
  },

  emit(d, sin, cos) {
    const k = 1 + (d.z * 3 | 0), col = this.style[d.color].spark;
    for (let i = 0; i < k && this.nSparks < this.MAX_SPARKS; i++) {
      const spread = (Math.random() - .5) * 90 * d.z, p = this.sparks[this.nSparks++];
      p.x = d.x + (Math.random() - .5) * d.s; p.y = d.y + (Math.random() - .5) * d.s;
      p.vx = -sin * d.v * 0.25 + cos * spread; p.vy = cos * d.v * 0.25 + sin * spread;
      p.life = 0; p.max = 0.35 + Math.random() * 0.55; p.col = col; p.z = d.z;
    }
  },

  /** Chispas en un pool fijo: las muertas se intercambian con la última viva. */
  drawSparks(c, dt) {
    c.globalCompositeOperation = "lighter"; c.lineCap = "round";
    const P = this.sparks, damp = Math.pow(0.97, dt * 60);
    for (let i = 0; i < this.nSparks; i++) {
      const p = P[i];
      p.life += dt;
      if (p.life >= p.max) { P[i] = P[--this.nSparks]; P[this.nSparks] = p; i--; continue; }
      p.x += p.vx * dt; p.y += p.vy * dt; p.vx *= damp; p.vy *= damp;
      const k = 1 - p.life / p.max;
      c.strokeStyle = k > .6 ? "rgb(255,226,170)" : p.col; c.globalAlpha = k;
      c.lineWidth = 0.6 + p.z * 1.4 * k;
      c.beginPath(); c.moveTo(p.x, p.y); c.lineTo(p.x - p.vx * 0.05, p.y - p.vy * 0.05); c.stroke();
    }
    c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
  },
};
