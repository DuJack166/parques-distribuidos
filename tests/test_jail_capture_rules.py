# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_jail_capture_rules.py – Salida obligatoria de la cárcel y captura
# con el primer dado (SPEC.md §3).
"""Reglas cubiertas:

* 3 intentos solo con 0 fichas activas en el recorrido; con alguna ficha
  en juego (y otras capturadas en la cárcel) el turno es un tiro normal.
* Presadas obligatorias, igual en toda la partida (también la primera
  salida): 1-1 y 6-6 sacan todas las fichas encarceladas; 2-2 a 5-5 sacan
  máximo 2.  Después el jugador conserva el turno y lanza de nuevo.
* Los dos dados se juegan por separado, pero la ficha que captura con un
  dado se queda en esa casilla: el dado restante va a otra ficha.
"""
from __future__ import annotations

from unittest.mock import patch

import pytest

from server.advisor_ai import evaluate_moves
from server.board_engine import BoardEngine
from server.board_rules import _EXITS, GOAL, JAIL
from tests.test_server_flow import duo, msgs, send, srv  # noqa: F401


def roll(srv, s, dice) -> dict:
    with patch.object(srv, "_roll_dice", return_value=dice):
        send(srv, s, "ROLL_DICE")
    return msgs(s, "DICE_RESULT")[-1]["payload"]


def place(srv, color, positions) -> None:
    for i, pos in enumerate(positions):
        srv.engine.force_position(color, i, pos)


# ── Cantidad obligatoria de fichas que salen (motor) ────────────────

@pytest.mark.parametrize("pair,expected", [(1, [0, 1, 2, 3]), (6, [0, 1, 2, 3]),
                                           (2, [0, 1]), (3, [0, 1]),
                                           (4, [0, 1]), (5, [0, 1])])
def test_first_exit_follows_the_same_rule(pair, expected):
    e = BoardEngine()
    e.add_player("red")
    assert e.release_from_jail("red", (pair, pair)) == expected


@pytest.mark.parametrize("jailed", [1, 2, 3, 4])
@pytest.mark.parametrize("pair", [1, 2, 3, 4, 5, 6])
def test_release_count_after_captures(jailed, pair):
    e = BoardEngine()
    e.add_player("red")
    for i in range(4):
        e.force_position("red", i, JAIL if i < jailed else 10 + i)
    expected = jailed if pair in (1, 6) else min(2, jailed)
    assert e.jail_release_count("red", (pair, pair)) == expected
    released = e.release_from_jail("red", (pair, pair))
    assert len(released) == expected
    assert e.jail_count("red") == jailed - expected
    assert all(e.get_positions("red")[i] == _EXITS["red"] for i in released)


def test_no_release_without_pair():
    e = BoardEngine()
    e.add_player("blue")
    assert e.release_from_jail("blue", (3, 4)) == []
    assert e.jail_count("blue") == 4


# ── Intentos: solo con 0 fichas activas ─────────────────────────────

class TestAttempts:
    def test_three_attempts_only_with_no_active_tokens(self, duo):  # noqa: F811
        srv, a, _ = duo
        place(srv, "red", [GOAL, JAIL, JAIL, JAIL])   # meta no cuenta como activa
        res = roll(srv, a, (1, 2))
        assert res["jail_result"]["attempts_left"] == 2
        assert srv.turns.current_turn_color() == "red"

    def test_one_active_token_means_single_normal_roll(self, duo):  # noqa: F811
        srv, a, _ = duo
        place(srv, "red", [10, JAIL, JAIL, JAIL])
        res = roll(srv, a, (1, 2))
        assert res["jail_result"] is None and res["remaining_dice"] == [1, 2]
        send(srv, a, "DRAG_MOVE", {"token_index": 0, "origin": 10,
                                   "destination": 13, "dice_value": 3})
        assert srv.turns.current_turn_color() == "green"

    def test_active_token_without_moves_loses_turn_at_once(self, duo):  # noqa: F811
        srv, a, _ = duo
        place(srv, "red", [207, JAIL, JAIL, JAIL])    # 207 + 2..6 se pasa
        res = roll(srv, a, (2, 3))
        assert res["no_legal_moves"] and res["turn_over"]
        assert srv.turns.current_turn_color() == "green"


# ── Presadas obligatorias en el servidor ────────────────────────────

class TestMandatoryRelease:
    @pytest.mark.parametrize("pair,n", [((1, 1), 4), ((6, 6), 4), ((2, 2), 2),
                                        ((3, 3), 2), ((4, 4), 2), ((5, 5), 2)])
    def test_first_exit_of_the_game(self, duo, pair, n):  # noqa: F811
        srv, a, _ = duo
        res = roll(srv, a, pair)
        assert res["jail_consumed"] and res["jail_result"]["released_count"] == n
        assert srv.engine.get_positions("red") == [0] * n + [JAIL] * (4 - n)
        assert res["extra_roll"] and not res["turn_over"]
        assert res["remaining_dice"] == []            # no se mueve con ese par

    @pytest.mark.parametrize("pair,expected", [
        ((1, 1), [0, 0, 0, 0]), ((6, 6), [0, 0, 0, 0]),
        ((2, 2), [0, 0, JAIL, JAIL]), ((5, 5), [0, 0, JAIL, JAIL])])
    def test_all_four_captured_after_first_exit(self, duo, pair, expected):  # noqa: F811
        srv, a, _ = duo
        roll(srv, a, (6, 6))                          # primera salida: las 4
        place(srv, "red", [JAIL] * 4)                 # luego las capturan todas
        res = roll(srv, a, (1, 2))                    # vuelven los 3 intentos
        assert res["jail_result"]["attempts_left"] == 2
        res = roll(srv, a, pair)
        assert srv.engine.get_positions("red") == expected
        assert res["extra_roll"] and res["remaining_dice"] == []

    @pytest.mark.parametrize("pair,expected", [
        ((6, 6), [10, 0, 0, 0]), ((1, 1), [10, 0, 0, 0]),
        ((3, 3), [10, 0, 0, JAIL]), ((4, 4), [10, 0, 0, JAIL])])
    def test_after_capture_with_active_token(self, duo, pair, expected):  # noqa: F811
        srv, a, _ = duo
        place(srv, "red", [10, JAIL, JAIL, JAIL])
        res = roll(srv, a, pair)
        assert res["jail_result"]["released_count"] == expected.count(0)
        assert srv.engine.get_positions("red") == expected
        assert res["remaining_dice"] == [] and srv.remaining_dice.get("red") is None

    def test_single_jailed_token_with_middle_pair(self, duo):  # noqa: F811
        srv, a, _ = duo
        place(srv, "red", [10, 20, 30, JAIL])
        roll(srv, a, (5, 5))
        assert srv.engine.get_positions("red") == [10, 20, 30, 0]

    def test_keeps_turn_and_rolls_again_to_move(self, duo):  # noqa: F811
        srv, a, _ = duo
        place(srv, "red", [10, JAIL, JAIL, JAIL])
        roll(srv, a, (2, 2))
        assert srv.turns.current_turn_color() == "red"
        res = roll(srv, a, (1, 3))                    # relanza para mover
        assert res["jail_result"] is None and res["remaining_dice"] == [1, 3]
        send(srv, a, "DRAG_MOVE", {"token_index": 1, "origin": 0,
                                   "destination": 4, "dice_value": 4})
        assert srv.engine.get_positions("red")[1] == 4
        assert srv.turns.current_turn_color() == "green"

    def test_pair_without_jailed_tokens_is_a_normal_move(self, duo):  # noqa: F811
        srv, a, _ = duo
        place(srv, "red", [10, GOAL, GOAL, GOAL])
        res = roll(srv, a, (3, 3))
        assert res["jail_result"] is None and res["remaining_dice"] == [3, 3]


# ── Captura con un dado: esa ficha se queda ─────────────────────────

def capture_with_3(srv, a, red):
    place(srv, "red", red)
    srv.engine.force_position("green", 0, 13)     # 13 no es seguro
    roll(srv, a, (5, 3))
    send(srv, a, "DRAG_MOVE", {"token_index": 0, "origin": 10,
                               "destination": 13, "dice_value": 3})


class TestCaptureLocksTheToken:
    def test_capturing_token_cannot_use_the_other_die(self, duo):  # noqa: F811
        srv, a, b = duo
        capture_with_3(srv, a, [10, 30, GOAL, GOAL])
        ok = msgs(b, "MOVE_OK")[-1]["payload"]
        assert ok["captured"] and ok["positions"]["green"][0] == JAIL
        assert ok["remaining_dice"] == [5] and ok["locked_token"] == 0
        rec = msgs(a, "RECOMMENDATION")[-1]["payload"]   # privada al jugador
        assert rec["token_index"] == 1 and not msgs(b, "RECOMMENDATION")
        send(srv, a, "DRAG_MOVE", {"token_index": 0, "origin": 13,
                                   "destination": 18, "dice_value": 5})
        assert "otra ficha" in msgs(a, "MOVE_FAIL")[-1]["payload"]["reason"]
        assert srv.engine.get_positions("red")[0] == 13
        send(srv, a, "DRAG_MOVE", {"token_index": 1, "origin": 30,
                                   "destination": 35, "dice_value": 5})
        assert srv.engine.get_positions("red")[:2] == [13, 35]
        assert srv.turns.current_turn_color() == "green"

    def test_die_is_lost_if_no_other_token_can_move(self, duo):  # noqa: F811
        srv, a, b = duo
        capture_with_3(srv, a, [10, GOAL, GOAL, GOAL])
        ok = msgs(b, "MOVE_OK")[-1]["payload"]
        assert ok["discarded_die"] == 5 and ok["remaining_dice"] == []
        assert ok["locked_token"] is None and ok["turn_over"]
        assert srv.engine.get_positions("red")[0] == 13
        assert srv.turns.current_turn_color() == "green"

    def test_capture_with_the_sum_has_no_leftover(self, duo):  # noqa: F811
        srv, a, b = duo
        place(srv, "red", [10, 30, GOAL, GOAL])
        srv.engine.force_position("green", 0, 18)
        roll(srv, a, (5, 3))
        send(srv, a, "DRAG_MOVE", {"token_index": 0, "origin": 10,
                                   "destination": 18, "dice_value": 8})
        ok = msgs(b, "MOVE_OK")[-1]["payload"]
        assert ok["captured"] and ok["locked_token"] is None and ok["turn_over"]

    def test_lock_ends_with_the_roll(self, duo):  # noqa: F811
        srv, a, _ = duo
        place(srv, "red", [10, 30, GOAL, GOAL])
        srv.engine.force_position("green", 0, 13)
        roll(srv, a, (3, 3))                          # par: vuelve a lanzar
        send(srv, a, "DRAG_MOVE", {"token_index": 0, "origin": 10,
                                   "destination": 13, "dice_value": 3})
        send(srv, a, "DRAG_MOVE", {"token_index": 1, "origin": 30,
                                   "destination": 33, "dice_value": 3})
        assert srv.turns.current_turn_color() == "red"
        roll(srv, a, (1, 2))
        send(srv, a, "DRAG_MOVE", {"token_index": 0, "origin": 13,
                                   "destination": 14, "dice_value": 1})
        assert srv.engine.get_positions("red")[0] == 14

    def test_advisor_skips_the_locked_token(self):
        e = BoardEngine()
        e.add_player("red")
        e.add_player("green")
        e.force_position("red", 0, 10)
        e.force_position("red", 1, 30)
        e.force_position("green", 0, 13)
        assert e.move_token("red", 0, 10, 13, 3)["captured"]
        e.lock_token("red", 0)
        assert not e.move_token("red", 0, 13, 18, 5)["valid"]
        moves = evaluate_moves(e, "red", (5, 3), [5])
        assert moves and all(m.token_index == 1 for m in moves)
