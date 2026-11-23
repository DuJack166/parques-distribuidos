// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/cosmos_art2.js – Parqués Cósmico: detalles de superficie de los planetas nuevos
// (océano con continentes y nubes, desierto oxidado con casquete y cañones, gigante con
// tormenta) y los asteroides rocosos de la portada.  Se pinta una sola vez por objeto;
// paintPlanet (cosmos_art.js) llama a planetFeatures dentro del recorte del disco.
"use strict";

/** Mancha irregular (continente, nube, mancha de polvo) alrededor de (x, y). */
function blob(c, x, y, r, rnd, pts = 11) {
  c.beginPath();
  for (let i = 0; i <= pts; i++) {
    const a = (i / pts) * Math.PI * 2, k = r * (0.65 + rnd() * 0.5);
    const px = x + Math.cos(a) * k, py = y + Math.sin(a) * k * 0.8;
    i ? c.lineTo(px, py) : c.moveTo(px, py);
  }
  c.closePath(); c.fill();
}

function planetFeatures(c, kind, R, rnd) {
  if (kind === "terra") {
    for (let i = 0; i < 5; i++) {                       // continentes con costa más clara
      const x = (rnd() - 0.5) * 1.5 * R, y = (rnd() - 0.5) * 1.3 * R, r = R * (0.18 + rnd() * 0.28);
      c.fillStyle = "rgba(214,196,120,.55)"; blob(c, x, y, r * 1.08, rnd);
      c.fillStyle = `rgba(${60 + rnd() * 40 | 0},${120 + rnd() * 40 | 0},60,.92)`; blob(c, x, y, r, rnd);
    }
    c.fillStyle = "rgba(235,245,255,.75)";                // casquetes polares
    c.beginPath(); c.ellipse(0, -R * 0.95, R * 0.55, R * 0.16, 0, 0, Math.PI * 2); c.fill();
    c.beginPath(); c.ellipse(0, R * 0.97, R * 0.45, R * 0.12, 0, 0, Math.PI * 2); c.fill();
    for (let i = 0; i < 7; i++) {                       // nubes
      c.fillStyle = `rgba(255,255,255,${0.25 + rnd() * 0.3})`;
      const y = (rnd() - 0.5) * 1.6 * R;
      c.beginPath(); c.ellipse((rnd() - 0.5) * R, y, R * (0.25 + rnd() * 0.45), R * (0.04 + rnd() * 0.05), rnd() * 0.4 - 0.2, 0, Math.PI * 2); c.fill();
    }
  } else if (kind === "mars") {
    for (let i = 0; i < 9; i++) {                       // zonas oscuras de polvo
      c.fillStyle = `rgba(90,30,14,${0.18 + rnd() * 0.22})`;
      blob(c, (rnd() - 0.5) * 1.6 * R, (rnd() - 0.5) * 1.4 * R, R * (0.1 + rnd() * 0.22), rnd);
    }
    c.strokeStyle = "rgba(70,20,8,.45)"; c.lineWidth = Math.max(1, R * 0.035);   // cañón
    c.beginPath(); c.moveTo(-R * 0.7, R * 0.05);
    c.bezierCurveTo(-R * 0.2, -R * 0.1, R * 0.1, R * 0.2, R * 0.6, R * 0.02); c.stroke();
    c.fillStyle = "rgba(250,246,240,.85)";
    c.beginPath(); c.ellipse(0, -R * 0.96, R * 0.42, R * 0.13, 0, 0, Math.PI * 2); c.fill();
  } else if (kind === "storm") {
    const x = (rnd() - 0.2) * R * 0.6, y = R * (0.2 + rnd() * 0.25);
    c.fillStyle = "rgba(20,40,110,.55)";
    c.beginPath(); c.ellipse(x, y, R * 0.24, R * 0.12, -0.1, 0, Math.PI * 2); c.fill();
    c.strokeStyle = "rgba(220,245,255,.45)"; c.lineWidth = Math.max(1, R * 0.025);
    c.beginPath(); c.ellipse(x, y, R * 0.3, R * 0.16, -0.1, 0.4, Math.PI * 1.7); c.stroke();
  }
}

/** Asteroide rocoso: polígono irregular con sombreado lateral y cráteres (radio R px). */
function paintAsteroid(R, seed, scale) {
  const rnd = seeded(seed), S = R * 2.6, [cv, c] = makeCanvas(S * scale, S * scale);
  c.scale(scale, scale); c.translate(S / 2, S / 2);
  const pts = 13, path = new Path2D();
  for (let i = 0; i <= pts; i++) {
    const a = (i / pts) * Math.PI * 2, k = R * (0.72 + rnd() * 0.36);
    const x = Math.cos(a) * k, y = Math.sin(a) * k * (0.78 + rnd() * 0.1);
    i ? path.lineTo(x, y) : path.moveTo(x, y);
  }
  path.closePath();
  const tone = 95 + rnd() * 40 | 0, g = c.createLinearGradient(-R, -R, R, R);
  g.addColorStop(0, `rgb(${tone + 50},${tone + 40},${tone + 30})`); g.addColorStop(0.55, `rgb(${tone},${tone - 8},${tone - 18})`);
  g.addColorStop(1, `rgb(${tone - 60},${tone - 64},${tone - 70})`);
  c.fillStyle = g; c.fill(path);
  c.save(); c.clip(path);
  for (let i = 0; i < 7; i++) {                         // cráteres
    const x = (rnd() - 0.5) * 1.3 * R, y = (rnd() - 0.5) * 1.1 * R, r = R * (0.08 + rnd() * 0.16);
    c.fillStyle = "rgba(30,24,20,.42)"; c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fill();
    c.strokeStyle = "rgba(255,240,220,.22)"; c.lineWidth = r * 0.3;
    c.beginPath(); c.arc(x, y, r, Math.PI * 0.9, Math.PI * 1.7); c.stroke();
  }
  c.restore();
  c.strokeStyle = "rgba(20,16,14,.6)"; c.lineWidth = Math.max(0.8, R * 0.05); c.stroke(path);
  return cv;
}
