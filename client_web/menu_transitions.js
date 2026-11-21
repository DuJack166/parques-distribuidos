// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/menu_transitions.js – Parqués Cósmico: entradas de los formularios de cuenta.
//  · «Registrarse» → nacimiento estelar: onda violeta-cian desde el botón y polvo estelar
//    que converge al centro, donde el formulario se despliega como holograma.
//  · «Iniciar Sesión» → salto hiperespacial: las estrellas se estiran, el agujero negro
//    lanza un pulso y un láser revela el panel de arriba abajo.
// La navegación es inmediata (nav.js); esto solo corre en paralelo, ≈350–550 ms.
"use strict";

/** Efectos de una sola vez que MenuFX dibuja sobre su canvas (sin repintar nada más). */
const Burst = {
  list: [],

  nova(x, y, W, H) {
    const cx = W / 2, cy = H / 2, parts = [];
    for (let i = 0; i < 80; i++) {
      const a = Math.random() * Math.PI * 2, d = Math.hypot(W, H) * (0.3 + Math.random() * 0.35);
      parts.push({x: cx + Math.cos(a) * d, y: cy + Math.sin(a) * d * 0.7, cyan: Math.random() < 0.5, r: 0.8 + Math.random() * 1.6});
    }
    this.list.push({kind: "nova", t0: performance.now(), ms: 520, x, y, cx, cy, max: Math.hypot(W, H) * 0.75, parts});
  },

  /** Pulso del agujero negro: lee su centro en cada cuadro (se recoloca al cambiar de pantalla). */
  pulse() { this.list.push({kind: "pulse", t0: performance.now(), ms: 540}); },

  draw(fx) {
    if (!this.list.length) return;
    const {c} = fx, now = performance.now();
    c.globalCompositeOperation = "lighter"; c.lineCap = "round";
    this.list = this.list.filter(b => {
      const k = (now - b.t0) / b.ms;
      if (k >= 1) return false;
      const out = 1 - (1 - k) ** 3, fade = 1 - k;
      if (b.kind === "nova") {
        const r = 8 + out * b.max;
        c.lineWidth = 3 + 26 * fade; c.strokeStyle = `rgba(139,92,246,${0.45 * fade})`;
        c.beginPath(); c.arc(b.x, b.y, r, 0, Math.PI * 2); c.stroke();
        c.lineWidth = 1.5 + 4 * fade; c.strokeStyle = `rgba(103,232,249,${0.9 * fade})`;
        c.beginPath(); c.arc(b.x, b.y, r * 0.96, 0, Math.PI * 2); c.stroke();
        const pull = k < .5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2, glow = Math.sin(Math.PI * Math.min(1, k * 1.1));
        for (const p of b.parts) {
          const x = p.x + (b.cx - p.x) * pull, y = p.y + (b.cy - p.y) * pull;
          c.strokeStyle = p.cyan ? `rgba(165,243,252,${glow})` : `rgba(196,181,253,${glow})`;
          c.lineWidth = p.r;
          c.beginPath(); c.moveTo(x, y); c.lineTo(x + (b.cx - p.x) * 0.04, y + (b.cy - p.y) * 0.04); c.stroke();
        }
      } else {
        Object.assign(b, {x: Hole.cx, y: Hole.cy, R: Hole.R});
        for (const [lag, col] of [[0, "103,232,249"], [0.12, "196,181,253"]]) {
          const q = Math.max(0, out - lag);
          c.lineWidth = 2 + 10 * fade; c.strokeStyle = `rgba(${col},${0.85 * fade})`;
          c.beginPath(); c.ellipse(b.x, b.y, b.R * (1.1 + q * 5), b.R * (1.1 + q * 5) * 0.9, 0, 0, Math.PI * 2); c.stroke();
        }
        c.lineWidth = 5 * fade; c.strokeStyle = `rgba(255,240,210,${fade})`;
        c.beginPath(); c.arc(b.x, b.y, b.R * 1.08, 0, Math.PI * 2); c.stroke();
      }
      return true;
    });
    c.globalCompositeOperation = "source-over";
  },
};

const Trans = {
  reduced: matchMedia("(prefers-reduced-motion: reduce)").matches,
  CLASSES: ["enter-nova", "enter-scan", "enter-fade"],

  /** Reinicia la animación CSS de entrada del panel. */
  enter(panel, cls) {
    panel.classList.remove(...this.CLASSES);
    void panel.offsetWidth;
    panel.classList.add(cls);
    panel.addEventListener("animationend", e => { if (e.target === panel) panel.classList.remove(cls); }, {once: true});
  },

  play(kind, x, y) {
    const panel = document.querySelector(`#view-${kind} .panel`);
    if (!panel) return;
    if (this.reduced) return this.enter(panel, "enter-fade");
    if (kind === "register") {
      Burst.nova(x, y, innerWidth, innerHeight);
      this.enter(panel, "enter-nova");
    } else {
      Cosmos.warp(460);
      Burst.pulse();
      this.enter(panel, "enter-scan");
    }
  },
};

// Se registra después del de nav.js: cuando corre, la pantalla ya cambió.
document.addEventListener("click", e => {
  const b = e.target.closest('[data-go="register"], [data-go="login"]');
  if (!b || Nav.current !== b.dataset.go) return;
  const r = b.getBoundingClientRect();
  Trans.play(b.dataset.go, r.left + r.width / 2, r.top + r.height / 2);
});
