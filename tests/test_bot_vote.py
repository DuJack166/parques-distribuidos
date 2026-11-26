# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_bot_vote.py – Votación para añadir Bots en salas públicas (server/bot_vote.py).
"""Un jugador propone un Bot, los humanos presentes votan y con mayoría
(más de la mitad) entra **un** Bot; otro Bot exige otra votación."""
from __future__ import annotations

import threading
from unittest.mock import patch

import pytest

from server.main import ParquesServer
from tests.test_rooms import create, enter, last
from tests.test_server_flow import msgs, send


@pytest.fixture()
def hub():
    return ParquesServer()


def votes(s) -> list[dict]:
    return [m["payload"] for m in msgs(s, "BOT_VOTE")]


def propose(hub, s, difficulty="normal"):
    send(hub, s, "BOT_VOTE_START", {"difficulty": difficulty})
    return votes(s)[-1] if votes(s) else None


def cast(hub, s, vid, yes=True):
    send(hub, s, "BOT_VOTE_CAST", {"id": vid, "yes": yes})


@pytest.fixture()
def added(hub):
    """``bots.add`` simulado: registra (color, dificultad) sin abrir sockets."""
    calls = []
    with patch("server.bots.bot_manager.BotManager.add",
               side_effect=lambda c, d: calls.append((c, d))):
        yield calls


def wait_bot(room):
    if room._vote_thread:
        room._vote_thread.join(2)


class TestMajority:
    def test_alone_your_vote_is_the_majority(self, hub, added):
        a = enter(hub, "Ana")
        v = propose(hub, a, "hard")
        assert v["status"] == "approved" and v["needed"] == 1
        wait_bot(a["room"])
        assert added == [("yellow", "hard")]

    def test_two_players_need_both(self, hub, added):
        a, b = enter(hub, "Ana"), enter(hub, "Beto")
        v = propose(hub, a)
        assert v["status"] == "open" and v["needed"] == 2 and v["yes"] == ["Ana"]
        assert last(b, "BOT_VOTE")["proposer"] == "Ana"       # Beto ve la votación
        cast(hub, b, v["id"], yes=True)
        assert votes(b)[-1]["status"] == "approved"
        wait_bot(a["room"])
        assert added == [("blue", "normal")]

    def test_one_no_out_of_two_rejects(self, hub, added):
        a, b = enter(hub, "Ana"), enter(hub, "Beto")
        v = propose(hub, a)
        cast(hub, b, v["id"], yes=False)
        assert votes(a)[-1]["status"] == "rejected" and added == []

    def test_three_players_need_two(self, hub, added):
        a, b, c = enter(hub, "Ana"), enter(hub, "Beto"), enter(hub, "Carla")
        v = propose(hub, b)
        assert v["needed"] == 2
        cast(hub, c, v["id"], yes=False)
        assert votes(a)[-1]["status"] == "open"
        cast(hub, a, v["id"], yes=True)
        assert votes(c)[-1]["status"] == "approved"

    def test_each_bot_needs_its_own_vote(self, hub, added):
        a, b = enter(hub, "Ana"), enter(hub, "Beto")
        v = propose(hub, a)
        cast(hub, b, v["id"])
        wait_bot(a["room"])
        v2 = propose(hub, b)
        assert v2["id"] != v["id"] and v2["status"] == "open"
        cast(hub, a, v2["id"])
        wait_bot(a["room"])
        assert len(added) == 2


class TestLifecycle:
    def test_only_one_vote_at_a_time(self, hub, added):
        a, b = enter(hub, "Ana"), enter(hub, "Beto")
        propose(hub, a)
        send(hub, b, "BOT_VOTE_START", {"difficulty": "normal"})
        assert "en curso" in last(b, "ERROR")["reason"]

    def test_late_joiner_sees_and_counts_in_the_vote(self, hub, added):
        a, b = enter(hub, "Ana"), enter(hub, "Beto")
        v = propose(hub, a)
        c = enter(hub, "Carla")
        assert last(c, "LOBBY_STATE")["vote"]["id"] == v["id"]
        assert votes(a)[-1]["voters"] == 3 and votes(a)[-1]["needed"] == 2
        cast(hub, c, v["id"])
        assert votes(b)[-1]["status"] == "approved"

    def test_leaving_recomputes_the_majority(self, hub, added):
        a, b, c = (enter(hub, n) for n in ("Ana", "Beto", "Carla"))
        v = propose(hub, a)
        cast(hub, b, v["id"], yes=False)              # 1 sí, 1 no de 3
        assert votes(a)[-1]["status"] == "open"
        send(hub, b, "ROOM_LEAVE")                    # quedan 2: aún falta Carla
        assert votes(a)[-1]["status"] == "open" and votes(a)[-1]["no"] == []
        send(hub, c, "ROOM_LEAVE")                    # sola: su voto basta
        assert votes(a)[-1]["status"] == "approved"
        wait_bot(a["room"])
        assert added == [("yellow", "normal")]

    def test_full_room_cannot_propose(self, hub, added):
        a, *_ = (enter(hub, n) for n in ("Ana", "Beto", "Carla", "Dario"))
        send(hub, a, "BOT_VOTE_START", {"difficulty": "normal"})
        assert "puesto libre" in last(a, "ERROR")["reason"]

    def test_vote_expires(self, hub, added):
        a, b = enter(hub, "Ana"), enter(hub, "Beto")
        v = propose(hub, a)
        a["room"]._vote_expire(v["id"])
        assert votes(b)[-1]["status"] == "expired" and added == []
        cast(hub, b, v["id"])
        assert "terminó" in last(b, "ERROR")["reason"]

    def test_starting_the_game_cancels_the_vote(self, hub, added, monkeypatch):
        monkeypatch.setattr("server.ready.COUNTDOWN_S", 0.01)
        a, b = enter(hub, "Ana"), enter(hub, "Beto")
        propose(hub, a)
        with patch("server.room.GameRoom._startup_seq"):     # sin Berkeley real
            send(hub, a, "READY_SET", {"ready": True})
            send(hub, b, "READY_SET", {"ready": True})
            for _ in range(200):
                if a["room"].game_started:
                    break
                threading.Event().wait(0.01)
        assert votes(b)[-1]["status"] == "cancelled"


class TestWhereVotingApplies:
    @pytest.mark.parametrize("kind", ["private", "bots"])
    def test_only_public_rooms(self, hub, added, kind):
        s = create(hub, "Ana", kind)
        send(hub, s, "BOT_VOTE_START", {"difficulty": "normal"})
        assert "públicas" in last(s, "ERROR")["reason"] and added == []

    def test_public_room_flags_voting(self, hub):
        a = enter(hub, "Ana")
        assert last(a, "ROOM_JOINED")["room"]["bot_vote"] is True
        assert create(hub, "Beto", "private")["room"].info()["bot_vote"] is False
