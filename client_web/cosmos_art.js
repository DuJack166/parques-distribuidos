// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/cosmos_art.js – Parqués Cósmico: pinta UNA vez en canvas las piezas del
// fondo espacial (mosaicos de estrellas, planetas, galaxia, nebulosa).  cosmos.js
// solo las desplaza con transform (compositor), sin repintar en cada fotograma.
"use strict";

/** Azar con semilla (mulberry32): el mismo cielo en cada visita. */
function seeded(seed) {
  return () => {
    seed |= 0; seed = seed + 0x6D2B79F5 | 0;
    let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}
function makeCanvas(w, h) {
  const c = document.createElement("canvas");
  c.width = Math.ceil(w); c.height = Math.ceil(h);
  return [c, c.getContext("2d")];
}
const STAR_TINTS = ["255,255,255", "205,225,255", "255,236,214", "190,210,255", "255,214,190"];

/** Mosaico cuadrado de estrellas que se repite sin costuras (lado `size` px CSS). */
function starTile(size, count, rMin, rMax, seed, scale) {
  const [cv, c] = makeCanvas(size * scale, size * scale), rnd = seeded(seed);
  c.scale(scale, scale);
  for (let i = 0; i < count; i++) {
    const x = rnd() * size, y = rnd() * size, r = rMin + (rMax - rMin) * rnd() ** 2.2;
    const tint = STAR_TINTS[Math.floor(rnd() * STAR_TINTS.length)], a = 0.35 + 0.65 * rnd();
    for (const [ox, oy] of [[0, 0], [size, 0], [-size, 0], [0, size], [0, -size]]) {
      if ((ox && Math.abs(x + ox - size / 2) > size / 2 + 8) || (oy && Math.abs(y + oy - size / 2) > size / 2 + 8)) continue;
      c.beginPath(); c.arc(x + ox, y + oy, r, 0, Math.PI * 2);
      c.fillStyle = `rgba(${tint},${a})`; c.fill();
      if (r > 1.5) {                           // destello en cruz de las estrellas cercanas
        c.strokeStyle = `rgba(${tint},${a * 0.35})`; c.lineWidth = 0.6;
        c.beginPath(); c.moveTo(x + ox - r * 4, y + oy); c.lineTo(x + ox + r * 4, y + oy);
        c.moveTo(x + ox, y + oy - r * 4); c.lineTo(x + ox, y + oy + r * 4); c.stroke();
      }
    }
  }
  return cv;
}

/** Sombra y atmósfera comunes: luz desde arriba a la izquierda. */
function shadeSphere(c, R, glow) {
  const sh = c.createRadialGradient(-R * 0.45, -R * 0.5, R * 0.1, -R * 0.2, -R * 0.2, R * 1.35);
  sh.addColorStop(0, "rgba(255,255,255,.2)"); sh.addColorStop(0.42, "rgba(0,0,0,0)");
  sh.addColorStop(0.68, "rgba(2,4,12,.55)"); sh.addColorStop(0.86, "rgba(2,4,12,.88)"); sh.addColorStop(1, "rgba(2,4,12,.97)");
  c.fillStyle = sh; c.fillRect(-R, -R, 2 * R, 2 * R);
  c.restore();
  const at = c.createRadialGradient(0, 0, R * 0.85, 0, 0, R * 1.18);
  at.addColorStop(0, `rgba(${glow},0)`); at.addColorStop(0.4, `rgba(${glow},.42)`);
  at.addColorStop(1, `rgba(${glow},0)`);
  c.fillStyle = at; c.beginPath(); c.arc(0, 0, R * 1.18, 0, Math.PI * 2); c.fill();
}

const PLANETS = {
  gas: {base: ["#f3c98b", "#c9824a", "#7b4426"], glow: "255,190,130", bands: true},
  ice: {base: ["#e6fbff", "#7cc7ea", "#2c5d9a"], glow: "150,220,255", swirls: true},
  rock: {base: ["#d7c3b0", "#8f7766", "#43352d"], glow: "220,200,180", craters: true},
  violet: {base: ["#f1d4ff", "#a066d8", "#3b1d6b"], glow: "200,150,255", bands: true, ring: true},
  lava: {base: ["#ffb07a", "#b8401c", "#2d0b07"], glow: "255,120,60", craters: true},
  // Más variedad (detalles en cosmos_art2.js → planetFeatures)
  terra: {base: ["#7fd3ff", "#1f6fb8", "#0b2a5c"], glow: "140,200,255", feature: "terra"},
  mars: {base: ["#f0a479", "#b5532b", "#4a1a0c"], glow: "255,160,120", feature: "mars"},
  neptune: {base: ["#a8f0ff", "#2b8fd6", "#0b2f6b"], glow: "120,210,255", bands: true, feature: "storm"},
  toxic: {base: ["#e9ff9a", "#7fb52a", "#22400a"], glow: "200,255,120", bands: true},
  ringedIce: {base: ["#f4f1e6", "#c9bfa6", "#5f5440"], glow: "240,230,200", bands: true, ring: true},
};

/** Planeta de radio R (px CSS).  Lienzo de 3.8R con anillo (llega a 1.91R) y 3R sin él
 *  (la atmósfera llega a 1.18R): nada se corta contra el borde del canvas.
 *  `hd`: grano de superficie y luz de borde (planetas cercanos, nítidos);
 *  `haze` (0–1): bruma azul-violeta que baja el contraste (planetas lejanos). */
function paintPlanet(kind, R, seed, scale, {hd = false, haze = 0} = {}) {
  const P = PLANETS[kind], rnd = seeded(seed), S = R * (P.ring ? 3.8 : 3);
  const [cv, c] = makeCanvas(S * scale, S * scale);
  c.scale(scale, scale); c.translate(S / 2, S / 2);
  const tilt = (rnd() - 0.5) * 0.7;
  const ring = (front) => {
    c.save(); c.rotate(tilt); c.scale(1, 0.28);
    c.beginPath(); c.arc(0, 0, R * 1.75, front ? 0 : Math.PI, front ? Math.PI : Math.PI * 2);
    c.lineWidth = R * 0.32; c.strokeStyle = "rgba(220,200,255,.45)"; c.stroke();
    c.lineWidth = R * 0.08; c.strokeStyle = "rgba(255,240,255,.55)"; c.stroke();
    c.restore();
  };
  if (P.ring) ring(false);
  c.save();
  c.beginPath(); c.arc(0, 0, R, 0, Math.PI * 2); c.clip();
  const g = c.createLinearGradient(0, -R, 0, R);
  P.base.forEach((col, i) => g.addColorStop(i / (P.base.length - 1), col));
  c.fillStyle = g; c.fillRect(-R, -R, 2 * R, 2 * R);
  if (P.bands) {
    c.rotate(tilt);
    for (let i = 0; i < 14; i++) {
      const y = -R + rnd() * 2 * R, h = R * (0.03 + rnd() * 0.12);
      c.fillStyle = `rgba(${rnd() > 0.5 ? "255,240,220" : "60,25,20"},${0.1 + rnd() * 0.22})`;
      c.beginPath(); c.moveTo(-R, y);
      for (let x = -R; x <= R; x += R / 8) c.lineTo(x, y + Math.sin(x / R * 6 + i) * h * 0.4);
      c.lineTo(R, y + h); c.lineTo(-R, y + h); c.fill();
    }
    if (kind === "gas") { c.fillStyle = "rgba(170,60,30,.55)"; c.beginPath(); c.ellipse(R * 0.25, R * 0.3, R * 0.2, R * 0.1, 0, 0, Math.PI * 2); c.fill(); }
  }
  if (P.swirls) for (let i = 0; i < 9; i++) {
    c.strokeStyle = `rgba(255,255,255,${0.12 + rnd() * 0.25})`; c.lineWidth = R * (0.03 + rnd() * 0.06);
    c.beginPath(); c.arc((rnd() - 0.5) * R, (rnd() - 0.5) * R, R * (0.3 + rnd() * 0.6), rnd() * 6, rnd() * 6 + 1.6); c.stroke();
  }
  if (P.craters) for (let i = 0; i < 16; i++) {
    const x = (rnd() - 0.5) * 1.7 * R, y = (rnd() - 0.5) * 1.7 * R, r = R * (0.04 + rnd() * 0.12);
    c.fillStyle = kind === "lava" ? `rgba(255,${120 + rnd() * 80},40,.55)` : "rgba(40,30,25,.35)";
    c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fill();
    c.strokeStyle = "rgba(255,255,255,.18)"; c.lineWidth = r * 0.25; c.stroke();
  }
  if (P.feature && typeof planetFeatures === "function") planetFeatures(c, P.feature, R, rnd);
  if (hd) surfaceGrain(c, R, rnd);
  shadeSphere(c, R, P.glow);
  if (hd) rimLight(c, R, P.glow);
  if (P.ring) ring(true);
  if (haze > 0) {                                   // bruma espacial: tinte frío sobre lo pintado
    c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.globalCompositeOperation = "source-atop";
    c.fillStyle = `rgba(52,62,128,${haze})`; c.fillRect(0, 0, cv.width, cv.height); c.restore();
  }
  return cv;
}

/** Grano fino de superficie (dentro del recorte del planeta). */
function surfaceGrain(c, R, rnd) {
  for (let i = 0; i < 260; i++) {
    const a = rnd() * Math.PI * 2, r = Math.sqrt(rnd()) * R * 0.98;
    c.fillStyle = rnd() > 0.5 ? "rgba(255,255,255,.07)" : "rgba(0,0,0,.09)";
    c.fillRect(Math.cos(a) * r, Math.sin(a) * r, R * (0.01 + rnd() * 0.03), R * (0.006 + rnd() * 0.012));
  }
}

/** Luz de borde: media luna brillante del lado iluminado (arriba a la izquierda). */
function rimLight(c, R, glow) {
  c.save();
  c.beginPath(); c.arc(0, 0, R, 0, Math.PI * 2); c.clip();
  const g = c.createRadialGradient(R * 0.22, R * 0.26, R * 0.9, 0, 0, R * 1.02);
  g.addColorStop(0, `rgba(${glow},0)`); g.addColorStop(0.75, `rgba(${glow},0)`); g.addColorStop(1, `rgba(${glow},.55)`);
  c.globalCompositeOperation = "lighter";
  c.fillStyle = g; c.fillRect(-R, -R, 2 * R, 2 * R);
  c.restore();
  c.lineWidth = Math.max(1, R * 0.012); c.strokeStyle = `rgba(${glow},.35)`;
  c.beginPath(); c.arc(0, 0, R, Math.PI * 0.85, Math.PI * 1.75); c.stroke();
}

/** Galaxia espiral inclinada (radio R px CSS). */
function paintGalaxy(R, seed, scale) {
  const rnd = seeded(seed), [cv, c] = makeCanvas(2 * R * scale, 2 * R * scale);
  c.save(); c.scale(scale, scale); c.translate(R, R); c.rotate(rnd() * Math.PI); c.scale(1, 0.42);
  const core = c.createRadialGradient(0, 0, 0, 0, 0, R * 0.5);
  core.addColorStop(0, "rgba(255,240,215,.95)"); core.addColorStop(0.25, "rgba(255,200,170,.35)"); core.addColorStop(1, "rgba(120,90,200,0)");
  c.fillStyle = core; c.beginPath(); c.arc(0, 0, R * 0.5, 0, Math.PI * 2); c.fill();
  const haze = c.createRadialGradient(0, 0, R * 0.1, 0, 0, R);
  haze.addColorStop(0, "rgba(160,140,255,.22)"); haze.addColorStop(1, "rgba(90,120,255,0)");
  c.fillStyle = haze; c.beginPath(); c.arc(0, 0, R, 0, Math.PI * 2); c.fill();
  for (let i = 0; i < 4200; i++) {
    const arm = i % 2, t = rnd() ** 0.7, ang = t * 7.5 + arm * Math.PI + (rnd() - 0.5) * 0.6;
    const r = t * R * 0.95, x = Math.cos(ang) * r, y = Math.sin(ang) * r;
    c.fillStyle = rnd() > 0.85 ? "rgba(255,200,230,.55)" : `rgba(${170 + rnd() * 60},${190 + rnd() * 50},255,${0.15 + rnd() * 0.4})`;
    c.fillRect(x, y, 0.6 + rnd() * 0.9, 0.6 + rnd() * 0.9);
  }
  c.restore();
  return fadeEdges(cv);
}

/** Máscara elíptica: el contenido llega a alpha 0 antes del borde (sin cuadros ni costuras). */
function fadeEdges(cv, from = 0.55) {
  const c = cv.getContext("2d"), W = cv.width, H = cv.height;
  c.save(); c.globalCompositeOperation = "destination-in";
  c.translate(W / 2, H / 2); c.scale(1, H / W);
  const g = c.createRadialGradient(0, 0, 0, 0, 0, W / 2);
  g.addColorStop(0, "#000"); g.addColorStop(from, "#000"); g.addColorStop(0.97, "rgba(0,0,0,0)");
  c.fillStyle = g; c.fillRect(-W / 2, -W / 2, W, W);
  c.restore();
  return cv;
}

/** Mosaico de polvo cósmico: motas finas y velos suaves que se repiten sin costuras. */
function dustTile(size, seed, scale) {
  const [cv, c] = makeCanvas(size * scale, size * scale), rnd = seeded(seed);
  c.scale(scale, scale);
  for (let i = 0; i < 14; i++) {
    const x = rnd() * size, y = rnd() * size, r = size * (0.08 + rnd() * 0.14);
    const col = rnd() > 0.5 ? "120,90,230" : "60,140,230";
    for (const ox of [-size, 0, size]) for (const oy of [-size, 0, size]) {
      const g = c.createRadialGradient(x + ox, y + oy, 0, x + ox, y + oy, r);
      g.addColorStop(0, `rgba(${col},${0.025 + rnd() * 0.03})`); g.addColorStop(1, `rgba(${col},0)`);
      c.fillStyle = g; c.fillRect(x + ox - r, y + oy - r, r * 2, r * 2);
    }
  }
  for (let i = 0; i < 500; i++) {
    c.fillStyle = `rgba(200,210,255,${0.05 + rnd() * 0.16})`;
    c.fillRect(rnd() * size, rnd() * size, 0.5 + rnd() * 0.7, 0.5 + rnd() * 0.7);
  }
  return cv;
}

/** Nebulosa: nubes suaves superpuestas (se ve grande y borrosa, baja resolución basta). */
function paintNebula(W, seed) {
  const rnd = seeded(seed), H = W * 0.7, [cv, c] = makeCanvas(W, H);
  const hues = [["120,70,220", "40,140,255"], ["220,60,160", "90,60,230"], ["20,170,200", "60,90,230"]][Math.floor(rnd() * 3)];
  for (let i = 0; i < 26; i++) {      // cada nube cabe entera en el lienzo (centro ± radio)
    const r = W * (0.06 + rnd() * 0.14), x = r + rnd() * (W - 2 * r), y = r + rnd() * Math.max(0, H - 2 * r);
    const g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, `rgba(${hues[i % 2]},${0.05 + rnd() * 0.09})`); g.addColorStop(1, `rgba(${hues[i % 2]},0)`);
    c.fillStyle = g; c.fillRect(x - r, y - r, 2 * r, 2 * r);
  }
  return fadeEdges(cv);
}
