// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/ui.js – Lobby, dashboard (turno/semáforo, dados, reloj, IA) y modales.
"use strict";

const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, ch => (
  {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[ch]));
const dot = c => `<span class="dot" style="background:${COLORS[c] || "#888"}"></span>`;
const BOT_LEVEL = {normal: "Normal", hard: "Difícil"};
const PIPS = {1: [4], 2: [0, 8], 3: [0, 4, 8], 4: [0, 2, 6, 8], 5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8]};

const UI = {
  /** Botón apagado SIN el atributo `disabled`: en Safari y Firefox un botón
   *  que se deshabilita al pulsarlo y se rehabilita con el cursor encima no
   *  recibe el siguiente clic hasta mover el ratón.  Cada acción valida su
   *  propia condición (App.roll, Bots.add…). */
  setOff(el, off) { el.classList.toggle("off", !!off); el.setAttribute("aria-disabled", String(!!off)); },

  // ── Pantallas ────────────────────────────────────────────────────
  screen(name) {
    $("lobby-overlay").hidden = name === "game";
    $("game").hidden = name !== "game";
  },
  lobbyStep(step) {
    for (const s of ["login-step", "sala-step", "blocked-step"]) $(s).hidden = s !== step;
  },
  renderLobby(st) {
    // Pre-sala en vivo: el servidor difunde LOBBY_STATE a todas las pestañas
    const owner = {};
    (st.players || []).forEach(p => { owner[p.color] = p.username; });
    document.querySelectorAll(".cbtn").forEach(b => {
      const c = b.dataset.color, taken = c in owner;
      b.disabled = taken && !(S.registered && c === S.myColor);
      b.classList.toggle("taken", taken);
      b.querySelector(".taken-by").textContent = taken ? `Ocupado por: ${owner[c]}` : "";
      b.title = taken ? `${COLOR_ES[c]} – Ocupado por: ${owner[c]}` : `${COLOR_ES[c]} – Libre`;
      if (b.disabled && b.classList.contains("sel")) { b.classList.remove("sel"); S.selColor = ""; }
    });
    const list = (st.players || []).map(p => `<li>${dot(p.color)}<b>${esc(p.username)}</b>
      ${p.bot ? `<span class="botchip">🤖 ${BOT_LEVEL[p.bot] || p.bot}</span>` : ""}
      <span class="muted">${COLOR_ES[p.color]}</span>${S.registered && p.username === S.myUser ? '<span class="you">tú</span>' : ""}
      ${p.bot ? `<button class="ghost small bot-x" data-bot-remove="${p.color}" title="Quitar Bot">✕</button>` : ""}</li>`);
    // Siempre 4 filas (ocupadas o libres): los botones no se mueven al entrar alguien
    const rows = list.concat(Array(Math.max(0, 4 - list.length)).fill('<li class="empty">Puesto libre</li>')).join("");
    $("player-list").innerHTML = rows;
    $("presala-list").innerHTML = rows;
    $("blocked-list").innerHTML = list.join("");
    $("presala-count").textContent = `(${st.count || 0}/4)`;
    $("lobby-live").innerHTML = (st.players || []).map(p => dot(p.color)).join("") +
      `<span>${st.count || 0}/4 en la sala</span>`;
    $("sala-count").textContent = `${st.count || 0}/4`;
    UI.setOff($("btn-start"), (st.count || 0) < 2);
    $("sala-hint").textContent = (st.count || 0) < 2
      ? "Se necesitan mínimo 2 jugadores para iniciar (puedes añadir Bots)" : "¡Listos! Cualquier jugador puede iniciar";
    if (typeof Bots !== "undefined") Bots.render(st);
    UI.validateLogin();
  },
  validateLogin() {
    UI.setOff($("btn-connect"), !($("username").value.trim() && S.selColor && S.wsReady &&
      (typeof Account === "undefined" || Account.pinOk())));
  },

  // ── Dashboard ────────────────────────────────────────────────────
  turn() {
    const c = S.currentTurn, mine = S.isMyTurn();
    const who = S.players.find(p => p.color === c);
    $("turn-name").innerHTML = c ? `${dot(c)} ${esc(who ? who.username : COLOR_ES[c])}` : "Preparando…";
    $("card-turn").style.setProperty("--turn", COLORS[c] || "#475569");
    const lock = $("turn-lock");
    lock.className = "lock " + (mine ? "open" : "closed");
    const whoName = who ? who.username : (COLOR_ES[c] || "?");
    lock.textContent = S.initialPhase
      ? (mine ? `🎲 Tiro inicial (ronda ${S.initialRound}): ¡lanza para decidir quién empieza!`
              : `🔒 Esperando a que ${whoName} lance el dado inicial (ronda ${S.initialRound})`)
      : !S.playing ? "⏳ Sincronizando relojes (Berkeley)…"
      : mine ? "🟢 Semáforo verde: ¡es tu turno!" : `🔒 Bloqueado por semáforo — turno de ${whoName}`;
    UI.rollBtn();
    $("jail-attempts").textContent = mine && S.jailAttempts !== null && !S.remaining.length
      ? `Intentos para sacar pares: ${S.jailAttempts}/3` : "";
    UI.players();
  },
  rollBtn() {   // también cada 250 ms: el botón nunca queda desfasado del estado
    if (S.rollInFlight && Date.now() - S.rollAt > 4000) S.rollInFlight = false;  // respuesta perdida
    UI.setOff($("btn-roll"), !S.canRoll());
  },
  dice(d, owner, animate = true) {
    [$("die1"), $("die2")].forEach((el, k) => {
      el.innerHTML = Array.from({length: 9}, (_, i) =>
        `<i class="${(PIPS[d[k]] || []).includes(i) ? "on" : ""}"></i>`).join("");
      if (animate) { el.classList.remove("roll"); void el.offsetWidth; el.classList.add("roll"); }
    });
    $("dice-owner").innerHTML = owner ? `${dot(owner)} ${COLOR_ES[owner]}` : "";
    $("dice-remaining").textContent = S.remaining.length && owner === S.myColor
      ? `Por mover: ${S.remaining.join(" y ")}` + (S.remaining.length === 2 ? ` (o ${S.remaining[0] + S.remaining[1]})` : "")
      : "";
  },
  turnTimer() {   // cuenta regresiva del turno (el servidor aplica el límite)
    const el = $("turn-timer"), left = Math.max(0, Math.ceil((S.turnDeadline - Date.now()) / 1000));
    const on = (S.playing || S.initialPhase) && S.turnDeadline;   // sin `hidden`: no mueve el panel
    el.textContent = on ? `⏱ ${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}` : "\u00a0";
    el.classList.toggle("urgent", !!on && left <= 15);
  },
  recommendation(rec) { Rec.render(rec); },   // tarjeta en recommend.js
  crownBanner(on) { $("crown-banner").hidden = !on; },
  clock() {
    if (S.clockSource === null) return;
    const now = new Date(Date.now() + S.clockOffset * 1000);
    $("clock-time").textContent = now.toLocaleTimeString("es-CO", {hour12: false});
    $("clock-offset").textContent = `${S.clockOffset >= 0 ? "+" : ""}${(S.clockOffset * 1000).toFixed(1)} ms`;
    $("clock-source").textContent = S.clockSource;
  },
  players() {
    const order = S.order.length ? S.order : S.players.map(p => p.color);
    $("game-players").innerHTML = order.map(c => {
      const p = S.players.find(x => x.color === c); if (!p) return "";
      const pos = S.positions[c] || [], goal = pos.filter(v => v === GOAL).length;
      const out = pos.filter(v => v !== JAIL && v !== GOAL).length;
      return `<li class="${c === S.currentTurn ? "active" : ""}">${dot(c)}<b>${esc(p.username)}</b>
        ${p.bot ? `<span class="botchip">🤖 ${BOT_LEVEL[p.bot] || ""}</span>` : ""}
        ${p.username === S.myUser ? '<span class="you">tú</span>' : ""}
        <span class="chips">🏁${goal} · 🎯${out} · 🔒${pos.length - goal - out}</span></li>`;
    }).join("");
  },
  log(text, color) {
    const li = document.createElement("li");
    li.innerHTML = (color ? dot(color) : "") + esc(text);
    const ul = $("event-log"); ul.prepend(li);
    while (ul.children.length > 40) ul.lastChild.remove();
  },
  toast(text, kind = "info") {
    const t = $("toast"); t.textContent = text; t.className = `show ${kind}`;
    clearTimeout(UI._tt); UI._tt = setTimeout(() => { t.className = ""; }, 3200);
  },

  // ── Modales (estadísticas en stats.js) ──────────────────────────
  gameOver(p) {
    $("over-modal").hidden = false;
    $("over-title").innerHTML = p.winner ? `${dot(p.color)} ¡${esc(p.winner)} gana!` : "Partida terminada";
    $("over-text").textContent = p.reason === "abandono"
      ? "Los demás jugadores abandonaron la partida." : "Coronó sus 4 fichas en la Meta.";
    $("over-lines").innerHTML = (p.bot_lines || []).map(l =>
      `<li>${dot(l.color)}<b>${esc(l.username)}:</b> ${esc(l.text)}</li>`).join("");
  },
};
