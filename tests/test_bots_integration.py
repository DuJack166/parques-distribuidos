# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_bots_integration.py – Bots como clientes TCP reales (sockets + hilos).
"""Servidor TCP real en localhost con un humano guionizado que crea su
cuenta, abre una sala «Jugar con Bots» y añade Bots (``BOT_ADD``).
Verifica el alta/baja, el ticket, una
partida completa (Berkeley, semáforo, chat), las estadísticas con Bots
y el cierre de la sala cuando no quedan humanos."""
from __future__ import annotations

import json
import socket
import threading
import time

import pytest

import server.bots.bot_manager as bot_manager
import server.game_setup as game_setup
from server.bots.bot_client import BotClient
from server.main import ParquesServer


def wait_for(pred, timeout=8.0, step=0.02) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(step)
    return pred()


class Human(BotClient):
    """Cliente humano guionizado: se registra, crea una sala de Bots y
    elige su color; guarda lo que recibe y juega solo con la política
    Normal (sin chatear)."""

    def __init__(self, port, name="Juan", color="red"):
        super().__init__("127.0.0.1", port, name, color, "normal", "", delay_ms=0)
        self.hello = [
            ("AUTH_REGISTER", {"username": name, "password": "secreta1"}),
            ("ROOM_CREATE", {"kind": "bots"}),
            ("COLOR_SELECT", {"color": color})]
        self.seen: list[dict] = []
        self.autoplay = True

    def _hello(self):
        for mtype, payload in self.hello:
            self._send(mtype, payload)

    def _on_line(self, line):
        self.seen.append(json.loads(line))
        if self.autoplay or self.seen[-1]["type"] in ("SYNC_REQUEST",):
            super()._on_line(line)

    def _say(self, text):
        pass

    def send(self, mtype, payload=None):
        self._send(mtype, payload)

    def of(self, mtype):
        return [m["payload"] for m in list(self.seen) if m["type"] == mtype]

    def lobby(self):
        states = self.of("LOBBY_STATE")
        return states[-1] if states else {"players": [], "count": 0, "bots": 0}


@pytest.fixture()
def server(monkeypatch):
    # Berkeley sin red: reloj maestro local inmediato
    monkeypatch.setattr(game_setup, "get_master_time",
                        lambda: (time.time(), "local (prueba)"))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = ParquesServer("127.0.0.1", port)
    threading.Thread(target=srv.serve, daemon=True).start()
    assert wait_for(lambda: _can_connect(port))
    yield srv
    for room in list(srv.rooms.values()):
        room.bots.clear()


def _can_connect(port) -> bool:
    try:
        socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
        return True
    except OSError:
        return False


@pytest.fixture()
def human(server):
    h = Human(server.port)
    h.start()
    assert wait_for(lambda: h.of("ROOM_JOINED"))
    yield h
    h.stop()


@pytest.fixture()
def room(server, human):
    """La sala «Jugar con Bots» que creó el humano."""
    return next(r for r in server.rooms.values() if r.kind == "bots")


def add_bot(h, color, level, count):
    h.send("BOT_ADD", {"color": color, "difficulty": level})
    assert wait_for(lambda: h.lobby().get("bots") == count), h.of("ERROR")


class TestLobbyBots:
    def test_add_bots_with_difficulty_and_remove(self, server, human):
        add_bot(human, "green", "hard", 1)
        add_bot(human, "blue", "normal", 2)
        players = {p["color"]: p for p in human.lobby()["players"]}
        assert players["green"]["username"] == "Alien Javier"
        assert players["green"]["bot"] == "hard" and players["blue"]["bot"] == "normal"
        assert players["red"]["bot"] is None
        slot = next(s for s in human.lobby()["slots"] if s["color"] == "blue")
        assert slot == {"color": "blue", "username": "Alien Juan", "bot": "normal"}
        human.send("BOT_REMOVE", {"color": "green"})
        assert wait_for(lambda: human.lobby().get("bots") == 1)
        assert "green" not in human.lobby()["taken_colors"]

    def test_limits_and_validation(self, server, human):
        for n, color in enumerate(["green", "blue", "yellow"], 1):
            add_bot(human, color, "normal", n)
        names = [p["username"] for p in human.lobby()["players"] if p["bot"]]
        assert len(set(names)) == 3                     # nombres distintos
        for payload in ({"color": "green", "difficulty": "hard"},      # ocupado
                        {"color": "red", "difficulty": "hard"},        # el mío
                        {"color": "pink", "difficulty": "hard"},
                        {"color": "green", "difficulty": "imposible"}):
            n = len(human.of("ERROR"))
            human.send("BOT_ADD", payload)
            assert wait_for(lambda: len(human.of("ERROR")) > n)
        assert human.lobby()["bots"] == 3 and human.lobby()["count"] == 4

    def test_bot_identity_needs_a_one_time_ticket(self, server, human):
        add_bot(human, "green", "hard", 1)
        for hello in ([("AUTH_REGISTER", {"username": "Bot Gambito",
                                          "password": "secreta1"})],
                      [("AUTH_LOGIN", {"username": "Bot Gambito", "color": "blue",
                                       "bot_ticket": "inventado"})]):
            fake = Human(server.port, "Bot Gambito", "blue")
            fake.hello = hello
            fake.start()
            assert wait_for(lambda: fake.of("AUTH_FAIL"))
            fake.stop()
        assert human.lobby()["count"] == 2

    def test_bot_is_seated_when_add_returns(self, room, human):
        assert room.bots.add("green", "hard") is None   # espera su AUTH_OK
        assert any(p["color"] == "green" for p in room.turns.get_players())

    def test_connecting_bot_reserves_its_color_and_blocks_start(self, room, human):
        class Connecting:          # Bot creado que aún no se registra
            joined, ticket = threading.Event(), ""
            def stop(self): pass   # noqa: E704
        room.bots._bots["blue"] = Connecting()
        human.send("COLOR_SELECT", {"color": "blue"})   # color reservado
        assert wait_for(lambda: any("Alien" in e["reason"]
                                    for e in human.of("ERROR")))
        human.send("GAME_START")
        assert wait_for(lambda: any("conectando" in e["reason"]
                                    for e in human.of("ERROR")))
        assert not room.game_started
        room.bots._bots.pop("blue")

    def test_error_and_free_color_when_the_bot_cannot_join(self, room, human,
                                                           monkeypatch):
        monkeypatch.setattr(bot_manager, "JOIN_TIMEOUT_S", 0.3)
        monkeypatch.setattr(BotClient, "run", lambda self: None)
        assert "No se pudo conectar" in room.bots.add("green", "normal")
        assert not room.bots.reserved("green") and room.bots.count() == 0

    def test_bots_leave_when_the_last_human_leaves_the_lobby(self, server, room,
                                                             human):
        add_bot(human, "green", "hard", 1)
        human.stop()
        assert wait_for(lambda: room.turns.player_count() == 0)
        assert room.bots.count() == 0 and not room.game_started
        assert wait_for(lambda: room.room_id not in server.rooms)   # sala borrada

    def test_other_rooms_do_not_see_the_bots(self, server, room, human):
        add_bot(human, "green", "hard", 1)
        assert all(r["count"] == 0 for r in server.rooms_state()["rooms"])
        assert room.summary()["players"] == ["Juan", "Alien Javier"]


class TestFullGame:
    def test_human_and_two_bots_play_to_the_end(self, server, room, human):
        add_bot(human, "green", "hard", 1)
        add_bot(human, "blue", "normal", 2)
        human.send("GAME_START")
        assert wait_for(lambda: human.of("GAME_OVER"), timeout=90), \
            (human.of("TURN_START")[-1:], human.of("ERROR")[-3:])
        over = human.of("GAME_OVER")[-1]
        assert over["reason"] == "meta" and over["winner"]
        assert over["positions"][over["color"]] == [100] * 4
        assert {l["username"] for l in over["bot_lines"]} == \
            {"Alien Javier", "Alien Juan"}
        # Berkeley incluyó a los Bots; todos pasaron por el tiro inicial
        assert human.of("SYNC_RESULT")[0]["source"] == "local (prueba)"
        assert len(human.of("TURN_ORDER")[0]["order"]) == 3
        # el servidor validó todo: ninguna jugada del humano fue rechazada
        assert not human.of("MOVE_FAIL")
        # chat: los Bots saludaron y comentaron por el mismo socket TCP
        chat = human.of("CHAT_MSG")
        assert {c["username"] for c in chat} >= {"Alien Javier", "Alien Juan"}
        assert all(c["kind"] == "bot" for c in chat)
        # recomendación privada del motor Difícil para el humano
        assert human.of("RECOMMENDATION")[0]["engine"]["name"]
        # estadísticas: cuenta para el humano; los Bots no entran al ranking
        hist = server.stats.match_history("Juan")
        assert len(hist) == 1 and "Alien Juan" in hist[0]["participants"]
        assert hist[0]["won"] == (over["winner"] == "Juan")
        assert server.stats.player_stats("Juan")["total_matches"] == 1
        assert all(r["username"] == "Juan" for r in server.stats.top_winners())
        assert server.stats.player_stats("Bot Pacho")["total_matches"] == 0
        # la sala se reabre y los Bots se desconectan
        assert wait_for(lambda: room.bots.count() == 0)
        assert not room.game_started and room.turns.player_count() == 0

    def test_game_ends_when_the_only_human_leaves(self, server, room, human, monkeypatch):
        # Cortar la conexión deja al humano «ausente» (server/reconnect.py); si
        # no vuelve en RECONNECT_GRACE_S cuenta como abandono y la partida termina.
        monkeypatch.setenv("RECONNECT_GRACE_S", "0.2")
        human.autoplay = False            # el humano no juega su turno
        add_bot(human, "green", "normal", 1)
        human.send("GAME_START")
        assert wait_for(lambda: human.of("TURN_START"))
        human.stop()
        assert wait_for(lambda: not room.game_started)
        assert wait_for(lambda: room.bots.count() == 0)
        # sin humanos: se guarda con el Bot como ganador (el abandono es derrota)
        assert wait_for(lambda: server.stats.match_history("Juan"))
        (row,) = server.stats.match_history("Juan")
        assert row["won"] is False and server.stats.player_stats("Juan")["wins"] == 0

    def test_bots_answer_human_chat(self, server, room, human):
        add_bot(human, "green", "hard", 1)
        human.autoplay = False
        human.send("GAME_START")
        assert wait_for(lambda: human.of("TURN_START"))
        n = len(human.of("CHAT_MSG"))
        human.send("CHAT_SEND", {"text": "estratega, ¿lista para perder?",
                                 "client_id": "h1"})
        assert wait_for(lambda: any(
            c["kind"] == "bot" for c in human.of("CHAT_MSG")[n + 1:]))
        mine = human.of("CHAT_MSG")[n]
        assert (mine["username"], mine["kind"]) == ("Juan", "human")
