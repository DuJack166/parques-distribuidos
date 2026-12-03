// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/chat.js – Chat de la sala (jugadores y Aliens) por el mismo WebSocket:
// en la pre-sala pública (panel a la derecha) y durante la partida. Los mensajes de
// la pre-sala siguen visibles en el chat de la partida.
// El servidor limita la frecuencia, sanea el texto y descarta duplicados (client_id).
"use strict";

// Panel de chat de la pre-sala (solo salas públicas: ver Rooms.renderRoom)
document.getElementById("view-room").insertAdjacentHTML("beforeend", `
  <aside id="room-chat" class="panel room-chat" hidden>
    <div class="card-label ico-label"><span data-icon="chat"></span>Chat de la sala</div>
    <ul id="room-chat-log" class="chat-log" aria-live="polite"></ul>
    <form id="room-chat-form" class="chat-form" autocomplete="off">
      <input id="room-chat-input" maxlength="200" placeholder="Escríbele a los jugadores…" aria-label="Mensaje de chat de la sala">
      <button type="submit" class="accent-btn">Enviar</button>
    </form>
  </aside>`);

const Chat = {
  seen: new Set(),
  logs: ["chat-log", "room-chat-log"],

  add(p) {
    if (this.seen.has(p.id)) return;   // mensaje repetido
    this.seen.add(p.id);
    const cls = p.username === S.myUser ? "me" : "";   // los Aliens se ven como un jugador más
    const html = `${dot(p.color)}<b>${esc(p.username)}:</b> <span>${esc(p.text)}</span>`;
    for (const id of this.logs) {
      const ul = $(id), li = document.createElement("li");
      li.className = cls; li.innerHTML = html;
      ul.append(li);
      while (ul.children.length > 60) ul.firstChild.remove();
      ul.scrollTop = ul.scrollHeight;
    }
  },

  send(e, inputId) {
    e.preventDefault();
    const input = $(inputId), text = input.value.trim();
    if (!text || !S.registered) return;
    const id = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now() + Math.random()));
    App.send("CHAT_SEND", {text, client_id: id});
    input.value = "";
  },

  reset() {
    this.seen.clear();
    for (const id of this.logs) $(id).innerHTML = "";
  },
};

App.handlers.CHAT_MSG = p => Chat.add(p);
{
  const joined = App.handlers.ROOM_JOINED;   // sala nueva: chat vacío
  App.handlers.ROOM_JOINED = p => { Chat.reset(); joined(p); };
}
document.addEventListener("DOMContentLoaded", () => {
  $("chat-form").addEventListener("submit", e => Chat.send(e, "chat-input"));
  $("room-chat-form").addEventListener("submit", e => Chat.send(e, "room-chat-input"));
});
