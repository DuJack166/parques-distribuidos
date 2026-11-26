// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/prefs.js – Preferencias del jugador en este navegador: modo de mover las fichas
// («click» = tocar ficha y luego casilla, por defecto; «drag» = arrastrar).  Lo comparten
// Opciones (menú principal) y Configuración (partida); se guarda en localStorage.
// Solo cambia cómo el cliente arma la intención: el servidor valida cada DRAG_MOVE igual.
"use strict";

// Celular o tableta (dedo como puntero principal): efectos más livianos —menos partículas y
// menos resolución en los lienzos de fondo— para cuidar la batería y no perder fluidez.
const LITE = matchMedia("(pointer: coarse)").matches && Math.min(screen.width, screen.height) <= 900;

const Prefs = {
  KEY: "parques.move",
  MODES: ["click", "drag"],
  move: "click",

  load() {
    try {
      const v = localStorage.getItem(this.KEY);
      if (this.MODES.includes(v)) this.move = v;
    } catch (e) { /* sin storage: modo clic */ }
  },

  setMove(mode) {
    if (!this.MODES.includes(mode) || mode === this.move) return this.sync();
    this.move = mode;
    try { localStorage.setItem(this.KEY, mode); } catch (e) { /* sin storage */ }
    this.sync();
    document.dispatchEvent(new CustomEvent("prefs:move", {detail: mode}));
  },

  /** Control segmentado «Clic / Toque · Arrastrar» (role=radiogroup) para Opciones y Configuración. */
  control(id) {
    const opt = (mode, icon, title, sub) => `
      <button class="seg-opt" type="button" role="radio" data-move="${mode}" aria-checked="false">
        <span data-icon="${icon}"></span><span><b>${title}</b><small>${sub}</small></span></button>`;
    return `<div id="${id}" class="seg move-seg" role="radiogroup" aria-label="Movimiento de fichas">
      ${opt("click", "tap", "Clic / Toque", "Toca la ficha y luego su destino")}
      ${opt("drag", "drag", "Arrastrar", "Desliza la ficha hasta la casilla")}</div>`;
  },

  sync() {
    document.querySelectorAll("[data-move]").forEach(b => {
      const on = b.dataset.move === this.move;
      b.setAttribute("aria-checked", String(on));
      b.tabIndex = on ? 0 : -1;
      b.classList.toggle("on", on);
    });
  },
};

Prefs.load();

document.addEventListener("click", e => {
  const b = e.target.closest("[data-move]");
  if (b) Prefs.setMove(b.dataset.move);
});
document.addEventListener("keydown", e => {   // flechas dentro del grupo (patrón radiogroup)
  const b = e.target.closest && e.target.closest("[data-move]");
  if (!b || !["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) return;
  e.preventDefault();
  const next = Prefs.MODES[(Prefs.MODES.indexOf(Prefs.move) + 1) % Prefs.MODES.length];
  Prefs.setMove(next);
  const el = b.parentElement.querySelector(`[data-move="${next}"]`);
  if (el) el.focus();
});
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-move-slot]").forEach(slot => {
    slot.outerHTML = Prefs.control(slot.dataset.moveSlot);
  });
  if (typeof Icons !== "undefined") Icons.apply();
  Prefs.sync();
});
