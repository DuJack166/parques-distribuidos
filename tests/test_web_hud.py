# Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
# tests/test_web_hud.py – HUD flotante de la partida: mismos ids para la lógica, sin emojis,
# reloj de Berkeley dentro de Configuración, dados 3D con el valor del servidor, tablero
# que deja libres las zonas laterales y salida de la partida que vuelve al menú.
from __future__ import annotations

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent / "client_web"
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿️]")


def _read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


IDS = ["btn-roll", "die1", "die2", "turn-name", "turn-lock", "turn-timer", "card-ia", "rec-text", "btn-ia",
       "chat-log", "chat-form", "chat-input", "event-log", "game-players", "clock-time", "clock-offset",
       "clock-source", "btn-stats", "panel", "crown-banner", "dice-owner", "dice-remaining", "jail-attempts"]


@pytest.mark.parametrize("ident", IDS)
def test_hud_keeps_every_id_the_game_logic_uses(ident):
    markup = _read("hud_markup.js")
    assert markup.count(f'id="{ident}"') == 1, ident
    assert f'id="{ident}"' not in _read("index.html")          # sin duplicados


def test_hud_runs_before_the_scripts_that_bind_its_ids():
    html = _read("index.html")
    first = html.index("/static/hud_markup.js")
    for script in ("ui.js", "app.js", "chat.js", "recommend.js", "stats.js"):
        assert first < html.index(f"/static/{script}"), script


@pytest.mark.parametrize("name", ["hud_markup.js", "hud.js", "dice3d.js", "ui.js", "recommend.js", "app.js",
                                  "game_hud.css", "game_dice.css"])
def test_game_screen_has_no_emojis(name):
    assert not EMOJI.findall(_read(name)), EMOJI.findall(_read(name))


def test_modals_have_no_emojis():
    modals = _read("content.js").split("modals: `", 1)[1]
    assert not EMOJI.findall(modals)


def test_berkeley_clock_lives_inside_settings():
    markup = _read("hud_markup.js")
    settings = markup[markup.index('id="settings-modal"'):markup.index('id="history-modal"')]
    for ident in ("clock-time", "clock-offset", "clock-source", "clock-led"):
        assert f'id="{ident}"' in settings
    assert "Algoritmo de Berkeley" in settings


def test_dice_land_on_the_server_value():
    dice = _read("dice3d.js")
    orient = dict(re.findall(r"(\d): \[(-?\d+, -?\d+)\]", dice[dice.index("ORIENT"):dice.index("FACES")]))
    assert sorted(orient) == list("123456")
    faces = dict(re.findall(r"\[(\d), \"(rotate[XY]\(-?\d+deg\))\"\]", dice))
    # La rotación del cubo deshace la de su cara: la cara del valor queda al frente.
    for v, tf in faces.items():
        axis, deg = re.match(r"rotate([XY])\((-?\d+)deg\)", tf).groups()
        rx, ry = map(int, orient[v].split(", "))
        if axis == "X":
            assert (rx + int(deg)) % 360 == 0 and ry == 0, v
        else:
            assert (ry + int(deg)) % 360 == 0 and rx == 0, v
    assert "Dice3D.show(d, animate)" in _read("ui.js")
    assert "el.dataset.value = v" in dice


def test_board_leaves_room_for_both_side_zones():
    css = _read("cosmic.css")
    # Las alas llegan a .6512·bw del centro: a cada lado quedan ≥ 220 px de panel + 16 px de aire
    assert "calc((100vw - 2 * (12px + 16px + 220px)) / 1.3024)" in css
    assert "--side: min(328px, calc(50vw - var(--bw) * .6512 - 20px))" in css
    hud = _read("game_hud.css")
    assert re.search(r"\.hud-left, \.hud-right \{[^}]*width: calc\(var\(--side\) - 8px\)", hud)


def test_leaving_the_game_returns_to_the_menu_screens():
    hud = _read("hud.js")
    assert 'App.send("ROOM_LEAVE")' in hud
    assert re.search(r"App\.handlers\.ROOM_LEFT = p => \{[^}]*left\(p\); UI\.screen\(\"shell\"\)", hud)


@pytest.mark.parametrize("name", ["hud_markup.js", "hud.js", "dice3d.js", "game_hud.css", "game_dice.css"])
def test_hud_files_stay_under_250_lines_with_ai_header(name):
    text = _read(name)
    assert len(text.splitlines()) < 250 and "asistencia de IA" in text.splitlines()[0]


# ── Ajustes: eventos a la derecha, alarma sutil, salir y «Cómo jugar» en Configuración ──

def test_live_events_sit_bottom_right_and_chat_alone_bottom_left():
    markup = _read("hud_markup.js")
    left = markup[markup.index('class="hud-left"'):markup.index('class="hud-right"')]
    right = markup[markup.index('class="hud-right"'):markup.index("</aside>")]
    assert 'id="event-log"' in right and 'id="btn-history"' in right
    assert 'id="event-log"' not in left and 'id="btn-chat"' in left
    assert right.index('id="card-ia"') < right.index('id="event-log"')    # debajo del recomendador
    css = _read("game_hud.css")
    assert re.search(r"\.hud-right \.feed \{[^}]*margin-top: auto[^}]*width: calc\(var\(--side\) - 8px\)", css)


def test_destruction_alarm_is_thin_and_breathes_slowly():
    css = _read("cosmic_fx.css")
    rule = re.search(r"#alarm \{[^}]*\}", css).group(0)
    blur = max(int(b) for b in re.findall(r"inset 0 0 (\d+)px", rule))
    secs = float(re.search(r"animation: alarm ([\d.]+)s ease-in-out", rule).group(1))
    assert blur <= 40 and secs >= 4
    peak = max(float(x) for x in re.findall(r"opacity: ([\d.]+)", re.search(r"@keyframes alarm \{.*\}", css).group(0)))
    assert peak <= .75


def test_settings_offers_leave_and_how_to_play():
    markup, hud = _read("hud_markup.js"), _read("hud.js")
    settings = markup[markup.index('id="settings-modal"'):markup.index('id="history-modal"')]
    assert 'id="btn-settings-leave"' in settings and "Salir de la partida" in settings
    assert 'data-tab="howto"' in settings and 'id="set-panel-howto"' in settings
    assert '$("btn-settings-leave")' in hud and 'Hud.open("leave-modal")' in hud
    assert 'if (inGame) Nav.go("menu")' in hud


def test_how_to_play_covers_the_real_rules_without_emojis():
    assert "RULES.map" in _read("howto.js")      # misma fuente que «Instrucciones»
    howto = _read("rules_data.js")
    for text in ("4 fichas", "nave de escape", "3 intentos", "1-1 o 6-6", "máximo 2", "Espacio",
                 "tres pares seguidos", "coronas", "1:30", "SEGURO", "SALIDA", "su Cárcel", "un solo dado",
                 "pasillo de color", "cuenta exacta", "Recomendador IA", "Berkeley", "Chat", "Fases de destrucción"):
        assert text in howto, text
    assert "penaliz" not in howto.lower()          # tres pares es un premio, no un castigo
    assert not EMOJI.findall(howto)
    html = _read("index.html")
    assert html.index("/static/rules_data.js") < html.index("/static/howto.js")
    assert html.index("/static/hud_markup.js") < html.index("/static/howto.js") < html.index("/static/menu_icons.js")


@pytest.mark.parametrize("name", ["howto.js", "game_howto.css"])
def test_howto_files_stay_under_250_lines_with_ai_header(name):
    text = _read(name)
    assert len(text.splitlines()) < 250 and "asistencia de IA" in text.splitlines()[0]


def test_ai_why_is_shown_below_the_engine_advice_without_waiting():
    rec, markup = (open(f"client_web/{n}", encoding="utf-8").read() for n in ("recommend.js", "hud_markup.js"))
    assert 'id="rec-why"' in markup and "hidden" in markup[markup.index('id="rec-why"'):][:60]
    assert "IA redactando" not in rec                          # sin espera visible
    explain = rec[rec.index("  explain(p) {"):rec.index("  apply() {")]
    assert '$("rec-text")' not in explain                     # no reemplaza el consejo del motor
    assert '$("rec-why-text").textContent = p.text' in explain and "¿Por qué? · ${who}" in explain


def test_public_lobby_uses_ready_and_the_ship_arrives():
    html, ready, ship = (open(f"client_web/{n}", encoding="utf-8").read() for n in ("index.html", "ready.js", "ship.js"))
    assert 'id="btn-ready"' in html and 'id="ready-cd"' in html and "/static/ready.js" in html
    assert 'App.send("READY_SET", {ready: !Ready.mine()})' in ready
    assert "Nav.notice(\"Saliste de la sala\"" in ready              # aviso al ser sacado
    assert 'after("GAME_STARTED", () => { Ship.reset(); Ship.arrive(); });' in ship
    assert len(ready.splitlines()) < 250 and "asistencia de IA" in ready.splitlines()[0]


def test_apply_button_survives_the_why_text_at_100_percent_zoom():
    """Regresión: con el «¿Por qué?» de Gemini la tarjeta del Recomendador se
    encogía en la columna (alto fijo) y recortaba «Aplicar jugada».  Ahora cede
    primero el feed de eventos y el texto se desplaza por dentro; la fila del
    botón nunca se encoge (verificado en Chrome a 1280×620 … 1920×1080)."""
    from pathlib import Path
    css = (Path(__file__).resolve().parent.parent / "client_web" / "game_hud.css").read_text("utf-8")
    assert ".hud #card-ia .ia-head, .hud #card-ia .ia-row { flex-shrink: 0; }" in css
    assert ".hud-right .feed { flex-shrink: 50; }" in css
    assert "overflow-y: auto" in css.split(".hud #card-ia #rec-text, .hud #card-ia #rec-why")[1].split("}")[0]


def test_single_die_collapses_the_second_cube():
    """Último tramo: solo gira, aterriza y suena el primer dado; el segundo se
    recoge con una transición (antes giraba oculto y desaparecía de golpe)."""
    from pathlib import Path
    web = Path(__file__).resolve().parent.parent / "client_web"
    js, css = (web / "dice3d.js").read_text("utf-8"), (web / "game_dice.css").read_text("utf-8")
    assert "[0, 1].slice(0, this.count)" in js and 'classList.toggle("single", n === 1)' in js
    assert ".dice-row.single #die2 { width: 0; opacity: 0;" in css
    assert "values.length === 1 ||" in (web / "audio_hooks.js").read_text("utf-8")
