// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/menu_transitions.js – Parqués Cósmico: entrada de los formularios de cuenta
// («Registrarse» e «Iniciar Sesión»).  Sutil y profesional: el botón marca el clic con un
// realce fino (button_fx.js) y el panel aparece con opacidad, escala .98→1 y 6 px de subida
// en ≈280 ms.  La navegación es inmediata (nav.js); esto solo corre en paralelo.
"use strict";

/** Capa de efectos de una sola vez que MenuFX dibuja sobre su canvas (hoy sin efectos de cuenta). */
const Burst = { list: [], draw() {} };

const Trans = {
  reduced: matchMedia("(prefers-reduced-motion: reduce)").matches,
  from: null,

  /** «Reducir movimiento»: solo un fundido corto. */
  enter(panel, cls) {
    panel.classList.remove(cls);
    void panel.offsetWidth;
    panel.classList.add(cls);
    panel.addEventListener("animationend", e => { if (e.target === panel) panel.classList.remove(cls); }, {once: true});
  },

  play(kind) {
    const panel = document.querySelector(`#view-${kind} .panel`);
    if (!panel) return;
    if (this.reduced) return this.enter(panel, "enter-fade");
    BtnFX.reveal(panel);
  },
};

// Fase de captura (antes de nav.js): el botón aún se ve, así el realce nace sobre él.
document.addEventListener("click", e => {
  const b = e.target.closest('[data-go="register"], [data-go="login"]');
  if (b) BtnFX.burst(b);
  Trans.from = b ? b.dataset.go : null;
}, true);
// Fase de burbuja (después de nav.js): la pantalla ya cambió y el panel existe.
document.addEventListener("click", () => {
  if (Trans.from && Nav.current === Trans.from) Trans.play(Trans.from);
  Trans.from = null;
});
