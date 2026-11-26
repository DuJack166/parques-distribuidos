// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/render.js – Fichas en canvas (transparente, sobre el tablero cósmico de
// board_skin.js) + arrastre.  El cliente solo pinta y envía intenciones; el servidor valida todo.
"use strict";

let canvasEl = null, ctx2d = null, gameEl = null, drag = null, hoverTok = null;

/** Posición en píxeles (espacio de la imagen) de cada ficha, con apilado.
 *  En las cuñas de las curvas usa curveSlots (board_geometry.js). */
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
      let x = cx, y = cy, r = o === "j" ? 27 : TOKEN_R;
      if (slots) {                             // cuña de curva: eje radial
        [x, y, r] = slots[k];
      } else if (n > 1) {
        if ((o === "h" || o === "v") && n > 4) {  // 5 a 8 fichas: dos filas
          const [along, across] = twoRowSlot(k, n, forwardSign(m.pos, o));
          if (o === "h") { x += along; y += across; } else { y += along; x += across; }
          r = STACK8_R;
        } else if (o === "h" || o === "v") {   // fila a lo largo de la celda
          const off = (k - (n - 1) / 2) * 36;
          if (o === "h") x += off; else y += off;
          r = 16;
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

/** 5 a 8 fichas en una casilla recta (Seguros y Salidas; ≈166×45 px de blanco):
 *  las 4 primeras se corren un poco hacia adelante (sentido del recorrido) y
 *  las demás forman una fila detrás, centrada (la 6.ª al lado de la 5.ª…). */
const STACK8_R = 9, STACK8_ROW = 10.5;
function twoRowSlot(k, n, fwd) {
  if (k < 4) return [(k - 1.5) * 36, fwd * STACK8_ROW];
  const m = n - 4;
  return [(k - 4 - (m - 1) / 2) * 36, -fwd * STACK8_ROW];
}
/** +1/-1: hacia dónde avanza el recorrido en el eje transversal de la celda
 *  (y en celdas 'h', x en celdas 'v'); si la casilla gira, hacia el centro. */
function forwardSign(pos, o) {
  const ax = o === "h" ? 1 : 0, cur = TRACK[pos];
  for (const [a, b] of [[TRACK[(pos + 67) % 68], cur], [cur, TRACK[(pos + 1) % 68]]]) {
    const d = b[ax] - a[ax];
    if (Math.abs(d) > 5) return Math.sign(d);
  }
  return Math.sign([627, 588][ax] - cur[ax]) || 1;
}

function drawToken(c, x, y, r, col, label, opts = {}) {
  // Sprite pintado una vez (token_art.js) a un radio redondeado; los saltos solo lo escalan.
  // Con `opts.base` (radio de la ficha quieta) el salto no pide sprites nuevos a mitad de vuelo.
  const rq = Math.max(8, Math.round(opts.base || r)), spr = TokenArt.sprite(col, label, rq), h = spr.half * r / rq;
  if (opts.alpha !== undefined) c.globalAlpha = opts.alpha;
  c.drawImage(spr, x - h, y - h, h * 2, h * 2);
  if (opts.ring) {
    c.beginPath(); c.arc(x, y, r + 7, 0, Math.PI * 2);
    c.lineWidth = 4; c.strokeStyle = opts.ring; c.setLineDash(opts.dash || []); c.stroke(); c.setLineDash([]);
  }
  c.globalAlpha = 1;
}

/** Destinos jugables para una ficha propia (vacío si no es mi turno). */
let destMemo = null;                              // destinos calculados una vez por cuadro
function myDests(idx) {
  if (destMemo && destMemo.has(idx)) return destMemo.get(idx);
  let out = [];
  if (S.isMyTurn() && !S.pendingCrown && S.locked !== idx) {   // la que capturó se queda
    const pos = (S.positions[S.myColor] || [])[idx];
    out = legalDestsFor(S.myColor, pos, S.remaining);
  }
  if (destMemo) destMemo.set(idx, out);
  return out;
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

let lastSig = "";
const layoutMemo = {src: null, toks: []};
function drawBoard() {
  requestAnimationFrame(drawBoard);
  if (gameEl.hidden) { lastSig = ""; return; }   // fuera de la partida no se dibuja nada
  const c = ctx2d, now = performance.now(), t = now / 400;
  if (layoutMemo.src !== S.positions) { layoutMemo.src = S.positions; layoutMemo.toks = layoutTokens(S.positions); }
  let toks = layoutMemo.toks;                    // S.positions se reemplaza en cada mensaje del servidor
  if (typeof TokenAnim !== "undefined") toks = TokenAnim.frame(toks, now);   // token_anim.js
  // Solo se repinta si algo cambió: sin pulsos visibles (mi turno con jugadas, selección,
  // arrastre) y con las fichas quietas, el canvas no se toca (ahorra GPU en cada cuadro).
  const live = !!drag || MoveClick.sel !== null || (S.isMyTurn() && (S.pendingCrown || S.remaining.length > 0));
  const sig = live ? "" : toks.map(k => `${k.x | 0},${k.y | 0},${k.r * 10 | 0},${k.a ?? 1}`).join(";")
    + `|${hoverTok}|${App.lastRec ? App.lastRec.seq : ""}|${S.currentTurn}`;
  if (!live && sig === lastSig) return;
  lastSig = sig;
  destMemo = new Map();
  c.clearRect(0, 0, BOARD_W, BOARD_H);

  // Destinos válidos: ficha seleccionada (modo clic) o arrastrada / señalada (modo arrastrar)
  const picked = !drag && MoveClick.on() && MoveClick.drawDests(c, now);
  const focus = drag ? drag.idx : MoveClick.on() ? null : hoverTok;
  if (!picked && focus !== null && focus !== undefined) {
    for (const {dest, dv} of myDests(focus)) {
      const [x, y, o] = cellOf(S.myColor, dest, 0);
      c.beginPath(); c.arc(x, y, (o === "c" ? 16 : 22) + 2 * Math.sin(t * 2), 0, Math.PI * 2);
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
    if (tk.a !== undefined && tk.a <= 0) continue;
    drawToken(c, tk.x, tk.y, tk.r, tk.col, tk.idx + 1, {ring, dash, alpha: tk.a, base: tk.r0});
    MoveClick.ring(c, tk, now);
  }
  if (drag && drag.mx !== undefined)
    drawToken(c, drag.mx, drag.my, 26, S.myColor, drag.idx + 1, {ring: "#16a34a"});
  destMemo = null;
}

// ── Interacción (Pointer Events: ratón y táctil) ────────────────────
function toBoard(e) {
  const r = canvasEl.getBoundingClientRect();
  return [(e.clientX - r.left) * BOARD_W / r.width, (e.clientY - r.top) * BOARD_H / r.height];
}

let touchSlop = 0;   // radio extra de un toque con el dedo (px del tablero; 0 con ratón)

function tokenAt(mx, my) {
  const mine = layoutTokens(S.positions).filter(t => t.col === S.myColor);
  let best = null, bd = 1e9;
  for (const t of mine) {
    const d = Math.hypot(mx - t.x, my - t.y);
    if (d <= Math.max(t.r + 12, touchSlop) && d < bd) { best = t; bd = d; }
  }
  return best;
}

function initBoardInput() {
  canvasEl = document.getElementById("board-canvas");
  canvasEl.width = BOARD_W; canvasEl.height = BOARD_H;
  ctx2d = canvasEl.getContext("2d");
  gameEl = document.getElementById("game");

  canvasEl.addEventListener("pointerdown", e => {
    // Un dedo cubre ≈ 44 px de pantalla: en celular las fichas miden pocos px y se tocarían mal
    touchSlop = e.pointerType === "mouse" ? 0 : 22 * BOARD_W / canvasEl.getBoundingClientRect().width;
    const [mx, my] = toBoard(e);
    const tk = tokenAt(mx, my);
    if (S.pendingCrown) {                       // premio de 3 pares
      if (tk && S.crownable.includes(tk.idx)) App.crown(tk.idx);
      return;
    }
    if (MoveClick.on()) return MoveClick.down(mx, my, tk);   // modo Clic / Toque (move_click.js)
    if (!tk || !myDests(tk.idx).length) return;
    drag = {idx: tk.idx, origin: S.positions[S.myColor][tk.idx], mx, my, mx0: mx, my0: my};
    canvasEl.setPointerCapture(e.pointerId);
    canvasEl.classList.add("dragging");
  });
  canvasEl.addEventListener("pointermove", e => {
    const [mx, my] = toBoard(e);
    if (drag) { drag.mx = mx; drag.my = my; return; }
    const tk = tokenAt(mx, my);
    hoverTok = tk ? tk.idx : null;
    const can = tk && (myDests(tk.idx).length || (S.pendingCrown && S.crownable.includes(tk.idx)));
    canvasEl.style.cursor = MoveClick.on() ? (can || MoveClick.hitDest(mx, my) ? "pointer" : "default")
      : can ? "grab" : "default";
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
    // La ficha espera donde se soltó la respuesta del servidor (o vuelve deslizándose)
    if (typeof TokenAnim !== "undefined") TokenAnim.dropAt(S.myColor, drag.idx, mx, my, !!best);
    drag = null; canvasEl.classList.remove("dragging");
  };
  canvasEl.addEventListener("pointerup", finish);
  canvasEl.addEventListener("pointercancel", () => { drag = null; });
  requestAnimationFrame(drawBoard);
}
