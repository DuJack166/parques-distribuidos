// Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
// client_web/mobile.js – Comodidades del celular durante la partida (diseño en mobile.css):
// · bandeja del dock: botón «Historial» (los últimos eventos no caben a la vista);
// · recomendador: tocar el consejo abre o cierra el detalle; «Aplicar jugada» lo cierra;
// · pantalla siempre encendida mientras se juega (Screen Wake Lock API);
// · vibración corta en tu turno, al lanzar y cuando capturas o te capturan (Android;
//   iPhone no permite vibrar desde la web), con interruptor en Configuración.
// Solo cliente: no cambia ningún mensaje del protocolo.
"use strict";

document.getElementById("btn-chat").insertAdjacentHTML("afterend",
  `<button id="btn-feed-m" class="hud-pill m-only" type="button"><span data-icon="spark"></span>Historial</button>`);
document.getElementById("set-bg").closest("label").insertAdjacentHTML("afterend",
  `<label class="toggle" id="set-vibe-row" hidden><input id="set-vibe" type="checkbox" checked><span class="sw"></span>Vibrar en mi turno y en capturas</label>`);

const Mobile = {
  KEY: "parques.vibrate",
  vibe: true,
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

  // ── Vibración ───────────────────────────────────────────────────
  buzz(pattern) {
    if (this.vibe && navigator.vibrate && document.visibilityState === "visible") navigator.vibrate(pattern);
  },
  setVibe(on) {
    this.vibe = on;
    try { localStorage.setItem(this.KEY, on ? "1" : "0"); } catch (e) { /* sin storage */ }
  },

  // ── Recomendador táctil ─────────────────────────────────────────
  toggleRec(open) {
    const card = $("card-ia");
    card.classList.toggle("m-open", open ?? !card.classList.contains("m-open"));
  },
};

/** Envuelve un manejador del protocolo sin cambiar lo que hace. */
function mobileAfter(type, fn) {
  const prev = App.handlers[type];
  App.handlers[type] = p => { const before = S.positions; if (prev) prev(p); fn(p, before); };
}
mobileAfter("GAME_STARTED", () => Mobile.keepAwake());
mobileAfter("TURN_START", p => {
  Mobile.toggleRec(false);
  if (p.color === S.myColor) Mobile.buzz([70, 50, 70]);
});
mobileAfter("DICE_RESULT", p => { if (p.color === S.myColor && !p.auto) Mobile.buzz(25); });
mobileAfter("MOVE_OK", (p, before) => {
  if (!p.captured) return;
  if (p.color === S.myColor) return Mobile.buzz([40, 30, 40]);
  const was = (before || {})[S.myColor] || [], now = (p.positions || {})[S.myColor] || [];
  if (now.some((v, i) => v === JAIL && was[i] !== undefined && was[i] !== JAIL)) Mobile.buzz([180, 60, 180]);
});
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
  try { Mobile.vibe = localStorage.getItem(Mobile.KEY) !== "0"; } catch (e) { /* por defecto sí */ }
  const vibe = $("set-vibe");
  $("set-vibe-row").hidden = !navigator.vibrate;
  vibe.checked = Mobile.vibe;
  vibe.addEventListener("change", () => { Mobile.setVibe(vibe.checked); if (vibe.checked) Mobile.buzz(30); });
  $("btn-feed-m").addEventListener("click", () => $("btn-history").click());
  $("rec-text").addEventListener("click", () => Mobile.toggleRec());
  $("btn-ia").addEventListener("click", () => Mobile.toggleRec(false));
});
