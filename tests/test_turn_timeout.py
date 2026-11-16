# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_turn_timeout.py – Límite de 1:30 por turno (server/turn_timer.py).
"""Si el jugador en turno se demora, el servidor difunde ``TURN_TIMEOUT``
y juega el turno por él, todo al azar: lanza los dados si no lo había
hecho, mueve con cada dado sin evaluar la jugada, corona al azar y sigue
las reglas (cárcel, pares) hasta que el turno pasa al siguiente."""
from __future__ import annotations

import threading
import time
from unittest.mock import patch

from server.board_rules import GOAL, JAIL
from tests.test_server_flow import duo, login, msgs, send, srv, start_playing  # noqa: F401


def _fire(srv, color="red"):
    """Dispara el temporizador del turno actual de forma síncrona."""
    srv._on_turn_timeout(srv._turn_gen, color)


def _types(session) -> list[str]:
    return [m["type"] for m in msgs(session)]


def _steps(session) -> int:
    """Casillas avanzadas por los MOVE_OK (movimientos en el recorrido)."""
    return sum(m["payload"]["destination"] - m["payload"]["origin"]
               for m in msgs(session, "MOVE_OK"))


class TestAutoPlayWithoutRolling:
    """El jugador no lanzó: el servidor lanza y mueve por él."""

    def test_rolls_and_moves_at_random_then_turn_passes(self, duo):
        srv, a, b = duo
        srv.engine.force_position("red", 0, 10)
        srv.engine.force_position("red", 1, 20)
        with patch.object(srv, "_roll_dice", return_value=(2, 5)):
            _fire(srv)
        kinds = [t for t in _types(b)
                 if t in ("TURN_TIMEOUT", "DICE_RESULT", "MOVE_OK", "TURN_START")]
        assert kinds[0] == "TURN_TIMEOUT" and kinds[1] == "DICE_RESULT"
        assert kinds[-1] == "TURN_START"
        dice = msgs(b, "DICE_RESULT")[-1]["payload"]
        assert dice["dice"] == [2, 5] and dice["auto"] is True
        moves = msgs(b, "MOVE_OK")
        assert moves and all(m["payload"]["auto"] for m in moves)
        assert _steps(b) == 7                       # usó los dos dados
        out = msgs(b, "TURN_TIMEOUT")[-1]["payload"]
        assert out["color"] == "red" and out["phase"] == "game"
        assert srv.turns.current_turn_color() == "green"
        assert msgs(b, "TURN_START")[-1]["payload"]["color"] == "green"
        assert "red" not in srv.remaining_dice

    def test_all_in_jail_uses_the_three_attempts(self, duo):
        srv, a, b = duo
        with patch.object(srv, "_roll_dice", return_value=(1, 2)):
            _fire(srv)
        rolls = msgs(b, "DICE_RESULT")
        assert len(rolls) == 3 and all(r["payload"]["auto"] for r in rolls)
        assert rolls[-1]["payload"]["jail_result"]["turn_lost"] is True
        assert srv.engine.get_positions("red") == [JAIL] * 4
        assert srv.turns.current_turn_color() == "green"

    def test_pair_releases_from_jail_and_rolls_again(self, duo):
        srv, a, b = duo
        with patch.object(srv, "_roll_dice", side_effect=[(3, 3), (2, 5)]):
            _fire(srv)
        rolls = [r["payload"] for r in msgs(b, "DICE_RESULT")]
        assert [r["dice"] for r in rolls] == [[3, 3], [2, 5]]
        assert rolls[0]["jail_consumed"] and rolls[0]["jail_result"]["released_count"] == 4
        assert _steps(b) == 7
        assert JAIL not in srv.engine.get_positions("red")
        assert srv.turns.current_turn_color() == "green"

    def test_pairs_keep_the_turn_until_a_normal_roll(self, duo):
        srv, a, b = duo
        for i, pos in enumerate([10, 20, 30, 40]):   # nadie en la cárcel
            srv.engine.force_position("red", i, pos)
        with patch.object(srv, "_roll_dice", side_effect=[(4, 4), (1, 2)]):
            _fire(srv)
        assert len(msgs(b, "DICE_RESULT")) == 2     # el par dio otro lanzamiento
        assert _steps(b) == 8 + 3
        assert srv.turns.current_turn_color() == "green"

    def test_player_gets_no_private_errors_or_advice(self, duo):
        srv, a, b = duo
        srv.engine.force_position("red", 0, 10)
        with patch.object(srv, "_roll_dice", return_value=(2, 5)):
            _fire(srv)
        assert not msgs(a, "RECOMMENDATION")
        assert not msgs(a, "MOVE_FAIL") and not msgs(a, "ERROR")


class TestAutoPlayWithPendingDice:
    """El jugador ya lanzó pero no movió: el servidor mueve al azar."""

    def test_pending_dice_are_played_without_rolling_again(self, duo):
        srv, a, b = duo
        srv.engine.force_position("red", 0, 10)
        srv.engine.force_position("red", 1, 20)
        with patch.object(srv, "_roll_dice", return_value=(2, 5)):
            send(srv, a, "ROLL_DICE")
        _fire(srv)
        assert len(msgs(b, "DICE_RESULT")) == 1     # solo el del jugador
        assert "auto" not in msgs(b, "DICE_RESULT")[0]["payload"]
        assert all(m["payload"]["auto"] for m in msgs(b, "MOVE_OK"))
        assert _steps(b) == 7
        assert srv.turns.current_turn_color() == "green"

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

    def test_choice_is_random_over_every_legal_move(self, duo):
        """No evalúa jugadas: ``random.choice`` recibe todas las legales."""
        srv, a, b = duo
        srv.engine.force_position("red", 0, 10)
        srv.engine.force_position("red", 1, 20)
        srv.engine.force_position("green", 0, 12)   # captura posible con el 2
        with patch.object(srv, "_roll_dice", return_value=(2, 5)):
            send(srv, a, "ROLL_DICE")
        seen = []
        with patch("server.turn_timer.random.choice",
                   side_effect=lambda opts: seen.append(list(opts)) or opts[-1]):
            _fire(srv)
        # 2 fichas × (dado 2, dado 5, suma 7) = 6 jugadas candidatas
        assert sorted(seen[0]) == sorted(
            (i, dv, o + dv) for i, o in ((0, 10), (1, 20)) for dv in (2, 5, 7))
        assert srv.turns.current_turn_color() == "green"

    def test_pending_crown_is_chosen_at_random(self, duo):
        srv, a, _ = duo
        srv.engine.force_position("red", 0, 10)
        srv.engine.force_position("red", 1, 30)
        srv.pending_crown["red"] = True
        _fire(srv)
        crown = msgs(a, "CROWN_OK")[-1]["payload"]
        assert crown["token_index"] in (0, 1) and crown["auto"] is True
        assert srv.engine.get_positions("red")[crown["token_index"]] == GOAL
        assert srv.turns.current_turn_color() == "green"

    def test_random_move_reaching_goal_wins(self, duo):
        srv, a, b = duo
        for i, p in enumerate([GOAL, GOAL, GOAL, 207]):   # a 1 de la Meta
            srv.engine.force_position("red", i, p)
        srv.remaining_dice["red"] = [1]
        srv._pending_dice["red"] = (1, 4)
        _fire(srv)
        over = msgs(b, "GAME_OVER")[-1]["payload"]
        assert over["winner"] == "Alice" and over["reason"] == "meta"
        assert srv._auto is False


class TestInitialRollTimeout:
    """El límite también aplica al dado inicial: el servidor lo lanza."""

    def _initial(self, srv):
        a, b = login(srv, "Alice", "red"), login(srv, "Bob", "green")
        srv.turns.start_game()
        srv.game_started = True
        srv._begin_initial_roll()
        return a, b

    def test_initial_turn_start_announces_limit(self, srv):
        srv.turn_timeout = 90
        a, _ = self._initial(srv)
        start = msgs(a, "TURN_START")[-1]["payload"]
        assert start["phase"] == "initial" and start["turn_seconds"] == 90
        assert srv._turn_timer is not None and srv._turn_timer.is_alive()
        srv._cancel_turn_timer()

    def test_server_rolls_the_initial_dice_for_idle_players(self, srv):
        a, b = self._initial(srv)
        with patch.object(srv, "_roll_dice", side_effect=[(6, 5), (1, 2)]):
            _fire(srv, "red")
            first = msgs(b, "INITIAL_DICE")[-1]["payload"]
            assert first["color"] == "red" and first["auto"] is True
            assert msgs(b, "TURN_TIMEOUT")[-1]["payload"]["phase"] == "initial"
            assert srv.turns.current_turn_color() == "green"
            _fire(srv, "green")
        assert msgs(b, "TURN_ORDER")[-1]["payload"]["first"] == "red"
        start = msgs(b, "TURN_START")[-1]["payload"]
        assert start["phase"] == "game" and start["color"] == "red"
        assert srv.playing


class TestTimerLifecycle:
    def test_turn_start_announces_limit_and_arms_timer(self, srv):
        srv.turn_timeout = 90
        a, _ = login(srv, "Alice", "red"), login(srv, "Bob", "green")
        start_playing(srv)
        srv._bcast_turn_start()
        assert msgs(a, "TURN_START")[-1]["payload"]["turn_seconds"] == 90
        assert srv._turn_timer is not None and srv._turn_timer.is_alive()
        srv._cancel_turn_timer()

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
                          side_effect=lambda: (real(), done.set())), \
                patch.object(srv, "_roll_dice", return_value=(1, 2)):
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
