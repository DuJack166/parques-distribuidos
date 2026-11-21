// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/dice3d.js – Parqués Cósmico: los dos dados de la partida como cubos CSS 3D
// (preserve-3d) flotando en gravedad cero.  Al pulsar «Lanzar» giran rápido; cuando llega
// el resultado del SERVIDOR (UI.dice → Dice3D.show) aterrizan con la cara exacta de ese
// valor al frente.  Solo se anima `transform` y `opacity` (compositor).
"use strict";

const Dice3D = {
  // Orientación del cubo [rotateX, rotateY] que deja al frente la cara con ese valor.
  ORIENT: {1: [0, 0], 2: [0, -90], 3: [-90, 0], 4: [90, 0], 5: [0, 90], 6: [0, 180]},
  // Caras: valor y transformación que la coloca en el cubo.
  FACES: [[1, "rotateY(0deg)"], [6, "rotateY(180deg)"], [2, "rotateY(90deg)"],
    [5, "rotateY(-90deg)"], [3, "rotateX(90deg)"], [4, "rotateX(-90deg)"]],
  PIPS: {1: [4], 2: [0, 8], 3: [0, 4, 8], 4: [0, 2, 6, 8], 5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8]},
  rot: [[0, 0], [0, 0]],
  reduced: matchMedia("(prefers-reduced-motion: reduce)").matches,

  build() {
    ["die1", "die2"].forEach((id, k) => {
      const faces = this.FACES.map(([v, tf]) =>
        `<div class="face f${v}" style="transform:${tf} translateZ(calc(var(--d) / 2))">${
          Array.from({length: 9}, (_, i) => `<i class="${this.PIPS[v].includes(i) ? "on" : ""}"></i>`).join("")}</div>`).join("");
      const el = document.getElementById(id);
      el.innerHTML = `<div class="tilt"><div class="cube">${faces}</div></div><span class="burst"></span>`;
      el.style.setProperty("--float-delay", `${-k * 2.3}s`);
      this.set(k, this.rot[k], 0);
    });
  },

  cube(k) { return document.querySelector(`#die${k + 1} .cube`); },

  set(k, [rx, ry], ms, easing = "cubic-bezier(.15,.9,.25,1)") {
    this.rot[k] = [rx, ry];
    const c = this.cube(k);
    if (!c) return;
    c.style.transition = ms && !this.reduced ? `transform ${ms}ms ${easing}` : "none";
    c.style.transform = `rotateX(${rx}deg) rotateY(${ry}deg)`;
  },

  /** Primer número ≥ `from` congruente con `base` (mod 360). */
  ahead(from, base) { return base + 360 * Math.ceil((from - base) / 360); },

  /** Giro rápido mientras el servidor responde (la transición se re-dirige al llegar el valor). */
  tumble() {
    if (this.reduced) return;
    [0, 1].forEach(k => {
      const [rx, ry] = this.rot[k];
      this.set(k, [rx + 900 + k * 180, ry + 720 - k * 90], 1800, "linear");
      document.getElementById(`die${k + 1}`).classList.add("rolling");
    });
  },

  /** Muestra el resultado real del servidor; con `animate` aterriza girando. */
  show(values, animate = true) {
    [0, 1].forEach(k => {
      const v = values[k], el = document.getElementById(`die${k + 1}`);
      el.classList.remove("rolling");
      if (!this.ORIENT[v]) { el.dataset.value = ""; el.classList.add("idle"); return; }
      el.classList.remove("idle");
      el.dataset.value = v;
      const [bx, by] = this.ORIENT[v], [rx, ry] = this.rot[k];
      if (!animate || this.reduced) return this.set(k, [this.ahead(rx, bx), this.ahead(ry, by)], 0);
      // Al menos dos vueltas más desde donde va el cubo, frenando sobre la cara del servidor.
      this.set(k, [this.ahead(rx + 720 + k * 90, bx), this.ahead(ry + 540 + k * 180, by)], 950 + k * 120);
      el.classList.remove("landed"); void el.offsetWidth; el.classList.add("landed");
    });
  },
};

// El botón y la tecla Espacio llaman a App.roll: si de verdad se envió la tirada, giran.
{
  const roll = App.roll;
  App.roll = () => {
    const before = S.rollInFlight;
    roll();
    if (!before && S.rollInFlight) Dice3D.tumble();
  };
}
document.addEventListener("DOMContentLoaded", () => Dice3D.build());
