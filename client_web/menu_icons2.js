// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/menu_icons2.js – Parqués Cósmico: segunda tanda de iconos SVG espaciales hechos a
// medida (portada, Instrucciones, Opciones y modos de movimiento).  Misma rejilla 24×24 y
// trazo que menu_icons.js; se suman a Icons.P antes de que Icons.apply() pinte la página.
"use strict";

Object.assign(Icons.P, {
  // Modos de movimiento
  tap: `<circle class="pulse" cx="10" cy="7.5" r="3.6" opacity=".55"/><path d="M10 7.5v8.2l-1.6-1.5a1.6 1.6 0 0 0-2.3 2.2L9.6 20h7.2l1.4-5.4a1.8 1.8 0 0 0-1.3-2.2l-4.4-1.1V7.5a1.25 1.25 0 0 0-2.5 0z"/>`,
  drag: `<circle cx="6.5" cy="17.5" r="3"/><path d="M9.2 15.2 16.5 8" stroke-dasharray="2 2.2"/><path class="nudge" d="M13.2 6.8h4.2V11"/><circle cx="18.5" cy="6.5" r="1.4" fill="currentColor" stroke="none" opacity=".7"/>`,
  // Instrucciones / portada
  ringPlanet: `<circle cx="12" cy="12" r="5.6"/><path d="M3.2 15.4c-1-1.8 3-4.6 8.8-6.3s10.7-1.8 11.7 0-1.6 3.4-5.4 5" opacity=".75"/><path d="M8.6 9.6a4 4 0 0 1 2.6-1.6" opacity=".5"/>`,
  escape: `<path d="M12 2.8c3 2.6 4.4 6.4 4.4 10.4v3.3H7.6v-3.3c0-4 1.4-7.8 4.4-10.4z"/><circle cx="12" cy="10" r="1.8"/><path d="M7.6 13.5 4.8 16.8v2.4l2.8-1.4M16.4 13.5l2.8 3.3v2.4l-2.8-1.4"/><path class="blink" d="M10 18.8 12 21.6l2-2.8" opacity=".8"/>`,
  capsule: `<rect x="6.5" y="3.5" width="11" height="17" rx="5.5"/><path d="M6.5 9h11M6.5 15h11" opacity=".55"/><circle class="pulse" cx="12" cy="12" r="1.8" fill="currentColor" stroke="none"/>`,
  orbit: `<circle cx="12" cy="12" r="2.6"/><ellipse cx="12" cy="12" rx="9" ry="4.2" opacity=".7"/><g class="spin"><circle cx="20.6" cy="10.6" r="1.4" fill="currentColor" stroke="none"/></g>`,
  shieldStar: `<path d="M12 3 19.5 6v5.5c0 4.6-3.2 8.2-7.5 9.5-4.3-1.3-7.5-4.9-7.5-9.5V6z"/><path d="m12 8.2 1.2 2.5 2.7.4-2 1.9.5 2.7-2.4-1.3-2.4 1.3.5-2.7-2-1.9 2.7-.4z" fill="currentColor" stroke="none" opacity=".85"/>`,
  launch: `<path d="M4.5 19.5h15" opacity=".55"/><path d="M12 3.6 16 8h-2.4v5.4h-3.2V8H8z"/><path class="pulse" d="M10.4 15.6h3.2M10.9 17.6h2.2" opacity=".8"/>`,
  meteor: `<rect x="12.4" y="3.6" width="8" height="8" rx="2" transform="rotate(12 16.4 7.6)"/><circle cx="16.4" cy="7.6" r="1" fill="currentColor" stroke="none"/><path d="M11 12.6 3.6 20M13.4 14 8.4 19M9.4 10.4 5 14.8" opacity=".6"/>`,
  blackhole: `<circle cx="12" cy="12" r="3.2" fill="currentColor" stroke="none" opacity=".9"/><ellipse class="spin" cx="12" cy="12" rx="9.4" ry="3.6" opacity=".75"/><path d="M5.4 7.4a8.4 8.4 0 0 1 13.2 0M5.4 16.6a8.4 8.4 0 0 0 13.2 0" opacity=".45"/>`,
  aiCore: `<rect x="6.5" y="6.5" width="11" height="11" rx="2.4"/><path d="M9.5 3.5v3M14.5 3.5v3M9.5 17.5v3M14.5 17.5v3M3.5 9.5h3M3.5 14.5h3M17.5 9.5h3M17.5 14.5h3"/><circle class="pulse" cx="12" cy="12" r="2.2" fill="currentColor" stroke="none"/>`,
  capture: `<circle cx="9" cy="12" r="4.4"/><path class="nudge" d="M14.6 12h6M17.8 8.8l3 3.2-3 3.2"/><path d="M6.8 9.8l4.4 4.4M11.2 9.8l-4.4 4.4" opacity=".6"/>`,
  timer: `<circle cx="12" cy="13" r="7.6"/><path d="M12 13V8.8M9.6 2.8h4.8M18.6 6.4l1.4-1.4"/><path class="pulse" d="M12 13l3 2" opacity=".8"/>`,
  copy: `<rect x="8.5" y="8.5" width="11" height="12" rx="2"/><path d="M15.5 8.5V5.5a2 2 0 0 0-2-2h-7a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h2"/>`,
  check: `<path d="M5 12.5 10 17.5 19.5 7"/>`,
  pair: `<rect x="2.8" y="7" width="8.4" height="8.4" rx="1.8"/><rect x="12.8" y="7" width="8.4" height="8.4" rx="1.8"/><circle cx="7" cy="11.2" r="1.1" fill="currentColor" stroke="none"/><circle cx="17" cy="11.2" r="1.1" fill="currentColor" stroke="none"/>`,
});
