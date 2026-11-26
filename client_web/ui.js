// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/ui.js – Dashboard de la partida (turno/semáforo, dados, reloj, IA), avisos y fin de partida.
"use strict";

const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, ch => (
  {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[ch]));
const dot = c => `<span class="dot" style="background:${COLORS[c] || "#888"}"></span>`;
const BOT_LEVEL = {normal: "Normal", hard: "Difícil"};

const UI = {
  /** Botón apagado SIN el atributo `disabled`: en Safari y Firefox un botón
   *  que se deshabilita al pulsarlo y se rehabilita con el cursor encima no
   *  recibe el siguiente clic hasta mover el ratón.  Cada acción valida su
   *  propia condición (App.roll, Bots.add…). */
  setOff(el, off) { el.classList.toggle("off", !!off); el.setAttribute("aria-disabled", String(!!off)); },

  // ── Pantallas: "shell" (portada, menús, salas) o "game" (tablero) ──
  screen(name) {
    $("shell").hidden = name === "game";
    $("game").hidden = name !== "game";
  },

  // ── Dashboard ────────────────────────────────────────────────────
  turn() {
    const c = S.currentTurn, mine = S.isMyTurn();
    const who = S.players.find(p => p.color === c);
    $("turn-name").innerHTML = c ? `${dot(c)} <span>${esc(who ? who.username : COLOR_ES[c])}</span>` : "Preparando…";
    $("card-turn").style.setProperty("--turn", COLORS[c] || "#475569");
    const lock = $("turn-lock");
    lock.className = "lock " + (mine ? "open" : "closed");
    lock.style.setProperty("--turn", COLORS[c] || "#67e8f9");
    const whoName = who ? who.username : (COLOR_ES[c] || "?");
    // Aviso holográfico del turno (el semáforo del servidor sigue decidiendo quién juega).
    const [title, sub] = S.initialPhase
      ? (mine ? ["¡Es tu turno!", `Tiro inicial · ronda ${S.initialRound}: lanza para decidir quién empieza`]
              : [`Turno de ${whoName}`, `Tiro inicial · ronda ${S.initialRound}`])
      : !S.playing ? ["Preparando la partida", "Sincronizando relojes (Berkeley)…"]
      : mine ? ["¡Es tu turno!", "Semáforo verde: lanza los dados"] : [`Turno de ${whoName}`, "Bloqueado por semáforo"];
    lock.innerHTML = `${Icons.svg(mine ? "spark" : "lock")}<span><b>${esc(title)}</b><small>${esc(sub)}</small></span>`;
    UI.rollBtn();
    $("jail-attempts").textContent = mine && S.jailAttempts !== null && !S.remaining.length
      ? `Intentos para sacar pares: ${S.jailAttempts}/3` : "";
    UI.players();
  },
  rollBtn() {   // también cada 250 ms: el botón nunca queda desfasado del estado
    if (S.rollInFlight && Date.now() - S.rollAt > 4000) S.rollInFlight = false;  // respuesta perdida
    UI.setOff($("btn-roll"), !S.canRoll());
  },
  /** Último tramo (SPEC §3): con un solo dado se oculta el segundo cubo. */
  singleDie(on) { $("die2").hidden = on; },
  dice(d, owner, animate = true) {
    UI.singleDie(d.length === 1);
    Dice3D.show(d, animate);   // cubos 3D: aterrizan en el valor real del servidor (dice3d.js)
    $("dice-owner").innerHTML = owner ? `${dot(owner)} ${COLOR_ES[owner]}` : "";
    $("dice-remaining").textContent = S.remaining.length && owner === S.myColor
      ? `Por mover: ${S.remaining.join(" y ")}` + (S.remaining.length === 2 ? ` (o ${S.remaining[0] + S.remaining[1]})` : "")
      : "";
  },
  turnTimer() {   // cuenta regresiva del turno (el servidor aplica el límite)
    const el = $("turn-timer"), left = Math.max(0, Math.ceil((S.turnDeadline - Date.now()) / 1000));
    const on = (S.playing || S.initialPhase) && S.turnDeadline;   // sin `hidden`: no mueve el panel
    el.textContent = on ? `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}` : "\u00a0";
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
      const off = (S.away || []).includes(p.username);   // sin conexión: su asiento lo espera
      return `<li class="${c === S.currentTurn ? "active" : ""}${off ? " away" : ""}" style="--pc:${COLORS[c]}"${off ? ' title="Sin conexión: puede volver"' : ""}>${dot(c)}<b>${esc(p.username)}</b>
        ${p.bot ? `<span class="botchip" title="Bot ${BOT_LEVEL[p.bot] || ""}">${Icons.svg("bot")}${BOT_LEVEL[p.bot] || ""}</span>` : ""}
        ${p.username === S.myUser ? '<span class="you">tú</span>' : ""}
        <span class="chips" title="Meta · en juego · cárcel">${Icons.svg("flag")}${goal}${Icons.svg("target")}${out}${Icons.svg("lock")}${pos.length - goal - out}</span></li>`;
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
