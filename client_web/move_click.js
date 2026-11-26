// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/move_click.js – Modo «Clic / Toque» (predeterminado, prefs.js): tocar una ficha
// propia con jugadas la selecciona (anillo pulsante) y enciende sus casillas destino con el
// dado que usaría cada una; tocar un destino envía el mismo DRAG_MOVE que el arrastre
// (el servidor valida igual).  Tocar otra ficha válida cambia la selección; fuera, la quita.
// render.js lo llama desde sus Pointer Events (ratón y táctil por igual).
"use strict";

const MoveClick = {
  sel: null,          // índice de la ficha seleccionada (o null)
  since: 0,           // instante de la selección (anima la aparición de los destinos)
  HIT: 40,            // radio de toque de un destino (px del tablero)

  on() { return typeof Prefs === "undefined" || Prefs.move === "click"; },
  clear() { this.sel = null; },

  /** Etiqueta del dado que usaría el destino: «Dado 1», «Dado 2» o «Suma». */
  label(dv) {
    const r = S.remaining || [];
    if (S.lastDice && S.lastDice.length === 1) return "Dado";   // último tramo: un solo dado
    if (r.length === 2 && r[0] === r[1]) return dv === r[0] ? "Un dado" : "Suma";
    if (dv === r[0]) return "Dado 1";
    if (dv === r[1]) return "Dado 2";
    return "Suma";
  },

  hitDest(mx, my) {
    if (this.sel === null) return null;
    let best = null, bd = Math.max(this.HIT, typeof touchSlop === "number" ? touchSlop : 0);
    for (const opt of myDests(this.sel)) {
      const [x, y] = cellOf(S.myColor, opt.dest, 0);
      const d = Math.hypot(mx - x, my - y);
      if (d < bd) { best = opt; bd = d; }
    }
    return best;
  },

  /** Toque en el tablero: destino de la ficha seleccionada > otra ficha válida > deseleccionar. */
  down(mx, my, tk) {
    const opt = this.hitDest(mx, my);
    if (opt) {
      App.move(this.sel, S.positions[S.myColor][this.sel], opt.dest, opt.dv);
      this.sel = null;
      return;
    }
    if (tk && myDests(tk.idx).length) {
      this.sel = this.sel === tk.idx ? null : tk.idx;
      this.since = performance.now();
      return;
    }
    if (tk && S.isMyTurn() && !S.remaining.length) UI.toast("Primero lanza los dados");
    this.sel = null;
  },

  /** Destinos encendidos de la ficha seleccionada: halo pulsante, valor y dado que usa. */
  drawDests(c, now) {
    if (this.sel === null) return false;
    const opts = myDests(this.sel);
    if (!opts.length) { this.sel = null; return false; }
    const k = Math.min(1, (now - this.since) / 220), ease = 1 - (1 - k) ** 3;   // entrada 220 ms
    const pulse = Math.sin(now / 260);
    for (const {dest, dv} of opts) {
      const [x, y, o] = cellOf(S.myColor, dest, 0);
      const R = ((o === "c" ? 17 : 23) + 2 * pulse) * (0.6 + 0.4 * ease);
      c.save();
      c.globalAlpha = ease;
      c.beginPath(); c.arc(x, y, R + 7, 0, Math.PI * 2);
      c.fillStyle = "rgba(34,211,238,.16)"; c.fill();
      c.beginPath(); c.arc(x, y, R, 0, Math.PI * 2);
      c.fillStyle = "rgba(16,185,129,.42)"; c.fill();
      c.lineWidth = 3.5; c.strokeStyle = "#5eead4"; c.stroke();
      c.fillStyle = "#ecfeff"; c.font = "800 18px Inter, Arial"; c.textAlign = "center";
      c.textBaseline = "middle"; c.fillText(dv, x, y + 1);
      const tag = this.label(dv);                   // pastilla con el dado que se usa
      c.font = "800 16px Inter, Arial";
      const w = c.measureText(tag).width + 16, ty = y - R - 16;
      c.fillStyle = "rgba(4,16,32,.9)";
      c.beginPath(); c.roundRect(x - w / 2, ty - 12, w, 24, 12); c.fill();
      c.lineWidth = 1; c.strokeStyle = "rgba(94,234,212,.8)"; c.stroke();
      c.fillStyle = "#a7f3d0"; c.fillText(tag, x, ty + 0.5);
      c.restore();
    }
    return true;
  },

  /** Anillo de selección alrededor de la ficha elegida. */
  ring(c, tk, now) {
    if (this.sel === null || tk.col !== S.myColor || tk.idx !== this.sel) return;
    const k = Math.min(1, (now - this.since) / 180);
    c.save();
    c.lineWidth = 3; c.strokeStyle = "#5eead4";
    c.shadowColor = "#22d3ee"; c.shadowBlur = 14;
    c.beginPath(); c.arc(tk.x, tk.y, tk.r + 6 + 2 * Math.sin(now / 200), 0, Math.PI * 2 * k); c.stroke();
    c.restore();
  },
};

{   // La selección se limpia cuando cambia el estado de la jugada
  const H = App.handlers;
  for (const type of ["MOVE_OK", "MOVE_FAIL", "TURN_START", "DICE_RESULT", "GAME_OVER"]) {
    const prev = H[type];
    if (prev) H[type] = p => { MoveClick.clear(); prev(p); };
  }
  document.addEventListener("prefs:move", () => MoveClick.clear());
}
