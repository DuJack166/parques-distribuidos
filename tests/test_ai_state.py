# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_ai_state.py – Planes de turno del motor de IA frente al BoardEngine real.
from __future__ import annotations

import random

import pytest

from server.ai.state import (crown, from_engine, has_legal_move, legal_moves,
                             make_state, none_on_board, release, turn_plans)
from server.board_engine import BoardEngine
from server.board_rules import _ALL_SAFE, _EXITS, GOAL, JAIL, VALID_COLORS


def engine_from(positions: dict) -> BoardEngine:
    e = BoardEngine()
    for color, toks in positions.items():
        e.add_player(color)
        for i, pos in enumerate(toks):
            e.force_position(color, i, pos)
    return e


def random_positions(rng: random.Random) -> dict:
    colors = rng.sample(VALID_COLORS, rng.randint(2, 4))
    used: dict[int, str] = {}
    out = {}
    for color in colors:
        toks = []
        for _ in range(4):
            kind = rng.random()
            if kind < 0.2:
                toks.append(JAIL)
            elif kind < 0.3:
                toks.append(GOAL)
            elif kind < 0.45:
                toks.append({"red": 200, "green": 300, "yellow": 400,
                             "blue": 500}[color] + rng.randint(1, 7))
            else:
                while True:   # casilla alcanzable y sin rival en casilla abierta
                    sq = (_EXITS[color] + rng.randint(0, 63)) % 68
                    if sq in _ALL_SAFE or used.get(sq, color) == color:
                        break
                used.setdefault(sq, color)
                toks.append(sq)
        out[color] = toks
    return out


class TestPlansMatchEngine:
    def test_fuzz_every_plan_is_legal_in_the_real_engine(self):
        rng = random.Random(2026)
        checked = 0
        for _ in range(500):
            positions = random_positions(rng)
            color = rng.choice(list(positions))
            dice = (rng.randint(1, 6), rng.randint(1, 6))
            state = make_state(positions, list(positions))
            for plan in turn_plans(state, color, dice):
                e = engine_from(positions)
                for m in plan.moves:
                    res = e.move_token(color, m.token, m.origin, m.dest, m.die)
                    assert res["valid"], (positions, dice, m)
                    assert res["captured"] == bool(m.captured)
                assert {c: tuple(p) for c, p in e.get_all_positions().items()} \
                    == dict(zip(plan.state.order, plan.state.tokens))
                checked += 1
        assert checked > 2000

    def test_no_plans_iff_engine_has_no_legal_single_move(self):
        rng = random.Random(7)
        for _ in range(300):
            positions = random_positions(rng)
            color = rng.choice(list(positions))
            dice = (rng.randint(1, 6), rng.randint(1, 6))
            state = make_state(positions, list(positions))
            assert bool(turn_plans(state, color, dice)) == \
                has_legal_move(state, color, dice)


class TestDiceSplitting:
    def test_sum_and_split_are_both_offered(self):
        st = make_state({"red": [10, 30, GOAL, GOAL], "green": [JAIL] * 4},
                        ["red", "green"])
        finals = {p.state.of("red")[:2] for p in turn_plans(st, "red", (5, 3))}
        assert (18, 30) in finals and (10, 38) in finals      # suma
        assert (15, 33) in finals and (13, 35) in finals      # un dado cada ficha

    def test_capture_with_first_die_leaves_that_token_still(self):
        st = make_state({"red": [10, GOAL, GOAL, GOAL], "green": [13, 100, 100, 100]},
                        ["red", "green"])
        plans = turn_plans(st, "red", (5, 3))
        split = next(p for p in plans if p.captured)
        assert [(m.origin, m.dest, m.die) for m in split.moves] == [(10, 13, 3)]
        assert split.discarded == 5
        assert split.state.of("green")[0] == JAIL
        by_sum = next(p for p in plans if len(p.moves) == 1)
        assert by_sum.moves[0].die == 8 and not by_sum.captured   # la suma no captura al pasar

    def test_die_without_legal_move_is_discarded(self):
        st = make_state({"red": [206, GOAL, GOAL, JAIL], "green": [JAIL] * 4},
                        ["red", "green"])
        (plan,) = turn_plans(st, "red", (1, 5))
        assert plan.moves[0].dest == 207 and plan.discarded == 5

    def test_no_capture_on_protected_squares(self):
        st = make_state({"red": [5, GOAL, GOAL, GOAL], "green": [7, 100, 100, 100]},
                        ["red", "green"])
        assert all(not p.captured for p in turn_plans(st, "red", (2, 4)))

    def test_capturing_token_keeps_still_for_the_other_die(self):
        st = make_state({"red": [10, 30, GOAL, GOAL], "green": [13, JAIL, JAIL, JAIL]},
                        ["red", "green"])
        plans = turn_plans(st, "red", (3, 5))
        caps = [p for p in plans if p.captured and len(p.moves) == 2]
        assert caps and all(p.moves[1].token == 1 for p in caps)
        assert all(p.state.frozen is None for p in plans)
        alone = make_state({"red": [10, GOAL, GOAL, GOAL], "green": [13, JAIL, JAIL, JAIL]},
                           ["red", "green"])
        cap = [p for p in turn_plans(alone, "red", (3, 5)) if p.captured]
        assert [len(p.moves) for p in cap] == [1] and cap[0].discarded == 5

    def test_single_remaining_die(self):
        st = make_state({"red": [10, 30, GOAL, GOAL], "green": [JAIL] * 4},
                        ["red", "green"])
        plans = turn_plans(st, "red", (5, 3), remaining=[5])
        assert {p.moves[0].dest for p in plans} == {15, 35}
        assert all(len(p.moves) == 1 for p in plans)


class TestJailRuleAndState:
    @pytest.mark.parametrize("pair,count", [(1, 4), (6, 4), (2, 2), (5, 2)])
    def test_first_exit_follows_the_same_rule(self, pair, count):
        st = make_state({"red": [JAIL] * 4, "green": [JAIL] * 4}, ["red", "green"])
        after, n = release(st, "red", pair)
        assert n == count and after.of("red").count(0) == count

    @pytest.mark.parametrize("pair,expected", [(1, 3), (6, 3), (2, 2), (5, 2)])
    def test_release_after_captures(self, pair, expected):
        st = make_state({"red": [10, JAIL, JAIL, JAIL], "green": [JAIL] * 4},
                        ["red", "green"])
        assert release(st, "red", pair)[1] == expected

    def test_from_engine_tracks_order_and_locked_token(self):
        e = engine_from({"red": [10, 30, GOAL, GOAL], "green": [JAIL] * 4})
        assert from_engine(e).frozen is None
        e.lock_token("red", 0)
        st = from_engine(e, ["green", "red"])
        assert st.order == ("green", "red") and st.frozen == ("red", 0)
        assert st.rivals_after("green") == ("red",)
        assert {m[0] for m in legal_moves(st, "red", [5])} == {1}

    def test_helpers(self):
        assert none_on_board((JAIL, GOAL, JAIL, GOAL))
        assert not none_on_board((JAIL, 5, JAIL, GOAL))
        assert not none_on_board((GOAL,) * 4)
        st = make_state({"red": [10, GOAL, GOAL, GOAL]}, ["red"])
        assert crown(st, "red", 0).has_won("red")
