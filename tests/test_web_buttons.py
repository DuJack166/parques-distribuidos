# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_web_buttons.py – Botones de acción del cliente web sin `disabled`.
"""Regresión: en Safari y Firefox un botón que se deshabilita al pulsarlo y
se rehabilita con el cursor encima no recibe el siguiente clic hasta mover
el ratón (no dejaba lanzar el 2.º intento ni añadir otro Bot).  Por eso
«Lanzar dados», «Añadir Bot», «Iniciar Partida», «Registrarse», «Iniciar
Sesión» y «Unirse» se apagan con ``UI.setOff`` (clase ``off`` +
``aria-disabled``) y cada acción
valida su condición; además el panel reserva el alto de los textos que
cambian para que «Lanzar dados» no se mueva bajo el cursor."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent / "client_web"
BUTTONS = ["btn-roll", "btn-bot-add", "btn-start", "btn-register", "btn-login",
           "btn-join-private"]


def _read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("button", BUTTONS)
def test_action_buttons_never_use_the_disabled_attribute(button):
    tag = re.search(rf'<button[^>]*id="{button}"[^>]*>', _read("index.html") + _read("hud_markup.js"))
    assert tag and not re.search(r"\sdisabled\b", tag.group(0))
    for js in WEB.glob("*.js"):
        assert not re.search(rf'\$\("{button}"\)\.disabled\s*=', js.read_text("utf-8")), js.name


def test_setoff_marks_the_button_without_disabling_it():
    ui = _read("ui.js")
    body = ui[ui.index("setOff(el, off)"):].split("\n", 1)[0]
    assert 'classList.toggle("off"' in body and "aria-disabled" in body
    assert "disabled =" not in body
    assert "button.off" in _read("style.css")


def test_each_action_checks_its_own_condition():
    app, bots = _read("app.js"), _read("lobby_bots.js")
    roll = app[app.index("  roll() {"):app.index("  move(idx")]
    assert "S.canRoll()" in roll and "S.rollAt" in roll
    add = bots[bots.index("  add() {"):bots.index("  failed() {")]
    assert "Bots.busy" in add and "Bots.full" in add and "setTimeout" in add
    account, rooms = _read("account.js"), _read("rooms.js")
    register = account[account.index("  submitRegister(e) {"):account.index("  // ── Inicio de sesión")]
    assert "p1.length < 6" in register and "p1 !== p2" in register    # ≥ 6 y coinciden
    assert "Account.name.ok" in register                              # nombre libre en la base
    login = account[account.index("  submitLogin(e) {"):account.index("  // ── Respuestas")]
    assert "name && pass" in login
    start = rooms[rooms.index("  start() {"):rooms.index("// ── Mensajes del servidor")]
    assert "< 2" in start
    assert "code.length !== 4" in rooms[rooms.index("  joinByCode(e) {"):rooms.index("  copyCode() {")]


def test_roll_button_does_not_move_under_the_cursor():
    html = _read("index.html") + _read("hud_markup.js")    # el HUD de la partida lo inserta hud_markup.js
    css, ui = _read("style.css"), _read("ui.js")
    for elem in ("turn-timer", "jail-attempts", "dice-remaining"):
        tag = re.search(rf'<[a-z]+[^>]*id="{elem}"[^>]*>', html)
        assert tag and "hidden" not in tag.group(0)          # siempre ocupan su alto
        assert not re.search(rf'\$\("{elem}"\)\.hidden|{elem.split("-")[0]}\.hidden', ui)
    assert re.search(r"\.dice-status\s*{[^}]*min-height", css)
    assert re.search(r"\.turn-timer\s*{[^}]*min-height", css)
    assert re.search(r"\.lock\s*{[^}]*min-height", css)


def test_space_key_never_scrolls_and_ignores_key_repeat():
    app = _read("app.js")
    handler = app[app.index('document.addEventListener("keydown"'):app.index("setInterval(")]
    assert "e.preventDefault()" in handler and "e.repeat" in handler
    assert "chat-input" in handler                 # chat vacío: Espacio también lanza


# ── Pantallas del flujo nuevo (portada, cuenta, menús, salas) ────────

def test_all_screens_exist():
    html = _read("index.html")
    for view in ("landing", "register", "login", "menu", "play", "public",
                 "private", "room", "instructions", "options"):
        assert f'id="view-{view}"' in html, view
    for label in ("Registrarse", "Iniciar Sesión", "Jugar en Sala Pública",
                  "Jugar en Sala Privada", "Jugar con Aliens", "Crear Sala",
                  "Unirse a una Sala", "Audio y controles", "Movimiento de fichas",
                  "Cerrar sesión", "Iniciar Partida"):
        assert label in html, label
    assert html.count("data-eye=") == 3          # ojo en las 3 contraseñas


def test_password_is_never_stored_in_the_browser():
    account = _read("account.js")
    store = account[account.index("  onAuthOk(p) {"):account.index("  onAuthFail(p) {")]
    assert "token: p.token" in store and "password" not in store
    assert "localStorage.setItem" in account


def test_welcome_and_instructions_cover_the_rules():
    content = _read("content.js")
    about = content[content.index("about: `"):content.index("instructions: `")]
    for text in ("¿Qué es el Parqués?", "Tu misión cósmica", "nave de escape", "Saca pares",
                 "SEGURO", "Captura", "Instrucciones"):          # presentación para jugadores nuevos
        assert text in about, text
    assert "RULES.map" in content and "rulesCards(" in content   # Instrucciones = rules_data.js
    rules = _read("rules_data.js")
    for text in ("96 casillas", "Tiro inicial", "3 intentos", "1-1 o 6-6", "se queda",
                 "tres pares seguidos", "pasillo de color", "cuenta exacta", "no hay barreras",
                 "Fases de destrucción", "Recomendador IA", "Clic / Toque", "Arrastrar", "Berkeley"):
        assert text in rules, text


@pytest.mark.parametrize("name", ["index.html", "style.css", "screens.css",
                                  "app.js", "account.js", "rooms.js", "nav.js",
                                  "content.js", "ui.js", "render.js",
                                  "board_geometry.js", "lobby_bots.js",
                                  "vote.js", "chat.js", "cosmic.css", "cosmic_fx.css",
                                  "cosmic_state.js", "token_anim.js", "board_skin.js",
                                  "cosmos_art.js", "cosmos.js", "ship_art.js",
                                  "deck_art.js", "ship_fx.js", "ship.js", "escape.js"])
def test_web_files_stay_under_250_lines(name):
    assert len(_read(name).splitlines()) < 250


def test_session_is_kept_only_if_the_player_asks():
    """«Mantener la sesión iniciada en este PC»: desmarcada por defecto en ambos formularios;
    sin marcar, el token va a sessionStorage (se pierde al cerrar la pestaña)."""
    html, account = _read("index.html"), _read("account.js")
    for pre in ("reg", "login"):
        tag = html[html.index(f'id="{pre}-remember"') - 60:html.index(f'id="{pre}-remember"') + 40]
        assert 'type="checkbox"' in tag and "checked" not in tag.replace('type="checkbox"', "")
        assert f'Account.remember = $("{pre}-remember").checked' in account
    assert "Mantener la sesión iniciada en este PC" in html
    store = account[account.index("  store(a) {"):account.index("  drop() {")]
    assert "if (a.remember) localStorage.setItem" in store and "else sessionStorage.setItem" in store
    assert "localStorage.removeItem(this.OLD)" in account          # sesiones v2 (sin elegir) se descartan
