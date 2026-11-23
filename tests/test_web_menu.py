# Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
# tests/test_web_menu.py – Portada y menús «Parqués Cósmico»: sin emojis, capas de fondo que
# no bloquean clics, agujero negro solo sin sesión y lluvia de dados solo con sesión.
from __future__ import annotations

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent / "client_web"
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿️]")


def _read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


def _section(html: str, start: str, end: str) -> str:
    return html[html.index(start):html.index(end)]


def test_landing_menus_and_topbar_have_no_emojis():
    html = _read("index.html")
    menus = _section(html, "<head>", "<!-- Salas públicas -->")
    assert not EMOJI.findall(menus), EMOJI.findall(menus)
    about = _section(_read("content.js"), "about: `", "instructions: `")
    assert not EMOJI.findall(about)
    assert not EMOJI.findall(_section(_read("account.js"), "toggleEye(btn)", "},\n};"))


def test_menu_icons_are_svg_and_every_icon_exists():
    html = _read("index.html") + _read("content.js") + _read("rules_data.js") + _read("prefs.js")
    icons = _read("menu_icons.js") + _read("menu_icons2.js")
    names = set(re.findall(r'data-icon="(\w+)"', html))
    assert {"play", "book", "gear", "globe", "key", "bot", "back", "stats", "logout", "avatar", "ship"} <= names
    for name in names - {"ship"}:
        assert re.search(rf"\b{name}: `", icons), name
    assert "<svg" in icons and "flame" in icons


@pytest.mark.parametrize("selector", ["#menu-fx", "#cosmos"])
def test_background_layers_never_take_clicks(selector):
    css = _read("menu_hud.css") + _read("cosmic.css")
    rule = re.search(re.escape(selector) + r"\s*\{[^}]*\}", css).group(0)
    assert "pointer-events: none" in rule


def test_black_hole_only_without_session_and_dice_only_with_session():
    fx = _read("menu_fx.js")
    modes = dict(re.findall(r'(\w+): "(hole|dice)"', fx[fx.index("MODES"):fx.index("init()")]))
    assert {v for k, v in modes.items() if k in ("landing", "register", "login")} == {"hole"}
    assert {v for k, v in modes.items() if k in ("menu", "play")} == {"dice"}
    assert "game" not in modes and 'getElementById("shell").hidden' in fx   # en la partida: capa apagada
    assert "MenuFX.view(view)" in _read("nav.js")
    assert "requestAnimationFrame" in fx and "document.hidden" in fx and "prefers-reduced-motion" in fx


def test_title_is_centered_in_the_menu_not_in_the_topbar_corner():
    css = _read("menu_hud.css") + _read("menu_hero.css")
    assert 'body[data-view="menu"] #menu-hero' in css
    assert re.search(r'body\[data-view="menu"\] #topbar \.brand[^{]*\{\s*visibility: hidden', css)


@pytest.mark.parametrize("name", ["menu_fx.js", "menu_dice.js", "menu_icons.js", "menu_hud.css", "menu_hero.css"])
def test_new_menu_files_stay_under_250_lines_with_ai_header(name):
    text = _read(name)
    assert len(text.splitlines()) < 250
    assert "asistencia de IA" in text.splitlines()[0]


# ── Pulido: recortes, nave fuera, fondo en todo el menú, dados más lentos, transiciones ──

def test_ringed_planets_get_room_for_their_rings_and_glows_fade_out():
    art = _read("cosmos_art.js")
    assert re.search(r"S = R \* \(P\.ring \? 3\.[5-9]", art)            # anillo hasta 1.91R
    assert "x = r + rnd() * (W - 2 * r)" in art                          # nubes dentro del lienzo
    assert art.count("return fadeEdges(") >= 2                           # galaxia y nebulosa (los planetas ya no se desenfocan)
    assert "rgba(0,0,0,0)" in art[art.index("function fadeEdges"):]


def test_no_ship_over_the_titles():
    html = _read("index.html")
    landing = _section(html, '<section id="view-landing"', "<!-- Registro -->")
    hero = _section(html, '<div id="menu-hero"', "</div>")
    assert 'data-icon="ship"' not in landing and 'data-icon="ship"' not in hero
    assert 'class="hole-anchor"' in landing and ".hole-anchor" in _read("menu_fx.js")


def test_dice_rain_covers_every_signed_in_menu_view():
    fx = _read("menu_fx.js")
    modes = dict(re.findall(r'(\w+): "(hole|dice)"', fx[fx.index("MODES"):fx.index("init()")]))
    for view in ("menu", "play", "public", "private", "room", "instructions", "options"):
        assert modes.get(view) == "dice", view


def test_dice_fall_slower_and_a_shooting_star_crosses_now_and_then():
    dice = _read("menu_dice.js")
    base, per_z = map(float, re.search(r"v: (\d+) \+ z \* (\d+)", dice).groups())
    assert base + per_z <= 200                                           # antes 70 + 320
    assert "shoot: true" in dice and "nextShot = 6 + Math.random() * 8" in dice


def test_space_has_twinkle_dust_hazy_far_and_sharp_near_planets_in_lanes():
    cosmos, art = _read("cosmos.js"), _read("cosmos_art.js")
    assert "dustTile(" in cosmos and '"far"' in cosmos and '"near"' in cosmos
    assert "hd: d > 0.6" in cosmos and "haze: 0.5 * (1 - d)" in cosmos  # profundidad: cerca nítido, lejos brumoso
    assert "NEAR_RES" not in art and "rimLight(" in art                 # sin desenfoque horneado
    assert "laneFree(" in cosmos and "this.lanes.delete(lane)" in cosmos  # carriles: nunca se cruzan
    assert "Math.min(W, H) * 0.1" in cosmos and "depthPlanet(d, 14, 48" in cosmos   # sin planetas gigantes
    assert cosmos.count("opacity: 0.") >= 2 and 'scale: "1.06"' in cosmos   # titileo y respiración
    assert "filter" not in cosmos                                        # desenfoque horneado, no por cuadro


def test_account_forms_are_centered_with_their_own_entrances():
    css, js = _read("menu_forms.css"), _read("menu_transitions.js")
    assert re.search(r"#view-register, #view-login \{[^}]*align-content: center", css)
    assert ".panel.enter-fade" in css and "enter-fade" in js           # «reducir movimiento»
    assert "BtnFX.reveal(panel)" in js and "BtnFX.burst(b)" in js
    for heavy in ("Burst.nova(", "Cosmos.warp(", "Burst.pulse("):        # efectos grandes retirados
        assert heavy not in js


def test_account_button_effects_are_subtle_and_never_clipped():
    css, fx, html = _read("menu_hud.css"), _read("button_fx.js"), _read("index.html")
    assert re.search(r"#fx-burst \{[^}]*position: fixed; inset: 0;[^}]*pointer-events: none; overflow: visible", css)
    assert 'id="fx-burst"' in html and "duration: 280" in fx and "ms: 240" in fx
    assert "grow = e * 10" in fx and "spark(" not in fx                 # realce fino, sin partículas


@pytest.mark.parametrize("name", ["menu_transitions.js", "menu_forms.css", "cosmos.js", "cosmos_art.js"])
def test_polish_files_stay_under_250_lines_with_ai_header(name):
    text = _read(name)
    assert len(text.splitlines()) < 250 and "asistencia de IA" in text.splitlines()[0]
