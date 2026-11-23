# Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
# tests/test_private_bots.py – Bots en salas privadas: solo el creador los añade o quita.
"""El creador (``host``) de una sala privada completa los cupos con Bots
(Normal o Difícil) junto a sus amigos; los invitados no pueden, el límite
sigue en 4 jugadores y el rol de creador pasa al siguiente humano."""
from __future__ import annotations

from unittest.mock import patch

import pytest

from server.main import ParquesServer
from tests.test_auth_password import last, register
from tests.test_bots_integration import Human, server, wait_for  # noqa: F401
from tests.test_rooms import create
from tests.test_server_flow import msgs, send


@pytest.fixture()
def hub():
    return ParquesServer()


def guest(hub, name, host_session) -> dict:
    s = register(hub, name)
    send(hub, s, "ROOM_JOIN", {"code": host_session["room"].code})
    return s


class TestPrivateRoomBots:
    def test_private_room_allows_bots_and_reports_host(self, hub):
        a = create(hub, "Ana", "private")
        info = last(a, "ROOM_JOINED")["room"]
        assert info["bots_allowed"] and info["host"] == "Ana"
        b = guest(hub, "Beto", a)
        assert last(b, "LOBBY_STATE")["room"]["host"] == "Ana"

    def test_host_adds_and_removes_bots(self, hub):
        a = create(hub, "Ana", "private")
        room = a["room"]
        with patch.object(room.bots, "add", return_value=None) as add:
            send(hub, a, "BOT_ADD", {"color": "blue", "difficulty": "hard"})
        add.assert_called_once_with("blue", "hard")
        with patch.object(room.bots, "remove", return_value=True) as rm:
            send(hub, a, "BOT_REMOVE", {"color": "blue"})
        rm.assert_called_once_with("blue")
        assert not msgs(a, "ERROR")

    def test_guest_cannot_manage_bots(self, hub):
        a = create(hub, "Ana", "private")
        b = guest(hub, "Beto", a)
        with patch.object(a["room"].bots, "add") as add, \
                patch.object(a["room"].bots, "remove") as rm:
            send(hub, b, "BOT_ADD", {"color": "blue", "difficulty": "normal"})
            assert "creador" in last(b, "ERROR")["reason"]
            send(hub, b, "BOT_REMOVE", {"color": "blue"})
        add.assert_not_called() and rm.assert_not_called()

    def test_host_role_passes_to_next_human(self, hub):
        a = create(hub, "Ana", "private")
        b = guest(hub, "Beto", a)
        room = a["room"]
        send(hub, a, "ROOM_LEAVE")
        assert room.host == "Beto"
        assert last(b, "LOBBY_STATE")["room"]["host"] == "Beto"
        with patch.object(room.bots, "add", return_value=None) as add:
            send(hub, b, "BOT_ADD", {"color": "red", "difficulty": "normal"})
        add.assert_called_once()

    def test_limit_of_four_players_with_real_bots(self, hub):
        """2 humanos + 2 Bots llenan la sala; el 3.er Bot se rechaza."""
        a = create(hub, "Ana", "private")
        guest(hub, "Beto", a)
        room = a["room"]
        with patch("server.bots.bot_manager.BotClient") as bc:
            bc.return_value.joined.wait.return_value = True
            bc.return_value.is_alive.return_value = True
            assert room.bots.add("blue", "normal") is None
            assert room.bots.add("green", "hard") is None
            assert room.bots.add("red", "normal") is not None   # 4/4: no cabe otro
        assert room.bots.count() == 2


class TestPrivateRoomBotsOverTcp:
    """Bot real (hilo + socket TCP) en una sala privada con un invitado."""

    def test_host_fills_private_room_with_real_bot(self, server):
        host = Human(server.port, "Anfitrion")
        host.hello[1] = ("ROOM_CREATE", {"kind": "private"})
        host.autoplay = False
        host.start()
        assert wait_for(lambda: host.of("ROOM_JOINED"))
        code = host.of("ROOM_JOINED")[-1]["room"]["code"]
        friend = Human(server.port, "Amiga", "green")
        friend.hello[1] = ("ROOM_JOIN", {"code": code})
        friend.autoplay = False
        friend.start()
        try:
            assert wait_for(lambda: friend.lobby()["count"] == 2)
            host.send("BOT_ADD", {"color": "blue", "difficulty": "hard"})
            assert wait_for(lambda: friend.lobby().get("bots") == 1), host.of("ERROR")
            friend.send("BOT_ADD", {"color": "yellow", "difficulty": "normal"})
            assert wait_for(lambda: any("creador" in e["reason"]
                                        for e in friend.of("ERROR")))
            assert friend.lobby()["count"] == 3
        finally:
            friend.stop()
            host.stop()
