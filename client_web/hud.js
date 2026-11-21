// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/hud.js – Parqués Cósmico: comportamiento del HUD flotante de la partida.
// Configuración (ajustes + reloj de Berkeley), salir de la partida, chat desplegable con
// mensajes sin leer, historial de eventos, anillo del tiempo del turno y recomendador
// minimizable.  Solo envuelve handlers existentes; la lógica del juego no cambia.
"use strict";

const Hud = {
  turnSecs: 0, unread: 0,
  PREFS: "parques.hud",
  prefs: {bg: true, ia: true, iaOpen: true},

  load() {
    try { Object.assign(this.prefs, JSON.parse(localStorage.getItem(this.PREFS) || "{}")); } catch (e) { /* sin storage */ }
  },
  save() { try { localStorage.setItem(this.PREFS, JSON.stringify(this.prefs)); } catch (e) { /* sin storage */ } },

  apply() {
    $("set-bg").checked = this.prefs.bg; $("set-ia").checked = this.prefs.ia;
    Cosmos.pause(!this.prefs.bg);
    document.body.classList.toggle("hide-ia", !this.prefs.ia);
    $("card-ia").classList.toggle("collapsed", !this.prefs.iaOpen);
    $("btn-ia-min").setAttribute("aria-expanded", String(this.prefs.iaOpen));
  },

  open(id) { $(id).hidden = false; },

  /** Pestañas de Configuración: «Ajustes» y «Cómo jugar». */
  tab(name) {
    document.querySelectorAll(".set-tab").forEach(b => {
      const on = b.dataset.tab === name;
      b.classList.toggle("on", on); b.setAttribute("aria-selected", String(on));
    });
    $("set-panel-main").hidden = name !== "main";
    $("set-panel-howto").hidden = name !== "howto";
    $("settings-modal").classList.toggle("wide", name === "howto");
    $("set-panel-howto").scrollTop = 0;
  },

  // ── Chat flotante: no empuja ni achica el tablero ──
  toggleChat(force) {
    const panel = $("card-chat"), show = force ?? panel.hidden;
    panel.hidden = !show;
    $("btn-chat").setAttribute("aria-expanded", String(show));
    if (show) { this.setUnread(0); const log = $("chat-log"); log.scrollTop = log.scrollHeight; $("chat-input").focus(); }
  },
  setUnread(n) {
    this.unread = n;
    const b = $("chat-unread");
    b.hidden = !n; b.textContent = n > 9 ? "9+" : String(n);
    b.classList.remove("bump"); void b.offsetWidth; if (n) b.classList.add("bump");
  },

  history() {
    $("history-list").innerHTML = $("event-log").innerHTML || '<li class="muted">Aún no hay eventos.</li>';
    this.open("history-modal");
  },

  // ── Anillo del turno: se vacía con el tiempo y late en los últimos 10 s ──
  ring() {
    const ring = $("turn-ring"), card = $("card-turn");
    const on = (S.playing || S.initialPhase) && S.turnDeadline && this.turnSecs;
    const left = on ? Math.max(0, (S.turnDeadline - Date.now()) / 1000) : 0;
    ring.style.strokeDashoffset = on ? String(100 - (left / this.turnSecs) * 100) : "0";
    card.classList.toggle("urgent", !!on && left <= 10);
    card.classList.toggle("timed", !!on);
  },

  // LED del reloj: verde con fuente externa, ámbar con el reloj local, gris sin sincronizar.
  clockLed() {
    const src = S.clockSource, led = $("clock-led");
    led.className = "led-dot " + (src === null ? "" : /local|fallback/i.test(src) ? "warn" : "ok");
    $("clock-status").textContent = src === null ? "Sin sincronizar" : /local|fallback/i.test(src) ? "Reloj local" : "Sincronizado";
  },
};

// ── Envolturas de handlers y funciones existentes (sin tocar su lógica) ──
{
  const turnStart = App.handlers.TURN_START;
  App.handlers.TURN_START = p => { Hud.turnSecs = p.turn_seconds || 0; turnStart(p); Hud.ring(); };
  const chat = App.handlers.CHAT_MSG;
  App.handlers.CHAT_MSG = p => {
    const fresh = !Chat.seen.has(p.id);
    chat(p);
    if (fresh && !$("game").hidden && $("card-chat").hidden && p.username !== S.myUser) Hud.setUnread(Hud.unread + 1);
  };
  const left = App.handlers.ROOM_LEFT;   // salir en plena partida: vuelve a las pantallas del menú
  App.handlers.ROOM_LEFT = p => {
    const inGame = !$("game").hidden;
    left(p); UI.screen("shell"); Hud.toggleChat(false); Hud.setUnread(0);
    if (inGame) Nav.go("menu");          // desde la partida: al menú principal
  };
  const timer = UI.turnTimer, clock = UI.clock;
  UI.turnTimer = () => { timer(); Hud.ring(); };
  UI.clock = () => { clock(); Hud.clockLed(); };
}

document.addEventListener("DOMContentLoaded", () => {
  Hud.load(); Hud.apply();
  $("btn-settings").addEventListener("click", () => { Hud.tab("main"); Hud.open("settings-modal"); });
  document.querySelectorAll(".set-tab").forEach(b => b.addEventListener("click", () => Hud.tab(b.dataset.tab)));
  $("btn-settings-leave").addEventListener("click", () => { $("settings-modal").hidden = true; Hud.open("leave-modal"); });
  $("btn-leave-game").addEventListener("click", () => Hud.open("leave-modal"));
  $("btn-leave-confirm").addEventListener("click", () => { $("leave-modal").hidden = true; App.send("ROOM_LEAVE"); });
  $("btn-chat").addEventListener("click", () => Hud.toggleChat());
  $("btn-history").addEventListener("click", () => Hud.history());
  $("btn-ia-min").addEventListener("click", () => { Hud.prefs.iaOpen = !Hud.prefs.iaOpen; Hud.save(); Hud.apply(); });
  $("set-bg").addEventListener("change", e => { Hud.prefs.bg = e.target.checked; Hud.save(); Hud.apply(); });
  $("set-ia").addEventListener("change", e => { Hud.prefs.ia = e.target.checked; Hud.save(); Hud.apply(); });
  document.addEventListener("keydown", e => {
    if (e.key !== "Escape") return;
    for (const id of ["settings-modal", "history-modal", "leave-modal"]) $(id).hidden = true;
    if (!$("card-chat").hidden) Hud.toggleChat(false);
  });
  Hud.clockLed();
});
