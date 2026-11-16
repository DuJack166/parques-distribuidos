# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_web_buttons.py – Botones de acción del cliente web sin `disabled`.
"""Regresión: en Safari y Firefox un botón que se deshabilita al pulsarlo y
se rehabilita con el cursor encima no recibe el siguiente clic hasta mover
el ratón (no dejaba lanzar el 2.º intento ni añadir otro Bot).  Por eso
«Lanzar dados», «Añadir Bot», «Iniciar partida» y «Entrar a la sala» se
apagan con ``UI.setOff`` (clase ``off`` + ``aria-disabled``) y cada acción
valida su condición; además el panel reserva el alto de los textos que
cambian para que «Lanzar dados» no se mueva bajo el cursor."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent / "client_web"
BUTTONS = ["btn-roll", "btn-bot-add", "btn-start", "btn-connect"]


def _read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("button", BUTTONS)
def test_action_buttons_never_use_the_disabled_attribute(button):
    tag = re.search(rf'<button[^>]*id="{button}"[^>]*>', _read("index.html"))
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
    assert "Account.pinOk()" in app[app.index("  login() {"):app.index("  roll() {")]


def test_roll_button_does_not_move_under_the_cursor():
    html, css, ui = _read("index.html"), _read("style.css"), _read("ui.js")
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
