// Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
// client_web/voice.js – Chat de voz de la sala con WebRTC (malla P2P, solo audio).
// El audio va directo entre navegadores; el servidor solo reenvía la señalización
// (VOICE_JOIN/LEAVE/SIGNAL por el mismo WebSocket → socket TCP, ver server/voice.py).
// Quien entra a la voz llama a los que ya estaban: nunca hay dos ofertas cruzadas.
"use strict";

const MIC_SVG = `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"
  stroke-linejoin="round" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/></svg>`;
const MIC_OFF_SVG = MIC_SVG.replace("</svg>", `<path d="M4 4l16 16"/></svg>`);
const VOICE_BAR = id => `
  <div id="${id}" class="voice-bar" hidden>
    <button class="voice-join" type="button">${MIC_SVG}<span>Unirse a la voz</span></button>
    <button class="voice-mic" type="button" hidden aria-pressed="false" title="Silenciar mi micrófono">${MIC_SVG}</button>
    <span class="voice-members" aria-live="polite"></span>
  </div>`;
document.getElementById("btn-start").insertAdjacentHTML("beforebegin", VOICE_BAR("voice-room"));
document.getElementById("btn-chat").insertAdjacentHTML("afterend", VOICE_BAR("voice-game"));

const Voice = {
  on: false, muted: false, busy: false, stream: null, ctx: null,
  ice: [{urls: ["stun:stun.l.google.com:19302"]}],
  members: [], peers: new Map(),          // username → {pc, audio, queue, meter}
  speaking: new Set(), meters: new Map(),  // username → AnalyserNode

  async start() {
    if (this.on || this.busy || !S.registered) return;
    if (!navigator.mediaDevices?.getUserMedia || !window.RTCPeerConnection)
      return UI.toast("Tu navegador no permite el micrófono aquí (necesita HTTPS)", "err");
    this.busy = true;
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({audio: {
        echoCancellation: true, noiseSuppression: true, autoGainControl: true}, video: false});
    } catch (e) {
      this.busy = false;
      return UI.toast(e.name === "NotAllowedError" ? "Permiso de micrófono denegado"
        : "No se encontró un micrófono", "err");
    }
    this.busy = false;
    if (!S.registered) return this.stop(false);   // salió de la sala mientras pedía permiso
    this.ctx = this.ctx || new (window.AudioContext || window.webkitAudioContext)();
    this.ctx.resume?.();
    this.on = true; this.muted = false;
    this.meter(S.myUser, this.stream);
    App.send("VOICE_JOIN");
    this.render();
  },

  /** Sale de la voz; `notify` = avisar al servidor (no hace falta si ya salió de la sala). */
  stop(notify = true) {
    if (notify && this.on) App.send("VOICE_LEAVE");
    for (const u of [...this.peers.keys()]) this.drop(u);
    this.stream?.getTracks().forEach(t => t.stop());
    this.stream = null; this.on = false; this.muted = false;
    this.meters.clear(); this.speaking.clear(); this.members = [];
    this.render();
  },

  toggleMute() {
    if (!this.stream) return;
    this.muted = !this.muted;
    this.stream.getAudioTracks().forEach(t => { t.enabled = !this.muted; });
    this.render();
  },

  // ── Conexiones WebRTC ───────────────────────────────────────────
  peer(user) {
    let pr = this.peers.get(user);
    if (pr) return pr;
    const pc = new RTCPeerConnection({iceServers: this.ice});
    const audio = new Audio(); audio.autoplay = true;
    pr = {pc, audio, queue: []};
    this.peers.set(user, pr);
    this.stream.getTracks().forEach(t => pc.addTrack(t, this.stream));
    pc.onicecandidate = e => { if (e.candidate) this.signal(user, {candidate: e.candidate.toJSON()}); };
    pc.ontrack = e => {
      audio.srcObject = e.streams[0]; audio.play().catch(() => {});
      this.meter(user, e.streams[0]);
    };
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === "failed")
        UI.toast(`No se pudo conectar la voz con ${user} (su red bloquea la conexión directa)`, "warn");
    };
    return pr;
  },

  drop(user) {
    const pr = this.peers.get(user);
    if (!pr) return;
    pr.pc.close(); pr.audio.srcObject = null;
    this.peers.delete(user); this.meters.delete(user); this.speaking.delete(user);
  },

  signal(to, data) { App.send("VOICE_SIGNAL", {to, data}); },

  async call(user) {
    const {pc} = this.peer(user);
    await pc.setLocalDescription(await pc.createOffer());
    this.signal(user, {sdp: pc.localDescription.toJSON()});
  },

  async onSignal(from, data) {
    if (!this.on || !data) return;
    const pr = this.peer(from), pc = pr.pc;
    try {
      if (data.sdp) {
        await pc.setRemoteDescription(data.sdp);
        if (data.sdp.type === "offer") {
          await pc.setLocalDescription(await pc.createAnswer());
          this.signal(from, {sdp: pc.localDescription.toJSON()});
        }
        for (const c of pr.queue.splice(0)) await pc.addIceCandidate(c);
      } else if (data.candidate) {
        if (pc.remoteDescription) await pc.addIceCandidate(data.candidate);
        else pr.queue.push(data.candidate);   // llegó antes que la oferta/respuesta
      }
    } catch (e) { console.warn("voz:", e); }
  },

  // ── Indicador de quién habla ────────────────────────────────────
  meter(user, stream) {
    if (!this.ctx) return;
    const an = this.ctx.createAnalyser(); an.fftSize = 512;
    this.ctx.createMediaStreamSource(stream).connect(an);   // sin salida: solo se mide
    this.meters.set(user, an);
  },

  tick() {
    if (!this.on) return;
    const buf = new Uint8Array(512);
    let changed = false;
    for (const [user, an] of this.meters) {
      an.getByteTimeDomainData(buf);
      let sum = 0;
      for (const v of buf) sum += (v - 128) ** 2;
      const talk = Math.sqrt(sum / buf.length) > 6 && !(user === S.myUser && this.muted);
      if (talk !== this.speaking.has(user)) { talk ? this.speaking.add(user) : this.speaking.delete(user); changed = true; }
    }
    if (changed) this.render();
  },

  // ── Interfaz ────────────────────────────────────────────────────
  render() {
    const allowed = S.registered && S.room && S.room.kind !== "bots";
    const names = this.on ? this.members : [];
    for (const id of ["voice-room", "voice-game"]) {
      const bar = $(id);
      bar.hidden = !allowed;
      bar.classList.toggle("on", this.on);
      bar.classList.toggle("talk", [...this.speaking].some(u => u !== S.myUser));
      bar.querySelector(".voice-join span").textContent = this.on ? "Salir de la voz" : "Unirse a la voz";
      const mic = bar.querySelector(".voice-mic");
      mic.hidden = !this.on;
      mic.innerHTML = this.muted ? MIC_OFF_SVG : MIC_SVG;
      mic.classList.toggle("muted", this.muted);
      mic.setAttribute("aria-pressed", String(this.muted));
      mic.title = this.muted ? "Activar mi micrófono" : "Silenciar mi micrófono";
      bar.querySelector(".voice-members").innerHTML = names.map(u =>
        `<span class="vm${this.speaking.has(u) ? " talk" : ""}">${esc(u)}</span>`).join("");
    }
  },
};

App.handlers.VOICE_PEERS = p => {
  if (!Voice.on) return;
  if (Array.isArray(p.ice_servers) && p.ice_servers.length) Voice.ice = p.ice_servers;
  (p.peers || []).forEach(u => Voice.call(u).catch(e => console.warn("voz:", e)));
};
App.handlers.VOICE_STATE = p => {
  Voice.members = p.members || [];
  if (Voice.on) for (const u of [...Voice.peers.keys()]) if (!Voice.members.includes(u)) Voice.drop(u);
  Voice.render();
};
App.handlers.VOICE_SIGNAL = p => Voice.onSignal(p.from, p.data);
{
  const reset = App.resetLocal;   // salir de la sala, fin de partida o conexión perdida
  App.resetLocal = () => { Voice.stop(false); reset(); Voice.render(); };
  for (const t of ["ROOM_JOINED", "LOBBY_STATE", "GAME_STARTED"]) {
    const h = App.handlers[t];
    App.handlers[t] = p => { h(p); Voice.render(); };
  }
}
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".voice-join").forEach(b =>
    b.addEventListener("click", () => (Voice.on ? Voice.stop() : Voice.start())));
  document.querySelectorAll(".voice-mic").forEach(b => b.addEventListener("click", () => Voice.toggleMute()));
  setInterval(() => Voice.tick(), 150);
});
