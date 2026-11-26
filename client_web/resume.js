// Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
// client_web/resume.js – Volver a la partida tras perder la conexión (server/reconnect.py).
// · Cambiar de wifi a datos, quedarse sin internet, pasar a otra app o recargar la pestaña no es
//   abandonar: al reconectarse (sola, con la sesión guardada) llega GAME_RESUME y la partida sigue
//   donde quedó.  «Salir de la partida» sí es abandono.
// · Latido: PING cada 15 s; si el servidor no responde en 40 s la conexión está muerta (típico
//   al cambiar de red en el celular) y se abre una nueva sin esperar a que el navegador lo note.
// · Si la cuenta se abre en otra pestaña o dispositivo, esta deja de reconectarse (SESSION_REPLACED).
"use strict";

const Resume = {
  PING_MS: 15000,
  DEAD_MS: 40000,

  /** Reconstruye el estado de la partida a partir del servidor y muestra el tablero. */
  apply(p) {
    const t = p.turn || null, mine = !!t && t.color === p.your_color;
    Object.assign(S, {
      room: p.room, registered: true, myColor: p.your_color, players: p.players || [],
      order: p.order || [], positions: p.positions || {}, playing: !!p.playing,
      initialPhase: !!t && t.phase === "initial", initialRound: (t && t.round) || 1,
      currentTurn: t ? t.color : "", remaining: p.remaining_dice || [], locked: p.locked_token ?? null,
      pendingCrown: !!p.pending_crown, crownable: p.crownable || [], turnOver: false, rollInFlight: false,
      lastDice: p.last_dice && p.last_dice.length ? p.last_dice : null, away: p.away || [],
      turnDeadline: t && t.seconds_left ? Date.now() + t.seconds_left * 1000 : 0,
      jailAttempts: mine && !(p.remaining_dice || []).length && (p.positions[p.your_color] || []).every(v => v === JAIL || v === GOAL)
        ? t.jail_attempts_left : null,
    });
    if (p.sync && p.sync.offset !== undefined) { S.clockOffset = Number(p.sync.offset) || 0; S.clockSource = p.sync.source || "local"; }
    UI.screen("game");
    Ship.reset();
    UI.dice(S.lastDice || [0, 0], t ? t.color : "", false);
    if (t && t.single_die && !S.lastDice) UI.singleDie(true);
    UI.crownBanner(S.pendingCrown);
    UI.recommendation(null);
    UI.log("Volviste a la partida: sigue donde la dejaste");
    UI.toast(mine ? "¡Volviste! Es tu turno" : "¡Volviste a la partida!", "ok");
    Voice.render();
    if (typeof Mobile !== "undefined") Mobile.keepAwake();   // pantalla encendida otra vez
  },

  replaced() {
    $("loading-text").textContent = "Abriste tu partida en otra pestaña o dispositivo.";
    Nav.notice("Sesión abierta en otro lugar",
      "Tu cuenta se está usando en otra pestaña o dispositivo. Recarga esta página si quieres jugar aquí.");
  },

  // ── Latido ──────────────────────────────────────────────────────
  beat() {
    if (!S.ws || S.ws.readyState !== WebSocket.OPEN || !S.authed) return;
    if (S.lastRx && Date.now() - S.lastRx > this.DEAD_MS) return this.kill();
    App.send("PING");
  },
  /** Cierra una conexión que ya no responde y abre otra de inmediato. */
  kill() {
    const ws = S.ws;
    if (!ws) return;
    ws.onclose = ws.onmessage = null;
    try { ws.close(); } catch (e) { /* ya estaba cerrada */ }
    App.lost(300);
  },
  /** Al volver a la pestaña o a la red: comprobar ya, sin esperar al siguiente latido. */
  check() {
    if (S.replaced || document.visibilityState !== "visible") return;
    if (!S.ws || S.ws.readyState === WebSocket.CLOSED) { clearTimeout(App.retry); return App.connect(); }
    if (S.ws.readyState === WebSocket.OPEN) {
      const sent = Date.now();
      App.send("PING");
      setTimeout(() => { if ((S.lastRx || 0) < sent && S.ws.readyState === WebSocket.OPEN) Resume.kill(); }, 5000);
    }
  },
};

App.handlers.GAME_RESUME = p => Resume.apply(p);
App.handlers.PONG = () => {};
App.handlers.SESSION_REPLACED = () => {
  S.replaced = true;
  try { S.ws.close(); } catch (e) { /* nada */ }
};
App.handlers.PLAYER_AWAY = p => {
  S.away = [...new Set([...(S.away || []), p.username])];
  UI.log(`${p.username} perdió la conexión: tiene ${Math.round(p.seconds / 60)} min para volver`, p.color);
  if (S.registered) UI.players();
};
App.handlers.PLAYER_BACK = p => {
  S.away = (S.away || []).filter(u => u !== p.username);
  if (p.username !== S.myUser) UI.log(`${p.username} volvió a la partida`, p.color);
  if (S.registered) UI.players();
};
{
  const left = App.handlers.PLAYER_LEFT;   // un ausente que no volvió a tiempo
  App.handlers.PLAYER_LEFT = p => { S.away = (S.away || []).filter(u => u !== p.username); left(p); };
}
setInterval(() => Resume.beat(), Resume.PING_MS);
addEventListener("online", () => Resume.check());
document.addEventListener("visibilitychange", () => Resume.check());
