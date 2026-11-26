# Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
# tests/test_single_die.py – Último tramo con un solo dado (SPEC §3).
"""Con 3 fichas en la Meta y la 4.ª en juego a 6 casillas o menos, el jugador
lanza un solo dado: no hay pares (ni tiro extra), la ficha debe entrar con el
número exacto y, si se pasa, el turno pasa al siguiente."""
from __future__ import annotations

from unittest.mock import patch

from server.board_rules import GOAL, JAIL, TOTAL_PATH, single_die_turn, steps_to_goal
from tests.test_server_flow import duo, msgs, send, srv  # noqa: F401  (fixtures)


def setup(srv, last):
    for i, p in enumerate([GOAL, GOAL, GOAL, last]):
        srv.engine.force_position("red", i, p)


def test_steps_to_goal_match_the_board():
    assert steps_to_goal("red", 0) == TOTAL_PATH == 71
    assert steps_to_goal("red", 63) == 8 and steps_to_goal("red", 202) == 6
    assert steps_to_goal("green", 46) == 8 and steps_to_goal("red", JAIL) is None


def test_rule_needs_three_crowned_and_six_or_less():
    assert single_die_turn("red", [GOAL, GOAL, GOAL, 202])          # 6 casillas
    assert not single_die_turn("red", [GOAL, GOAL, GOAL, 201])      # 7 casillas
    assert not single_die_turn("red", [GOAL, GOAL, 207, 207])       # solo 2 en la Meta
    assert not single_die_turn("red", [GOAL, GOAL, GOAL, JAIL])     # la última no está en juego


def test_roll_gives_one_die_and_exact_entry_wins(duo):
    srv, a, _ = duo
    setup(srv, 205)                                     # le faltan 3
    with patch.object(srv, "_roll_dice", return_value=(3, 3)):
        send(srv, a, "ROLL_DICE")
    dr = msgs(a, "DICE_RESULT")[-1]["payload"]
    assert dr["dice"] == [3] and dr["single_die"] and not dr["is_pair"]
    assert dr["remaining_dice"] == [3] and not dr["extra_roll"]
    send(srv, a, "DRAG_MOVE", {"token_index": 3, "origin": 205,
                               "destination": GOAL, "dice_value": 3})
    assert msgs(a, "GAME_OVER")[-1]["payload"]["winner"] == "Alice"


def test_too_high_passes_the_turn(duo):
    srv, a, _ = duo
    setup(srv, 205)
    with patch.object(srv, "_roll_dice", return_value=(5, 5)):   # sería par con 2 dados
        send(srv, a, "ROLL_DICE")
    dr = msgs(a, "DICE_RESULT")[-1]["payload"]
    assert dr["dice"] == [5] and dr["no_legal_moves"] and dr["turn_over"]
    assert srv.turns.current_turn_color() == "green"


def test_turn_start_announces_it(duo):
    srv, a, b = duo
    setup(srv, 205)
    srv._bcast_turn_start()
    assert msgs(b, "TURN_START")[-1]["payload"]["single_die"] is True
