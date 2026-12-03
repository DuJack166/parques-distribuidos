// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/lobby_bots.js – Pre-sala de «Jugar con Aliens» y de salas privadas (solo el creador):
// añadir de 1 a 3 Aliens (color libre + dificultad).
// El servidor crea cada Alien como un cliente TCP propio (BOT_ADD / BOT_REMOVE).
"use strict";

const Bots = {
  busy: false,     // BOT_ADD enviado, esperando la sala actualizada o un error
  full: false,     // sin colores libres o ya hay 3 Aliens
  timer: null,
  // El botón se apaga con UI.setOff (sin `disabled`): así el siguiente clic llega
  // aunque el cursor no se haya movido (Safari/Firefox), p. ej. al añadir 2 Aliens seguidos.
  button(off, text) {
    UI.setOff($("btn-bot-add"), off);
    $("btn-bot-add").innerHTML = text ? esc(text) : `${Icons.svg("bot")}<span>Añadir</span>`;
  },
  /** «Jugar con Aliens»: el jugador; sala privada: solo su creador (el servidor lo valida). */
  canManage(room) {
    return !!(room && room.bots_allowed) && (room.kind !== "private" || room.host === S.myUser);
  },
  render(st) {
    Bots.busy = false; clearTimeout(Bots.timer);
    const free = (st.slots || []).filter(s => !s.username).map(s => s.color);
    Bots.full = (st.bots || 0) >= (st.max_bots || 3) || !free.length;
    $("bot-box").hidden = !Bots.canManage(st.room || S.room) || !!st.started;
    $("bot-count").textContent = `(${st.bots || 0}/${st.max_bots || 3})`;
    const sel = $("bot-color"), keep = sel.value;
    sel.innerHTML = free.map(c => `<option value="${c}">${COLOR_ES[c]}</option>`).join("");
    if (free.includes(keep)) sel.value = keep;
    sel.disabled = Bots.full;
    Bots.button(Bots.full);
  },
  add() {
    if (Bots.busy) return;
    const color = $("bot-color").value;
    if (Bots.full || !color) return UI.toast("La sala ya está completa (máximo 3 Aliens y 4 jugadores)", "warn");
    Bots.busy = true;
    Bots.button(true, "Conectando…");
    App.send("BOT_ADD", {color, difficulty: $("bot-level").value});
    Bots.timer = setTimeout(() => {   // sin respuesta: no dejar el botón bloqueado
      if (Bots.failed()) UI.toast("El servidor no respondió; inténtalo de nuevo", "err");
    }, 8000);
  },
  failed() {
    if (!Bots.busy) return false;
    Bots.busy = false; clearTimeout(Bots.timer);
    Bots.button(Bots.full);
    return true;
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
