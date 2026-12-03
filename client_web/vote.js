// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/vote.js – Pre-sala pública: votar para añadir un Alien (BOT_VOTE_START / BOT_VOTE_CAST).
// Cada Alien exige su propia votación; se aprueba con la mayoría de los humanos presentes.
"use strict";

document.getElementById("bot-box").insertAdjacentHTML("afterend", `
  <div id="vote-box" class="bot-box vote-box" hidden>
    <div class="card-label">Votar por un Alien <span id="vote-count" class="muted"></span></div>
    <div id="vote-idle" class="bot-row">
      <select id="vote-level" aria-label="Dificultad del Alien propuesto">
        <option value="normal">Normal · oportunista</option>
        <option value="hard">Difícil · estratega</option>
      </select>
      <button id="btn-vote-start" class="accent-btn" type="button"><span data-icon="bot"></span>Proponer Alien</button>
    </div>
    <div id="vote-open" hidden>
      <p id="vote-text" class="vote-text"></p>
      <div class="bot-row">
        <button id="btn-vote-yes" class="accent-btn ico-btn" type="button"><span data-icon="check"></span>Sí</button>
        <button id="btn-vote-no" class="ghost ico-btn" type="button"><span data-icon="close"></span>No</button>
      </div>
    </div>
  </div>`);

const VOTE_END = {
  approved: "Votación aprobada: entra un Alien",
  rejected: "Votación rechazada: no se añade el Alien",
  expired: "Se acabó el tiempo de la votación",
  cancelled: "Votación cancelada",
};

const Vote = {
  cur: null, deadline: 0, timer: null,

  render(st) {
    const room = S.room || {};
    $("vote-box").hidden = !room.bot_vote || !!(st && st.started);
    if (st) {
      const free = (st.slots || []).some(s => !s.username);
      Vote.full = (st.bots || 0) >= (st.max_bots || 3) || !free;
      $("vote-count").textContent = `(${st.bots || 0}/${st.max_bots || 3} Aliens)`;
    }
    Vote.show();
  },
  update(v) {
    if (v && v.status !== "open") {
      if (Vote.cur && Vote.cur.id === v.id)
        UI.toast(v.reason || VOTE_END[v.status] || "Votación terminada", v.status === "approved" ? "ok" : "warn");
      v = null;
    }
    Vote.cur = v;
    Vote.deadline = v ? Date.now() + (v.seconds_left || 0) * 1000 : 0;
    clearInterval(Vote.timer);
    if (v) Vote.timer = setInterval(Vote.show, 1000);
    Vote.show();
  },
  show() {
    const v = Vote.cur;
    $("vote-idle").hidden = !!v; $("vote-open").hidden = !v;
    UI.setOff($("btn-vote-start"), !!Vote.full);
    if (!v) return;
    const secs = Math.max(0, Math.ceil((Vote.deadline - Date.now()) / 1000));
    const mine = v.yes.includes(S.myUser) ? "sí" : v.no.includes(S.myUser) ? "no" : "";
    $("vote-text").innerHTML = `<b>${esc(v.proposer)}</b> propone añadir un Alien ${BOT_LEVEL[v.difficulty] || v.difficulty}.
      Votos a favor: <b>${v.yes.length}/${v.needed}</b> necesarios (${v.voters} jugadores) · ${secs} s` +
      (mine ? ` · Tu voto: <b>${mine}</b>` : "");
    $("btn-vote-yes").classList.toggle("sel", mine === "sí");
    $("btn-vote-no").classList.toggle("sel", mine === "no");
  },
  start() {
    if (Vote.full) return UI.toast("No hay puesto libre para otro Alien", "warn");
    App.send("BOT_VOTE_START", {difficulty: $("vote-level").value});
  },
  cast(yes) { if (Vote.cur) App.send("BOT_VOTE_CAST", {id: Vote.cur.id, yes}); },
};

App.handlers.BOT_VOTE = p => Vote.update(p);
{
  const lobby = App.handlers.LOBBY_STATE;
  App.handlers.LOBBY_STATE = p => {
    lobby(p);
    if (!Vote.cur || !p.vote || p.vote.id !== Vote.cur.id) Vote.update(p.vote || null);
    Vote.render(p);
  };
  const left = App.handlers.ROOM_LEFT;
  App.handlers.ROOM_LEFT = p => { Vote.update(null); left(p); };
}

document.addEventListener("DOMContentLoaded", () => {
  $("btn-vote-start").addEventListener("click", Vote.start);
  $("btn-vote-yes").addEventListener("click", () => Vote.cast(true));
  $("btn-vote-no").addEventListener("click", () => Vote.cast(false));
});
