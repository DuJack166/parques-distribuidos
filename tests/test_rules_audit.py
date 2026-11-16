# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_rules_audit.py – Auditoría de reglas (SPEC.md §3 y §4).
"""Comprueba en el servidor: protección total del pasillo propio,
seguros/salidas sin captura, retención de turno por pares, premio de
3 pares (coronar ficha elegida) y rechazo de destinos falsificados."""
from __future__ import annotations

from unittest.mock import patch

import pytest

from server.board_engine import BoardEngine
from server.board_rules import (_ALL_SAFE, _EXITS, GOAL, JAIL, VALID_COLORS,
                                compute_destination, is_hallway_of)
from tests.test_server_flow import duo, login, msgs, send, srv  # noqa: F401


@pytest.fixture()
def engine():
    e = BoardEngine()
    for c in VALID_COLORS:
        e.add_player(c)
    return e


class TestHallwayProtection:
    def test_no_rival_can_ever_reach_a_foreign_hallway(self):
        """Barrido exhaustivo: ningún origen + dado lleva a un rival al
        pasillo de otro color."""
        origins = list(range(68)) + [b + k for b in (200, 300, 400, 500)
                                     for k in range(1, 8)]
        for mover in VALID_COLORS:
            for origin in origins:
                for dv in range(1, 13):
                    dest = compute_destination(mover, origin, dv)
                    if dest is None or dest == GOAL or dest < 200:
                        continue
                    assert is_hallway_of(mover, dest), (mover, origin, dv)

    def test_token_in_own_hallway_is_safe(self, engine):
        engine.force_position("red", 0, 203)
        assert engine.is_safe_position("red", 203)
        assert engine._try_capture("green", 203) is False
        assert engine.get_positions("red")[0] == 203


class TestSafeSquares:
    @pytest.mark.parametrize("square", sorted(_ALL_SAFE))
    def test_safe_and_exit_squares_never_capture(self, engine, square):
        engine.force_position("green", 0, square)
        origin = (square - 3) % 68
        engine.force_position("red", 0, origin)
        dest = compute_destination("red", origin, 3)
        if dest != square:
            pytest.skip("red gira a su pasillo antes de esa casilla")
        res = engine.move_token("red", 0, origin, square, 3)
        assert res == {"valid": True, "captured": False}
        assert engine.get_positions("green")[0] == square

    def test_exits_are_protected(self):
        assert set(_EXITS.values()) <= _ALL_SAFE

    def test_capture_on_common_square(self, engine):
        engine.force_position("green", 0, 10)
        engine.force_position("red", 0, 8)
        assert engine.move_token("red", 0, 8, 10, 2)["captured"] is True
        assert engine.get_positions("green")[0] == JAIL


class TestPairsAndCrown:
    def test_pair_keeps_turn(self, duo):  # noqa: F811
        srv, a, b = duo
        for i, pos in enumerate([10, GOAL, GOAL, GOAL]):  # sin fichas en cárcel
            srv.engine.force_position("red", i, pos)
        with patch.object(srv, "_roll_dice", return_value=(2, 2)):
            send(srv, a, "ROLL_DICE")
        dr = msgs(a, "DICE_RESULT")[-1]["payload"]
        assert dr["is_pair"] and dr["extra_roll"] and not dr["turn_over"]
        send(srv, a, "DRAG_MOVE", {"token_index": 0, "origin": 10,
                                   "destination": 14, "dice_value": 4})
        ok = msgs(a, "MOVE_OK")[-1]["payload"]
        assert ok["extra_roll"] is True and ok["turn_over"] is False
        assert srv.turns.current_turn_color() == "red"

    def test_three_pairs_let_player_choose_token_to_crown(self, duo):  # noqa: F811
        srv, a, b = duo
        for i, pos in enumerate([10, 30, GOAL, GOAL]):
            srv.engine.force_position("red", i, pos)
        srv.engine._pairs_count["red"] = 2
        with patch.object(srv, "_roll_dice", return_value=(5, 5)):
            send(srv, a, "ROLL_DICE")
        dr = msgs(a, "DICE_RESULT")[-1]["payload"]
        assert dr["crown_reward"] and sorted(dr["crownable"]) == [0, 1]
        send(srv, a, "CROWN_SELECT", {"token_index": 1})
        assert srv.engine.get_positions("red")[1] == GOAL
        assert msgs(b, "CROWN_OK")[-1]["payload"]["token_index"] == 1


class TestServerAuthority:
    @pytest.mark.parametrize("fake_dest", [20, 13, 201, GOAL])
    def test_forged_destination_rejected(self, duo, fake_dest):  # noqa: F811
        srv, a, b = duo
        srv.engine.force_position("red", 0, 10)
        with patch.object(srv, "_roll_dice", return_value=(1, 2)):
            send(srv, a, "ROLL_DICE")
        send(srv, a, "DRAG_MOVE", {"token_index": 0, "origin": 10,
                                   "destination": fake_dest, "dice_value": 1})
        assert msgs(a, "MOVE_FAIL")
        assert srv.engine.get_positions("red")[0] == 10
