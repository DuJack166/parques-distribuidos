// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/lobby_bots.js – Pre-sala: añadir de 1 a 3 Bots (color libre + dificultad).
// El servidor crea cada Bot como un cliente TCP propio (BOT_ADD / BOT_REMOVE).
"use strict";

const Bots = {
  busy: false,     // BOT_ADD enviado, esperando la sala actualizada o un error
  render(st) {
    Bots.busy = false;
    const box = $("bot-box");
    const free = (st.slots || []).filter(s => !s.username).map(s => s.color);
    const full = (st.bots || 0) >= (st.max_bots || 3) || !free.length;
    box.hidden = !S.registered || !!st.started;
    $("bot-count").textContent = `(${st.bots || 0}/${st.max_bots || 3})`;
    const sel = $("bot-color"), keep = sel.value;
    sel.innerHTML = free.map(c => `<option value="${c}">${COLOR_ES[c]}</option>`).join("");
    if (free.includes(keep)) sel.value = keep;
    $("btn-bot-add").disabled = full;
    $("btn-bot-add").textContent = "🤖 Añadir";
    sel.disabled = full;
  },
  add() {
    const color = $("bot-color").value;
    if (!color || Bots.busy) return;
    Bots.busy = true;
    $("btn-bot-add").disabled = true;
    $("btn-bot-add").textContent = "Conectando…";
    App.send("BOT_ADD", {color, difficulty: $("bot-level").value});
  },
  failed() {
    if (!Bots.busy) return;
    Bots.busy = false;
    $("btn-bot-add").disabled = false;
    $("btn-bot-add").textContent = "🤖 Añadir";
  },
  remove(color) { App.send("BOT_REMOVE", {color}); },
};

{
  const onError = App.handlers.ERROR;
  App.handlers.ERROR = p => { Bots.failed(); onError(p); };
}

document.addEventListener("DOMContentLoaded", () => {
  $("btn-bot-add").addEventListener("click", Bots.add);
  $("player-list").addEventListener("click", e => {
    const b = e.target.closest("[data-bot-remove]");
    if (b) Bots.remove(b.dataset.botRemove);
  });
});
