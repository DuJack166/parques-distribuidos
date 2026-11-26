// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/account.js – Cuenta: registro, inicio de sesión, sesión recordada y cierre.
// La contraseña nunca se guarda en el navegador: tras validarla, el servidor entrega un
// token aleatorio.  Si el jugador marca «Mantener la sesión iniciada en este PC» el token va a
// localStorage (la cuenta carga sola al volver); si no, a sessionStorage: sobrevive a recargar
// la pestaña, pero al cerrarla la sesión termina y la próxima visita empieza en la portada.
// El servidor valida todo de nuevo (nombre único en la base de datos, mínimo 6 caracteres).
"use strict";

const Account = {
  KEY: "parques.account.v3", OLD: "parques.account.v2",   // v2: sesiones guardadas sin preguntar
  stored: null,                          // {username, token, remember}
  remember: null,                        // casilla marcada en el último envío (null: inicio con token)
  name: {value: "", ok: false},          // último nombre comprobado en el servidor
  timer: null,

  load() {
    try {
      localStorage.removeItem(this.OLD);   // antes se recordaba siempre: ahora se elige al entrar
      const a = JSON.parse(localStorage.getItem(this.KEY) || sessionStorage.getItem(this.KEY) || "null");
      return a && a.username && a.token ? a : null;
    } catch (e) { return null; }
  },
  store(a) {
    try {
      this.drop();
      if (a.remember) localStorage.setItem(this.KEY, JSON.stringify(a));   // este PC, hasta «Cerrar sesión»
      else sessionStorage.setItem(this.KEY, JSON.stringify(a));            // solo esta pestaña
    } catch (e) { /* modo privado */ }
  },
  drop() { try { localStorage.removeItem(this.KEY); sessionStorage.removeItem(this.KEY); } catch (e) { /* modo privado */ } },
  wipe() { this.stored = null; this.drop(); },

  clean: s => s.trim().split(/\s+/).join(" "),
  hint(id, text, ok) {
    const el = $(id);
    el.textContent = text;
    el.className = "hint" + (text && ok !== undefined ? (ok ? " ok" : " bad") : "");
  },

  /** WebSocket abierto: entra sola con la sesión guardada o muestra la portada. */
  onOpen() {
    this.stored = this.load();
    if (!this.stored) return Nav.go("landing");
    $("loading-text").textContent = "Cargando tu sesión…";
    App.send("AUTH_LOGIN", {username: this.stored.username, token: this.stored.token});
  },

  // ── Registro: validación en vivo ────────────────────────────────
  onNameInput() {
    const name = Account.clean($("reg-user").value);
    clearTimeout(Account.timer);
    Account.name = {value: name.toLowerCase(), ok: false};
    Account.hint("reg-user-hint", name ? "Comprobando disponibilidad…" : "");
    if (name) Account.timer = setTimeout(() => App.send("AUTH_CHECK", {username: name}), 300);
    Account.validateRegister();
  },
  onCheck(p) {   // AUTH_CHECK_RESULT: respuesta de la base de datos
    if ((p.username || "").toLowerCase() !== Account.clean($("reg-user").value).toLowerCase()) return;
    Account.name = {value: p.username.toLowerCase(), ok: !!p.available};
    Account.hint("reg-user-hint", p.available ? "✓ Nombre disponible" : `✗ ${p.reason}`, !!p.available);
    Account.validateRegister();
  },
  validateRegister() {
    const p1 = $("reg-pass").value, p2 = $("reg-pass2").value;
    Account.hint("reg-pass-hint", !p1 ? "" : p1.length < 6
      ? `✗ Mínimo 6 caracteres (faltan ${6 - p1.length})` : "✓ Contraseña válida", p1.length >= 6);
    Account.hint("reg-pass2-hint", !p2 ? "" : p1 !== p2
      ? "✗ Las contraseñas no coinciden" : "✓ Las contraseñas coinciden", p1 === p2);
    const ok = Account.name.ok && p1.length >= 6 && p1 === p2;
    UI.setOff($("btn-register"), !ok);
    return ok;
  },
  submitRegister(e) {
    e.preventDefault();
    const name = Account.clean($("reg-user").value), p1 = $("reg-pass").value, p2 = $("reg-pass2").value;
    const error = !name ? "Escribe un nombre de usuario"
      : p1.length < 6 ? "La contraseña debe tener mínimo 6 caracteres"
      : p1 !== p2 ? "Las contraseñas no coinciden"
      : !Account.name.ok ? "Elige un nombre de usuario disponible" : "";
    $("reg-error").textContent = error;
    if (error) return;
    Account.remember = $("reg-remember").checked;
    App.send("AUTH_REGISTER", {username: name, password: p1});
  },

  // ── Inicio de sesión ────────────────────────────────────────────
  validateLogin() {
    UI.setOff($("btn-login"), !(Account.clean($("login-user").value) && $("login-pass").value));
  },
  submitLogin(e) {
    e.preventDefault();
    const name = Account.clean($("login-user").value), pass = $("login-pass").value;
    $("login-error").textContent = name && pass ? "" : "Escribe tu usuario y tu contraseña";
    if (!name || !pass) return;
    Account.remember = $("login-remember").checked;
    App.send("AUTH_LOGIN", {username: name, password: pass});
  },

  // ── Respuestas del servidor ─────────────────────────────────────
  onAuthOk(p) {
    S.authed = true; S.myUser = p.username;
    const remember = this.remember ?? !!(this.stored && this.stored.remember);   // con token: lo elegido antes
    this.stored = {username: p.username, token: p.token, remember};
    this.store(this.stored);
    this.remember = null;
    $("reg-remember").checked = $("login-remember").checked = false;
    $("profile-name").textContent = p.username;
    for (const id of ["reg-user", "reg-pass", "reg-pass2", "login-user", "login-pass"]) $(id).value = "";
    Account.clearCode();   // el código de otra cuenta no queda escrito
    for (const id of ["reg-user-hint", "reg-pass-hint", "reg-pass2-hint"]) Account.hint(id, "");
    $("reg-error").textContent = $("login-error").textContent = "";
    Account.validateRegister(); Account.validateLogin();
    if (p.new_user) UI.toast(`¡Cuenta creada! Bienvenido, ${p.username}`, "ok");
    if (!p.resume) Nav.go("menu");   // con partida en curso llega GAME_RESUME (resume.js)
  },
  onAuthFail(p) {
    if (p.token_invalid) {   // token revocado o de otra base: volver a iniciar sesión
      this.wipe(); Nav.go("landing");
      return UI.toast(p.reason || "Inicia sesión de nuevo", "warn");
    }
    const register = Nav.current === "register";
    $(register ? "reg-error" : "login-error").textContent = p.reason || "No se pudo iniciar sesión";
    if (register && p.field === "username") {
      Account.name.ok = false;
      Account.hint("reg-user-hint", `✗ ${p.reason}`, false);
      Account.validateRegister();
    }
    if (!register && p.field === "password") { $("login-pass").value = ""; $("login-pass").focus(); Account.validateLogin(); }
    if (Nav.current === "loading") Nav.go("landing");
  },

  /** «Cerrar sesión»: revoca el token en el servidor y limpia el navegador. */
  logout() {
    App.send("AUTH_LOGOUT", {token: this.stored ? this.stored.token : ""});
    this.wipe();
    S.authed = false; S.myUser = "";
    App.resetLocal(); Chat.reset(); Vote.update(null);
    Account.clearCode();
    Nav.go("landing");
  },

  /** Vacía el código de sala privada (cada cuenta debe escribirlo de nuevo). */
  clearCode() { $("join-code").value = ""; Rooms.onCodeInput(); },

  /** Botón del ojo: muestra u oculta la contraseña de su campo. */
  toggleEye(btn) {
    const input = $(btn.dataset.eye), show = input.type === "password";
    input.type = show ? "text" : "password";
    btn.innerHTML = Icons.svg(show ? "eyeOff" : "eye");
    btn.setAttribute("aria-pressed", String(show));
    input.focus();
  },
};

App.handlers.AUTH_OK = p => Account.onAuthOk(p);
App.handlers.AUTH_FAIL = p => Account.onAuthFail(p);
App.handlers.AUTH_CHECK_RESULT = p => Account.onCheck(p);

document.addEventListener("DOMContentLoaded", () => {
  $("reg-user").addEventListener("input", Account.onNameInput);
  $("reg-pass").addEventListener("input", Account.validateRegister);
  $("reg-pass2").addEventListener("input", Account.validateRegister);
  $("register-form").addEventListener("submit", Account.submitRegister);
  $("login-user").addEventListener("input", Account.validateLogin);
  $("login-pass").addEventListener("input", Account.validateLogin);
  $("login-form").addEventListener("submit", Account.submitLogin);
  $("btn-logout").addEventListener("click", () => Account.logout());
  document.addEventListener("click", e => {
    const b = e.target.closest("[data-eye]");
    if (b) Account.toggleEye(b);
  });
});
