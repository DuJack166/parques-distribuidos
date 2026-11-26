// Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
// client_web/mobile.js – Comodidades del celular durante la partida (diseño en mobile.css):
// · bandeja del dock: botón «Historial» (los últimos eventos no caben a la vista);
// · recomendador: tocar el consejo abre o cierra el detalle; «Aplicar jugada» lo cierra;
// · pantalla siempre encendida mientras se juega (Screen Wake Lock API);
// Solo cliente: no cambia ningún mensaje del protocolo.
"use strict";

document.getElementById("btn-chat").insertAdjacentHTML("afterend",
  `<button id="btn-feed-m" class="hud-pill m-only" type="button"><span data-icon="spark"></span>Historial</button>`);

const Mobile = {
  lock: null,       // WakeLockSentinel mientras hay partida

  // ── Pantalla encendida ──────────────────────────────────────────
  async keepAwake() {
    if (!("wakeLock" in navigator) || this.lock || document.visibilityState !== "visible") return;
    try {
      this.lock = await navigator.wakeLock.request("screen");
      this.lock.addEventListener("release", () => { this.lock = null; });
    } catch (e) { this.lock = null; }   // ahorro de batería extremo o permiso denegado
  },
  sleep() { this.lock?.release().catch(() => {}); this.lock = null; },
  inGame() { return S.registered && !$("game").hidden; },

  // ── Recomendador táctil ─────────────────────────────────────────
  toggleRec(open) {
    const card = $("card-ia");
    card.classList.toggle("m-open", open ?? !card.classList.contains("m-open"));
  },
};

/** Envuelve un manejador del protocolo sin cambiar lo que hace. */
function mobileAfter(type, fn) {
  const prev = App.handlers[type];
  App.handlers[type] = p => { if (prev) prev(p); fn(p); };
}
mobileAfter("GAME_STARTED", () => Mobile.keepAwake());
mobileAfter("TURN_START", () => Mobile.toggleRec(false));
{
  const reset = App.resetLocal;   // fin de partida, salir o conexión perdida: la pantalla puede apagarse
  App.resetLocal = () => { Mobile.sleep(); reset(); };
}

// Escribiendo con el teclado del celular: el fondo animado se queda quieto (libera la GPU para
// el teclado) y vuelve a moverse al salir del campo.
function typingField(el) { return el && /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) && !/^(range|checkbox|radio)$/.test(el.type); }
document.addEventListener("focusin", e => {
  if (!LITE || !typingField(e.target)) return;
  MenuFX.typing = true; Cosmos.pause(true);
});
document.addEventListener("focusout", () => {
  if (!LITE || !MenuFX.typing) return;
  setTimeout(() => {   // otro campo pudo tomar el foco (pasar de usuario a contraseña)
    if (typingField(document.activeElement)) return;
    MenuFX.typing = false; Cosmos.pause(typeof Hud !== "undefined" && Hud.prefs && !Hud.prefs.bg);
    MenuFX.refit(); MenuFX.wake();
  }, 250);
});
document.addEventListener("visibilitychange", () => {   // el sistema suelta el bloqueo al ocultar la pestaña
  if (document.visibilityState === "visible" && Mobile.inGame()) Mobile.keepAwake();
});
document.addEventListener("DOMContentLoaded", () => {
  $("btn-feed-m").addEventListener("click", () => $("btn-history").click());
  $("rec-text").addEventListener("click", () => Mobile.toggleRec());
  $("btn-ia").addEventListener("click", () => Mobile.toggleRec(false));
});
