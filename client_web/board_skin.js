// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/board_skin.js – Parqués Cósmico: el tablero de siempre (board_bg.png)
// re-teñido píxel a píxel una sola vez en un canvas propio: el fondo crema se
// vuelve transparente (se ve la cubierta de la nave), las casillas blancas un
// holograma, los letreros SALIDA/SEGURO se redibujan nítidos, las cárceles son
// cápsulas de contención y el círculo central, la plataforma de la nave de escape.  Mismas coordenadas que
// board_geometry.js: ninguna casilla se mueve.
"use strict";

const SKIN = {
  line: [12, 20, 40],                          // líneas negras → azul noche
  cellIn: [230, 238, 251], cellOut: [168, 186, 220],   // casillas: centro → borde
  hue: {red: [226, 52, 64], yellow: [246, 200, 44], green: [30, 174, 96], blue: [56, 102, 240]},
};
// [posición, texto, color, x0, y0, x1, y1]: interior de cada casilla con letrero,
// medido sobre board_bg.png (sin las líneas negras).
const LABELS = [
  [0, "SALIDA", "red", 365, 200, 530, 245], [7, "SEGURO", "red", 203, 344, 258, 492],
  [12, "SEGURO", "yellow", 4, 496, 52, 671], [17, "SALIDA", "yellow", 203, 675, 258, 826],
  [24, "SEGURO", "yellow", 365, 926, 530, 974], [29, "SEGURO", "blue", 534, 1125, 722, 1173],
  [34, "SALIDA", "blue", 725, 926, 891, 974], [41, "SEGURO", "blue", 998, 675, 1054, 827],
  [46, "SEGURO", "green", 1204, 497, 1252, 671], [51, "SALIDA", "green", 998, 344, 1054, 493],
  [58, "SEGURO", "green", 725, 200, 893, 245], [63, "SEGURO", "red", 534, 3, 722, 51],
];
const PAD_R = 192.5, ERASE_R = 194.5, JAIL_R = 62;   // ERASE_R: borra el contorno del círculo viejo
const rgb = (c, a = 1) => `rgba(${c.map(Math.round).join(",")},${a})`;
const mix = (p, q, t) => p.map((v, i) => v + (q[i] - v) * t);

/** Relleno de casilla: más claro hacia el centro (igual que recolor). */
function cellFill(c) {
  const g = c.createRadialGradient(...ESCAPE_C, 0, ...ESCAPE_C, 820);
  g.addColorStop(0, rgb(SKIN.cellIn)); g.addColorStop(1, rgb(SKIN.cellOut));
  return g;
}

/** Re-tiñe los píxeles: neutros (blanco↔negro), crema (fondo) y los 4 colores.
 *  Sin crear objetos por píxel; filas [y0, y1) para repartirlo en ratos libres. */
function recolor(img, y0 = 0, y1 = img.height) {
  const d = img.data, W = img.width, [l0, l1, l2] = SKIN.line, [cx, cy] = ESCAPE_C;
  const [i0, i1, i2] = SKIN.cellIn, [o0, o1, o2] = SKIN.cellOut, E2 = ERASE_R ** 2, J2 = JAIL_R ** 2;
  const jails = Object.values(JAILS).flat(), hue = SKIN.hue;
  for (let y = y0; y < y1; y++) {
    const dy2 = (y - cy) ** 2, cornerRow = y < 345 || y > 830;
    for (let x = 0; x < W; x++) {
      const i = (y * W + x) * 4, r2 = (x - cx) ** 2 + dy2;
      if (r2 < E2) { d[i + 3] = 0; continue; }                 // plataforma de la nave de escape
      if (cornerRow && (x < 362 || x > 895) &&                 // cunas de la cárcel (se redibujan)
          jails.some(([jx, jy]) => (x - jx) ** 2 + (y - jy) ** 2 < J2)) { d[i + 3] = 0; continue; }
      const r = d[i], g = d[i + 1], b = d[i + 2];
      const mx = r > g ? (r > b ? r : b) : (g > b ? g : b), mn = r < g ? (r < b ? r : b) : (g < b ? g : b);
      let c0 = l0, c1 = l1, c2 = l2, t = mx / 255, a = 255;
      if (mx - mn < 0.16 * mx + 8) {                            // blanco/gris/negro → holograma
        const u = Math.min(1, Math.sqrt(r2) / 820);
        c0 = i0 + (o0 - i0) * u; c1 = i1 + (o1 - i1) * u; c2 = i2 + (o2 - i2) * u;
      } else if (r > 20 && b > 0.5 * r && b < 0.86 * r && g > 0.9 * r) {   // crema (+ borde negro)
        a = Math.round(255 * Math.max(0, 1 - r / 253)); t = 0;
      } else {
        const h = hue[b > r && b > g ? "blue" : g > r * 1.25 ? "green" : g > r * 0.55 ? "yellow" : "red"];
        c0 = h[0]; c1 = h[1]; c2 = h[2];
      }
      d[i] = l0 + (c0 - l0) * t; d[i + 1] = l1 + (c1 - l1) * t; d[i + 2] = l2 + (c2 - l2) * t; d[i + 3] = a;
    }
  }
  return img;
}

/** Los 4 abanicos con 6 cuñas (SPEC §1), con los colores del holograma. */
function drawCurves(c) {
  c.save();
  for (const cv of CURVES) {
    c.beginPath();
    cv.fill.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
    c.closePath(); c.fillStyle = cellFill(c); c.fill();
    c.beginPath();
    for (const [p, q] of cv.dividers) { c.moveTo(p[0], p[1]); c.lineTo(q[0], q[1]); }
    c.lineWidth = 3.5; c.strokeStyle = rgb(SKIN.line); c.stroke();
  }
  c.restore();
}

function drawLabel(c, [, text, col, x0, y0, x1, y1]) {
  const w = x1 - x0 + 1, h = y1 - y0 + 1, vert = h > w, base = SKIN.hue[col];
  const g = vert ? c.createLinearGradient(x0, 0, x1, 0) : c.createLinearGradient(0, y0, 0, y1);
  g.addColorStop(0, rgb(mix(base, [255, 255, 255], 0.22))); g.addColorStop(1, rgb(mix(base, [0, 0, 0], 0.18)));
  c.fillStyle = g; c.fillRect(x0, y0, w, h);
  c.save();
  c.translate(x0 + w / 2, y0 + h / 2);
  if (vert) c.rotate(x0 < ESCAPE_C[0] ? -Math.PI / 2 : Math.PI / 2);
  const len = vert ? h : w, thick = vert ? w : h;
  let size = thick * 0.46;
  c.textAlign = "center"; c.textBaseline = "middle";
  if ("letterSpacing" in c) c.letterSpacing = "2px";
  do { c.font = `800 ${size}px Orbitron, Inter, sans-serif`; size -= 0.5; }
  while (c.measureText(text).width > len * 0.84 && size > 8);
  c.fillStyle = col === "yellow" ? "#14203a" : "#ffffff";
  c.shadowColor = col === "yellow" ? "rgba(255,255,255,.35)" : "rgba(0,0,0,.45)"; c.shadowBlur = 3;
  c.fillText(text, 0, 1);
  c.restore();
}

/** Plataforma de lanzamiento bajo la nave de escape (antes, el logo UTP). */
function drawPad(c) {
  const [cx, cy] = ESCAPE_C, ring = (r, w, s, dash = []) => {
    c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2);
    c.setLineDash(dash); c.lineWidth = w; c.strokeStyle = s; c.stroke();
  };
  const g = c.createRadialGradient(cx, cy, 20, cx, cy, PAD_R);
  g.addColorStop(0, "#1c2a4c"); g.addColorStop(0.7, "#101a33"); g.addColorStop(1, "#0a1124");
  c.beginPath(); c.arc(cx, cy, PAD_R, 0, Math.PI * 2); c.fillStyle = g; c.fill();
  ring(187, 3, "rgba(94,225,255,.6)");
  ring(175, 7, "rgba(245,165,36,.5)", [16, 11]);
  ring(163, 1.5, "rgba(94,225,255,.22)");
  c.setLineDash([]);
  for (const col of SEATS) {                       // franja de color bajo cada escalera
    const {foot, top} = ladderOf(col), vx = foot[0] - top[0], vy = foot[1] - top[1];
    const len = Math.min(Math.hypot(vx, vy), PAD_R - LADDER_TOP);
    c.save(); c.translate(...top); c.rotate(Math.atan2(vy, vx));
    const lg = c.createLinearGradient(0, 0, len, 0);
    lg.addColorStop(0, rgb(SKIN.hue[col], 0.05)); lg.addColorStop(1, rgb(SKIN.hue[col], 0.5));
    c.fillStyle = lg; c.fillRect(0, -26, len, 52); c.restore();
  }
}

// Cárceles: cápsulas de contención.  La roja (arriba a la izquierda) sigue el
// arco crema de la imagen (centro ≈ 260,237); las demás son su espejo.  Las
// cunas van en JAILS, donde se pintan las fichas presas.
const CAPSULE = "M40 14H334Q352 14 352 32V237A92 92 0 0 1 260 329H40Q14 329 14 303V40Q14 14 40 14Z";
const CAPSULE_TF = {red: [1, 0, 0, 1, 0, 0], green: [-1, 0, 0, 1, BOARD_W, 0],
  yellow: [1, 0, 0, -1, 0, BOARD_H], blue: [-1, 0, 0, -1, BOARD_W, BOARD_H]};
const CAPSULE_PLATE = {red: [176, 33], green: [1081, 33], yellow: [176, 1143], blue: [1081, 1143]};

function drawCapsules(c) {
  const shape = new Path2D(CAPSULE);
  for (const col of SEATS) {
    const hue = SKIN.hue[col];
    c.save(); c.transform(...CAPSULE_TF[col]);
    c.strokeStyle = rgb(hue, 0.16); c.lineWidth = 16; c.stroke(shape);
    const g = c.createLinearGradient(14, 14, 352, 329);
    g.addColorStop(0, "rgba(22,32,58,.95)"); g.addColorStop(1, "rgba(7,11,22,.97)");
    c.fillStyle = g; c.fill(shape);
    c.fillStyle = rgb(hue, 0.08); c.fill(shape);
    c.strokeStyle = rgb(hue); c.lineWidth = 3; c.stroke(shape);
    c.strokeStyle = "rgba(255,255,255,.12)"; c.lineWidth = 2;
    c.beginPath(); c.moveTo(40, 24); c.lineTo(330, 24); c.stroke();
    for (const [x, y] of [[32, 32], [334, 32], [32, 311]]) {
      c.beginPath(); c.arc(x, y, 4, 0, Math.PI * 2); c.fillStyle = "#3c4a66"; c.fill();
    }
    c.restore();
    const [px, py] = CAPSULE_PLATE[col];          // placa «CÁRCEL» (sin espejo)
    c.fillStyle = "#0a0f1c"; c.strokeStyle = rgb(hue, 0.75); c.lineWidth = 1.5;
    c.beginPath(); c.roundRect(px - 48, py - 11, 96, 22, 6); c.fill(); c.stroke();
    c.fillStyle = rgb(hue); c.font = "800 11px Orbitron, Inter, sans-serif";
    c.textAlign = "center"; c.textBaseline = "middle";
    if ("letterSpacing" in c) c.letterSpacing = "2.5px";
    c.fillText("CÁRCEL", px + 1, py + 1);
    if ("letterSpacing" in c) c.letterSpacing = "0px";
    for (const [x, y] of JAILS[col]) {             // cuna de cada ficha presa
      const w = c.createRadialGradient(x, y, 0, x, y, 36);
      w.addColorStop(0, "#03050b"); w.addColorStop(0.7, "#0b1222"); w.addColorStop(1, "#1c2740");
      const ring = (r, lw, st, dash = []) => {
        c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.setLineDash(dash);
        c.lineWidth = lw; c.strokeStyle = st; c.stroke();
      };
      ring(42, 12, rgb(hue, 0.22));
      c.beginPath(); c.arc(x, y, 36, 0, Math.PI * 2); c.fillStyle = w; c.fill();
      ring(36, 3, rgb(hue));
      ring(47, 2, rgb(hue, 0.55), [4, 10]);
      c.setLineDash([]);
    }
  }
}

const BoardSkin = {
  /** Pinta el tablero una vez (cuando cargan la imagen y la fuente). */
  build(canvas) {
    const img = new Image();
    img.src = "/static/board_bg.png";
    const font = document.fonts ? document.fonts.load("800 24px Orbitron") : Promise.resolve();
    const ready = Promise.all([img.decode(), Promise.race([font, new Promise(r => setTimeout(r, 2500))])]);
    const idle = () => new Promise(r => (window.requestIdleCallback ? requestIdleCallback(r, {timeout: 1500}) : setTimeout(r, 200)));
    return ready.then(async () => {
      // Resolución según el tamaño real del tablero en pantalla (máx. 2×)
      const est = innerWidth > 900 ? Math.min(innerHeight * 0.875, (innerWidth - 360) * 0.768) : innerWidth;
      const k = Math.min(2, Math.max(1, Math.round((devicePixelRatio || 1) * est / BOARD_W * 4) / 4));
      const src = document.createElement("canvas");
      src.width = BOARD_W; src.height = BOARD_H;
      const s = src.getContext("2d", {willReadFrequently: true});
      s.drawImage(img, 0, 0, BOARD_W, BOARD_H);
      const data = s.getImageData(0, 0, BOARD_W, BOARD_H);
      for (let y = 0; y < BOARD_H; y += 160) { await idle(); recolor(data, y, Math.min(BOARD_H, y + 160)); }
      s.putImageData(data, 0, 0);
      canvas.width = BOARD_W * k; canvas.height = BOARD_H * k;
      const c = canvas.getContext("2d");
      c.scale(k, k); c.imageSmoothingQuality = "high";
      c.drawImage(src, 0, 0);
      drawCurves(c);
      LABELS.forEach(l => drawLabel(c, l));
      drawCapsules(c);
      drawPad(c);
    }).catch(err => console.error("Tablero cósmico:", err));
  },
};
