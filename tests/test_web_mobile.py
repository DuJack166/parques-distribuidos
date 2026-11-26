# Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
# tests/test_web_mobile.py – Partida cómoda en el celular (mobile.css / mobile.js).
"""Regresión del diseño para celular: el dock y la columna horizontal se
cargan al final, la página permite zoom, los campos no hacen zoom en iOS,
los toques con el dedo tienen un radio generoso y en el celular los efectos
de fondo son más livianos.  La verificación visual se hizo en Chrome con
emulación táctil (iPhone vertical y horizontal)."""
from __future__ import annotations

import re
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "client_web"


def _read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


def test_mobile_files_load_last_and_viewport_allows_zoom():
    html = _read("index.html")
    assert html.rindex("mobile.css") > html.rindex('rel="stylesheet"') - 200
    assert html.rindex("/static/mobile.js") > html.rindex("/static/app.js")
    viewport = re.search(r'name="viewport" content="([^"]+)"', html).group(1)
    assert "viewport-fit=cover" in viewport
    assert "user-scalable=no" not in viewport and "maximum-scale" not in viewport


def test_dock_layouts_for_portrait_and_landscape():
    css = _read("mobile.css")
    assert "(orientation: portrait) and (max-width: 820px)" in css
    assert "(orientation: landscape) and (max-height: 540px)" in css
    assert "100dvh" in css and "safe-area-inset-bottom" in css
    assert re.search(r"font-size:\s*16px", css)              # sin zoom de iOS al escribir
    assert "overscroll-behavior: none" in css                # sin «tirar para recargar» en partida
    assert len(css.splitlines()) < 250 and len(_read("mobile.js").splitlines()) < 250


def test_finger_taps_get_a_bigger_hit_radius():
    render, click = _read("render.js"), _read("move_click.js")
    assert 'e.pointerType === "mouse" ? 0' in render
    assert "Math.max(t.r + 12, touchSlop)" in render
    assert "touchSlop" in click


def test_wake_lock_no_vibration_and_lite_effects():
    js = _read("mobile.js")
    assert 'navigator.wakeLock.request("screen")' in js
    assert "vibrate" not in js and "set-vibe" not in js    # se quitó a pedido del usuario
    assert "const LITE" in _read("prefs.js")
    for name in ("cosmos.js", "menu_dice.js", "menu_fx.js", "button_fx.js", "ship_fx.js"):
        assert "LITE" in _read(name), name


def test_keyboard_does_not_rebuild_the_background():
    """Regresión (celular): con ``interactive-widget=resizes-content`` el teclado
    redimensionaba la página decenas de veces y cada vez se reconstruían los
    lienzos de pantalla completa; el navegador se congelaba (teclado negro).
    Ahora el viewport usa el comportamiento por defecto, el ajuste espera a que
    el tamaño se asiente y, escribiendo, el fondo queda quieto."""
    assert "interactive-widget" not in _read("index.html")
    fx, mobile = _read("menu_fx.js"), _read("mobile.js")
    assert "setTimeout(() => this.refit(), 220)" in fx and "this.typing" in fx
    assert "setTimeout(() => this.resize(), 220)" in _read("button_fx.js")
    assert "MenuFX.typing = true" in mobile and "Cosmos.pause(true)" in mobile
