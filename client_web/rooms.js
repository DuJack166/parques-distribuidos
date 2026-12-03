// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/rooms.js – Submenú «Jugar»: salas públicas en vivo, sala privada con código,
// partida con Aliens y la pre-sala (elegir color, ver jugadores, iniciar; en las públicas,
// «Listo para jugar»: ready.js).
// El servidor decide todo (ROOMS_STATE, ROOM_JOINED / ROOM_FAIL, LOBBY_STATE); aquí solo se pinta.
"use strict";

const ROOM_COLORS = ["red", "green", "blue", "yellow"];   // orden en que se ofrecen

const Rooms = {
  // ── Salas públicas ──────────────────────────────────────────────
  renderGrid() {
    $("rooms-grid").innerHTML = S.rooms.map(r => {
      const full = r.count >= r.max;
      const status = r.started ? `En curso ${Icons.svg("lock")}` : `${r.count}/${r.max} ${full ? "Completa" : "Esperando"}`;
      return `<button class="room-card${r.started ? " locked" : full ? " full" : ""}" data-room="${esc(r.id)}">
        <span class="room-name">${esc(r.name)}</span>
        <span class="room-status">${status}</span>
        <span class="room-players">${r.players.length ? r.players.map(esc).join(", ") : "Sin jugadores"}</span>
      </button>`;
    }).join("") || '<p class="muted">Cargando salas…</p>';
  },
  clickRoom(id) {
    const r = S.rooms.find(x => x.id === id);
    if (!r) return;
    if (r.started)   // aviso de bloqueo reglamentario
      return Nav.notice("Partida en curso", `La ${r.name} está bloqueada hasta que termine la partida actual. ` +
        "Cuando termine, la sala se reinicia sola a 0/4.");
    App.send("ROOM_JOIN", {room_id: id});
  },

  // ── Sala privada y sala de Aliens ─────────────────────────────────
  onCodeInput() {
    const el = $("join-code");
    el.value = el.value.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 4);
    UI.setOff($("btn-join-private"), el.value.length !== 4);
  },
  joinByCode(e) {
    e.preventDefault();
    const code = $("join-code").value;
    if (code.length !== 4) return UI.toast("El código tiene exactamente 4 caracteres", "warn");
    App.send("ROOM_JOIN", {code});
  },
  copyCode() {
    const code = (S.room || {}).code || "";
    const done = () => UI.toast(`Código ${code} copiado`, "ok");
    if (navigator.clipboard && window.isSecureContext)
      return navigator.clipboard.writeText(code).then(done, () => UI.toast(`Código: ${code}`));
    const tmp = Object.assign(document.createElement("input"), {value: code});
    document.body.append(tmp); tmp.select();
    try { document.execCommand("copy"); done(); } catch (ex) { UI.toast(`Código: ${code}`); }
    tmp.remove();
  },

  // ── Pre-sala ────────────────────────────────────────────────────
  renderRoom(st) {
    const room = st.room || S.room || {}, count = st.count || 0;
    $("room-name").textContent = room.name || "Sala";
    $("sala-count").textContent = `${count}/4`;
    $("room-code-box").hidden = !room.code;
    $("room-code").textContent = room.code || "";
    const pub = room.kind === "public";        // chat a la derecha (pre-sala pública)
    $("view-room").classList.toggle("with-chat", pub);
    $("room-chat").hidden = !pub;
    const owner = {};
    (st.players || []).forEach(p => { owner[p.color] = p.username; });
    $("color-grid").innerHTML = ROOM_COLORS.map(c => {
      const mine = c === S.myColor, taken = c in owner && !mine;
      return `<button class="cbtn${mine ? " sel" : ""}${taken ? " taken" : ""}" data-color="${c}" type="button"
        title="${COLOR_ES[c]} – ${mine ? "Tu color" : taken ? "Ocupado por: " + esc(owner[c]) : "Libre"}">
        ${dot(c)}<span class="cn">${COLOR_ES[c]}<small class="taken-by">${
          mine ? "Tu color" : taken ? "Ocupado por: " + esc(owner[c]) : "Libre"}</small></span></button>`;
    }).join("");
    const list = (st.players || []).map(p => `<li>${dot(p.color)}<b>${esc(p.username)}</b>
      ${p.bot ? `<span class="botchip">${Icons.svg("bot")}${BOT_LEVEL[p.bot] || p.bot}</span>` : ""}
      <span class="muted">${COLOR_ES[p.color]}</span>${p.username === S.myUser ? '<span class="you">tú</span>' : ""}
      ${Ready.badge(p.username, p.bot)}
      ${p.bot && Bots.canManage(room) ? `<button class="ghost small bot-x" data-bot-remove="${p.color}" title="Quitar Alien" aria-label="Quitar Alien">${Icons.svg("close")}</button>` : ""}</li>`);
    // Siempre 4 filas (ocupadas o libres): los botones no se mueven al entrar alguien
    $("player-list").innerHTML = list.concat(
      Array(Math.max(0, 4 - list.length)).fill('<li class="empty">Puesto libre</li>')).join("");
    UI.setOff($("btn-start"), count < 2);
    $("sala-hint").textContent = count >= 2 ? "¡Listos! Cualquier jugador puede iniciar la partida"
      : room.bots_allowed ? "Añade al menos 1 Alien para iniciar"
      : pub ? "Se necesitan mínimo 2 jugadores para iniciar (o votad por un Alien)"
      : "Se necesitan mínimo 2 jugadores para iniciar";
    Bots.render(st);
  },
  pickColor(color) {
    if (color === S.myColor) return;
    const taken = ((S.lobby || {}).players || []).some(p => p.color === color);
    if (taken) return UI.toast("Ese color ya está ocupado", "warn");
    App.send("COLOR_SELECT", {color});
  },
  start() {
    if (((S.lobby || {}).count || 0) < 2)
      return UI.toast("Se necesitan mínimo 2 jugadores para iniciar", "warn");
    App.send("GAME_START");
  },
};

// ── Mensajes del servidor ───────────────────────────────────────────
App.handlers.ROOMS_STATE = p => { S.rooms = p.rooms || []; Rooms.renderGrid(); };
App.handlers.ROOM_JOINED = p => {
  S.room = p.room; S.registered = true; S.myColor = p.your_color; S.players = p.players || [];
  $("join-code").value = ""; Rooms.onCodeInput();
  Nav.go("room");
};
App.handlers.ROOM_FAIL = p => (p.locked
  ? Nav.notice("Partida en curso", p.reason || "La sala está bloqueada hasta que termine la partida.")
  : UI.toast(p.reason || "No se pudo entrar a la sala", "err"));
App.handlers.ROOM_LEFT = () => { App.resetLocal(); Nav.go("play"); };
App.handlers.LOBBY_STATE = p => {
  S.lobby = p; S.players = p.players || [];
  if (p.room) S.room = p.room;
  const me = S.players.find(x => x.username === S.myUser);
  if (me) S.myColor = me.color;
  Ready.update(p);           // antes de pintar: las marcas de «Listo» van en la lista
  Rooms.renderRoom(p);
  Ready.render();
};
Nav.enter.public = () => { Rooms.renderGrid(); App.send("ROOMS_QUERY"); };

document.addEventListener("DOMContentLoaded", () => {
  $("rooms-grid").addEventListener("click", e => {
    const b = e.target.closest("[data-room]");
    if (b) Rooms.clickRoom(b.dataset.room);
  });
  $("btn-play-bots").addEventListener("click", () => App.send("ROOM_CREATE", {kind: "bots"}));
  $("btn-create-private").addEventListener("click", () => App.send("ROOM_CREATE", {kind: "private"}));
  $("join-code").addEventListener("input", Rooms.onCodeInput);
  $("join-form").addEventListener("submit", Rooms.joinByCode);
  $("btn-copy-code").addEventListener("click", Rooms.copyCode);
  $("color-grid").addEventListener("click", e => {
    const b = e.target.closest("[data-color]");
    if (b) Rooms.pickColor(b.dataset.color);
  });
  $("btn-start").addEventListener("click", Rooms.start);
  $("btn-leave-room").addEventListener("click", () => App.send("ROOM_LEAVE"));
});
