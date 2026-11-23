// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/nav.js – Navegación entre pantallas (portada, cuenta, menús, salas, instrucciones).
// Cualquier elemento con `data-go="vista"` cambia de pantalla; las vistas privadas
// exigen sesión iniciada (el servidor valida de nuevo cada acción).
"use strict";

const Nav = {
  current: "loading",
  OPEN: ["loading", "landing", "register", "login"],   // vistas sin sesión
  enter: {},   // ganchos al entrar a una vista: Nav.enter.public = () => …

  go(view) {
    if (!Nav.OPEN.includes(view) && !S.authed) view = "landing";
    if (S.room && view !== "room") view = "room";        // dentro de una sala: solo su pre-sala
    document.querySelectorAll("#shell .view").forEach(v => { v.hidden = v.id !== `view-${view}`; });
    $("topbar").hidden = Nav.OPEN.includes(view);
    $("btn-mute-landing").hidden = !["landing", "register", "login"].includes(view);   // solo música, sin sesión
    Nav.current = view;
    if (typeof MenuFX !== "undefined" && MenuFX.cv) MenuFX.view(view);   // fondo animado de portada y menús
    $("shell").scrollTop = 0;
    if (Nav.enter[view]) Nav.enter[view]();
  },

  /** Aviso modal (p. ej. sala bloqueada por partida en curso). */
  notice(title, text) {
    $("notice-title").textContent = title;
    $("notice-text").textContent = text;
    $("notice-modal").hidden = false;
  },
};

document.addEventListener("click", e => {
  const b = e.target.closest("[data-go]");
  if (b) Nav.go(b.dataset.go);
});
