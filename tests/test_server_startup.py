# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_server_startup.py – Secuencia de inicio: Berkeley + TIRO_INICIAL.
"""GAME_START → sincronización Berkeley con reloj maestro externo →
fase interactiva de dado inicial (un jugador a la vez con semáforo,
desempate solo entre empatados) → TURN_ORDER → TURN_START del juego."""
from __future__ import annotations

import time
from unittest.mock import patch

import pytest

from server.main import ParquesServer
from tests.test_server_flow import login, msgs, send


def _wait(pred, timeout=3.0) -> bool:
    deadline = time.monotonic() + timeout
    while not pred() and time.monotonic() < deadline:
        time.sleep(0.02)
    return bool(pred())


def _start(srv, a) -> None:
    """GAME_START con reloj maestro simulado; espera la fase inicial."""
    with patch("server.game_setup.get_master_time",
               return_value=(1_800_000_000.0, "NTP time.aws.com")), \
         patch("server.game_setup._SYNC_TIMEOUT", 0.3):
        send(srv, a, "GAME_START")
        assert _wait(lambda: msgs(a, "TURN_START"))


def _last_turn(s) -> dict:
    return msgs(s, "TURN_START")[-1]["payload"]


@pytest.fixture()
def trio():
    srv = ParquesServer()
    a, b = login(srv, "Alice", "red"), login(srv, "Bob", "green")
    c = login(srv, "Carol", "blue")
    _start(srv, a)
    return srv, a, b, c


class TestStartupSequence:
    def test_berkeley_then_interactive_phase(self, trio):
        srv, a, b, c = trio
        assert msgs(b, "SYNC_RESULT")[-1]["payload"]["source"] == \
            "NTP time.aws.com"
        assert srv.phase == "TIRO_INICIAL" and srv.playing is False
        first = _last_turn(a)
        # Orden de asientos: rojo, amarillo, azul, verde
        assert first["phase"] == "initial" and first["color"] == "red"
        assert first["contenders"] == ["red", "blue", "green"]
        assert not msgs(a, "INITIAL_DICE")  # nada automático

    def test_only_current_player_can_roll(self, trio):
        srv, a, b, c = trio
        send(srv, b, "ROLL_DICE")
        assert "semáforo" in msgs(b, "ERROR")[-1]["payload"]["reason"]
        assert not msgs(a, "INITIAL_DICE")

    def test_moves_rejected_during_initial_phase(self, trio):
        srv, a, b, c = trio
        send(srv, a, "DRAG_MOVE", {"token_index": 0, "origin": 0,
                                   "destination": 3, "dice_value": 3})
        assert "tiro inicial" in msgs(a, "ERROR")[-1]["payload"]["reason"]

    def test_tie_rerolled_only_by_tied_players(self, trio):
        srv, a, b, c = trio
        rolls = iter([(6, 6), (2, 1), (6, 6), (1, 1), (5, 4)])
        with patch.object(srv, "_roll_dice", side_effect=lambda: next(rolls)):
            send(srv, a, "ROLL_DICE")            # red 12
            assert _last_turn(a)["color"] == "blue"
            send(srv, c, "ROLL_DICE")            # blue 3
            assert _last_turn(a)["color"] == "green"
            send(srv, b, "ROLL_DICE")            # green 12 → empate
            tie = msgs(a, "INITIAL_TIE")[-1]["payload"]
            assert tie["colors"] == ["red", "green"]
            t = _last_turn(a)
            assert t["color"] == "red" and t["round"] == 2
            assert t["contenders"] == ["red", "green"]
            send(srv, c, "ROLL_DICE")            # azul ya no participa
            assert "semáforo" in msgs(c, "ERROR")[-1]["payload"]["reason"]
            send(srv, a, "ROLL_DICE")            # red 2
            send(srv, b, "ROLL_DICE")            # green 9 → gana
        order = msgs(a, "TURN_ORDER")[-1]["payload"]
        assert order["first"] == "green"
        assert order["order"] == ["green", "red", "blue"]
        t = _last_turn(c)
        assert t["phase"] == "game" and t["color"] == "green"
        assert t["jail_attempts_left"] == 3
        assert srv.playing is True and srv.phase == "JUEGO"

    def test_disconnect_of_current_roller_passes_turn(self, trio):
        srv, a, b, c = trio
        srv._on_disconnect(a)                    # rojo tenía el turno
        t = _last_turn(b)
        assert t["phase"] == "initial" and t["color"] == "blue"
        assert "red" not in t["contenders"]

    def test_abandon_during_initial_phase_ends_game(self):
        srv = ParquesServer()
        a, b = login(srv, "Alice", "red"), login(srv, "Bob", "green")
        _start(srv, a)
        srv._on_disconnect(b)
        over = msgs(a, "GAME_OVER")[-1]["payload"]
        assert over["winner"] == "Alice" and over["reason"] == "abandono"
        assert srv.phase == "LOBBY"
