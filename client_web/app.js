// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/app.js – Estado del cliente y conexión WebSocket (puente → socket TCP).
// Cada pestaña abre su propio WebSocket, y el gateway le asigna su propio socket TCP.
"use strict";

// ── Estado local (solo refleja lo que dice el servidor) ─────────────
const S = {
  ws: null, wsReady: false, myUser: "", myColor: "", selColor: "",
  registered: false, playing: false, players: [], order: [], positions: {},
  currentTurn: "", remaining: [], lastDice: null, jailAttempts: null,
  pendingCrown: false, crownable: [], turnOver: false, rollInFlight: false, rollAt: 0,
  clockOffset: 0, clockSource: null, statsTab: "top_winners", lobby: null,
  initialPhase: false, initialRound: 1, turnDeadline: 0,
  isMyTurn() { return (this.playing || this.initialPhase) && this.currentTurn === this.myColor; },
  canRoll() {
    return this.isMyTurn() && !this.remaining.length && !this.pendingCrown &&
      !this.turnOver && !this.rollInFlight;
  },
};

const App = {
  connect() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    S.ws = new WebSocket(`${proto}://${location.host}/ws`);
    S.ws.onopen = () => { S.wsReady = true; App.send("LOBBY_QUERY"); UI.validateLogin(); };
    S.ws.onmessage = e => {
      try { App.handle(JSON.parse(e.data)); } catch (ex) { console.error(ex); }
    };
    S.ws.onclose = () => {
      S.wsReady = false;
      const wasIn = S.registered;
      App.resetLocal();
      UI.screen("lobby"); UI.lobbyStep("login-step"); UI.validateLogin();
      UI.toast(wasIn ? "Conexión perdida: vuelve a registrarte" : "Reconectando…", "warn");
      setTimeout(App.connect, 2000);
    };
  },
  send(type, payload) {
    if (!S.ws || S.ws.readyState !== WebSocket.OPEN) return;
    S.ws.send(JSON.stringify({type, sender: S.myUser || "anon",
      timestamp: Date.now() / 1000 + S.clockOffset, payload: payload || {}}));
  },
  resetLocal() {
    Object.assign(S, {registered: false, playing: false, initialPhase: false, order: [], positions: {},
      currentTurn: "", remaining: [], lastDice: null, jailAttempts: null,
      pendingCrown: false, crownable: [], turnOver: false, rollInFlight: false, turnDeadline: 0});
  },

  // ── Intenciones del jugador ─────────────────────────────────────
  login() {
    S.myUser = Account.current ? Account.current.username : $("username").value.trim();
    if (!S.myUser || !S.selColor || !Account.pinOk()) return;
    S.myColor = S.selColor;
    App.send("AUTH_LOGIN", {username: S.myUser, color: S.myColor, ...Account.credentials()});
  },
  roll() {
    if (!S.canRoll()) {   // el botón no usa `disabled`: aquí se explica por qué no
      if (!S.playing && !S.initialPhase) return;
      return UI.toast(!S.isMyTurn() ? "Aún no es tu turno" : S.pendingCrown ? "Elige la ficha a coronar"
        : S.remaining.length ? "Mueve tus fichas con los dados pendientes" : "Espera un momento…", "warn");
    }
    S.rollInFlight = true; S.rollAt = Date.now(); UI.turn(); App.send("ROLL_DICE");
  },
  move(idx, origin, dest, dv) {
    App.send("DRAG_MOVE", {token_index: idx, origin, destination: dest, dice_value: dv});
  },
  crown(idx) { App.send("CROWN_SELECT", {token_index: idx}); },

  // ── Mensajes del servidor ───────────────────────────────────────
  handle(msg) {
    const t = msg.type, p = msg.payload || {};
    const H = App.handlers[t];
    if (H) H(p);
    UI.turn();
  },
  handlers: {
    LOBBY_STATE(p) {
      S.lobby = p; S.players = p.players || [];
      UI.renderLobby(p);
      if (S.registered || S.playing) return;
      UI.lobbyStep(p.started ? "blocked-step" : "login-step");
    },
    AUTH_OK(p) {
      S.registered = true; S.myColor = p.your_color; S.myUser = p.username || S.myUser;
      Account.onAuthOk(p);
      $("lobby-error").textContent = ""; UI.lobbyStep("sala-step");
      if (S.lobby) UI.renderLobby(S.lobby);
    },
    AUTH_FAIL(p) {
      $("lobby-error").textContent = p.reason || "No se pudo registrar";
      Account.onAuthFail(p);
      if (p.locked) UI.lobbyStep("blocked-step");
    },
    PLAYER_JOINED(p) { UI.log(`${p.username} entró a la sala`, p.color); },
    GAME_STARTED(p) {
      if (!S.registered) return;
      S.players = p.players || S.players;
      UI.screen("game"); UI.log("¡La partida comenzó! Sala bloqueada.");
    },
    SYNC_REQUEST() { App.send("SYNC_RESPONSE", {local_time: Date.now() / 1000}); },
    SYNC_RESULT(p) {
      S.clockOffset = Number(p.offset) || 0; S.clockSource = p.source || "local";
      UI.clock(); UI.log(`Berkeley: ajuste ${(S.clockOffset * 1000).toFixed(1)} ms (maestro: ${S.clockSource})`);
    },
    INITIAL_DICE(p) {
      S.rollInFlight = false;
      UI.dice(p.dice, p.color);
      UI.log(`Dado inicial ${p.username}: ${p.dice[0]} + ${p.dice[1]} = ${p.total}` +
        (p.auto ? " (automático)" : ""), p.color);
    },
    INITIAL_TIE(p) { UI.log(`Empate entre ${p.colors.map(c => COLOR_ES[c]).join(", ")}: relanzan`); },
    TURN_ORDER(p) {
      S.initialPhase = false;
      S.order = p.order || [];
      UI.log("Orden de turnos: " + S.order.map(c => COLOR_ES[c]).join(" → "));
    },
    BOARD_STATE(p) { S.positions = p.positions || {}; },
    TURN_START(p) {
      if (p.phase === "initial") {  // fase TIRO_INICIAL: semáforo de uno en uno
        S.initialPhase = true; S.initialRound = p.round || 1; S.currentTurn = p.color;
        S.rollInFlight = false; S.remaining = []; S.turnOver = false; S.jailAttempts = null;
        S.turnDeadline = p.turn_seconds ? Date.now() + p.turn_seconds * 1000 : 0;
        UI.recommendation(null);
        if (p.color === S.myColor) UI.toast("¡Lanza el dado inicial!", "ok");
        return;
      }
      S.initialPhase = false;
      S.playing = true; S.currentTurn = p.color; S.remaining = []; S.turnOver = false;
      S.rollInFlight = false; S.pendingCrown = false; S.crownable = []; S.lastDice = null;
      S.turnDeadline = p.turn_seconds ? Date.now() + p.turn_seconds * 1000 : 0;
      S.jailAttempts = (S.positions[p.color] || []).every(v => v === JAIL || v === GOAL)
        ? p.jail_attempts_left : null;
      UI.recommendation(null); UI.crownBanner(false);
      UI.log(`Turno de ${p.username || COLOR_ES[p.color]}`, p.color);
      if (p.color === S.myColor) UI.toast("¡Es tu turno! Lanza los dados", "ok");
    },
    DICE_RESULT(p) {
      S.positions = p.all_positions || S.positions;
      S.lastDice = p.dice; S.rollInFlight = false;
      const mine = p.color === S.myColor;
      if (mine) {
        S.remaining = p.remaining_dice || [];
        S.turnOver = !!p.turn_over;
        S.pendingCrown = !!p.crown_reward; S.crownable = p.crownable || [];
        const jr = p.jail_result;
        S.jailAttempts = jr ? (jr.released ? null : jr.attempts_left) : null;
        UI.crownBanner(S.pendingCrown);
      }
      UI.dice(p.dice, p.color);
      UI.recommendation(p.recommendation);
      UI.log(`${p.username} sacó ${p.dice[0]} y ${p.dice[1]}` + (p.is_pair ? " (¡pares!)" : "") +
        (p.auto ? " (automático)" : ""), p.color);
      if (p.jail_consumed) {
        const n = (p.jail_result || {}).released_count || 0;
        UI.log(`${n} ficha(s) salen de la cárcel a la Salida`, p.color);
        if (mine && !p.auto) UI.toast(`¡Pares! ${n} ficha(s) a la Salida. Lanza de nuevo para mover`, "ok");
      }
      if (p.no_legal_moves) UI.log("Sin jugadas legales", p.color);
    },
    MOVE_OK(p) {
      S.positions = p.positions || S.positions;
      if (p.color === S.myColor) {
        S.remaining = p.remaining_dice || [];
        S.turnOver = !!p.turn_over;
        UI.recommendation(p.recommendation);
        if (p.discarded_die) UI.toast(`El dado ${p.discarded_die} no tiene jugada legal y se descarta`, "warn");
        if (p.extra_roll && !p.auto) UI.toast("¡Pares! Lanza de nuevo", "ok");
      }
      UI.dice(S.lastDice || [0, 0], p.color, false);   // sin volver a girar los dados
      UI.log(`${p.username} movió la ficha ${p.token_index + 1}` + (p.auto ? " (al azar)" : "") +
        (p.captured ? " y ¡capturó! 💥" : ""), p.color);
    },
    TURN_TIMEOUT(p) {   // límite de tiempo: el servidor lanza y mueve al azar por el jugador
      const lim = `${Math.floor(p.seconds / 60)}:${String(p.seconds % 60).padStart(2, "0")}`;
      UI.log(`${p.username} superó ${lim} min: el juego juega su turno al azar`, p.color);
      if (p.color === S.myColor) UI.toast(`Se agotó tu tiempo (${lim}): el juego jugó por ti al azar`, "warn");
    },
    MOVE_FAIL(p) { UI.toast(p.reason || "Movimiento inválido", "err"); },
    CROWN_OK(p) {
      S.positions = p.positions || S.positions;
      if (p.color === S.myColor) { S.pendingCrown = false; S.crownable = []; UI.crownBanner(false); }
      UI.log(`${p.username} coronó la ficha ${p.token_index + 1} 👑`, p.color);
    },
    PLAYER_LEFT(p) {
      S.players = S.players.filter(x => x.username !== p.username);
      S.order = S.order.filter(c => c !== p.color);
      UI.log(`${p.username} abandonó la partida`, p.color);
    },
    GAME_OVER(p) {
      const wasPlaying = S.registered;
      S.positions = p.positions || S.positions;
      App.resetLocal();
      if (wasPlaying) UI.gameOver(p);
      UI.screen("lobby"); UI.lobbyStep("login-step");
    },
    STATS_RESPONSE(p) { Stats.render(p); },
    ERROR(p) { S.rollInFlight = false; UI.toast(p.reason || "Error", "err"); },
  },
};

// ── Inicio ──────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".cbtn").forEach(b => b.addEventListener("click", () => {
    if (b.disabled || S.registered) return;
    document.querySelectorAll(".cbtn").forEach(x => x.classList.remove("sel"));
    b.classList.add("sel"); S.selColor = b.dataset.color; UI.validateLogin();
  }));
  $("username").addEventListener("input", UI.validateLogin);
  $("username").addEventListener("keydown", e => { if (e.key === "Enter") $("pin").focus(); });
  $("pin").addEventListener("input", () => {
    $("pin").value = $("pin").value.replace(/\D/g, "").slice(0, 4); UI.validateLogin();
  });
  $("pin").addEventListener("keydown", e => { if (e.key === "Enter") App.login(); });
  $("btn-logout").addEventListener("click", () => Account.logout());
  $("btn-connect").addEventListener("click", App.login);
  $("btn-start").addEventListener("click", () => ((S.lobby || {}).count || 0) < 2
    ? UI.toast("Se necesitan mínimo 2 jugadores (puedes añadir Bots)", "warn") : App.send("GAME_START"));
  $("btn-roll").addEventListener("click", App.roll);
  $("btn-stats").addEventListener("click", Stats.open);
  $("btn-stats-lobby").addEventListener("click", Stats.open);
  $("prob-search").addEventListener("submit", Stats.searchProbability);
  document.querySelectorAll(".tab").forEach(t => t.addEventListener("click", () => Stats.tab(t.dataset.q)));
  document.querySelectorAll("[data-close]").forEach(b =>
    b.addEventListener("click", () => { $(b.dataset.close).hidden = true; }));
  document.addEventListener("keydown", e => {   // Espacio = lanzar los dados
    if (e.code !== "Space" || $("game").hidden) return;
    const el = e.target, tag = el.tagName;
    // Con el chat vacío Espacio también lanza; con texto, o en otro control, es de ese control
    if (el.id === "chat-input" ? el.value !== "" || !S.canRoll()
        : /^(INPUT|TEXTAREA|SELECT|A)$/.test(tag) || (tag === "BUTTON" && el.id !== "btn-roll")) return;
    e.preventDefault();                          // nunca desplaza el panel
    if (!e.repeat && S.canRoll()) App.roll();    // mantener la tecla no relanza
  });
  $("btn-roll").addEventListener("keyup", e => { if (e.code === "Space") e.preventDefault(); });
  setInterval(() => { UI.clock(); UI.turnTimer(); UI.rollBtn(); }, 250);
  initBoardInput();
  UI.screen("lobby"); UI.lobbyStep("login-step");
  Account.init();
  App.connect();
});
