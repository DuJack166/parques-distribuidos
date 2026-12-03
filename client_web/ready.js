// Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
// client_web/ready.js – Pre-sala pública: «Listo para jugar», plazo de 1 minuto y cuenta
// regresiva de 5 s.  El servidor decide todo (LOBBY_STATE.ready, server/ready.py); aquí solo
// se pinta y se cuenta hacia atrás entre mensajes (un reloj local de 250 ms).
"use strict";

const Ready = {
  st: null, at: 0, tick: 0, shown: null,

  pub() { return ((S.room || {}).kind) === "public"; },
  mine() { return !!this.st && this.st.players.includes(S.myUser); },
  /** Segundos que quedan de un valor recibido hace un rato. */
  left(v) { return Math.max(0, v - (performance.now() - this.at) / 1000); },
  clock(s) { s = Math.ceil(s); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; },

  /** LOBBY_STATE: guarda el estado de «Listo» y arranca el reloj si hace falta. */
  update(st) {
    this.st = st.ready || null; this.at = performance.now();
    clearInterval(this.tick); this.tick = 0;
    const live = this.st && (this.st.countdown !== null || Object.keys(this.st.deadlines).length);
    if (live) this.tick = setInterval(() => this.render(), 250);
    this.render();
  },

  /** Marca de cada jugador en la lista: «Listo» o el tiempo que le queda. */
  badge(user, bot) {
    if (!this.pub()) return "";
    if (bot || (this.st && this.st.players.includes(user)))
      return `<span class="ready-chip on">${Icons.svg("check")}Listo</span>`;
    const d = this.st && this.st.deadlines[user];
    return `<span class="ready-chip${d !== undefined ? " wait" : ""}" data-ready-user="${esc(user)}">${
      d !== undefined ? Icons.svg("clock") + this.clock(this.left(d)) : "Sin listo"}</span>`;
  },

  render() {
    const pub = this.pub(), btn = $("btn-ready");
    btn.hidden = !pub; $("btn-start").hidden = pub;
    if (!pub || !this.st || Nav.current !== "room") return this.overlay(null);
    const st = this.st, mine = this.mine();
    btn.classList.toggle("is-ready", mine);
    btn.querySelector("span:last-child").textContent = mine ? "Ya no estoy listo" : "Listo para jugar";
    document.querySelectorAll("[data-ready-user]").forEach(el => {
      const d = st.deadlines[el.dataset.readyUser];
      if (d !== undefined) el.innerHTML = Icons.svg("clock") + this.clock(this.left(d));
    });
    const count = (S.lobby || {}).count || 0, cd = st.countdown;
    const myDeadline = st.deadlines[S.myUser];
    $("sala-hint").textContent = cd !== null ? "¡Todos listos! La partida está por iniciar"
      : myDeadline !== undefined ? `Tienes ${this.clock(this.left(myDeadline))} para darle «Listo para jugar» o saldrás de la sala`
      : count < 2 ? "Se necesitan mínimo 2 jugadores (o votad por un Alien)"
      : mine ? "Esperando a que los demás den «Listo para jugar»"
      : "Dale «Listo para jugar»: cuando todos estén listos, la partida inicia en 5 s";
    $("sala-hint").classList.toggle("urgent", myDeadline !== undefined && this.left(myDeadline) <= 15);
    this.overlay(cd === null ? null : this.left(cd));
  },

  /** Cuenta regresiva a pantalla completa (5, 4, 3, 2, 1, ¡Despegue!). */
  overlay(secs) {
    const box = $("ready-cd");
    if (secs === null) { box.hidden = true; this.shown = null; return; }
    const n = Math.ceil(secs), text = n > 0 ? String(n) : "¡Despegue!";
    box.hidden = false;
    if (text === this.shown) return;
    this.shown = text;
    const num = $("ready-cd-n");
    num.textContent = text; num.classList.toggle("go", n <= 0);
    num.classList.remove("pop"); void num.offsetWidth; num.classList.add("pop");
    if (window.Sfx && Sfx.click) Sfx.click();
  },

  toggle() {
    if (!Ready.pub()) return;
    App.send("READY_SET", {ready: !Ready.mine()});
  },

  stop() { clearInterval(this.tick); this.tick = 0; this.st = null; this.overlay(null); },
};

(() => {   // ganchos: solo observan los mensajes que ya maneja rooms.js / app.js
  const H = App.handlers, after = (type, fn) => {
    const prev = H[type];
    H[type] = p => { if (prev) prev(p); fn(p); };
  };
  after("GAME_STARTED", () => Ready.stop());
  after("ROOM_LEFT", p => {
    Ready.stop();
    if (p.kicked) Nav.notice("Saliste de la sala", p.reason || "No diste «Listo para jugar» a tiempo.");
  });
})();

document.addEventListener("DOMContentLoaded", () => $("btn-ready").addEventListener("click", Ready.toggle));
