// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/audio.js – Parqués Cósmico: motor de audio (Web Audio API).
//   música: <audio loop> → MediaElementSource → lowpass → ganancia música ┐
//   efectos (sfx.js) ─────────────────────────────────→ ganancia efectos  ├→ maestro → salida
// El AudioContext nace con la primera interacción (política de autoplay).  Con un panel
// de pausa abierto la música se «amortigua»: lowpass ≈500 Hz y 60 % de volumen en 350 ms.
// Solo sonido: no toca reglas ni mensajes del juego.
"use strict";

const Sound = {
  KEY: "parques.audio",
  MUSIC_URL: "/static/assets/audio/planetary_scale.m4a",
  MUSIC_MAX: 0.55,
  DICE_BOOST: 2.4,           // el sonido de los dados iba muy por debajo de la música           // techo de la música (los efectos van encima)
  OPEN_HZ: 20000, MUFFLED_HZ: 500, MUFFLED_VOL: 0.6, MUFFLE_S: 0.35, FADE_IN_S: 2.4,
  prefs: {music: 0.6, sfx: 0.8, mute: false},
  ctx: null, el: null, master: null, music: null, sfx: null, dice: null, filter: null, muffled: false,

  load() {
    try { Object.assign(this.prefs, JSON.parse(localStorage.getItem(this.KEY) || "{}")); } catch (e) { /* sin storage */ }
  },
  save() { try { localStorage.setItem(this.KEY, JSON.stringify(this.prefs)); } catch (e) { /* sin storage */ } },

  ready() { return !!this.ctx && this.ctx.state === "running"; },

  /** Primera interacción del usuario: crea el grafo y arranca la música con fade-in. */
  unlock() {
    if (this.ctx) { if (this.ctx.state === "suspended" && !document.hidden) this.resume(); return; }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const c = this.ctx = new AC();
    this.master = c.createGain(); this.master.connect(c.destination);
    this.sfx = c.createGain(); this.sfx.connect(this.master);
    // Bus de los dados: ×2.4 de ganancia con un compresor suave para que suenen con cuerpo sin saturar
    const comp = c.createDynamicsCompressor();
    comp.threshold.value = -12; comp.knee.value = 8; comp.ratio.value = 4;
    comp.attack.value = 0.003; comp.release.value = 0.15; comp.connect(this.sfx);
    this.dice = c.createGain(); this.dice.gain.value = this.DICE_BOOST; this.dice.connect(comp);
    this.music = c.createGain(); this.music.gain.value = 0; this.music.connect(this.master);
    this.filter = c.createBiquadFilter();
    Object.assign(this.filter, {type: "lowpass"}); this.filter.Q.value = 0.7;
    this.filter.frequency.value = this.muffled ? this.MUFFLED_HZ : this.OPEN_HZ;
    this.filter.connect(this.music);
    const el = this.el = document.createElement("audio");
    Object.assign(el, {loop: true, preload: "auto", src: this.MUSIC_URL});
    el.addEventListener("error", () => console.warn("Parqués Cósmico: no se pudo cargar la música", el.error));
    c.createMediaElementSource(el).connect(this.filter);
    this.levels(0);
    this.resume().then(() => this.fadeIn());
  },

  resume() {
    if (!this.ctx) return Promise.resolve();
    const play = () => (this.el ? this.el.play().catch(() => { /* espera otra interacción */ }) : null);
    return this.ctx.resume().then(play, play);
  },

  /** Volumen objetivo de la música según preferencias, silencio y amortiguación. */
  musicTarget() {
    if (this.prefs.mute) return 0;
    return this.prefs.music * this.MUSIC_MAX * (this.muffled ? this.MUFFLED_VOL : 1);
  },

  fadeIn() {
    if (!this.ctx) return;
    const g = this.music.gain, t = this.ctx.currentTime;
    g.cancelScheduledValues(t); g.setValueAtTime(0, t);
    g.linearRampToValueAtTime(this.musicTarget(), t + this.FADE_IN_S);
  },

  /** Aplica sliders y silencio con una rampa corta (sin chasquidos). */
  levels(ramp = 0.12) {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    for (const [node, v] of [[this.music, this.musicTarget()], [this.sfx, this.prefs.mute ? 0 : this.prefs.sfx]]) {
      node.gain.cancelScheduledValues(t);
      node.gain.setValueAtTime(node.gain.value, t);
      node.gain.linearRampToValueAtTime(v, t + ramp);
    }
  },

  /** Música «detrás de la cabina»: paso-bajos y volumen bajan/suben en 350 ms. */
  muffle(on) {
    if (on === this.muffled) return;
    this.muffled = on;
    if (!this.ctx) return;
    const t = this.ctx.currentTime, f = this.filter.frequency, g = this.music.gain;
    f.cancelScheduledValues(t); f.setValueAtTime(Math.max(20, f.value), t);
    f.exponentialRampToValueAtTime(on ? this.MUFFLED_HZ : this.OPEN_HZ, t + this.MUFFLE_S);
    g.cancelScheduledValues(t); g.setValueAtTime(g.value, t);
    g.linearRampToValueAtTime(this.musicTarget(), t + this.MUFFLE_S);
  },

  set(key, value) {
    this.prefs[key] = value; this.save(); this.levels();
    document.dispatchEvent(new CustomEvent("sound:prefs"));
  },
  toggleMute() { this.set("mute", !this.prefs.mute); },

  /** Pestaña oculta: se suspende todo (no gasta CPU ni suena de fondo). */
  visibility() {
    if (!this.ctx) return;
    if (document.hidden) { this.el.pause(); this.ctx.suspend(); } else this.resume();
  },
};

Sound.load();
for (const ev of ["pointerdown", "keydown", "touchend"])
  document.addEventListener(ev, () => Sound.unlock(), {capture: true, passive: true});
document.addEventListener("visibilitychange", () => Sound.visibility());
