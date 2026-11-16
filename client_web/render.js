// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/render.js – Dibujo del tablero en canvas + arrastre de fichas.
// El cliente solo pinta y envía intenciones; el servidor valida todo.
"use strict";

const boardImg = new Image();
boardImg.src = "/static/board_bg.png";
let canvasEl = null, ctx2d = null, drag = null, hoverTok = null;

/** Distancia de un punto a la recta que pasa por el segmento [p, q]. */
function lineDist(pt, [p, q]) {
  const dx = q[0] - p[0], dy = q[1] - p[1];
  return Math.abs(dy * (pt[0] - p[0]) - dx * (pt[1] - p[1])) / Math.hypot(dx, dy);
}

const LINE_CLEAR = 4.5;  // media línea negra + borde blanco de la ficha

/** Centros y radio para n fichas en una cuña de curva: apiladas a lo largo
 *  del eje radial (del arco interior al exterior), centradas en el radio
 *  medio y siempre dentro del área blanca (sin tocar las líneas negras). */
function curveSlots(geo, n) {
  const {pi, po, edges} = geo, L = Math.hypot(po[0] - pi[0], po[1] - pi[1]);
  const fits = (s, r) => {
    const pt = lerp(pi, po, s);
    return s * L >= r + LINE_CLEAR && (1 - s) * L >= r + LINE_CLEAR &&
      edges.every(e => lineDist(pt, e) >= r + LINE_CLEAR);
  };
  for (const shift of [0, 0.05, 0.1, 0.15, 0.2]) {   // si no cabe, hacia afuera (más ancho)
    for (let r = n === 1 ? 22 : 17; r >= 10; r--) {
      const gap = (2 * r + 3) / L, s0 = 0.5 + shift - gap * (n - 1) / 2;
      const ss = Array.from({length: n}, (_, k) => s0 + k * gap);
      if (ss.every(s => fits(s, r))) return ss.map(s => [...lerp(pi, po, s), r]);
    }
  }
  return Array.from({length: n}, (_, k) => [...lerp(pi, po, 0.2 + 0.6 * k / Math.max(1, n - 1)), 9]);
}

/** Posición en píxeles (espacio de la imagen) de cada ficha, con apilado. */
function layoutTokens(positions) {
  const groups = {};
  for (const [col, plist] of Object.entries(positions || {})) {
    plist.forEach((pos, idx) => {
      const key = pos === JAIL ? `j:${col}:${idx}` : pos === GOAL ? `g:${col}` : `p:${pos}`;
      (groups[key] = groups[key] || []).push({col, idx, pos});
    });
  }
  const out = [];
  for (const members of Object.values(groups)) {
    const n = members.length;
    const first = cellOf(members[0].col, members[0].pos, members[0].idx);
    const slots = first[2] === "c" ? curveSlots(first[3], n) : null;
    members.forEach((m, k) => {
      const [cx, cy, o] = cellOf(m.col, m.pos, m.idx);
      let x = cx, y = cy, r = o === "j" ? 27 : 22;
      if (slots) {                             // cuña de curva: eje radial
        [x, y, r] = slots[k];
      } else if (n > 1) {
        if (o === "h" || o === "v") {          // fila a lo largo de la celda
          const off = (k - (n - 1) / 2) * 36;
          if (o === "h") x += off; else y += off;
          r = 17;
        } else {                               // mini-cuadrícula 2×2
          x += (k % 2 ? 1 : -1) * 16; y += (k < 2 ? -1 : 1) * 16;
          r = 15;
        }
      }
      out.push({...m, x, y, r});
    });
  }
  return out;
}

/** Redibuja los 4 abanicos con 6 cuñas (SPEC: 6 casillas entre Salida y Seguro). */
function drawCurves(c) {
  c.save();
  for (const cv of CURVES) {
    c.beginPath();
    cv.fill.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
    c.closePath(); c.fillStyle = "#fcfcfc"; c.fill();
    c.beginPath();
    for (const [p, q] of cv.dividers) { c.moveTo(p[0], p[1]); c.lineTo(q[0], q[1]); }
    c.lineWidth = 3.5; c.strokeStyle = "#050505"; c.stroke();
  }
  c.restore();
}

function drawToken(c, x, y, r, col, label, opts = {}) {
  c.save();
  c.shadowColor = "rgba(0,0,0,.45)"; c.shadowBlur = 8; c.shadowOffsetY = 3;
  const g = c.createRadialGradient(x - r / 3, y - r / 3, r / 6, x, y, r);
  g.addColorStop(0, "#fff"); g.addColorStop(0.25, COLORS[col]); g.addColorStop(1, shade(COLORS[col]));
  c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fillStyle = g; c.fill();
  c.shadowColor = "transparent";
  c.lineWidth = 3.5; c.strokeStyle = "#fff"; c.stroke();
  c.lineWidth = 1.5; c.strokeStyle = "rgba(0,0,0,.6)"; c.stroke();
  if (opts.ring) {
    c.beginPath(); c.arc(x, y, r + 7, 0, Math.PI * 2);
    c.lineWidth = 4; c.strokeStyle = opts.ring; c.setLineDash(opts.dash || []); c.stroke();
  }
  c.fillStyle = col === "yellow" ? "#222" : "#fff";
  c.font = `800 ${Math.round(r * 0.9)}px Inter, Arial`; c.textAlign = "center"; c.textBaseline = "middle";
  c.fillText(label, x, y + 1);
  c.restore();
}

function shade(hex) {
  const n = parseInt(hex.slice(1), 16);
  const f = v => Math.max(0, Math.round(v * 0.55));
  return `rgb(${f(n >> 16)},${f((n >> 8) & 255)},${f(n & 255)})`;
}

/** Destinos jugables para una ficha propia (vacío si no es mi turno). */
function myDests(idx) {
  if (!S.isMyTurn() || S.pendingCrown) return [];
  const pos = (S.positions[S.myColor] || [])[idx];
  return legalDestsFor(S.myColor, pos, S.remaining);
}

/** Ruta sugerida por el recomendador: flecha punteada ficha → destino. */
function drawRecommended(c, toks) {
  const rec = App.lastRec;
  if (!rec || drag || !S.isMyTurn()) return;
  const tk = toks.find(t => t.col === S.myColor && t.idx === rec.token_index);
  if (!tk) return;
  const [x, y] = cellOf(S.myColor, rec.destination, 0);
  c.save();
  c.lineWidth = 4; c.strokeStyle = "#a78bfa"; c.setLineDash([10, 8]);
  c.beginPath(); c.moveTo(tk.x, tk.y); c.lineTo(x, y); c.stroke();
  c.setLineDash([]); c.beginPath(); c.arc(x, y, 15, 0, Math.PI * 2); c.stroke();
  c.restore();
}

function drawBoard() {
  const c = ctx2d;
  c.clearRect(0, 0, BOARD_W, BOARD_H);
  if (boardImg.complete) { c.drawImage(boardImg, 0, 0, BOARD_W, BOARD_H); drawCurves(c); }
  const toks = layoutTokens(S.positions);
  const t = performance.now() / 400;

  // Destinos válidos de la ficha arrastrada / señalada
  const focus = drag ? drag.idx : hoverTok;
  if (focus !== null && focus !== undefined) {
    for (const {dest, dv} of myDests(focus)) {
      const [x, y, o] = cellOf(S.myColor, dest, 0);
      c.beginPath(); c.arc(x, y, (o === "c" ? 18 : 26) + 3 * Math.sin(t * 2), 0, Math.PI * 2);
      c.fillStyle = "rgba(34,197,94,.28)"; c.fill();
      c.lineWidth = 4; c.strokeStyle = "#16a34a"; c.stroke();
      c.fillStyle = "#064e3b"; c.font = "800 18px Inter, Arial"; c.textAlign = "center";
      c.textBaseline = "middle"; c.fillText(dv, x, y);
    }
  }
  drawRecommended(c, toks);
  for (const tk of toks) {
    if (drag && tk.col === S.myColor && tk.idx === drag.idx) continue;
    let ring = null, dash = null;
    if (tk.col === S.myColor && S.pendingCrown && S.crownable.includes(tk.idx)) {
      ring = "#facc15"; dash = [6, 4];
    } else if (tk.col === S.myColor && myDests(tk.idx).length) {
      ring = `rgba(255,255,255,${0.55 + 0.45 * Math.sin(t * 2)})`;
    }
    drawToken(c, tk.x, tk.y, tk.r, tk.col, tk.idx + 1, {ring, dash});
  }
  if (drag && drag.mx !== undefined)
    drawToken(c, drag.mx, drag.my, 26, S.myColor, drag.idx + 1, {ring: "#16a34a"});
  requestAnimationFrame(drawBoard);
}

// ── Interacción (Pointer Events: ratón y táctil) ────────────────────
function toBoard(e) {
  const r = canvasEl.getBoundingClientRect();
  return [(e.clientX - r.left) * BOARD_W / r.width, (e.clientY - r.top) * BOARD_H / r.height];
}

function tokenAt(mx, my) {
  const mine = layoutTokens(S.positions).filter(t => t.col === S.myColor);
  let best = null, bd = 1e9;
  for (const t of mine) {
    const d = Math.hypot(mx - t.x, my - t.y);
    if (d <= t.r + 12 && d < bd) { best = t; bd = d; }
  }
  return best;
}

function initBoardInput() {
  canvasEl = document.getElementById("board-canvas");
  canvasEl.width = BOARD_W; canvasEl.height = BOARD_H;
  ctx2d = canvasEl.getContext("2d");

  canvasEl.addEventListener("pointerdown", e => {
    const [mx, my] = toBoard(e);
    const tk = tokenAt(mx, my);
    if (!tk) return;
    if (S.pendingCrown) {                       // premio de 3 pares
      if (S.crownable.includes(tk.idx)) App.crown(tk.idx);
      return;
    }
    if (!myDests(tk.idx).length) return;
    drag = {idx: tk.idx, origin: S.positions[S.myColor][tk.idx], mx, my, mx0: mx, my0: my};
    canvasEl.setPointerCapture(e.pointerId);
    canvasEl.classList.add("dragging");
  });
  canvasEl.addEventListener("pointermove", e => {
    const [mx, my] = toBoard(e);
    if (drag) { drag.mx = mx; drag.my = my; return; }
    const tk = tokenAt(mx, my);
    hoverTok = tk ? tk.idx : null;
    canvasEl.style.cursor = tk && (myDests(tk.idx).length ||
      (S.pendingCrown && S.crownable.includes(tk.idx))) ? "grab" : "default";
  });
  const finish = e => {
    if (!drag) return;
    const [mx, my] = toBoard(e);
    let best = null, bd = 75;
    for (const opt of myDests(drag.idx)) {
      const [x, y] = cellOf(S.myColor, opt.dest, 0);
      const d = Math.hypot(mx - x, my - y);
      if (d < bd) { best = opt; bd = d; }
    }
    if (best) App.move(drag.idx, drag.origin, best.dest, best.dv);
    else if (Math.hypot(mx - drag.mx0, my - drag.my0) > 20) UI.toast("Suelta la ficha sobre una casilla resaltada");
    drag = null; canvasEl.classList.remove("dragging");
  };
  canvasEl.addEventListener("pointerup", finish);
  canvasEl.addEventListener("pointercancel", () => { drag = null; });
  requestAnimationFrame(drawBoard);
}
