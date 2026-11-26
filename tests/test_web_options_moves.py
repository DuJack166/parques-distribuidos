# Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
# tests/test_web_options_moves.py – Opciones del menú (audio + movimiento), modo Clic / Toque por
# defecto con Arrastrar opcional, dados más fuertes, HUD sin título y Bots del creador en sala privada.
from __future__ import annotations

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent / "client_web"
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


def _read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


def test_options_view_shares_audio_and_move_controls_with_the_game():
    html, hooks, hud = _read("index.html"), _read("audio_hooks.js"), _read("hud_markup.js")
    opts = html[html.index('id="view-options"'):html.index('data-go="menu"><span data-icon="back">', html.index('id="view-options"'))]
    assert "Próximamente" not in html
    for key in ("music", "sfx"):
        assert f'data-audio="{key}"' in opts and f'data-audio="{key}"' in hud
    assert 'data-audio="mute"' not in opts and 'data-audio="mute"' in hud   # Opciones sin «Silenciar todo»
    assert 'data-move-slot="move-seg-menu"' in opts and 'data-move-slot="move-seg-game"' in hud
    assert 'querySelectorAll("[data-audio]")' in hooks and 'Sound.set("mute", el.checked)' in hooks


def test_click_to_move_is_the_default_and_drag_stays_available():
    prefs, render, click = _read("prefs.js"), _read("render.js"), _read("move_click.js")
    assert 'KEY: "parques.move"' in prefs and 'move: "click"' in prefs
    assert 'MODES: ["click", "drag"]' in prefs and "localStorage.setItem(this.KEY" in prefs
    assert "if (MoveClick.on()) return MoveClick.down(mx, my, tk);" in render
    assert "drag = {idx: tk.idx" in render                        # el arrastre sigue intacto
    assert "App.move(this.sel, S.positions[S.myColor][this.sel], opt.dest, opt.dv)" in click
    for label in ('"Dado 1"', '"Dado 2"', '"Suma"'):
        assert label in click
    for t in ("MOVE_OK", "TURN_START", "DICE_RESULT"):
        assert t in click                                         # la selección se limpia
    html = _read("index.html")
    assert html.index("/static/prefs.js") < html.index("/static/hud_markup.js")
    assert html.index("/static/app.js") < html.index("/static/move_click.js") < html.index("/static/board_skin.js")


def test_dice_sound_goes_through_a_louder_compressed_bus():
    audio, sfx = _read("audio.js"), _read("sfx.js")
    boost = float(re.search(r"DICE_BOOST: ([\d.]+)", audio).group(1))
    assert 2 <= boost <= 3 and "createDynamicsCompressor()" in audio
    assert sfx.count("Sound.dice") >= 2                           # golpes y aterrizaje


def test_game_has_no_title_plate_and_side_panels_clear_the_wings():
    assert "hud-plate" not in _read("hud_markup.js") and "PARQUÉS" not in _read("hud_markup.js")
    css = _read("game_hud.css")
    assert ".hud-left { left: 12px; } .hud-right { right: 12px; }" in css
    assert "@container (max-width: 270px)" in _read("game_dice.css")


def test_private_room_host_manages_bots_in_the_lobby_ui():
    bots = _read("lobby_bots.js")
    assert 'room.kind !== "private" || room.host === S.myUser' in bots
    assert "Bots.canManage(room)" in _read("rooms.js")


@pytest.mark.parametrize("name", ["index.html", "rooms.js", "vote.js", "chat.js", "lobby_bots.js",
                                  "content.js", "rules_data.js", "prefs.js", "move_click.js"])
def test_no_generic_emojis_in_the_interface(name):
    assert not EMOJI.findall(_read(name)), name


@pytest.mark.parametrize("name", ["prefs.js", "move_click.js", "rules_data.js", "rules.css", "menu_icons2.js", "token_art.js", "cosmos_art2.js",
                                  "menu_gravity.js", "menu_absorb.js", "token_anim.js", "dice3d.js", "menu_dice.js", "button_fx.js", "render.js", "menu_fx.js", "content.js"])
def test_new_files_stay_under_250_lines_with_ai_header(name):
    text = _read(name)
    assert len(text.splitlines()) < 250 and "asistencia de IA" in text.splitlines()[0]


def test_tokens_are_pawns_with_space_helmets_painted_once():
    art, render = _read("token_art.js"), _read("render.js")
    for part in ("base en arco", "cuerpo cónico", "collar", "cabeza", "Casco de astronauta", "reflejo"):
        assert part in art, part
    assert "TokenArt.sprite(col, label, rq)" in render and "shadowBlur" not in render
    assert "if (!live && sig === lastSig) return;" in render           # tablero quieto: no se repinta
    html = _read("index.html")
    assert html.index("/static/token_art.js") < html.index("/static/render.js")


def test_landing_mute_and_no_duplicate_buttons_in_the_game_bar():
    html, nav, hud = _read("index.html"), _read("nav.js"), _read("hud_markup.js")
    assert 'id="btn-mute-landing"' in html and '["landing", "register", "login"]' in nav
    assert 'id="btn-mute"' not in hud and 'id="btn-leave-game"' not in hud
    assert 'id="btn-settings-leave"' in hud and 'data-audio="mute"' in hud   # siguen en Configuración


def test_instructions_cards_share_one_height_and_back_is_visible():
    content, rules, screens = _read("content.js"), _read("rules.css"), _read("screens.css")
    assert "function rulesFit()" in content and "Nav.enter.instructions = rulesFit" in content
    assert "grid-auto-rows: var(--rule-h, auto)" in rules
    assert re.search(r"\.back \{[^}]*height: 46px;[^}]*border: 1px solid rgba\(103, 232, 249", screens)
    assert '<button class="back" type="button" data-go="menu"><span data-icon="back">' in _read("index.html")


def test_sky_has_more_planet_kinds_asteroids_and_rare_ships():
    art, art2, grav = _read("cosmos_art.js"), _read("cosmos_art2.js"), _read("menu_gravity.js")
    for kind in ("terra:", "mars:", "neptune:", "toxic:", "ringedIce:"):
        assert kind in art, kind
    assert "function paintAsteroid(" in art2 and "this.rockSprites" in grav
    assert "this.ships = [mk()];" in grav and "this.nextShip = 14 + Math.random() * 10;" in grav
    assert "ZONE: {RING: 1.7, DISK: 4.1}," in grav                        # zona = lo dibujado (lente + disco)
    assert "this.inZone(b.x, b.y, b.rim || 0)" in grav and "Math.hypot(dx, dy) < R * RING + rim" in grav
    assert "(dx / a) ** 2 + (dy / b) ** 2 < 1" in grav and "b = R * DISK * Hole.TILT + rim" in grav
    assert "this.step(d, dt, fx" in grav and "Absorb.swallow(" in grav    # el dado-meteorito también cae


@pytest.mark.parametrize("name", ["game_hud.css", "menu_hud.css", "menu_forms.css", "menu_hero.css", "rules.css"])
def test_no_backdrop_blur_over_the_animated_background(name):
    assert "backdrop-filter" not in _read(name), name


def test_sky_planets_that_touch_the_black_hole_are_swallowed():
    """Los planetas del cielo (cosmos.js) que tocan el disco pasan a la física del agujero."""
    cosmos, grav = _read("cosmos.js"), _read("menu_gravity.js")
    assert "*falling()" in cosmos and "take(el)" in cosmos and "this.bodies.add(el)" in cosmos
    assert "f.a.cancel(); f.done();" in cosmos                    # libera carril y contador
    assert "this.seize();" in grav and "for (const o of Cosmos.falling())" in grav
    assert "if (!this.inZone(o.cx, o.cy, o.pr)) continue;" in grav and "Cosmos.take(o.el);" in grav
