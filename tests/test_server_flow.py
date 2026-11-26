# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_server_flow.py – Flujo del servidor con sockets simulados.
"""Una sala (``GameRoom``) con usuarios ya autenticados: pre-sala sin
fantasmas, bloqueo de sala, anti-suplantación,
cárcel con fichas mixtas, pares sin jugadas, coronación, fin de partida,
desconexiones en partida (la secuencia de inicio está en
test_server_startup.py)."""
from __future__ import annotations

import json
import threading
from unittest.mock import patch

import pytest

from server.board_rules import GOAL, JAIL
from server.room import GameRoom


class FakeSock:
    data = b""

    def sendall(self, b: bytes) -> None:
        self.data += b


def mk(srv=None) -> dict:
    """Conexión simulada (aún sin cuenta ni sala)."""
    return {"sock": FakeSock(), "username": None, "color": None, "room": None,
            "wlock": threading.Lock(), "addr": None, "bot": None}


def msgs(s: dict, mtype: str | None = None) -> list[dict]:
    out = [json.loads(l) for l in s["sock"].data.decode().splitlines() if l]
    return [m for m in out if mtype is None or m["type"] == mtype]


def send(srv, s, mtype, payload=None, sender=None):
    srv._dispatch(s, {"type": mtype, "sender": sender or s["username"],
                      "payload": payload or {}})


def login(srv, name, color=None) -> dict:
    """Usuario ya autenticado (cuenta *name*) que entra a la sala *srv*."""
    s = mk(srv)
    s["username"] = name
    srv.join(s, color)
    return s


def start_playing(srv, first="red") -> None:
    """Inicia sin hilo de arranque (sin red); turno para *first*."""
    srv.turns.start_game()
    srv.game_started = srv.playing = True
    while srv.turns.current_turn_color() != first:
        srv.turns.advance_turn()


@pytest.fixture()
def srv():
    return GameRoom()  # una sala suelta, StatsDB en memoria


@pytest.fixture()
def duo(srv):
    a, b = login(srv, "Alice", "red"), login(srv, "Bob", "green")
    start_playing(srv)
    return srv, a, b


class TestLobby:
    def test_failed_login_disconnect_keeps_legit_player(self, srv):
        login(srv, "Alice", "red")
        intruder = login(srv, "Alice", "green")
        assert "ya está en uso" in msgs(intruder, "ROOM_FAIL")[-1]["payload"]["reason"]
        srv._on_disconnect(intruder)
        assert "Alice" in srv.clients and srv.turns.player_count() == 1

    def test_lobby_disconnect_frees_color(self, srv):
        a, b = login(srv, "Alice", "red"), login(srv, "Bob", "green")
        srv._on_disconnect(a)
        assert srv.turns.player_count() == 1
        assert a["room"] is None and a["color"] is None
        assert a["username"] == "Alice"          # la cuenta sigue iniciada
        assert msgs(b, "LOBBY_STATE")[-1]["payload"]["taken_colors"] == ["green"]
        c = login(srv, "Carol", "red")
        assert msgs(c, "ROOM_JOINED")[-1]["payload"]["your_color"] == "red"

    def test_lobby_query_without_login(self, srv):
        login(srv, "Alice", "red")
        tab = mk(srv)
        send(srv, tab, "LOBBY_QUERY")
        st = msgs(tab, "LOBBY_STATE")[-1]["payload"]
        assert st["taken_colors"] == ["red"] and st["started"] is False

    def test_cannot_start_with_one_player(self, srv):
        a = login(srv, "Alice", "red")
        send(srv, a, "GAME_START")
        assert "mínimo 2" in msgs(a, "ERROR")[-1]["payload"]["reason"]
        assert srv.game_started is False

    def test_login_after_start_is_locked(self, duo):
        srv, _, _ = duo
        late = login(srv, "Carol", "blue")
        fail = msgs(late, "ROOM_FAIL")[-1]["payload"]
        assert fail["locked"] is True and "Carol" not in srv.clients

    def test_unregistered_cannot_act(self, duo):
        srv, _, _ = duo
        tab = mk(srv)
        send(srv, tab, "ROLL_DICE", sender="Alice")
        assert msgs(tab, "ERROR") and not msgs(tab, "DICE_RESULT")


class TestTurnSecurity:
    def test_spoofed_sender_is_ignored(self, duo):
        srv, a, b = duo
        send(srv, b, "ROLL_DICE", sender="Alice")  # Bob se hace pasar por Alice
        assert "semáforo" in msgs(b, "ERROR")[-1]["payload"]["reason"]
        assert not msgs(a, "DICE_RESULT")

    def test_move_out_of_turn_rejected(self, duo):
        srv, _, b = duo
        send(srv, b, "DRAG_MOVE", {"token_index": 0, "origin": -1,
                                   "destination": 51, "dice_value": 2})
        assert msgs(b, "ERROR")

    def test_crown_without_reward_rejected(self, duo):
        srv, a, _ = duo
        srv.engine.force_position("red", 0, 10)
        send(srv, a, "CROWN_SELECT", {"token_index": 0})
        assert msgs(a, "ERROR") and srv.engine.get_positions("red")[0] == 10


class TestRules:
    def test_jail_exit_with_mixed_tokens_is_automatic(self, duo):
        srv, a, _ = duo
        srv.engine.force_position("red", 0, 10)
        with patch.object(srv, "_roll_dice", return_value=(3, 3)):
            send(srv, a, "ROLL_DICE")
        res = msgs(a, "DICE_RESULT")[-1]["payload"]
        assert res["jail_consumed"] and res["jail_result"]["released_count"] == 2
        assert srv.engine.get_positions("red") == [10, 0, 0, JAIL]
        assert res["extra_roll"] and srv.turns.current_turn_color() == "red"

    def test_drag_out_of_jail_is_rejected(self, duo):
        srv, a, _ = duo
        srv.engine.force_position("red", 0, 10)
        with patch.object(srv, "_roll_dice", return_value=(2, 5)):
            send(srv, a, "ROLL_DICE")
        send(srv, a, "DRAG_MOVE", {"token_index": 1, "origin": JAIL,
                                   "destination": 0, "dice_value": 7})
        assert msgs(a, "MOVE_FAIL") and srv.engine.get_positions("red")[1] == JAIL

    def test_three_jail_attempts_then_turn_passes(self, duo):
        srv, a, b = duo
        with patch.object(srv, "_roll_dice", return_value=(1, 2)):
            for _ in range(3):
                send(srv, a, "ROLL_DICE")
        attempts = [m["payload"]["jail_result"]["attempts_left"]
                    for m in msgs(a, "DICE_RESULT")]
        assert attempts == [2, 1, 0]
        assert srv.turns.current_turn_color() == "green"
        assert msgs(b, "TURN_START")[-1]["payload"]["color"] == "green"

    def test_pair_without_legal_moves_keeps_turn(self, duo):
        srv, a, _ = duo
        # 2 en la Meta (con 3 regiría la regla de un solo dado) y dos a 1 casilla
        for i, p in enumerate([207, 207, GOAL, GOAL]):
            srv.engine.force_position("red", i, p)
        with patch.object(srv, "_roll_dice", return_value=(2, 2)):
            send(srv, a, "ROLL_DICE")
        assert srv.turns.current_turn_color() == "red"
        with patch.object(srv, "_roll_dice", return_value=(2, 3)):
            send(srv, a, "ROLL_DICE")
        assert srv.turns.current_turn_color() == "green"

    def test_single_die_then_other_die(self, duo):
        srv, a, _ = duo
        srv.engine.force_position("red", 0, 10)
        with patch.object(srv, "_roll_dice", return_value=(2, 5)):
            send(srv, a, "ROLL_DICE")
        send(srv, a, "DRAG_MOVE", {"token_index": 0, "origin": 10,
                                   "destination": 12, "dice_value": 2})
        assert srv.remaining_dice["red"] == [5]
        send(srv, a, "DRAG_MOVE", {"token_index": 0, "origin": 12,
                                   "destination": 17, "dice_value": 5})
        assert srv.engine.get_positions("red")[0] == 17
        assert srv.turns.current_turn_color() == "green"

    def test_three_pairs_crown_flow(self, duo):
        srv, a, _ = duo
        srv.engine.force_position("red", 0, 10)
        srv.engine._pairs_count["red"] = 2
        with patch.object(srv, "_roll_dice", return_value=(5, 5)):
            send(srv, a, "ROLL_DICE")
        res = msgs(a, "DICE_RESULT")[-1]["payload"]
        # 5-5 saca primero 2 fichas de la cárcel (obligatorio) y luego corona
        assert res["crown_reward"] is True and res["crownable"] == [0, 1, 2]
        assert res["jail_result"]["released_count"] == 2
        send(srv, a, "ROLL_DICE")  # no puede relanzar con corona pendiente
        assert "coronar" in msgs(a, "ERROR")[-1]["payload"]["reason"]
        send(srv, a, "CROWN_SELECT", {"token_index": 0})
        assert msgs(a, "CROWN_OK")
        assert srv.engine.get_positions("red")[0] == GOAL
        assert srv.turns.current_turn_color() == "green"


class TestEndAndDisconnect:
    def test_game_over_saves_match_and_reopens_lobby(self, duo):
        srv, a, b = duo
        for i, p in enumerate([GOAL, GOAL, GOAL, 207]):
            srv.engine.force_position("red", i, p)
        with patch.object(srv, "_roll_dice", return_value=(1, 2)):
            send(srv, a, "ROLL_DICE")
        send(srv, a, "DRAG_MOVE", {"token_index": 3, "origin": 207,
                                   "destination": GOAL, "dice_value": 1})
        over = msgs(b, "GAME_OVER")[-1]["payload"]
        assert over["winner"] == "Alice" and over["reason"] == "meta"
        assert srv.stats.top_winners()[0]["username"] == "Alice"
        assert srv.game_started is False and srv.clients == {}
        # la sala queda en 0/4 y los jugadores vuelven al menú con su cuenta
        assert (b["room"], b["color"], b["username"]) == (None, None, "Bob")
        assert srv.summary()["count"] == 0 and srv.summary()["started"] is False
        assert msgs(login(srv, "Carol", "red"), "ROOM_JOINED")

    def test_disconnect_of_active_player_passes_turn(self, srv):
        a, b, c = (login(srv, "A", "red"), login(srv, "B", "yellow"),
                   login(srv, "C", "blue"))
        start_playing(srv, "red")
        srv._on_disconnect(a)
        assert srv.turns.current_turn_color() == "yellow"
        assert msgs(c, "TURN_START")[-1]["payload"]["color"] == "yellow"
        assert msgs(b, "PLAYER_LEFT")

    def test_disconnect_leaving_one_player_ends_game(self, duo):
        srv, a, b = duo
        srv._on_disconnect(b)
        over = msgs(a, "GAME_OVER")[-1]["payload"]
        assert over["winner"] == "Alice" and over["reason"] == "abandono"
