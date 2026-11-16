# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_ai_dice.py – 36 combinaciones de dados y probabilidades exactas de captura.
from __future__ import annotations

import random

import pytest

from server.ai import dice
from server.ai.evaluate import state_threat
from server.ai.state import make_state
from server.board_rules import (_ALL_SAFE, _EXITS, GOAL, JAIL, VALID_COLORS,
                                compute_destination)


def brute_hits(color: str, origin: int, square: int) -> int:
    """Tiros (de 36) con los que la ficha termina un movimiento en *square*."""
    n = 0
    for d1 in range(1, 7):
        for d2 in range(1, 7):
            dests = {compute_destination(color, origin, v) for v in (d1, d2, d1 + d2)}
            n += square in dests
    return n


class TestCombinations:
    def test_36_ordered_rolls(self):
        assert len(dice.ROLLS) == 36 == dice.TOTAL
        assert len(set(dice.ROLLS)) == 36

    def test_21_outcomes_weights_sum_36(self):
        assert len(dice.OUTCOMES) == 21
        assert sum(w for _, w in dice.OUTCOMES) == 36
        assert all(w == (1 if a == b else 2) for (a, b), w in dice.OUTCOMES)

    def test_pair_probabilities(self):
        assert dice.PAIR_MASK.bit_count() == 6
        assert dice.P_PAIR == pytest.approx(1 / 6)
        assert dice.P_PAIR_3_TRIES == pytest.approx(1 - (5 / 6) ** 3)


class TestReach:
    @pytest.mark.parametrize("dist,expected", [
        (1, 11), (2, 12), (6, 16), (7, 6), (11, 2), (12, 1), (13, 0)])
    def test_known_hit_counts_by_distance(self, dist, expected):
        # verde en 20 (lejos de su entrada 46): solo importa la distancia
        assert dice.hits("green", [20], 20 + dist) == expected

    def test_matches_brute_force_everywhere(self):
        rng = random.Random(4)
        for _ in range(400):
            color = rng.choice(VALID_COLORS)
            origin, square = rng.randrange(68), rng.randrange(68)
            assert dice.hits(color, [origin], square) == \
                brute_hits(color, origin, square)

    def test_rival_turning_into_hallway_cannot_reach_beyond_entry(self):
        # verde entra a su pasillo tras la 46: desde 45 no alcanza 47 ni 48
        assert dice.hits("green", [45], 46) == 11
        assert dice.hits("green", [45], 47) == 0
        assert dice.hits("green", [45], 48) == 0

    def test_several_tokens_union_their_rolls(self):
        both = dice.hits("green", [20, 22], 23)
        assert both == (dice.hit_mask("green", [20], 23)
                        | dice.hit_mask("green", [22], 23)).bit_count()
        assert both > max(dice.hits("green", [20], 23), dice.hits("green", [22], 23))

    def test_tokens_in_jail_goal_or_hallway_do_not_reach(self):
        assert dice.hits("green", [JAIL, GOAL, 303], 30) == 0


class TestCaptureProbability:
    def test_first_roll_exact_plus_pair_reroll(self):
        # distancia 1: 11 tiros; pares que no capturan: 2-2 … 6-6 (5)
        p = dice.capture_prob("green", (20, GOAL, GOAL, GOAL), 21)
        assert p == pytest.approx(11 / 36 + (5 / 36) * (11 / 36))

    def test_no_tokens_in_reach_is_zero(self):
        assert dice.capture_prob("green", (20, GOAL, GOAL, GOAL), 40) == 0.0

    def test_jail_release_then_capture_from_exit(self):
        exit_sq = _EXITS["green"]
        from_exit = dice.hits("green", [exit_sq], exit_sq + 5) / 36
        idle = dice.capture_prob("green", (JAIL,) * 4, exit_sq + 5)
        assert idle == pytest.approx(dice.P_PAIR_3_TRIES * from_exit)
        active = dice.capture_prob("green", (JAIL, 10, GOAL, GOAL), exit_sq + 5)
        assert active == pytest.approx(dice.P_PAIR * from_exit)

    def test_combine_independent_rivals(self):
        assert dice.combine([0.5, 0.5]) == pytest.approx(0.75)
        assert dice.combine([]) == 0.0


class TestThreatRespectsProtection:
    def test_zero_on_safe_squares_hallway_jail_and_goal(self):
        st = make_state({"red": [7, 203, JAIL, GOAL], "green": [5, 6, 2, 1]},
                        ["red", "green"])
        for square in list(_ALL_SAFE) + [203, JAIL, GOAL]:
            assert state_threat(st, "red", square) == 0.0

    def test_positive_on_open_square_with_rival_behind(self):
        st = make_state({"red": [25, JAIL, JAIL, JAIL], "green": [20, 100, 100, 100]},
                        ["red", "green"])
        assert state_threat(st, "red", 25) == pytest.approx(
            dice.capture_prob("green", (20, 100, 100, 100), 25))
        assert state_threat(st, "red", 40) == 0.0
