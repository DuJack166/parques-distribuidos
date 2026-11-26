# Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
# tests/test_voice.py – Señalización del chat de voz (server/voice.py).
"""El servidor solo reenvía la señalización WebRTC entre los miembros de la
voz de una misma sala; el audio va directo entre navegadores."""
from __future__ import annotations

from unittest.mock import patch

import pytest

from server.main import ParquesServer
from tests.test_rooms import create, enter, last
from tests.test_server_flow import msgs, send


@pytest.fixture()
def hub():
    with patch("server.room.GameRoom._startup_seq"):
        yield ParquesServer()


def test_join_returns_peers_and_stun_and_broadcasts_members(hub, monkeypatch):
    monkeypatch.delenv("TURN_URL", raising=False)
    a, b = enter(hub, "Ana"), enter(hub, "Beto")
    send(hub, a, "VOICE_JOIN")
    pa = last(a, "VOICE_PEERS")
    assert pa["peers"] == [] and pa["ice_servers"][0]["urls"][0].startswith("stun:")
    send(hub, b, "VOICE_JOIN")
    assert last(b, "VOICE_PEERS")["peers"] == ["Ana"]   # Beto llama a Ana
    assert last(a, "VOICE_STATE")["members"] == ["Ana", "Beto"]


def test_turn_server_from_env(hub, monkeypatch):
    monkeypatch.setenv("TURN_URL", "turn:t.example:3478")
    monkeypatch.setenv("TURN_USERNAME", "u")
    monkeypatch.setenv("TURN_CREDENTIAL", "c")
    a = enter(hub, "Ana")
    send(hub, a, "VOICE_JOIN")
    turn = last(a, "VOICE_PEERS")["ice_servers"][1]
    assert turn == {"urls": ["turn:t.example:3478"], "username": "u", "credential": "c"}


def test_signal_is_relayed_only_between_voice_members(hub):
    a, b, c = enter(hub, "Ana"), enter(hub, "Beto"), enter(hub, "Caro")
    send(hub, a, "VOICE_JOIN")
    send(hub, a, "VOICE_SIGNAL", {"to": "Beto", "data": {"sdp": "x"}})
    assert not msgs(b, "VOICE_SIGNAL")          # Beto no está en la voz
    send(hub, b, "VOICE_JOIN")
    send(hub, b, "VOICE_SIGNAL", {"to": "Ana", "data": {"sdp": {"type": "offer"}}})
    assert last(a, "VOICE_SIGNAL") == {"from": "Beto", "data": {"sdp": {"type": "offer"}}}
    assert not msgs(c, "VOICE_SIGNAL")


def test_no_relay_across_rooms_or_oversized(hub):
    a, b = enter(hub, "Ana"), enter(hub, "Beto", "public-2")
    for s in (a, b):
        send(hub, s, "VOICE_JOIN")
    send(hub, a, "VOICE_SIGNAL", {"to": "Beto", "data": {"sdp": "x"}})
    assert not msgs(b, "VOICE_SIGNAL")
    c = enter(hub, "Caro")
    send(hub, c, "VOICE_JOIN")
    send(hub, c, "VOICE_SIGNAL", {"to": "Ana", "data": {"sdp": "x" * 20_000}})
    assert not msgs(a, "VOICE_SIGNAL")


def test_leaving_the_room_leaves_the_voice(hub):
    a, b = enter(hub, "Ana"), enter(hub, "Beto")
    send(hub, a, "VOICE_JOIN")
    send(hub, b, "VOICE_JOIN")
    send(hub, b, "ROOM_LEAVE")
    assert last(a, "VOICE_STATE")["members"] == ["Ana"]
    send(hub, a, "VOICE_LEAVE")
    assert a["room"].voice == set()


def test_bots_never_join_the_voice(hub):
    s = create(hub, "Ana", "bots")
    s["bot"] = "hard"      # una sesión de Bot no entra a la voz
    send(hub, s, "VOICE_JOIN")
    assert not msgs(s, "VOICE_PEERS") and s["room"].voice == set()
