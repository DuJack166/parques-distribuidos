// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/menu_icons.js – Parqués Cósmico: iconos SVG vectoriales hechos a medida
// (sin emojis) y la nave del título con propulsores animados.  Cada `<span data-icon="x">`
// recibe su SVG al cargar; el brillo lo pone menu_hud.css con drop-shadow.
"use strict";

const Icons = {
  // Trazos en una rejilla de 24×24; las clases (.spin, .blink…) las anima el CSS al pasar el cursor.
  P: {
    play: `<path d="M4 7.5 12 3l8 4.5v9L12 21l-8-4.5z" opacity=".45"/><path class="pulse" d="M10 8.6v6.8l5.6-3.4z" fill="currentColor" stroke="none"/>`,
    book: `<path d="M12 6.5C9.8 5 7 4.6 3.5 5v13c3.5-.4 6.3 0 8.5 1.5 2.2-1.5 5-1.9 8.5-1.5V5C17 4.6 14.2 5 12 6.5zM12 6.5v13"/><path class="blink" d="M6 9h3.4M6 12h3.4M14.6 9H18M14.6 12H18" opacity=".7"/>`,
    gear: `<g class="spin"><circle cx="12" cy="12" r="3.2"/><path d="M12 2.8v2.6M12 18.6v2.6M2.8 12h2.6M18.6 12h2.6M5.5 5.5l1.9 1.9M16.6 16.6l1.9 1.9M5.5 18.5l1.9-1.9M16.6 7.4l1.9-1.9"/><circle cx="12" cy="12" r="6.6" stroke-dasharray="3 2.2"/></g>`,
    globe: `<circle cx="12" cy="12" r="8.6"/><path d="M3.4 12h17.2"/><g class="spin-y"><ellipse cx="12" cy="12" rx="3.8" ry="8.6"/></g><path d="M5.2 7h13.6M5.2 17h13.6" opacity=".55"/>`,
    key: `<circle cx="7.6" cy="12" r="4"/><circle cx="7.6" cy="12" r="1.3" fill="currentColor"/><path d="M11.6 12H21M17.4 12v3.2M20 12v2.2"/><path class="blink" d="M11.6 12H21" stroke-dasharray="1.5 2.5"/>`,
    bot: `<rect x="4.5" y="8" width="15" height="11" rx="3"/><path d="M12 8V4.6"/><circle class="blink" cx="12" cy="3.6" r="1.2" fill="currentColor"/><circle cx="9" cy="13" r="1.5" fill="currentColor" stroke="none"/><circle cx="15" cy="13" r="1.5" fill="currentColor" stroke="none"/><path d="M9.5 16.4h5M2.6 12.2v3.4M21.4 12.2v3.4"/>`,
    back: `<path class="nudge" d="M10 6 4 12l6 6M4.6 12H20"/>`,
    stats: `<path d="M3.5 20.5h17" opacity=".6"/><rect class="bar1" x="5" y="11" width="3" height="7.5" rx=".8"/><rect class="bar2" x="10.5" y="6.5" width="3" height="12" rx=".8"/><rect class="bar3" x="16" y="13.5" width="3" height="5" rx=".8"/><path d="M5.5 8.5 11.8 4l5.8 6" opacity=".55" stroke-dasharray="1.6 1.8"/>`,
    logout: `<path d="M14 4.5H7.5a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2H14"/><path class="nudge-r" d="M15 8.5 18.5 12 15 15.5M10 12h8.4"/>`,
    avatar: `<circle cx="12" cy="11" r="7.4"/><path d="M7 10.4a5 3.8 0 0 1 10 0v1.4a5 3 0 0 1-10 0z" fill="currentColor" fill-opacity=".28"/><path d="M9.4 9.6h2.4" opacity=".9"/><path d="M5 19.8c1.8-1.5 4.3-2.3 7-2.3s5.2.8 7 2.3"/><path d="M12 3.6V2.2" opacity=".6"/>`,
    socket: `<path d="M8 3.5v4M16 3.5v4"/><path d="M5.5 7.5h13v3.2a6.5 6.5 0 0 1-13 0z"/><path d="M12 17.2v3.3"/><path class="blink" d="M9.6 11.4h4.8" opacity=".8"/>`,
    clock: `<circle cx="12" cy="12.5" r="7.8"/><path class="sweep" d="M12 12.5V7.6"/><path d="M12 12.5l3.2 2"/><path d="M9.6 2.8h4.8M19.2 5.4l1.4 1.4" opacity=".6"/>`,
    brain: `<path d="M12 5.2a3.2 3.2 0 0 0-6 1 3.2 3.2 0 0 0-1.6 5.6 3.2 3.2 0 0 0 2 5.4A3 3 0 0 0 12 18.8zM12 5.2a3.2 3.2 0 0 1 6 1 3.2 3.2 0 0 1 1.6 5.6 3.2 3.2 0 0 1-2 5.4A3 3 0 0 1 12 18.8z"/><circle class="blink" cx="9" cy="10" r="1" fill="currentColor"/><circle cx="15" cy="13.5" r="1" fill="currentColor"/><path d="M9 10l3 1.8 3 1.7" opacity=".6"/>`,
    rooms: `<rect x="3.5" y="4" width="7" height="7" rx="1.4"/><rect x="13.5" y="4" width="7" height="7" rx="1.4"/><rect x="3.5" y="14" width="7" height="6" rx="1.4"/><rect class="blink" x="13.5" y="14" width="7" height="6" rx="1.4" fill="currentColor" fill-opacity=".3"/>`,
    eye: `<path d="M2.5 12S6 5.8 12 5.8 21.5 12 21.5 12 18 18.2 12 18.2 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>`,
    eyeOff: `<path d="M2.5 12S6 5.8 12 5.8 21.5 12 21.5 12 18 18.2 12 18.2 2.5 12 2.5 12z" opacity=".5"/><path d="M4 4l16 16"/>`,
    // ── HUD de la partida ──
    crown: `<path d="M3.5 8.5 8 12l4-6.5 4 6.5 4.5-3.5-1.8 9.5H5.3z" fill="currentColor" fill-opacity=".22"/><path d="M5.5 20.5h13" opacity=".7"/>`,
    chat: `<path d="M4.5 5.5h15a1.5 1.5 0 0 1 1.5 1.5v8.5a1.5 1.5 0 0 1-1.5 1.5H10l-4.5 3.5V17h-1A1.5 1.5 0 0 1 3 15.5V7a1.5 1.5 0 0 1 1.5-1.5z"/><path class="blink" d="M8 11.2h.01M12 11.2h.01M16 11.2h.01" stroke-width="2.4"/>`,
    dice: `<rect x="3.5" y="3.5" width="17" height="17" rx="3.5"/><g fill="currentColor" stroke="none"><circle cx="8.2" cy="8.2" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="15.8" cy="15.8" r="1.5"/></g>`,
    spark: `<path d="M12 3.5 13.9 10l6.6 2-6.6 2L12 20.5 10.1 14l-6.6-2 6.6-2z" fill="currentColor" fill-opacity=".25"/>`,
    flag: `<path d="M5.5 21V4"/><path d="M5.5 4.5h11l-2.4 3.7 2.4 3.8h-11" fill="currentColor" fill-opacity=".25"/>`,
    target: `<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4.2"/><circle cx="12" cy="12" r="1.2" fill="currentColor"/>`,
    lock: `<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5M12 14.5v2.2"/>`,
    shield: `<path d="M12 3 19.5 6v5.5c0 4.6-3.2 8.2-7.5 9.5-4.3-1.3-7.5-4.9-7.5-9.5V6z" fill="currentColor" fill-opacity=".18"/><path d="m8.6 12 2.4 2.4 4.5-4.6"/>`,
    warn: `<path d="M12 3.8 21.2 19.5H2.8z" fill="currentColor" fill-opacity=".18"/><path d="M12 9.5v4.6M12 16.8h.01"/>`,
    close: `<path d="M6 6l12 12M18 6 6 18"/>`,
    chevron: `<path d="m6.5 9.5 5.5 5.5 5.5-5.5"/>`,
    speaker: `<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" fill="currentColor" fill-opacity=".2"/><path class="blink" d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>`,
    speakerOff: `<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" fill="currentColor" fill-opacity=".2"/><path d="m15.5 9.5 5 5M20.5 9.5l-5 5"/>`,
  },

  svg(name) {
    return `<svg class="ico ico-${name}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"
      stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${this.P[name] || ""}</svg>`;
  },

  /** Nave del título: casco metálico, cabina, alas y dos propulsores con llama de plasma. */
  n: 0,
  ship() {
    const k = `sh${++this.n}`;
    return `<svg class="hero-ship" viewBox="0 0 120 170" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="${k}h" x1="0" x2="1"><stop offset="0" stop-color="#5b6787"/><stop offset=".35" stop-color="#eef2ff"/>
          <stop offset=".55" stop-color="#b4bfdc"/><stop offset="1" stop-color="#3b4563"/></linearGradient>
        <linearGradient id="${k}w" x1="0" x2="1"><stop offset="0" stop-color="#2b2f6e"/><stop offset=".5" stop-color="#6d5ce8"/>
          <stop offset="1" stop-color="#2b2f6e"/></linearGradient>
        <radialGradient id="${k}c" cx=".38" cy=".3" r=".8"><stop offset="0" stop-color="#e0fbff"/><stop offset=".35" stop-color="#38bdf8"/>
          <stop offset="1" stop-color="#0c1a4a"/></radialGradient>
        <linearGradient id="${k}f" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff"/><stop offset=".25" stop-color="#7dd3fc"/>
          <stop offset=".6" stop-color="#8b5cf6" stop-opacity=".75"/><stop offset="1" stop-color="#8b5cf6" stop-opacity="0"/></linearGradient>
      </defs>
      <g class="flames">
        <path class="flame f1" d="M44 118q6 30 6 44q6-14 6-44z" fill="url(#${k}f)"/>
        <path class="flame f2" d="M64 118q6 30 6 44q6-14 6-44z" fill="url(#${k}f)"/>
        <path class="flame core" d="M47 118q3 16 3 22q3-6 3-22zM67 118q3 16 3 22q3-6 3-22z" fill="#fff"/>
      </g>
      <path d="M38 70 10 104l2 12 30-12zM82 70l28 34-2 12-30-12z" fill="url(#${k}w)" stroke="#a5b4fc" stroke-width=".8"/>
      <path d="M14 108l26-10M106 108 80 98" stroke="#22d3ee" stroke-width="1.2" opacity=".8"/>
      <rect x="40" y="104" width="16" height="16" rx="3" fill="#2a3150" stroke="#8b96bd"/>
      <rect x="64" y="104" width="16" height="16" rx="3" fill="#2a3150" stroke="#8b96bd"/>
      <path d="M60 6c14 14 22 40 22 70v34q0 6-6 8H44q-6-2-6-8V76c0-30 8-56 22-70z" fill="url(#${k}h)" stroke="#e5e9ff" stroke-width=".8"/>
      <path d="M60 6c6 8 10 18 12 28H48c2-10 6-20 12-28z" fill="#c7364f" opacity=".9"/>
      <ellipse cx="60" cy="52" rx="10" ry="14" fill="url(#${k}c)" stroke="#e0f2fe" stroke-width="1.2"/>
      <path d="M46 84h28M46 92h28" stroke="#4b587c" stroke-width="1.2"/>
      <circle class="nav-l" cx="12" cy="113" r="2.4" fill="#f43f5e"/><circle class="nav-r" cx="108" cy="113" r="2.4" fill="#22c55e"/>
    </svg>`;
  },

  apply(root = document) {
    root.querySelectorAll("[data-icon]").forEach(el => {
      if (el.dataset.done) return;
      el.innerHTML = el.dataset.icon === "ship" ? this.ship() : this.svg(el.dataset.icon);
      el.dataset.done = "1";
    });
  },
};

/** Tarjetas holográficas: el borde se ilumina donde está el cursor (variables --mx/--my). */
function trackGlow(e) {
  const card = e.target.closest(".mod, .hud-btn");
  if (!card) return;
  const r = card.getBoundingClientRect();
  card.style.setProperty("--mx", `${e.clientX - r.left}px`);
  card.style.setProperty("--my", `${e.clientY - r.top}px`);
}

document.addEventListener("DOMContentLoaded", () => {
  Icons.apply();
  document.getElementById("shell").addEventListener("pointermove", trackGlow, {passive: true});
});
