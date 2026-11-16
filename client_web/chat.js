// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/chat.js – Chat de la partida (jugadores y Bots) por el mismo WebSocket.
// El servidor limita la frecuencia, sanea el texto y descarta duplicados (client_id).
"use strict";

const Chat = {
  seen: new Set(),

  add(p) {
    if (this.seen.has(p.id)) return;   // mensaje repetido
    this.seen.add(p.id);
    const li = document.createElement("li");
    li.className = p.kind === "bot" ? "bot" : p.username === S.myUser ? "me" : "";
    li.innerHTML = `${dot(p.color)}<b>${esc(p.username)}</b><span>${esc(p.text)}</span>`;
    const ul = $("chat-log");
    ul.append(li);
    while (ul.children.length > 60) ul.firstChild.remove();
    ul.scrollTop = ul.scrollHeight;
  },

  send(e) {
    e.preventDefault();
    const input = $("chat-input"), text = input.value.trim();
    if (!text || !S.registered) return;
    const id = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now() + Math.random()));
    App.send("CHAT_SEND", {text, client_id: id});
    input.value = "";
  },

  reset(ai) {
    this.seen.clear();
    $("chat-log").innerHTML = "";
    const who = {gemini: "Gemini", openai: "OpenAI"}[(ai || {}).provider];
    $("chat-ai").textContent = who ? `✨ Bots con ${who}` : "Bots con frases propias";
  },
};

App.handlers.CHAT_MSG = p => Chat.add(p);
{
  const started = App.handlers.GAME_STARTED;
  App.handlers.GAME_STARTED = p => { started(p); if (S.registered) Chat.reset(p.ai); };
}
document.addEventListener("DOMContentLoaded", () => $("chat-form").addEventListener("submit", e => Chat.send(e)));
