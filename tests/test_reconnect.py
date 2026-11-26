# Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
# tests/test_reconnect.py – Volver a la partida tras perder la conexión (server/reconnect.py).
"""Perder la conexión en partida no es abandonar: el asiento se guarda y al
volver a iniciar sesión el jugador recibe ``GAME_RESUME`` y sigue jugando.
«Salir de la partida» sí es abandono; si queda un jugador, gana; con un
humano y un Bot la partida sigue."""
from __future__ import annotations

import threading

import pytest

from server.main import ParquesServer
from tests.test_auth_password import last, register, sign_in
from tests.test_rooms import start
from tests.test_server_flow import msgs, send


@pytest.fixture()
def hub(monkeypatch):
    monkeypatch.setenv("RECONNECT_GRACE_S", "30")
    return ParquesServer()


def table(hub, *names):
    """Sala privada con *names* sentados y la partida en juego."""
    first = register(hub, names[0])
    send(hub, first, "ROOM_CREATE", {"kind": "private"})
    room = first["room"]
    others = []
    for n in names[1:]:
        s = register(hub, n)
        send(hub, s, "ROOM_JOIN", {"code": room.code})
        others.append(s)
    start(room)
    return room, [first, *others]


def token(s) -> str:
    return last(s, "AUTH_OK")["token"]


def test_lost_connection_keeps_the_seat_and_login_resumes(hub):
    room, (a, b) = table(hub, "Ana", "Beto")
    tok = token(b)
    hub._on_disconnect(b)                           # wifi → datos: se cae el socket
    assert "Beto" in room.clients and room.away.keys() == {"Beto"}
    assert last(a, "PLAYER_AWAY")["username"] == "Beto"
    assert not msgs(a, "PLAYER_LEFT") and room.game_started
    b2 = sign_in(hub, "Beto", token=tok)            # la pestaña se reconecta sola
    assert last(b2, "AUTH_OK")["resume"] is True
    st = last(b2, "GAME_RESUME")
    assert st["your_color"] == b2["color"] and st["playing"] is True
    assert set(st["positions"]) == {p["color"] for p in st["players"]}
    assert st["turn"]["color"] == room.turns.current_turn_color()
    assert room.clients["Beto"] is b2 and not room.away
    assert last(a, "PLAYER_BACK")["username"] == "Beto"
    send(hub, b2, "CHAT_SEND", {"text": "volví"})   # la conexión nueva juega en la sala
    assert last(a, "CHAT_MSG")["text"] == "volví"


def test_old_socket_closing_late_does_not_kick_the_new_one(hub):
    room, (a, b) = table(hub, "Ana", "Beto")
    b2 = sign_in(hub, "Beto", token=token(b))       # nueva conexión antes de notar la caída
    assert last(b, "SESSION_REPLACED")["reason"]
    hub._on_disconnect(b)                           # el socket viejo se cierra después
    assert room.clients["Beto"] is b2 and not room.away
    assert not msgs(a, "PLAYER_AWAY")


def test_leaving_on_purpose_cannot_come_back_and_last_one_wins(hub):
    room, (a, b) = table(hub, "Ana", "Beto")
    send(hub, b, "ROOM_LEAVE")                      # «Salir de la partida»
    assert last(a, "GAME_OVER")["winner"] == "Ana"
    b2 = sign_in(hub, "Beto", token=token(b))
    assert last(b2, "AUTH_OK")["resume"] is False and not msgs(b2, "GAME_RESUME")


def test_not_coming_back_in_time_counts_as_abandon(hub, monkeypatch):
    monkeypatch.setenv("RECONNECT_GRACE_S", "0.05")
    room, (a, b, c) = table(hub, "Ana", "Beto", "Caro")
    hub._on_disconnect(c)
    done = threading.Event()
    for _ in range(200):
        if msgs(a, "PLAYER_LEFT"):
            done.set()
            break
        threading.Event().wait(0.01)
    assert done.is_set() and last(a, "PLAYER_LEFT")["username"] == "Caro"
    assert room.game_started and "Caro" not in room.clients   # Ana y Beto siguen


def test_human_and_bot_keep_playing_when_another_human_leaves(hub):
    room, (a, b, c) = table(hub, "Ana", "Beto", "Caro")
    b["bot"] = "normal"                             # Beto hace de Bot en esta prueba
    send(hub, c, "ROOM_LEAVE")
    assert last(a, "PLAYER_LEFT")["username"] == "Caro"
    assert not msgs(a, "GAME_OVER") and room.game_started


def test_lobby_disconnect_still_frees_the_seat(hub):
    first = register(hub, "Ana")
    send(hub, first, "ROOM_CREATE", {"kind": "private"})
    room = first["room"]
    b = register(hub, "Beto")
    send(hub, b, "ROOM_JOIN", {"code": room.code})
    hub._on_disconnect(b)
    assert "Beto" not in room.clients and not room.away


def test_ping_gets_pong(hub):
    s = register(hub, "Ana")
    send(hub, s, "PING")
    assert msgs(s, "PONG")


def test_two_minutes_to_come_back_by_default(monkeypatch):
    from server.reconnect import grace_seconds
    monkeypatch.delenv("RECONNECT_GRACE_S", raising=False)
    assert grace_seconds() == 120
