// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/howto.js – Parqués Cósmico: guía «Cómo jugar» dentro de Configuración.
// Las reglas salen de rules_data.js (las mismas que «Instrucciones» del menú), redactadas a
// partir de lo que aplica el servidor: no describe reglas que el motor no tenga.
// Va después de hud_markup.js y antes de que menu_icons.js pinte los iconos.
"use strict";

{
  let n = 0;
  document.getElementById("set-panel-howto").innerHTML = `
    <p class="howto-intro">Guía rápida de las reglas que aplica el servidor en cada partida.</p>
    <div class="howto-grid">${RULES.map(g => { const html = rulesCards(g.cards, n); n += g.cards.length; return html; }).join("")}</div>`;
}
