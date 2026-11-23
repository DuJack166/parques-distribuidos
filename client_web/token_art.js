// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/token_art.js – Parqués Cósmico: arte de las fichas.  Disco del color del jugador
// (tono oscuro, borde negro grueso) con un peón en el tono claro (cabeza, collar, cuerpo cónico
// y base en arco) y un casco de astronauta de vidrio sobre la cabeza.  Cada ficha se pinta UNA
// vez por color/número/radio en un sprite y render.js solo hace drawImage en cada cuadro.
"use strict";

const TokenArt = {
  cache: new Map(),
  SS: 2,                                   // supermuestreo del sprite (bordes limpios al reducir)
  // [disco oscuro, peón claro, contorno del peón, número]
  PAL: {
    red: ["#b3150f", "#ff6a5c", "#5a0905", "#5a0905"],
    green: ["#0b7a1e", "#2fe06a", "#04380d", "#04380d"],
    blue: ["#1b2fae", "#6f8cff", "#0a1452", "#0a1452"],
    yellow: ["#c99a00", "#ffe45c", "#5c4500", "#5c4500"],
  },

  sprite(col, label, r) {
    const key = `${col}|${label}|${Math.round(r * 2)}`;
    let cv = this.cache.get(key);
    if (!cv) { cv = this.paint(col, label, r); this.cache.set(key, cv); }
    return cv;
  },

  paint(col, label, r) {
    const pad = Math.ceil(r * 0.4) + 3, S = this.SS, size = Math.ceil((r + pad) * 2);
    const cv = document.createElement("canvas");
    cv.width = cv.height = size * S;
    const c = cv.getContext("2d"), [dark, light, line, num] = this.PAL[col] || this.PAL.red;
    c.scale(S, S); c.translate(size / 2, size / 2);
    // Sombra de contacto (horneada, sin shadowBlur por cuadro)
    const sh = c.createRadialGradient(0, r * 0.12, r * 0.6, 0, r * 0.12, r * 1.25);
    sh.addColorStop(0, "rgba(0,0,0,.45)"); sh.addColorStop(1, "rgba(0,0,0,0)");
    c.fillStyle = sh; c.beginPath(); c.arc(0, r * 0.12, r * 1.25, 0, Math.PI * 2); c.fill();
    // Disco
    const dg = c.createRadialGradient(-r * 0.35, -r * 0.4, r * 0.1, 0, 0, r);
    dg.addColorStop(0, this.mix(dark, "#ffffff", 0.18)); dg.addColorStop(1, dark);
    c.fillStyle = dg; c.beginPath(); c.arc(0, 0, r, 0, Math.PI * 2); c.fill();
    c.lineWidth = Math.max(1.6, r * 0.13); c.strokeStyle = "#0b0b0f"; c.stroke();
    // Peón (coordenadas en unidades de r)
    const u = r / 10;
    c.lineWidth = Math.max(0.8, u * 0.55); c.strokeStyle = line; c.lineJoin = "round";
    c.fillStyle = light;
    c.beginPath();                                          // base en arco (ancha, como la imagen)
    c.moveTo(-7.4 * u, 3.2 * u);
    c.quadraticCurveTo(0, 7.4 * u, 7.4 * u, 3.2 * u);
    c.quadraticCurveTo(0, 5.4 * u, -7.4 * u, 3.2 * u);
    c.fill(); c.stroke();
    c.beginPath();                                          // cuerpo cónico
    c.moveTo(-1.7 * u, -4.6 * u);
    c.quadraticCurveTo(-1.9 * u, 0.6 * u, -5.6 * u, 2.6 * u);
    c.quadraticCurveTo(0, 4.6 * u, 5.6 * u, 2.6 * u);
    c.quadraticCurveTo(1.9 * u, 0.6 * u, 1.7 * u, -4.6 * u);
    c.closePath(); c.fill(); c.stroke();
    c.beginPath(); c.ellipse(0, -5.4 * u, 3.5 * u, 1.2 * u, 0, 0, Math.PI * 2); c.fill(); c.stroke();   // collar
    c.beginPath(); c.arc(0, -8.7 * u, 2.6 * u, 0, Math.PI * 2); c.fill(); c.stroke();                   // cabeza (sobresale del disco)
    // Casco de astronauta: aro del traje + burbuja de vidrio con reflejo
    c.lineWidth = Math.max(1, u * 0.8); c.strokeStyle = "#d5deeb";
    c.beginPath(); c.ellipse(0, -6.3 * u, 3.1 * u, 0.85 * u, 0, Math.PI, Math.PI * 2); c.stroke();
    const hg = c.createRadialGradient(-1.4 * u, -10.2 * u, 0.3 * u, 0, -8.7 * u, 4 * u);
    hg.addColorStop(0, "rgba(255,255,255,.6)"); hg.addColorStop(0.45, "rgba(190,230,255,.16)");
    hg.addColorStop(1, "rgba(120,190,255,.34)");
    c.fillStyle = hg; c.beginPath(); c.arc(0, -8.7 * u, 3.9 * u, 0, Math.PI * 2); c.fill();
    c.lineWidth = Math.max(0.9, u * 0.5); c.strokeStyle = "rgba(235,245,255,.95)"; c.stroke();
    c.lineWidth = Math.max(0.8, u * 0.55); c.strokeStyle = "rgba(255,255,255,.92)"; c.lineCap = "round";
    c.beginPath(); c.arc(0, -8.7 * u, 2.95 * u, Math.PI * 1.08, Math.PI * 1.45); c.stroke();             // reflejo
    // Número de la ficha (el recomendador habla de «la ficha 1»)
    if (label !== undefined && label !== null && r >= 12) {
      c.fillStyle = num; c.font = `800 ${Math.round(3.6 * u)}px Inter, Arial`;
      c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(label, 0, 0.9 * u);
    }
    cv.half = size / 2;
    return cv;
  },

  mix(a, b, k) {
    const p = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), A = p(a), B = p(b);
    return `rgb(${A.map((v, i) => Math.round(v + (B[i] - v) * k)).join(",")})`;
  },
};
