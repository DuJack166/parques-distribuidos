// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/cosmos.js – Parqués Cósmico: viaje espacial de fondo.  Capas de estrellas que
// se repiten sin costuras (tres de ellas titilan con periodos distintos), polvo cósmico,
// nebulosas que respiran, planetas lejanos lentísimos y brumosos, planetas cercanos nítidos
// (solo fuera de la partida), galaxias y planetas que bajan despacio.  Cada planeta o galaxia
// reserva un carril vertical (todos bajan en línea recta): nunca se cruzan ni se tapan.
// Todo se mueve con transform/opacity/scale (Web Animations → compositor): cero trabajo
// por fotograma en el hilo principal.  En la portada, el agujero negro (menu_gravity.js)
// consulta dónde va cada planeta (falling) y se queda con el que toca su disco (take).
"use strict";

const Cosmos = {
  root: null, anims: new Set(), bodies: new Set(), rate: 1, k: 0, timers: {}, reduced: false,
  live: {main: 0, far: 0, near: 0}, CAP: {main: 3, far: 4, near: 1},
  lanes: new Set(), GAP: 28,     // carriles ocupados [x0, x1] y aire mínimo entre ellos (px)
  KINDS: ["terra", "galaxy", "gas", "mars", "nebula", "neptune", "ringedIce", "ice", "toxic", "rock", "violet", "lava"],
  FAR: ["violet", "ice", "lava", "gas", "rock", "terra", "neptune", "mars", "toxic"],

  init() {
    this.root = document.getElementById("cosmos");
    this.reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const scale = Math.min(LITE ? 1.5 : 2, devicePixelRatio || 1);
    this.layer(dustTile(768, 5, 1), 768, 420, "dust");
    // [lado, estrellas, radio mín/máx, semilla, segundos por vuelta, periodo de titileo]
    [[512, 340, 0.3, 1.0, 11, 240, 0], [512, 80, 0.7, 2.0, 23, 110, 0],
      [384, 80, 0.35, 1.3, 31, 240, 5300], [448, 70, 0.4, 1.5, 47, 180, 8300]]      // 2 capas titilan (antes 3)
      .forEach(([size, n, r0, r1, seed, secs, blink], i) =>
        this.layer(starTile(size, LITE ? Math.round(n * .6) : n, r0, r1, seed, scale), size, secs, `stars stars-${i}`, blink));
    this.spawn("main", 0.3); this.spawn("main", 0.65);          // el cielo no empieza vacío
    for (const at of [0.15, 0.5, 0.8]) this.spawn("far", at);
    if (this.reduced) return;
    this.schedule("main", 9000, 14000); this.schedule("far", 7000, 9000); this.schedule("near", 16000, 22000);
  },

  /** Mosaico que baja sin costuras; con `blink` además titila (solo opacidad). */
  layer(canvas, size, secs, cls, blink = 0) {
    canvas.toBlob(blob => {
      if (!blob) return;
      const el = document.createElement("div");
      el.className = cls;
      Object.assign(el.style, {backgroundImage: `url(${URL.createObjectURL(blob)})`,
        backgroundSize: `${size}px ${size}px`, top: `-${size}px`, height: `calc(100% + ${size}px)`});
      this.root.append(el);
      if (this.reduced) return;
      this.track(el.animate([{transform: "translate3d(0,0,0)"}, {transform: `translate3d(0,${size}px,0)`}],
        {duration: secs * 1000, iterations: Infinity}));
      if (blink) el.animate([{opacity: 0.15}, {opacity: 0.95}, {opacity: 0.35}, {opacity: 0.85}, {opacity: 0.15}],
        {duration: blink, iterations: Infinity, delay: -Math.random() * blink, easing: "ease-in-out"});
      if (this.paused) el.getAnimations().forEach(x => x.pause());
    });
  },

  track(a) { this.anims.add(a); a.updatePlaybackRate(this.rate); return a; },

  /** Velocidad del viaje (fase 3: los planetas pasan más rápido). */
  setRate(r) {
    if (this.reduced || r === this.rate) return;
    this.rate = r;
    this.anims.forEach(a => a.updatePlaybackRate(r));
  },

  schedule(tier, base, spread) {
    clearTimeout(this.timers[tier]);
    this.timers[tier] = setTimeout(() => {
      if (!document.hidden) this.spawn(tier, 0);
      this.schedule(tier, base, spread);
    }, (base + Math.random() * spread) / this.rate);
  },

  /** Un objeto que cruza la pantalla de arriba abajo; `at` = fracción ya recorrida. */
  spawn(tier, at, force) {
    if (this.live[tier] >= this.CAP[tier]) return;
    const shell = document.getElementById("shell");
    if (tier === "near" && (!shell || shell.hidden)) return;     // en la partida no tapa el tablero
    const W = innerWidth, H = innerHeight, scale = Math.min(LITE ? 1.5 : 2, devicePixelRatio || 1), rnd = Math.random;
    const kind = force || (tier === "main" ? this.KINDS[this.k++ % this.KINDS.length]
      : this.FAR[Math.floor(rnd() * this.FAR.length)]), seed = 101 + (this.k += 3) * 37;
    // Profundidad d (0 = muy lejos, 1 = cerca): de ella salen tamaño, velocidad, opacidad y bruma,
    // así lo pequeño siempre va lento, tenue y brumoso (parallax coherente).
    let el, w, speed, z = 2, body = 0, alpha = 1, pr = 0;   // body: diámetro visible (carril); pr: radio
    const depthPlanet = (d, Rmin, Rmax, vmin, vmax) => {
      const R = pr = Rmin + (Rmax - Rmin) * d;
      el = paintPlanet(kind, R, seed, scale, {hd: d > 0.6, haze: 0.5 * (1 - d) ** 1.3});
      w = el.width / scale; speed = vmin + (vmax - vmin) * d; alpha = 0.45 + 0.55 * d;
      body = (PLANETS[kind].ring ? 3.8 : 2.4) * R;
    };
    if (tier === "far") {                             // lejos: pequeño, lento, con bruma y poco contraste
      depthPlanet(rnd() * 0.25, 2.5, 7, 1, 2.6); z = 0;
    } else if (tier === "near") {                     // cerca: nítido, como mucho ~10 % del lado menor
      const d = 0.85 + 0.15 * rnd(), Rmax = Math.min(W, H) * 0.1;
      depthPlanet(d, Rmax * 0.7, Rmax, 16, 26); z = 4;
    } else if (kind === "galaxy") {
      w = 200 + 140 * rnd(); el = paintGalaxy(w / 2, seed, scale); speed = 6; z = 0; body = w * 0.8;
    } else if (kind === "nebula") {
      w = Math.max(W, H) * (0.7 + 0.3 * rnd()); el = paintNebula(520, seed); speed = 6; z = 0;
    } else {
      const d = 0.2 + 0.7 * rnd() ** 1.3;
      depthPlanet(d, 14, 48, 3, 14); z = 1 + Math.round(d * 2);
    }
    const h = w * el.height / el.width;
    const pick = () => {
      const left = this.k++ % 2;
      return kind === "nebula" || tier === "far" ? rnd() * W - w / 2
        : left ? rnd() * W * 0.32 - w * 0.35 : W * 0.68 + rnd() * W * 0.32 - w * 0.65;
    };
    let x = pick(), lane = null;
    if (body) {                                       // carril libre (hasta 8 intentos) o se pospone
      for (let i = 0; i < 8 && !this.laneFree(x + w / 2, body); i++) x = pick();
      if (!this.laneFree(x + w / 2, body)) return;
      lane = [x + w / 2 - body / 2, x + w / 2 + body / 2];
      this.lanes.add(lane);
    }
    const rot = rnd() * 40 - 20, spin = (rnd() - 0.5) * 16;
    el.className = `cosmo-obj cosmo-${tier === "main" ? kind : tier}`;
    Object.assign(el.style, {width: `${w}px`, height: `${h}px`, zIndex: z});
    if (alpha < 1) el.style.opacity = alpha.toFixed(2);
    this.root.append(el); this.live[tier]++;
    if (kind === "nebula" && !this.reduced)                       // respira despacio (scale + opacidad)
      el.animate([{scale: "1", opacity: 0.6}, {scale: "1.06", opacity: 0.92}],
        {duration: 14000, direction: "alternate", iterations: Infinity, easing: "ease-in-out"});
    const from = `translate3d(${x}px,${-h}px,0) rotate(${rot}deg)`;
    const to = `translate3d(${x}px,${H}px,0) rotate(${rot + spin}deg)`;
    if (this.reduced) { el.style.transform = `translate3d(${x}px,${(H + h) * at - h}px,0) rotate(${rot}deg)`; return; }
    const ms = (H + h) / speed * 1000;
    const a = this.track(el.animate([{transform: from}, {transform: to}], {duration: ms, easing: "linear"}));
    a.currentTime = ms * at;
    const done = () => { el.remove(); this.live[tier]--; this.anims.delete(a); this.lanes.delete(lane); this.bodies.delete(el); };
    a.onfinish = done;
    if (pr) {                                         // planeta: el agujero negro puede atraparlo
      el._fall = {a, done, x, w, h, H0: H, ms, rot, spin, alpha, pr, rgb: PLANETS[kind].glow.split(",").map(Number)};
      this.bodies.add(el);
    }
    if (this.paused) el.getAnimations().forEach(x => x.pause());
  },

  /** Centro, velocidad y giro actuales de cada planeta que cae (para menu_gravity.js). */
  *falling() {
    for (const el of this.bodies) {
      const f = el._fall, k = (f.a.currentTime || 0) / f.ms, y = -f.h + (f.H0 + f.h) * k;
      yield {el, cx: f.x + f.w / 2, cy: y + f.h / 2, vy: (f.H0 + f.h) / f.ms * 1000 * this.rate, w: f.w, pr: f.pr,
        a: (f.rot + f.spin * k) * Math.PI / 180, spin: f.spin / f.ms * 1000 * Math.PI / 180, alpha: f.alpha, rgb: f.rgb};
    }
  },

  /** El agujero negro se quedó con este planeta: deja el cielo y libera su carril. */
  take(el) { const f = el._fall; if (f) { f.a.cancel(); f.done(); } },

  /** ¿El carril centrado en `cx` con ancho `body` no toca ninguno ocupado? */
  laneFree(cx, body) {
    const a = cx - body / 2 - this.GAP, b = cx + body / 2 + this.GAP;
    for (const [x0, x1] of this.lanes) if (a < x1 && b > x0) return false;
    return true;
  },

  /** Configuración de la partida: congela (o reanuda) todo el viaje de fondo. */
  paused: false,
  pause(on) {
    if (this.reduced || on === this.paused) return;
    this.paused = on;
    this.root.getAnimations({subtree: true}).forEach(a => (on ? a.pause() : a.play()));
    if (on) Object.values(this.timers).forEach(clearTimeout);
    else { this.schedule("main", 9000, 14000); this.schedule("far", 7000, 9000); this.schedule("near", 16000, 22000); }
  },

  /** Salto hiperespacial breve: las estrellas se estiran y el viaje acelera (menu_transitions.js). */
  warp(ms = 460) {
    if (this.reduced) return;
    this.root.querySelectorAll(".stars").forEach((el, i) => el.animate(
      [{scale: "1 1"}, {scale: `1 ${2.6 + i * 0.25}`, offset: 0.4}, {scale: "1 1"}],
      {duration: ms, easing: "cubic-bezier(.3,0,.2,1)"}));
    const prev = this.rate; this.setRate(prev * 7);
    setTimeout(() => this.setRate(prev), ms * 0.75);
  },
};

document.addEventListener("DOMContentLoaded", () => Cosmos.init());
