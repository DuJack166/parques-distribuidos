// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/content.js – Textos largos y modales que se insertan en index.html al cargar:
// presentación para jugadores nuevos (portada), «Instrucciones» (todas las reglas, por pestañas,
// desde rules_data.js) y los modales.
"use strict";

const Content = {
  about: `
    <div class="about-head"><span class="about-kicker">Bienvenida a bordo</span>
      <h2>Escapa antes de que la nave estalle</h2>
      <p>Un juego de mesa clásico en el espacio: lanza los dados, avanza tus fichas y llega primero al centro.</p></div>
    <div class="intro-grid">
      <article class="intro-card"><span class="intro-ico" data-icon="ringPlanet"></span>
        <h4>¿Qué es el Parqués?</h4>
        <p>Es el juego de mesa más querido de Colombia: de 2 a 4 jugadores, cada uno con <b>4 fichas</b> de su color,
          compiten con dos dados por dar la vuelta al tablero y llegar a la meta. Hay suerte, pero también estrategia:
          cuándo avanzar, cuándo protegerte y cuándo atacar.</p></article>
      <article class="intro-card"><span class="intro-ico" data-icon="escape"></span>
        <h4>Tu misión cósmica</h4>
        <p>El tablero es la cubierta de una <b>nave nodriza</b> que se va rompiendo a medida que la partida avanza.
          En el centro espera la <b>nave de escape</b>: gana quien suba primero sus 4 fichas a bordo antes de que
          la nodriza colapse.</p></article>
      <article class="intro-card"><span class="intro-ico" data-icon="meteor"></span>
        <h4>Cómo se juega, en 30 segundos</h4>
        <ol class="intro-steps">
          <li><b>Saca pares</b> para liberar tus fichas de la cárcel.</li>
          <li><b>Avanza</b> con cada dado por separado o con la suma.</li>
          <li>Refúgiate en las casillas <b>SEGURO</b> y <b>SALIDA</b>: ahí nadie te captura.</li>
          <li><b>Captura</b> cayendo sobre un rival: vuelve a su cárcel.</li>
          <li>Entra por tu pasillo de color y llega <b>exacto</b> a la nave del centro.</li>
        </ol></article>
    </div>
    <p class="intro-note"><span data-icon="book"></span>
      <span><b>Regístrate o inicia sesión</b> para consultar la guía completa en <b>Instrucciones</b>:
        turnos, pares, capturas, la llegada a la Meta y el Recomendador con IA.</span></p>`,

  instructions: `
    <p class="rules-intro">Todas las reglas que aplica el servidor en cada partida, por temas.</p>
    <nav class="rules-tabs" role="tablist" aria-label="Temas de las reglas">${RULES.map((g, i) => `
      <button class="rules-tab${i ? "" : " on"}" role="tab" type="button" id="rt-${g.id}" data-rules="${g.id}"
        aria-selected="${!i}" aria-controls="rp-${g.id}" tabindex="${i ? -1 : 0}">
        <span data-icon="${g.icon}"></span><span>${g.tab}</span></button>`).join("")}
    </nav>
    ${(() => { let n = 0; return RULES.map((g, i) => {
      const html = `<div class="rules-panel howto-grid" role="tabpanel" id="rp-${g.id}" aria-labelledby="rt-${g.id}"${i ? " hidden" : ""}>
        ${rulesCards(g.cards, n)}</div>`;
      n += g.cards.length; return html; }).join(""); })()}`,

  modals: `
  <div id="stats-modal" class="modal" hidden>
    <div class="modal-card holo">
      <header><h3><span data-icon="stats"></span>Estadísticas</h3><button class="ghost x" data-close="stats-modal" aria-label="Cerrar"><span data-icon="close"></span></button></header>
      <nav class="tabs">
        <button class="tab" data-q="top_winners">Ranking global</button>
        <button class="tab" data-q="match_history">Mi historial</button>
        <button class="tab" data-q="player_stats">Mis estadísticas</button>
        <button class="tab" data-q="player_probability">Probabilidad</button>
        <button class="tab" data-q="live_probabilities">P(ganar) en vivo</button>
      </nav>
      <form id="prob-search" class="prob-search" hidden>
        <input id="prob-user" list="users-dl" maxlength="20" placeholder="Busca un jugador registrado…" autocomplete="off">
        <datalist id="users-dl"></datalist>
        <button class="accent-btn" type="submit">Consultar</button>
      </form>
      <div id="stats-body"></div>
    </div>
  </div>

  <div id="over-modal" class="modal" hidden>
    <div class="modal-card center holo">
      <div class="lobby-icon" data-icon="crown"></div>
      <h3 id="over-title"></h3>
      <p id="over-text" class="muted"></p>
      <ul id="over-lines" class="over-lines"></ul>
      <button class="primary" data-close="over-modal">Volver al menú</button>
    </div>
  </div>

  <div id="notice-modal" class="modal" hidden>
    <div class="modal-card center holo">
      <div class="lobby-icon" data-icon="lock"></div>
      <h3 id="notice-title">Partida en curso</h3>
      <p id="notice-text" class="muted"></p>
      <button class="primary" data-close="notice-modal">Entendido</button>
    </div>
  </div>`,
};

document.getElementById("about").innerHTML = Content.about;
document.getElementById("instructions").innerHTML = Content.instructions;
document.getElementById("modals").innerHTML = Content.modals;

/** Pestañas de «Instrucciones» (patrón tablist: clic y flechas). */
function rulesTab(id, focus) {
  document.querySelectorAll(".rules-tab").forEach(t => {
    const on = t.dataset.rules === id;
    t.classList.toggle("on", on); t.setAttribute("aria-selected", String(on)); t.tabIndex = on ? 0 : -1;
    if (on && focus) t.focus();
  });
  document.querySelectorAll(".rules-panel").forEach(p => { p.hidden = p.id !== `rp-${id}`; });
}
document.getElementById("instructions").addEventListener("click", e => {
  const t = e.target.closest(".rules-tab");
  if (t) rulesTab(t.dataset.rules);
});
document.getElementById("instructions").addEventListener("keydown", e => {
  if (!e.target.closest(".rules-tab") || !["ArrowLeft", "ArrowRight"].includes(e.key)) return;
  const ids = RULES.map(g => g.id), cur = ids.indexOf(e.target.dataset.rules);
  rulesTab(ids[(cur + (e.key === "ArrowRight" ? 1 : ids.length - 1)) % ids.length], true);
});

/** Todas las tarjetas de Instrucciones miden lo mismo: el alto de la más larga (de todas las
 *  pestañas).  Se mide de forma síncrona (sin pintar en medio) al entrar y al redimensionar. */
function rulesFit() {
  const root = document.getElementById("instructions"), panels = [...root.querySelectorAll(".rules-panel")];
  if (document.getElementById("view-instructions").hidden) return;
  const was = panels.map(p => p.hidden);
  root.style.setProperty("--rule-h", "auto");
  panels.forEach(p => { p.hidden = false; });
  const h = Math.max(...[...root.querySelectorAll(".howto-card")].map(c => c.offsetHeight));
  panels.forEach((p, i) => { p.hidden = was[i]; });
  root.style.setProperty("--rule-h", `${h}px`);
}
Nav.enter.instructions = rulesFit;
{
  let t = 0;
  addEventListener("resize", () => { clearTimeout(t); t = setTimeout(rulesFit, 120); });
  if (document.fonts) document.fonts.ready.then(rulesFit);
}
