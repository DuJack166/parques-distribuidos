// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/account.js – Cuenta recordada en localStorage (nombre + token de sesión).
// El PIN nunca se guarda en el navegador: tras validarlo, el servidor entrega un
// token aleatorio que permite volver a entrar sin escribir el PIN.
"use strict";

const Account = {
  KEY: "parques.account.v1",
  current: null,  // {username, token}

  load() {
    try {
      const a = JSON.parse(localStorage.getItem(this.KEY) || "null");
      return a && a.username && a.token ? a : null;
    } catch (e) { return null; }
  },
  store(a) { try { localStorage.setItem(this.KEY, JSON.stringify(a)); } catch (e) { /* modo privado */ } },
  wipe() { try { localStorage.removeItem(this.KEY); } catch (e) { /* modo privado */ } },

  init() {
    this.current = this.load();
    if (this.current) $("username").value = this.current.username;
    this.render();
  },

  render() {
    const a = this.current;
    $("account-chip").hidden = !a;
    $("name-fields").hidden = !!a;
    if (a) $("account-name").textContent = a.username;
    UI.validateLogin();
  },

  // Credenciales para AUTH_LOGIN: token guardado o PIN escrito
  credentials() {
    return this.current ? {token: this.current.token} : {pin: $("pin").value.trim()};
  },
  pinOk() { return !!this.current || /^\d{4}$/.test($("pin").value.trim()); },

  onAuthOk(p) {
    if (p.token) {
      this.current = {username: p.username, token: p.token};
      this.store(this.current);
    }
    $("pin").value = "";
    if (p.new_user) UI.toast(`Cuenta creada: recuerda tu PIN, ${p.username}`, "ok");
    this.render();
  },

  onAuthFail(p) {
    if (p.token_invalid) {  // token revocado o de otra base: pedir PIN
      this.current = null; this.wipe(); this.render();
    }
    if (p.field === "pin") { $("pin").value = ""; $("pin").focus(); }
  },

  // «Cambiar de cuenta»: revoca el token en el servidor y limpia el navegador
  logout() {
    if (this.current) App.send("AUTH_FORGET", {token: this.current.token});
    this.current = null; this.wipe();
    $("username").value = ""; $("pin").value = ""; $("lobby-error").textContent = "";
    this.render(); $("username").focus();
  },
};
