# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_turn_timeout.py – Límite de 1:30 por turno (server/turn_timer.py).
"""Si el jugador en turno se demora, el servidor mueve sus fichas al azar
con los dados pendientes, difunde ``TURN_TIMEOUT`` y cede el turno."""
from __future__ import annotations

import threading
import time
from unittest.mock import patch

from server.board_rules import GOAL
from tests.test_server_flow import duo, login, msgs, send, srv, start_playing  # noqa: F401


def _fire(srv, color="red"):
    """Dispara el temporizador del turno actual de forma síncrona."""
    srv._on_turn_timeout(srv._turn_gen, color)


class TestTurnTimeout:
    def test_turn_start_announces_limit_and_arms_timer(self, srv):
        srv.turn_timeout = 90
        a, _ = login(srv, "Alice", "red"), login(srv, "Bob", "green")
        start_playing(srv)
        srv._bcast_turn_start()
        assert msgs(a, "TURN_START")[-1]["payload"]["turn_seconds"] == 90
        assert srv._turn_timer is not None and srv._turn_timer.is_alive()
        srv._cancel_turn_timer()

    def test_pending_dice_are_played_at_random_then_turn_passes(self, duo):
        srv, a, b = duo
        srv.engine.force_position("red", 0, 10)
        srv.engine.force_position("red", 1, 20)
        with patch.object(srv, "_roll_dice", return_value=(2, 5)):
            send(srv, a, "ROLL_DICE")
        _fire(srv)
        moves = msgs(b, "MOVE_OK")
        assert moves and all(m["payload"]["auto"] for m in moves)
        assert sum(m["payload"]["destination"] - m["payload"]["origin"]
                   for m in moves) == 7
        out = msgs(b, "TURN_TIMEOUT")[-1]["payload"]
        assert out["color"] == "red" and out["moves"] == len(moves)
        assert srv.turns.current_turn_color() == "green"
        assert "red" not in srv.remaining_dice

    def test_remaining_single_die_after_manual_move(self, duo):
        srv, a, _ = duo
        srv.engine.force_position("red", 0, 10)
        with patch.object(srv, "_roll_dice", return_value=(2, 5)):
            send(srv, a, "ROLL_DICE")
        send(srv, a, "DRAG_MOVE", {"token_index": 0, "origin": 10,
                                   "destination": 12, "dice_value": 2})
        _fire(srv)
        assert srv.engine.get_positions("red")[0] == 17
        assert srv.turns.current_turn_color() == "green"

    def test_without_rolling_only_loses_turn(self, duo):
        srv, a, b = duo
        before = srv.engine.get_all_positions()
        _fire(srv)
        assert not msgs(b, "MOVE_OK")
        assert msgs(b, "TURN_TIMEOUT")[-1]["payload"]["moves"] == 0
        assert srv.engine.get_all_positions() == before
        assert srv.turns.current_turn_color() == "green"
        assert msgs(b, "TURN_START")[-1]["payload"]["color"] == "green"

    def test_pending_crown_is_chosen_at_random(self, duo):
        srv, a, _ = duo
        srv.engine.force_position("red", 0, 10)
        srv.engine.force_position("red", 1, 30)
        srv.pending_crown["red"] = True
        _fire(srv)
        crowned = msgs(a, "CROWN_OK")[-1]["payload"]["token_index"]
        assert crowned in (0, 1)
        assert srv.engine.get_positions("red")[crowned] == GOAL
        assert srv.turns.current_turn_color() == "green"

    def test_random_move_reaching_goal_wins(self, duo):
        srv, a, b = duo
        for i, p in enumerate([GOAL, GOAL, GOAL, 10]):
            srv.engine.force_position("red", i, p)
        srv.remaining_dice["red"] = [3]
        srv._pending_dice["red"] = (3, 4)
        with patch("server.turn_timer.legal_moves",
                   return_value=[(3, 3, GOAL)]), \
                patch.object(srv.engine, "move_token", side_effect=lambda *a: (
                    srv.engine.force_position("red", 3, GOAL)
                    or {"valid": True, "captured": False})):
            _fire(srv)
        over = msgs(b, "GAME_OVER")[-1]["payload"]
        assert over["winner"] == "Alice" and over["reason"] == "meta"

    def test_stale_timer_does_nothing(self, duo):
        srv, a, b = duo
        old = srv._turn_gen
        srv._cancel_turn_timer()          # el turno ya cambió de generación
        srv._on_turn_timeout(old, "red")
        assert not msgs(b, "TURN_TIMEOUT")
        assert srv.turns.current_turn_color() == "red"

    def test_busy_semaphore_retries_later(self, duo):
        srv, a, b = duo
        assert srv.turns.try_acquire_turn("red")   # acción en curso
        with patch.object(srv, "_start_timer") as retry:
            _fire(srv)
        retry.assert_called_once()
        srv.turns.release_turn("red")
        assert srv.turns.current_turn_color() == "red"

    def test_real_timer_expires(self, duo):
        srv, a, b = duo
        srv.turn_timeout = 0.05
        done = threading.Event()
        real = srv._advance
        with patch.object(srv, "_advance",
                          side_effect=lambda: (real(), done.set())):
            srv._bcast_turn_start()
            assert done.wait(2)
        assert msgs(b, "TURN_TIMEOUT")
        srv._cancel_turn_timer()
        time.sleep(0.1)   # el timer del nuevo turno ya no hace nada
        assert len(msgs(b, "TURN_TIMEOUT")) == 1

    def test_reset_game_cancels_timer(self, duo):
        srv, a, b = duo
        gen = srv._turn_gen
        srv._finish_game("Alice")
        assert srv._turn_gen != gen
        srv._on_turn_timeout(gen, "red")
        assert not msgs(b, "TURN_TIMEOUT")
