// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/sfx.js – Parqués Cósmico: efectos sintetizados con Web Audio (sin archivos).
// Cada sonido = osciladores y ruido filtrado con envolvente ADSR (rampas exponenciales
// desde/hasta ~0: sin clics), tono con ±4 % de variación y nodos que se desconectan
// solos al terminar (`live` cuenta los vivos para detectar fugas).  Pasan por Sound.sfx.
"use strict";

const Sfx = {
  live: 0, noiseBuf: null, lastHover: 0,
  STEP_SCALE: [0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24],    // pentatónica: el avance sube «afinado»

  ctx() { return Sound.ready() && !Sound.prefs.mute && Sound.prefs.sfx > 0 ? Sound.ctx : null; },
  vary(f, pct = 0.04) { return f * (1 + (Math.random() * 2 - 1) * pct); },
  semis(f, n) { return f * 2 ** (n / 12); },

  track(node, stopAt, parts) {
    this.live++;
    node.onended = () => { parts.forEach(n => n.disconnect()); this.live--; };
    node.stop(stopAt);
  },

  /** Envolvente ADSR sobre una ganancia nueva conectada a `dest`. */
  env(c, t, {a = 0.005, d = 0.08, s = 0.3, hold = 0, r = 0.12, g = 0.3}, dest) {
    const gain = c.createGain(), p = gain.gain, peak = Math.max(0.0002, g);
    p.setValueAtTime(0.0001, t);
    p.exponentialRampToValueAtTime(peak, t + a);
    p.exponentialRampToValueAtTime(Math.max(0.0001, peak * s), t + a + d);
    p.setValueAtTime(Math.max(0.0001, peak * s), t + a + d + hold);
    p.exponentialRampToValueAtTime(0.0001, t + a + d + hold + r);
    gain.connect(dest || Sound.sfx);
    return [gain, t + a + d + hold + r + 0.03];
  },

  /** Tono: `f` → `f2` (glissando opcional) con su envolvente. */
  tone(t, {f, f2, type = "sine", glide, ...e}, dest) {
    const c = Sound.ctx, o = c.createOscillator(), [g, end] = this.env(c, t, e, dest);
    o.type = type; o.frequency.setValueAtTime(f, t);
    if (f2) o.frequency.exponentialRampToValueAtTime(f2, t + (glide || end - t));
    o.connect(g); o.start(t); this.track(o, end, [o, g]);
  },

  /** Ruido filtrado (golpes, rebotes, chispas). */
  noise(t, {f = 2000, f2, q = 1, kind = "bandpass", glide, ...e}, dest) {
    const c = Sound.ctx;
    if (!this.noiseBuf) {
      this.noiseBuf = c.createBuffer(1, c.sampleRate, c.sampleRate);
      const d = this.noiseBuf.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    }
    const src = c.createBufferSource(), bq = c.createBiquadFilter(), [g, end] = this.env(c, t, e, dest);
    src.buffer = this.noiseBuf; src.loop = true;
    bq.type = kind; bq.frequency.setValueAtTime(f, t); bq.Q.value = q;
    if (f2) bq.frequency.exponentialRampToValueAtTime(f2, t + (glide || end - t));
    src.connect(bq).connect(g); src.start(t, Math.random()); this.track(src, end, [src, bq, g]);
  },

  // ── Menús ───────────────────────────────────────────────────────
  hover() {
    const c = this.ctx(), now = performance.now();
    if (!c || now - this.lastHover < 45) return;
    this.lastHover = now;
    this.tone(c.currentTime, {f: this.vary(2600), type: "sine", a: 0.004, d: 0.05, s: 0.01, r: 0.03, g: 0.018});
    this.noise(c.currentTime, {f: 7000, q: 0.8, kind: "highpass", a: 0.003, d: 0.04, s: 0.01, r: 0.02, g: 0.012});
  },
  click() {
    const c = this.ctx(); if (!c) return;
    const t = c.currentTime, f = this.vary(1320);
    this.tone(t, {f, type: "triangle", a: 0.002, d: 0.06, s: 0.05, r: 0.08, g: 0.11});
    this.tone(t, {f: f * 2.01, type: "sine", a: 0.002, d: 0.04, s: 0.05, r: 0.1, g: 0.05});
    this.noise(t, {f: 4500, q: 2, a: 0.001, d: 0.02, s: 0.01, r: 0.02, g: 0.05});
  },
  sweep(up) {
    const c = this.ctx(); if (!c) return;
    const t = c.currentTime, [a, b] = up ? [420, 1500] : [1300, 380];
    this.tone(t, {f: this.vary(a), f2: this.vary(b), type: "sine", a: 0.01, d: 0.12, s: 0.4, r: 0.12, g: 0.09});
    this.tone(t + 0.02, {f: this.vary(a * 1.5), f2: this.vary(b * 1.5), type: "triangle", a: 0.01, d: 0.1, s: 0.3, r: 0.1, g: 0.035});
  },

  // ── Dados: rebotes que desaceleran hasta el impacto (≈ aterrizaje de Dice3D) ──
  diceShake() {
    const c = this.ctx(); if (!c) return;
    for (let i = 0; i < 3; i++) this.knock(c.currentTime + i * 0.07, 0.5 - i * 0.1);
  },
  knock(t, k) {                                         // por el bus de dados (más fuerte, comprimido)
    const bus = Sound.dice;
    this.noise(t, {f: this.vary(1800 + 900 * k), q: 4, a: 0.002, d: 0.05, s: 0.05, r: 0.05, g: 0.18 * k}, bus);
    this.noise(t, {f: this.vary(520 + 200 * k), q: 2, a: 0.002, d: 0.04, s: 0.05, r: 0.04, g: 0.1 * k}, bus);   // cuerpo
    this.tone(t, {f: this.vary(1900 + 700 * k), type: "sine", a: 0.002, d: 0.07, s: 0.05, r: 0.08, g: 0.05 * k}, bus);
  },
  diceLand(landS = 0.95, pair = false, soft = 1) {
    const c = this.ctx(); if (!c) return;
    const t0 = c.currentTime, n = 5;
    for (let i = 0; i < n; i++) {                       // intervalos que se alargan: desacelera
      const at = landS * (1 - ((n - i) / n) ** 1.6);
      this.knock(t0 + at, soft * (0.95 - i * 0.12));
    }
    const t = t0 + landS;                               // impacto final al revelarse la cara
    const bus = Sound.dice;
    this.noise(t, {f: 900, f2: 300, q: 1.2, kind: "lowpass", a: 0.002, d: 0.12, s: 0.1, r: 0.15, g: 0.3 * soft}, bus);
    this.tone(t, {f: 110, f2: 60, type: "sine", a: 0.003, d: 0.14, s: 0.1, r: 0.12, g: 0.24 * soft}, bus);
    this.tone(t, {f: this.vary(200), f2: 150, type: "triangle", a: 0.003, d: 0.1, s: 0.1, r: 0.1, g: 0.14 * soft}, bus);  // cuerpo 150–250 Hz
    this.tone(t, {f: this.vary(1760), type: "sine", a: 0.003, d: 0.3, s: 0.15, r: 0.4, g: 0.05 * soft}, bus);
    if (pair) [0, 4, 7, 12].forEach((n2, i) =>          // destello armónico de pares
      this.tone(t + 0.08 + i * 0.05, {f: this.semis(1046.5, n2), type: "sine", a: 0.01, d: 0.25, s: 0.3, r: 0.5, g: 0.07 * soft}));
  },

  // ── Fichas ─────────────────────────────────────────────────────
  steps(n, hopS, accent, soft = 1) {
    const c = this.ctx(); if (!c || !n) return;
    const t0 = c.currentTime;
    for (let i = 0; i < n; i++) {
      const f = this.semis(this.vary(392, 0.02), this.STEP_SCALE[Math.min(i, this.STEP_SCALE.length - 1)]);
      this.tone(t0 + i * hopS, {f, type: "triangle", a: 0.004, d: 0.07, s: 0.2, r: 0.09, g: 0.07 * soft});
      this.tone(t0 + i * hopS, {f: f / 2, type: "sine", a: 0.004, d: 0.06, s: 0.1, r: 0.06, g: 0.05 * soft});
    }
    const t = t0 + n * hopS;
    if (accent === "safe") [0, 7, 12].forEach((x, i) =>
      this.tone(t + i * 0.04, {f: this.semis(523.25, x), type: "sine", a: 0.01, d: 0.2, s: 0.3, r: 0.35, g: 0.06 * soft}));
    if (accent === "goal") [0, 4, 7, 11, 14].forEach((x, i) =>
      this.tone(t + i * 0.06, {f: this.semis(659.25, x), type: "sine", a: 0.01, d: 0.25, s: 0.35, r: 0.5, g: 0.07 * soft}));
  },
  capture(delayS = 0) {
    const c = this.ctx(); if (!c) return;
    const t = c.currentTime + delayS;
    this.tone(t, {f: 140, f2: 38, type: "sine", a: 0.003, d: 0.25, s: 0.2, r: 0.2, g: 0.45});            // sub-golpe
    this.noise(t, {f: 5200, f2: 900, q: 3, a: 0.002, d: 0.16, s: 0.1, r: 0.12, g: 0.22});               // chispa de plasma
    this.tone(t + 0.04, {f: this.vary(1400), f2: 70, type: "sawtooth", a: 0.005, d: 0.45, s: 0.2, r: 0.15, g: 0.06, glide: 0.5}); // desmaterialización
  },

  // ── Turno y victoria ───────────────────────────────────────────
  turnChime() {
    const c = this.ctx(); if (!c) return;
    const t = c.currentTime;
    this.tone(t, {f: this.vary(880, 0.02), type: "sine", a: 0.01, d: 0.18, s: 0.3, r: 0.4, g: 0.07});
    this.tone(t + 0.13, {f: this.vary(1318.5, 0.02), type: "sine", a: 0.01, d: 0.2, s: 0.3, r: 0.6, g: 0.06});
  },
  win() {
    const c = this.ctx(); if (!c) return;
    const t = c.currentTime;
    [0, 4, 7, 12, 16, 19, 24].forEach((n, i) =>          // arpegio mayor luminoso
      this.tone(t + i * 0.11, {f: this.semis(261.63, n), type: "triangle", a: 0.01, d: 0.3, s: 0.4, r: 0.6, g: 0.09}));
    [0, 4, 7].forEach(n =>                               // pad suave
      this.tone(t, {f: this.semis(130.81, n), type: "sine", a: 0.6, d: 0.8, s: 0.6, hold: 1.4, r: 1.6, g: 0.05}));
    for (let i = 0; i < 10; i++)                         // shimmer
      this.tone(t + 0.6 + i * 0.09, {f: this.vary(this.semis(2093, [0, 4, 7, 12][i % 4]), 0.01), type: "sine", a: 0.005, d: 0.1, s: 0.1, r: 0.25, g: 0.025});
    this.noise(t + 0.9, {f: 200, f2: 3200, q: 0.9, kind: "bandpass", a: 0.9, d: 0.6, s: 0.6, hold: 0.5, r: 1.2, g: 0.12, glide: 2.2}); // despegue
    this.tone(t + 0.9, {f: 55, f2: 220, type: "sawtooth", a: 0.8, d: 0.8, s: 0.5, hold: 0.4, r: 1, g: 0.05, glide: 2.4});
  },
};
