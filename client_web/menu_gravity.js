// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/menu_gravity.js – Parqués Cósmico: campo gravitacional del agujero negro de la
// portada (registro e inicio de sesión incluidos).  Pequeñas naves con estela y planetas
// cruzan el fondo; si pasan cerca, su trayectoria se curva, aceleran en espiral, se estiran
// hacia el centro (espaguetización) y el horizonte los traga con un destello en el disco.
// También flotan asteroides rocosos y, de vez en cuando, un dado-meteorito (menu_dice.js).
// Zona de captura = la parte DIBUJADA del agujero (inZone): el horizonte con los anillos de la
// lente (círculo de ZONE.RING·R) y el disco de acreción (elipse de ZONE.DISK·R × ZONE.DISK·R·TILT).
// Todo lo que la toca con su borde queda atrapado, incluidos los planetas del cielo de fondo
// (cosmos.js), que pasan a esta física en el punto donde tocan el disco (seize).  Lo que pasa
// fuera de la zona sigue recto.  Física: a = G / r² hacia el centro (Euler semi-implícito,
// dt ≤ 1/30) y se amortigua la velocidad tangencial, así lo atrapado cae en espiral y nunca
// escapa; la marea le arranca jirones y el horizonte lo traga (menu_absorb.js).
// Sin objetos nuevos por cuadro (pool fijo); lo dibuja MenuFX en su único requestAnimationFrame.
"use strict";

const Gravity = {
  ships: [], planets: [], rocks: [], sprites: {}, planetSprites: [], rockSprites: [], die: null,
  nextShip: 6, nextPlanet: 16, nextRock: 3, nextDie: 9,
  TRAIL: 18,                                   // puntos de estela por nave
  CAPTURE: 3.4,                                // escala de la marea (jirones, estiramiento) en R
  ZONE: {RING: 1.7, DISK: 4.1},                // parte dibujada: lente (círculo) y disco (elipse), en R
  SHIP_RGB: [125, 211, 252], ROCK_RGB: [176, 160, 140],
  PLANET_RGB: [[165, 230, 255], [90, 170, 230], [230, 120, 80], [90, 140, 255], [190, 180, 170], [170, 240, 90]],

  build(fx) {
    const mk = () => ({on: false, x: 0, y: 0, vx: 0, vy: 0, trail: new Float32Array(this.TRAIL * 2), n: 0, head: 0,
      caught: false, shed: 0, rgb: this.SHIP_RGB, mass: 0.7});
    this.ships = [mk()];                                     // una nave a la vez
    this.planets = [this.body()];
    this.rocks = [this.body(), this.body()];
    this.sprites.ship = this.shipSprite();
    const scale = Math.min(LITE ? 1.5 : 2, fx.dpr * 1.4);
    this.planetSprites = [["ice", 61], ["terra", 62], ["mars", 63], ["neptune", 64], ["rock", 65], ["toxic", 66]]
      .map(([k, seed]) => paintPlanet(k, 14, seed, scale, {hd: true}));
    this.rockSprites = [71, 72, 73, 74].map(seed => paintAsteroid(12, seed, scale));
    this.die = null;
  },

  body: () => ({on: false, x: 0, y: 0, vx: 0, vy: 0, spr: null, size: 0, w: 0, spin: 0, a: 0, alpha: 1,
    rim: 0, caught: false, shed: 0, rgb: null, mass: 1}),

  /** ¿Un objeto de radio `rim` centrado en (x, y) toca lo dibujado del agujero? */
  inZone(x, y, rim = 0) {
    const R = Hole.R, dx = x - Hole.cx, dy = y - Hole.cy, {RING, DISK} = this.ZONE;
    if (Math.hypot(dx, dy) < R * RING + rim) return true;          // horizonte + anillos de la lente
    const a = R * DISK + rim, b = R * DISK * Hole.TILT + rim;      // disco de acreción inclinado
    return (dx / a) ** 2 + (dy / b) ** 2 < 1;
  },

  /** Planetas del cielo (cosmos.js) que tocan el agujero: dejan su carril y caen en él. */
  seize() {
    if (Hole.cy < -Hole.out * 0.6) return;                   // agujero fuera de la vista (portada desplazada)
    for (const o of Cosmos.falling()) {
      if (!this.inZone(o.cx, o.cy, o.pr)) continue;
      const b = this.planets.find(p => !p.on) || this.planets[this.planets.push(this.body()) - 1];
      Object.assign(b, {on: true, x: o.cx, y: o.cy, vx: 0, vy: o.vy, spr: o.el, w: o.w, size: o.pr, rim: o.pr,
        a: o.a, spin: o.spin, alpha: o.alpha, caught: true, shed: 0, rgb: o.rgb, mass: Math.min(2.2, 0.8 + o.pr / 25)});
      Cosmos.take(o.el);
    }
  },

  /** Nave estilizada que apunta a +x (pintada una vez, 2× para nitidez). */
  shipSprite() {
    const [cv, c] = makeCanvas(68, 36);
    c.scale(2, 2); c.translate(16, 9);
    c.fillStyle = "#c7d2fe";
    c.beginPath(); c.moveTo(14, 0); c.quadraticCurveTo(6, -5, -8, -4); c.lineTo(-10, 0); c.lineTo(-8, 4);
    c.quadraticCurveTo(6, 5, 14, 0); c.fill();
    c.fillStyle = "#6366f1";                                   // alas
    c.beginPath(); c.moveTo(-2, -3.5); c.lineTo(-9, -8.5); c.lineTo(-6, -3.4); c.fill();
    c.beginPath(); c.moveTo(-2, 3.5); c.lineTo(-9, 8.5); c.lineTo(-6, 3.4); c.fill();
    c.fillStyle = "#22d3ee";                                   // cabina
    c.beginPath(); c.ellipse(5, 0, 3.4, 1.8, 0, 0, Math.PI * 2); c.fill();
    c.fillStyle = "rgba(255,255,255,.75)"; c.fillRect(-1, -0.4, 7, 0.8);
    return cv;
  },

  /** Entra por un borde hacia un punto: cerca del agujero (a veces) o cualquiera. */
  launch(b, fx, speed, aimHole) {
    const {W, H} = fx, side = Math.random() * 4 | 0, m = 40;
    [b.x, b.y] = side === 0 ? [-m, Math.random() * H] : side === 1 ? [W + m, Math.random() * H]
      : side === 2 ? [Math.random() * W, -m] : [Math.random() * W, H + m];
    const R = Hole.R, off = R * (0.6 + Math.random() * 0.9), oa = Math.random() * Math.PI * 2;
    let tx = Hole.cx + Math.cos(oa) * off, ty = Hole.cy + Math.sin(oa) * off * 0.6;
    if (!aimHole) {                                          // pasa lejos: apunta lejos del agujero
      do { tx = W * (0.1 + Math.random() * 0.8); ty = H * (0.1 + Math.random() * 0.8); }
      while (Math.hypot(tx - Hole.cx, ty - Hole.cy) < R * 4.5);
    }
    const d = Math.hypot(tx - b.x, ty - b.y) || 1;
    b.vx = (tx - b.x) / d * speed; b.vy = (ty - b.y) / d * speed;
    b.on = true; b.caught = false; b.shed = 0; b.w = 0; b.alpha = 1; b.rim = 6;
  },

  /** Paso de física; devuelve r/R (o -1 si el horizonte se lo tragó). */
  step(b, dt, fx, pad = 120) {
    const R = Hole.R, dx = Hole.cx - b.x, dy = Hole.cy - b.y, r = Math.hypot(dx, dy) || 1e-3;
    if (r < R * 1.02) { b.on = false; Absorb.swallow(b.rgb, b.mass); return -1; }
    const cap = R * this.CAPTURE;                            // escala de la marea
    if (!b.caught && this.inZone(b.x, b.y, b.rim || 0)) b.caught = true;   // tocó lo dibujado
    if (b.caught) {
      const ux = dx / r, uy = dy / r, a = 10 * R * R * R / Math.max(r * r, R * R * 0.8);
      b.vx += ux * a * dt; b.vy += uy * a * dt;
      // La velocidad tangencial se amortigua (la órbita se cierra en espiral) y la radial
      // nunca apunta hacia afuera: lo capturado no escapa.
      let vr = b.vx * ux + b.vy * uy;
      const kt = Math.exp(-dt * (0.9 + 1.4 * Math.max(0, 1 - r / cap)));
      if (vr < 0) vr *= Math.exp(-dt * 6);
      const tx = (b.vx - vr * ux) * kt, ty = (b.vy - vr * uy) * kt;
      b.vx = vr * ux + tx; b.vy = vr * uy + ty;
      if ((b.shed -= dt) <= 0 && r < cap * 0.85) {         // la marea le arranca jirones
        b.shed = 0.03 + 0.05 * (r / cap);
        Absorb.shed(b.x, b.y, b.rgb);
      }
    }
    b.x += b.vx * dt; b.y += b.vy * dt;
    if (!b.caught && (b.x < -pad || b.y < -pad || b.x > fx.W + pad || b.y > fx.H + pad)) b.on = false;
    return r / R;
  },

  /** Espaguetización: estira a lo largo del radio y adelgaza de lado cerca del horizonte. */
  warp(c, b, rr, dpr) {
    const C = this.CAPTURE, k = rr < C ? (C / rr - 1) * 0.8 : 0, ang = Math.atan2(Hole.cy - b.y, Hole.cx - b.x);
    c.setTransform(dpr, 0, 0, dpr, dpr * b.x, dpr * b.y);
    c.rotate(ang); c.scale(1 + k, 1 / (1 + k * 0.7)); c.rotate(-ang);
    c.globalAlpha = Math.max(0, Math.min(1, (rr - 1.02) / 0.9)) * (b.alpha ?? 1);
  },

  draw(fx, dt) {
    if (MenuFX.reduced || !Hole.R) return;
    dt = Math.min(dt, 1 / 30);
    const {c, dpr} = fx;
    this.seize();
    if ((this.nextShip -= dt) <= 0) {
      const b = this.ships.find(s => !s.on);
      if (b) { this.launch(b, fx, 80 + Math.random() * 50, Math.random() < 0.2); b.n = 0; }
      this.nextShip = 14 + Math.random() * 10;
    }
    if ((this.nextPlanet -= dt) <= 0) {
      const b = this.planets.find(p => !p.on);
      if (b) this.drift(b, fx, this.planetSprites, 16 + Math.random() * 16, 30 + Math.random() * 22, 0.25, 0.4);
      this.nextPlanet = 28 + Math.random() * 17;
    }
    if ((this.nextRock -= dt) <= 0) {
      const b = this.rocks.find(p => !p.on);
      if (b) this.drift(b, fx, this.rockSprites, 10 + Math.random() * 14, 25 + Math.random() * 25, 0.2, 1.4);
      this.nextRock = 9 + Math.random() * 6;
    }
    c.globalCompositeOperation = "source-over";
    for (const list of [this.planets, this.rocks]) for (const b of list) {
      if (!b.on) continue;
      const rr = this.step(b, dt, fx);
      if (rr < 0 || !b.on) continue;
      b.a += b.spin * dt;
      this.warp(c, b, rr, dpr); c.rotate(b.a);
      if (b.w) { const h = b.w * b.spr.height / b.spr.width; c.drawImage(b.spr, -b.w / 2, -h / 2, b.w, h); }
      else {
        const s = b.size * (b.spr.width / b.spr.height) * (list === this.rocks ? 2.6 / 2 : 3 / 2.4);
        c.drawImage(b.spr, -s / 2, -s / 2, s, s);
      }
      if (b.caught) { c.setTransform(dpr, 0, 0, dpr, 0, 0); Absorb.redshift(c, b.x, b.y, b.size * 0.6, (2.2 - rr) / 1.2); }
    }
    c.setTransform(dpr, 0, 0, dpr, 0, 0); c.globalAlpha = 1;
    for (const b of this.ships) {
      if (!b.on) continue;
      const rr = this.step(b, dt, fx);
      if (rr < 0 || !b.on) continue;
      this.trail(c, b, rr);
      this.warp(c, b, rr, dpr); c.rotate(Math.atan2(b.vy, b.vx));
      c.drawImage(this.sprites.ship, -16, -9, 34, 18);
      c.setTransform(dpr, 0, 0, dpr, 0, 0); c.globalAlpha = 1;
      if (b.caught) Absorb.redshift(c, b.x, b.y, 10, (2.2 - rr) / 1.2);
    }
    this.dice(fx, dt);
  },

  /** Planeta o asteroide que cruza flotando (`hole`: probabilidad de pasar muy cerca). */
  drift(b, fx, sprites, size, speed, hole, spin) {
    this.launch(b, fx, speed, Math.random() < hole);
    const i = Math.random() * sprites.length | 0, planet = sprites === this.planetSprites;
    b.spr = sprites[i]; b.rgb = planet ? this.PLANET_RGB[i] : this.ROCK_RGB; b.mass = planet ? 1.4 : 0.5;
    b.size = size; b.rim = size * 0.5; b.spin = (Math.random() - 0.5) * spin; b.a = Math.random() * 6;
  },

  /** Estela de propulsión: anillo de posiciones recientes, aditiva y cada vez más tenue. */
  trail(c, b, rr) {
    const t = b.trail, N = this.TRAIL;
    t[b.head * 2] = b.x; t[b.head * 2 + 1] = b.y;
    b.head = (b.head + 1) % N; b.n = Math.min(N, b.n + 1);
    const fade = Math.max(0, Math.min(1, (rr - 1.02) / 0.9));
    c.globalCompositeOperation = "lighter"; c.lineCap = "round";
    for (let i = 1; i < b.n; i++) {
      const p = (b.head - i + N) % N, q = (b.head - i - 1 + N) % N, k = 1 - i / N;
      c.strokeStyle = `rgba(${i < 4 ? "190,245,255" : "56,189,248"},${0.55 * k * fade})`;
      c.lineWidth = 2.6 * k;
      c.beginPath(); c.moveTo(t[p * 2], t[p * 2 + 1]); c.lineTo(t[q * 2], t[q * 2 + 1]); c.stroke();
    }
    c.globalCompositeOperation = "source-over";
  },

  /** Un dado-meteorito cada 14–26 s; ≈35 % cruza el halo y el agujero se lo traga. */
  dice(fx, dt) {
    const sin = Math.sin(Dice.ANG), cos = Math.cos(Dice.ANG);
    if (!this.die && (this.nextDie -= dt) <= 0) {
      const d = Object.assign(Dice.spawn(fx, Dice.NAMES[Math.random() * 4 | 0], false), {z: 0.85, s: 13, v: 210, k: 1, fade: 1});
      d.vx = -sin * d.v; d.vy = cos * d.v; d.on = true; d.caught = false; d.shed = 0; d.mass = 1; d.rim = d.s * 0.5;
      d.rgb = Dice.COLORS[d.color];
      if (Math.random() < 0.35) this.aim(d, fx);
      this.die = d;
      this.nextDie = 14 + Math.random() * 12;
    }
    const d = this.die;
    if (d) {
      const rr = this.step(d, dt, fx, Math.max(fx.W, fx.H));
      const spin = d.caught ? 1 + 5 * Math.max(0, 1 - (rr - 1) / (this.CAPTURE - 1)) : 1;
      d.rx += d.wx * dt * spin; d.ry += d.wy * dt * spin; d.rz += d.wz * dt * spin;
      if (rr < 0 || (!d.caught && (d.y > fx.H + 80 || d.x < -120))) this.die = null;
      else {
        if (d.caught) {                                   // se encoge y se apaga al acercarse
          d.k = Math.max(0.25, Math.min(1, (rr - 1) / 1.6));
          d.fade = Math.max(0, Math.min(1, (rr - 1.02) / 0.9));
        }
        Dice.meteor(fx, d, Math.atan2(-d.vy, -d.vx));
        if (d.caught) Absorb.redshift(fx.c, d.x, d.y, d.s * d.k, (2.2 - rr) / 1.2);
        else if ((d.spark += dt * 9) > 1) { d.spark = 0; Dice.emit(d, sin, cos); }
      }
    }
    Dice.drawSparks(fx.c, dt);
  },

  /** Coloca el dado para que su diagonal cruce el halo: parte de un punto cerca del
   *  agujero y retrocede por su trayectoria hasta quedar fuera de la pantalla. */
  aim(d, fx) {
    const R = Hole.R, ux = d.vx / d.v, uy = d.vy / d.v, off = (Math.random() - 0.5) * 2.2 * R;
    let x = Hole.cx - uy * off, y = Hole.cy + ux * off;
    for (let i = 0; i < 400 && x > -60 && x < fx.W + 60 && y > -60 && y < fx.H + 60; i++) { x -= ux * 12; y -= uy * 12; }
    d.x = x; d.y = y;
  },
};
