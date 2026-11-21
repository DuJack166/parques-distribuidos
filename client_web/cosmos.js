// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/cosmos.js – Parqués Cósmico: viaje espacial de fondo.  Capas de estrellas que
// se repiten sin costuras (tres de ellas titilan con periodos distintos), polvo cósmico,
// nebulosas que respiran, planetas lejanos lentísimos, planetas cercanos desenfocados
// (profundidad de campo, solo fuera de la partida), galaxias y planetas que bajan despacio.
// Todo se mueve con transform/opacity/scale (Web Animations → compositor): cero trabajo
// por fotograma en el hilo principal.
"use strict";

const Cosmos = {
  root: null, anims: new Set(), rate: 1, k: 0, timers: {}, reduced: false,
  live: {main: 0, far: 0, near: 0}, CAP: {main: 3, far: 4, near: 1},
  KINDS: ["gas", "galaxy", "ice", "rock", "nebula", "violet", "lava", "ice", "gas", "rock"],
  FAR: ["violet", "ice", "lava", "gas", "rock"],

  init() {
    this.root = document.getElementById("cosmos");
    this.reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const scale = Math.min(2, devicePixelRatio || 1);
    this.layer(dustTile(768, 5, 1), 768, 420, "dust");
    // [lado, estrellas, radio mín/máx, semilla, segundos por vuelta, periodo de titileo]
    [[512, 340, 0.3, 1.0, 11, 240, 0], [512, 80, 0.7, 2.0, 23, 110, 0],
      [384, 70, 0.35, 1.2, 31, 240, 5300], [448, 60, 0.35, 1.3, 47, 180, 7100], [416, 45, 0.5, 1.6, 59, 150, 9700]]
      .forEach(([size, n, r0, r1, seed, secs, blink], i) =>
        this.layer(starTile(size, n, r0, r1, seed, scale), size, secs, `stars stars-${i}`, blink));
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
    const W = innerWidth, H = innerHeight, scale = Math.min(2, devicePixelRatio || 1), rnd = Math.random;
    const kind = force || (tier === "main" ? this.KINDS[this.k++ % this.KINDS.length]
      : this.FAR[Math.floor(rnd() * this.FAR.length)]), seed = 101 + (this.k += 3) * 37;
    let el, w, speed, z = 2;
    if (tier === "far") {
      const R = 4 + 10 * rnd();
      el = paintPlanet(kind, R, seed, scale); w = el.width / scale; speed = 2 + 2 * rnd(); z = 0;
    } else if (tier === "near") {
      const R = 140 + 80 * rnd();
      el = paintNearPlanet(kind, R, seed); w = el.width / NEAR_RES; speed = 34 + 14 * rnd(); z = 4;
    } else if (kind === "galaxy") {
      w = 220 + 160 * rnd(); el = paintGalaxy(w / 2, seed, scale); speed = 8; z = 0;
    } else if (kind === "nebula") {
      w = Math.max(W, H) * (0.7 + 0.3 * rnd()); el = paintNebula(520, seed); speed = 6; z = 0;
    } else {
      const R = 26 + 100 * rnd() ** 1.4;
      el = paintPlanet(kind, R, seed, scale); w = el.width / scale; speed = 10 + R * 0.14;
    }
    const h = w * el.height / el.width, left = this.k % 2;
    const x = kind === "nebula" || tier === "far" ? rnd() * W - w / 2
      : left ? rnd() * W * 0.32 - w * 0.35 : W * 0.68 + rnd() * W * 0.32 - w * 0.65;
    const rot = rnd() * 40 - 20, spin = (rnd() - 0.5) * 16;
    el.className = `cosmo-obj cosmo-${tier === "main" ? kind : tier}`;
    Object.assign(el.style, {width: `${w}px`, height: `${h}px`, zIndex: z});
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
    a.onfinish = () => { el.remove(); this.live[tier]--; this.anims.delete(a); };
    if (this.paused) el.getAnimations().forEach(x => x.pause());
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
