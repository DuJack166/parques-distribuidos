# Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
# tests/test_web_audio.py – Audio de Parqués Cósmico: música enlazada y servida como
# audio/mp4, cadena MediaElementSource → lowpass → ganancia, amortiguación de 350 ms con
# rampa exponencial, efectos conectados a eventos reales y controles persistentes.
from __future__ import annotations

import mimetypes
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "client_web"
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿️]")


def _read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


def test_music_file_exists_and_is_served_as_audio_mp4():
    audio = _read("audio.js")
    url = re.search(r'MUSIC_URL: "/static/([^"]+)"', audio).group(1)
    assert (WEB / url).is_file() and " " not in url
    import server.web_gateway  # noqa: F401  (registra el tipo al importar)
    assert mimetypes.guess_type("x.m4a")[0] == "audio/mp4"


def test_music_chain_and_cabin_muffle():
    audio = _read("audio.js")
    assert "createMediaElementSource(el).connect(this.filter)" in audio
    assert 'type: "lowpass"' in audio and "this.filter.connect(this.music)" in audio
    assert "loop: true" in audio
    assert re.search(r"MUFFLED_HZ: (4[5-9]\d|5[0-5]\d)", audio)          # ≈450–550 Hz
    assert "MUFFLED_VOL: 0.6" in audio and "MUFFLE_S: 0.35" in audio and "OPEN_HZ: 20000" in audio
    assert "exponentialRampToValueAtTime(on ? this.MUFFLED_HZ : this.OPEN_HZ" in audio
    for ev in ('"pointerdown"', '"keydown"'):                              # desbloqueo por interacción
        assert ev in audio


def test_pause_panels_muffle_the_music():
    hooks = _read("audio_hooks.js")
    for modal in ("settings-modal", "stats-modal", "history-modal", "leave-modal"):
        assert f'"{modal}"' in hooks
    assert "MutationObserver" in hooks and 'attributeFilter: ["hidden"]' in hooks


def test_sfx_hooks_follow_real_game_events():
    hooks = _read("audio_hooks.js")
    for hook in ('after("MOVE_OK"', 'after("TURN_START"', "H.GAME_OVER =", "Dice3D.tumble =", "Dice3D.show ="):
        assert hook in hooks, hook
    assert "tokenRoute(p.color, p.origin, p.destination)" in hooks       # mismos pasos que token_anim.js
    assert "if (p.captured) Sfx.capture" in hooks
    assert "values[0] === values[1]" in hooks                             # destello de pares


def test_sfx_envelopes_vary_pitch_and_clean_up_nodes():
    sfx = _read("sfx.js")
    assert "exponentialRampToValueAtTime(0.0001" in sfx                   # sin clics al soltar
    assert "vary(f, pct = 0.04)" in sfx                                   # ±4 %
    assert "node.onended" in sfx and "disconnect()" in sfx and "this.live--" in sfx
    for fn in ("hover()", "click()", "sweep(up)", "diceShake()", "diceLand(", "steps(", "capture(", "turnChime()", "win()"):
        assert fn in sfx, fn


def test_audio_controls_persist():
    markup, audio = _read("hud_markup.js"), _read("audio.js")
    settings = markup[markup.index('id="settings-modal"'):markup.index('id="history-modal"')]
    for ident in ("vol-music", "vol-sfx", "set-mute"):
        assert f'id="{ident}"' in settings
    html = _read("index.html")
    assert 'id="btn-mute"' not in markup and 'id="btn-leave-game"' not in markup   # ya están en Configuración
    assert 'id="btn-mute-menu"' in html and 'id="btn-mute-landing"' in html
    assert "localStorage.setItem(this.KEY" in audio and 'KEY: "parques.audio"' in audio


@pytest.mark.parametrize("name", ["audio.js", "sfx.js", "audio_hooks.js"])
def test_audio_files_stay_small_with_ai_header_and_no_emojis(name):
    text = _read(name)
    assert len(text.splitlines()) < 250 and "asistencia de IA" in text.splitlines()[0]
    assert not EMOJI.findall(text)
