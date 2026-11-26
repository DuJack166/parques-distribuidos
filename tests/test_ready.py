# Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
# tests/test_ready.py – «Listo para jugar» de las salas públicas (server/ready.py).
"""En una sala pública nadie inicia por los demás: cuando todos los humanos
dan «Listo» empieza una cuenta regresiva y la partida inicia sola; quien no
da «Listo» en el minuto de gracia sale de la sala."""
from __future__ import annotations

import threading
from unittest.mock import patch

import pytest

from server.main import ParquesServer
from tests.test_rooms import create, enter, last
from tests.test_server_flow import msgs, send


@pytest.fixture()
def hub(monkeypatch):
    monkeypatch.setattr("server.ready.COUNTDOWN_S", 0.05)
    with patch("server.room.GameRoom._startup_seq"):          # sin Berkeley real
        yield ParquesServer()


def wait(cond, secs=2.0) -> bool:
    for _ in range(int(secs * 100)):
        if cond():
            return True
        threading.Event().wait(0.01)
    return False


def ready(hub, s, on=True):
    send(hub, s, "READY_SET", {"ready": on})


def lobby_ready(s) -> dict:
    return last(s, "LOBBY_STATE")["ready"]


def test_public_rooms_do_not_accept_game_start(hub):
    a, b = enter(hub, "Ana"), enter(hub, "Beto")
    send(hub, a, "GAME_START")
    assert "Listo para jugar" in last(a, "ERROR")["reason"]
    assert not a["room"].game_started


def test_all_ready_starts_after_the_countdown(hub):
    a, b = enter(hub, "Ana"), enter(hub, "Beto")
    ready(hub, a)
    assert lobby_ready(b)["players"] == ["Ana"] and lobby_ready(b)["countdown"] is None
    ready(hub, b)
    st = lobby_ready(a)
    assert st["players"] == ["Ana", "Beto"] and st["countdown"] is not None
    assert wait(lambda: a["room"].game_started)
    assert msgs(a, "GAME_STARTED") and msgs(b, "GAME_STARTED")


def test_unready_or_new_player_cancels_the_countdown(hub, monkeypatch):
    monkeypatch.setattr("server.ready.COUNTDOWN_S", 30)
    a, b = enter(hub, "Ana"), enter(hub, "Beto")
    ready(hub, a), ready(hub, b)
    assert lobby_ready(a)["countdown"] is not None
    ready(hub, b, False)
    assert lobby_ready(a)["countdown"] is None
    ready(hub, b)
    c = enter(hub, "Caro")                       # llega alguien sin «Listo»
    assert lobby_ready(a)["countdown"] is None and "Caro" in lobby_ready(a)["deadlines"]
    a["room"]._ready_reset()


def test_alone_you_cannot_start(hub):
    a = enter(hub, "Ana")
    ready(hub, a)
    assert lobby_ready(a)["countdown"] is None and lobby_ready(a)["deadlines"] == {}


def test_who_is_not_ready_has_a_deadline_and_is_kicked(hub, monkeypatch):
    monkeypatch.setattr("server.ready.READY_GRACE_S", 0.05)
    a, b, c = enter(hub, "Ana"), enter(hub, "Beto"), enter(hub, "Caro")
    assert lobby_ready(a)["deadlines"] == {}     # nadie listo: nadie espera
    ready(hub, a), ready(hub, b)
    assert set(lobby_ready(a)["deadlines"]) == {"Caro"}
    assert wait(lambda: msgs(c, "ROOM_LEFT"))
    left = last(c, "ROOM_LEFT")
    assert left["kicked"] and "Listo" in left["reason"]
    assert c["room"] is None and not a["room"].has_user("Caro")
    assert wait(lambda: a["room"].game_started)   # Ana y Beto ya estaban listos


def test_ready_in_time_cancels_the_deadline(hub, monkeypatch):
    monkeypatch.setattr("server.ready.COUNTDOWN_S", 30)
    a, b = enter(hub, "Ana"), enter(hub, "Beto")
    ready(hub, a)
    assert "Beto" in lobby_ready(a)["deadlines"]
    ready(hub, b)
    assert lobby_ready(a)["deadlines"] == {}
    a["room"]._ready_reset()


def test_ready_is_only_for_public_rooms(hub):
    a = create(hub, "Ana", "private")
    ready(hub, a)
    assert "salas públicas" in last(a, "ERROR")["reason"]
    assert last(a, "LOBBY_STATE")["ready"] is None
