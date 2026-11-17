# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_rooms.py – Salas públicas, privadas y de Bots (server/rooms.py).
"""El concentrador enruta a cada usuario a su sala: 10 salas públicas con
listado en vivo, salas privadas con código de 4 caracteres, sala
individual de Bots, bloqueo de la sala en curso y reinicio a 0/4, una
sala a la vez por usuario y partidas simultáneas sin estado compartido."""
from __future__ import annotations

from unittest.mock import patch

import pytest

from server.board_rules import GOAL
from server.main import ParquesServer
from server.rooms import _CODE_ALPHABET
from tests.test_auth_password import conn, last, register
from tests.test_server_flow import msgs, send


@pytest.fixture()
def hub():
    return ParquesServer()


def enter(hub, name, room_id="public-1") -> dict:
    s = register(hub, name)
    send(hub, s, "ROOM_JOIN", {"room_id": room_id})
    return s


def create(hub, name, kind) -> dict:
    s = register(hub, name)
    send(hub, s, "ROOM_CREATE", {"kind": kind})
    return s


def row(session, room_id) -> dict:
    return next(r for r in last(session, "ROOMS_STATE")["rooms"]
                if r["id"] == room_id)


def start(room) -> None:
    """Partida en curso sin la secuencia de arranque (sin red)."""
    room.turns.start_game()
    room.game_started = room.playing = True
    room._bcast_lobby()


class TestPublicRooms:
    def test_exactly_ten_named_rooms(self, hub):
        rooms = last(register(hub, "Ana"), "ROOMS_STATE")["rooms"]
        assert [r["name"] for r in rooms] == [f"Sala Pública #{i}"
                                              for i in range(1, 11)]
        assert all(r["count"] == 0 and r["max"] == 4 and not r["started"]
                   for r in rooms)

    def test_listing_is_live_for_users_in_the_menu(self, hub):
        watcher = register(hub, "Mirona")
        a, b = enter(hub, "Ana", "public-3"), enter(hub, "Beto", "public-3")
        assert last(a, "ROOM_JOINED")["room"]["name"] == "Sala Pública #3"
        seen = row(watcher, "public-3")
        assert seen["count"] == 2 and seen["players"] == ["Ana", "Beto"]
        assert row(watcher, "public-1")["count"] == 0
        # quien ya está en una sala no recibe el listado
        n = len(msgs(a, "ROOMS_STATE"))
        enter(hub, "Carla", "public-5")
        assert len(msgs(a, "ROOMS_STATE")) == n

    def test_room_in_progress_is_locked_until_it_ends(self, hub):
        watcher = register(hub, "Mirona")
        a, b = enter(hub, "Ana"), enter(hub, "Beto")
        room = a["room"]
        start(room)
        assert row(watcher, "public-1")["started"] is True
        send(hub, watcher, "ROOM_JOIN", {"room_id": "public-1"})
        fail = last(watcher, "ROOM_FAIL")
        assert fail["locked"] is True and "bloqueada" in fail["reason"]
        assert watcher["room"] is None
        # Ana gana: la sala se reinicia sola a 0/4 y todos vuelven al menú
        for i in range(4):
            room.engine.force_position("red", i, GOAL)
        room._finish_game("Ana")
        assert msgs(b, "GAME_OVER") and a["room"] is None and b["room"] is None
        again = row(watcher, "public-1")
        assert again["count"] == 0 and again["started"] is False
        assert row(a, "public-1")["count"] == 0     # los jugadores ven el listado
        send(hub, watcher, "ROOM_JOIN", {"room_id": "public-1"})
        assert last(watcher, "ROOM_JOINED")["your_color"] == "red"

    def test_unknown_room(self, hub):
        s = enter(hub, "Ana", "public-99")
        assert "no existe" in last(s, "ROOM_FAIL")["reason"]

    def test_bots_are_not_allowed_in_public_rooms(self, hub):
        s = enter(hub, "Ana")
        send(hub, s, "BOT_ADD", {"color": "green", "difficulty": "normal"})
        assert "Jugar con Bots" in last(s, "ERROR")["reason"]


class TestPrivateRooms:
    def test_create_gives_a_unique_4_character_code(self, hub):
        codes = set()
        for i in range(12):
            s = create(hub, f"Ana{i}", "private")
            info = last(s, "ROOM_JOINED")["room"]
            assert info["kind"] == "private" and len(info["code"]) == 4
            assert set(info["code"]) <= set(_CODE_ALPHABET)
            codes.add(info["code"])
        assert len(codes) == 12
        assert all(r["kind"] == "public" for r in hub.rooms_state()["rooms"])

    def test_join_requires_the_code(self, hub):
        a = create(hub, "Ana", "private")
        code = last(a, "ROOM_JOINED")["room"]["code"]
        b = register(hub, "Beto")
        send(hub, b, "ROOM_JOIN", {"code": "ZZZZ" if code != "ZZZZ" else "YYYY"})
        assert "No existe" in last(b, "ROOM_FAIL")["reason"]
        send(hub, b, "ROOM_JOIN", {"code": f" {code.lower()} "})
        assert last(b, "ROOM_JOINED")["room"]["code"] == code
        assert b["room"] is a["room"]
        assert last(a, "LOBBY_STATE")["count"] == 2

    def test_private_room_disappears_when_empty(self, hub):
        a = create(hub, "Ana", "private")
        code, room_id = a["room"].code, a["room"].room_id
        send(hub, a, "ROOM_LEAVE")
        assert msgs(a, "ROOM_LEFT") and room_id not in hub.rooms
        b = register(hub, "Beto")
        send(hub, b, "ROOM_JOIN", {"code": code})
        assert msgs(b, "ROOM_FAIL")


class TestBotRooms:
    def test_bot_room_is_individual_and_allows_bots(self, hub):
        a = create(hub, "Ana", "bots")
        room = a["room"]
        assert last(a, "ROOM_JOINED")["room"]["kind"] == "bots"
        assert room.allow_bots and room.code is None
        b = register(hub, "Beto")
        send(hub, b, "ROOM_JOIN", {"room_id": room.room_id})
        assert msgs(b, "ROOM_FAIL") and b["room"] is None      # no es pública
        with patch.object(room.bots, "add", return_value=None) as add:
            send(hub, a, "BOT_ADD", {"color": "green", "difficulty": "hard"})
        add.assert_called_once_with("green", "hard")

    def test_bot_ticket_must_belong_to_a_room(self, hub):
        s = conn(hub)
        send(hub, s, "AUTH_LOGIN", {"username": "Bot Pacho", "color": "green",
                                    "bot_ticket": "inventado"})
        assert msgs(s, "AUTH_FAIL") and s["username"] is None


class TestOneRoomAtATime:
    def test_same_user_cannot_sit_in_two_rooms(self, hub):
        a = enter(hub, "Ana", "public-1")
        token = last(a, "AUTH_OK")["token"]
        other_tab = conn(hub)
        send(hub, other_tab, "AUTH_LOGIN", {"username": "Ana", "token": token})
        send(hub, other_tab, "ROOM_JOIN", {"room_id": "public-2"})
        assert "otra pestaña" in last(other_tab, "ROOM_FAIL")["reason"]
        send(hub, a, "ROOM_JOIN", {"room_id": "public-2"})
        assert "Ya estás en una sala" in last(a, "ROOM_FAIL")["reason"]

    def test_leave_then_join_another(self, hub):
        a = enter(hub, "Ana", "public-1")
        send(hub, a, "ROOM_LEAVE")
        assert msgs(a, "ROOM_LEFT") and hub.rooms["public-1"].summary()["count"] == 0
        send(hub, a, "ROOM_JOIN", {"room_id": "public-2"})
        assert a["room"] is hub.rooms["public-2"]

    def test_disconnect_frees_the_seat(self, hub):
        a, b = enter(hub, "Ana"), enter(hub, "Beto")
        hub._on_disconnect(b)
        assert b not in hub.sessions
        assert last(a, "LOBBY_STATE")["count"] == 1


class TestRouting:
    def test_menu_actions_need_a_session(self, hub):
        s = conn(hub)
        for mtype in ("ROOMS_QUERY", "ROOM_JOIN", "ROOM_CREATE", "ROLL_DICE"):
            send(hub, s, mtype, {"room_id": "public-1", "kind": "private"})
        assert len(msgs(s, "ERROR")) == 4 and not msgs(s, "ROOM_JOINED")

    def test_game_actions_need_a_room(self, hub):
        s = register(hub, "Ana")
        send(hub, s, "ROLL_DICE")
        assert "ninguna sala" in last(s, "ERROR")["reason"]

    def test_stats_work_from_the_menu(self, hub):
        s = register(hub, "Ana")
        send(hub, s, "STATS_QUERY", {"query_type": "live_probabilities"})
        assert last(s, "STATS_RESPONSE")["results"] == []
        send(hub, s, "STATS_QUERY", {"query_type": "player_probability"})
        assert last(s, "STATS_RESPONSE")["live_progress"] is None

    def test_two_games_run_at_once_without_sharing_state(self, hub):
        a, b = enter(hub, "Ana", "public-1"), enter(hub, "Beto", "public-1")
        c, d = enter(hub, "Carla", "public-2"), enter(hub, "Dario", "public-2")
        r1, r2 = a["room"], c["room"]
        assert r1 is not r2 and r1.turns is not r2.turns
        assert r1.turns._semaphore is not r2.turns._semaphore
        start(r1)
        start(r2)
        for room in (r1, r2):
            room.engine.force_position("red", 0, 10)
        with patch.object(r1, "_roll_dice", return_value=(2, 5)):
            send(hub, a, "ROLL_DICE")
        assert last(b, "DICE_RESULT")["dice"] == [2, 5]
        assert not msgs(c, "DICE_RESULT") and not msgs(d, "DICE_RESULT")
        assert r1.remaining_dice == {"red": [2, 5]} and r2.remaining_dice == {}
        send(hub, a, "DRAG_MOVE", {"token_index": 0, "origin": 10,
                                   "destination": 17, "dice_value": 7})
        assert r1.engine.get_positions("red")[0] == 17
        assert r2.engine.get_positions("red")[0] == 10
        assert r1.turns.current_turn_color() == "yellow"
        assert r2.turns.current_turn_color() == "red"      # su turno no cambió
        send(hub, c, "CHAT_SEND", {"text": "hola sala 2", "client_id": "x"})
        assert msgs(d, "CHAT_MSG") and not msgs(a, "CHAT_MSG")
