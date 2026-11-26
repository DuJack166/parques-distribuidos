// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/audio_hooks.js – Parqués Cósmico: conecta el audio a los eventos reales del
// cliente sin tocar la lógica (solo envuelve handlers y funciones existentes, como hud.js):
// hover/clic de menús, paneles de pausa (música amortiguada), dados 3D, pasos de ficha,
// capturas, aviso de turno y victoria.  También enlaza los controles de Audio.
"use strict";

const AudioHooks = {
  SEL: ".hud-btn, .tac-btn, .hud-pill, .hud-chip, .room-card, .tab, .set-tab, .primary, .secondary, .ghost, "
    + ".accent-btn, .cbtn, .link, .hud-link, .roll-btn",
  // Paneles de «pausa»: con uno abierto la música suena detrás de la cabina.
  PAUSE: ["settings-modal", "stats-modal", "history-modal", "leave-modal"],
  hovered: null,

  /** Clic: volver/cerrar = barrido descendente; abrir/confirmar = ascendente; resto = clic. */
  kind(b) {
    if (b.matches("[data-close], .x, .hud-back, #btn-leave-room, #btn-leave-confirm, #btn-logout")
      || /^\s*Volver/.test(b.textContent) || b.dataset.go === "landing") return "down";
    if (b.matches(".tac-btn, [data-go], #btn-start, #btn-settings, #btn-stats, #btn-stats-menu, #btn-history, "
      + "#btn-play-bots, #btn-create-private, #btn-join-private, #btn-register, #btn-login, "
      + "#btn-settings-leave, #btn-chat")) return "up";
    return "click";
  },

  click(e) {
    const b = e.target.closest(this.SEL);
    if (!b || b.classList.contains("off") || b.id === "btn-roll") return;   // los dados tienen su sonido
    const k = this.kind(b);
    if (k === "click") Sfx.click(); else Sfx.sweep(k === "up");
  },

  hover(e) {
    if (e.pointerType && e.pointerType !== "mouse") return;
    const b = e.target.closest(this.SEL);
    if (b === this.hovered) return;
    this.hovered = b;
    if (b && !b.classList.contains("off")) Sfx.hover();
  },

  pauseCheck() { Sound.muffle(this.PAUSE.some(id => { const m = $(id); return m && !m.hidden; })); },

  /** Pasos de ficha al ritmo de token_anim.js (mismas casillas y misma duración por salto). */
  move(p) {
    const route = tokenRoute(p.color, p.origin, p.destination);
    const hops = Math.max(1, route.filter(x => x !== GOAL).length);
    const hopS = Math.min(HOP_MS, HOPS_MAX_MS / hops) / 1000, soft = p.color === S.myColor ? 1 : 0.7;
    const accent = p.destination === GOAL ? "goal" : SAFE_SQUARES.has(p.destination) ? "safe" : null;
    Sfx.steps(route.length ? hops : 0, hopS, accent, soft);
    if (p.captured) Sfx.capture(hops * hopS);
  },

  // ── Controles de Audio (Configuración y barras superiores) ──
  sync() {
    const {music, sfx, mute} = Sound.prefs;
    // Mismos controles en Opciones (menú) y Configuración (partida): data-audio="music|sfx|mute"
    document.querySelectorAll("[data-audio]").forEach(el => {
      const key = el.dataset.audio;
      if (key === "mute") { el.checked = mute; return; }
      el.value = Math.round((key === "music" ? music : sfx) * 100);
      el.style.setProperty("--val", `${el.value}%`);
      const out = el.parentElement.querySelector("output");
      if (out) out.textContent = `${el.value}%`;
    });
    for (const id of ["btn-mute-menu", "btn-mute-landing"]) {
      const b = $(id); if (!b) continue;
      const name = mute ? "speakerOff" : "speaker";
      b.innerHTML = `<span data-icon="${name}" data-done="1">${Icons.svg(name)}</span>`;
      b.setAttribute("aria-pressed", String(mute));
      b.setAttribute("aria-label", mute ? "Activar el sonido" : "Silenciar todo");
      b.classList.toggle("muted", mute);
    }
  },
};

// ── Envolturas (después de app.js, ship.js, escape.js, dice3d.js y hud.js) ──
{
  const H = App.handlers, after = (type, fn) => {
    const prev = H[type];
    H[type] = p => { prev(p); try { fn(p); } catch (e) { console.warn("audio", e); } };
  };
  after("MOVE_OK", p => AudioHooks.move(p));
  after("TURN_START", p => { if (p.color && p.color === S.myColor) Sfx.turnChime(); });
  const over = H.GAME_OVER;   // victoria: fanfarria + despegue mientras sale la nave de escape
  H.GAME_OVER = p => { if (p.winner && S.registered && !$("game").hidden) Sfx.win(); over(p); };

  const tumble = Dice3D.tumble.bind(Dice3D), show = Dice3D.show.bind(Dice3D);
  Dice3D.tumble = () => { tumble(); if (!Dice3D.reduced) Sfx.diceShake(); };
  Dice3D.show = (values, animate = true) => {
    show(values, animate);
    const ok = values && Dice3D.ORIENT[values[0]] && (values.length === 1 || Dice3D.ORIENT[values[1]]);
    if (ok && animate) Sfx.diceLand(Dice3D.reduced ? 0.05 : 1.0, values.length === 2 && values[0] === values[1],
      S.currentTurn === S.myColor ? 1 : 0.65);
  };
}

document.addEventListener("click", e => AudioHooks.click(e), true);
document.addEventListener("pointerover", e => AudioHooks.hover(e), {passive: true});
document.addEventListener("DOMContentLoaded", () => {
  const watch = new MutationObserver(() => AudioHooks.pauseCheck());
  AudioHooks.PAUSE.forEach(id => { const m = $(id); if (m) watch.observe(m, {attributes: true, attributeFilter: ["hidden"]}); });
  document.querySelectorAll("[data-audio]").forEach(el => {
    const key = el.dataset.audio;
    if (key === "mute") return el.addEventListener("change", () => Sound.set("mute", el.checked));
    el.addEventListener("input", () => Sound.set(key, el.value / 100));
    if (key === "sfx") el.addEventListener("change", () => Sfx.click());   // muestra del nuevo volumen
  });
  for (const id of ["btn-mute-menu", "btn-mute-landing"]) $(id).addEventListener("click", () => Sound.toggleMute());
  document.addEventListener("sound:prefs", () => AudioHooks.sync());
  AudioHooks.sync();
});
