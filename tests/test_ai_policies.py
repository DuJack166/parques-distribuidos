# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_ai_policies.py – Bots Normal (oportunista) y Difícil (Expecti-Maxⁿ).
from __future__ import annotations

import inspect
import random
import time

import pytest

from server.ai.policies import (HARD, NORMAL, HardPolicy, NormalPolicy,
                                make_policy, opportunist_score)
from server.ai.search import search
from server.ai.simulate import play_game, tournament
from server.ai.state import make_state, turn_plans
from server.board_rules import GOAL, JAIL

DENSE = {"red": [5, 20, 33, 61], "yellow": [22, 30, 45, 9],
         "blue": [40, 44, 50, 3], "green": [55, 60, 13, 27]}
ORDER = ["red", "yellow", "blue", "green"]


def duel(red, green):
    return make_state({"red": red, "green": green}, ["red", "green"])


# ── Bot Normal ──────────────────────────────────────────────────────

class TestNormal:
    def test_takes_the_obvious_capture(self):
        st = duel([10, 30, GOAL, GOAL], [13, 100, 100, 100])
        plan = NormalPolicy(random.Random(1), second_best_rate=0).choose(
            st, "red", (3, 1))
        assert plan.captured == ("green",)

    def test_prefers_safe_square_over_exposed_advance(self):
        # 5→7 (seguro) frente a 30→32 con verde justo detrás
        st = duel([5, 30, GOAL, GOAL], [28, 100, 100, 100])
        plan = NormalPolicy(second_best_rate=0).choose(st, "red", (2, 6), [2])
        assert plan.moves[0].dest == 7

    def test_second_best_about_20_percent_and_never_worse(self):
        st = make_state(DENSE, ORDER)
        policy = NormalPolicy(random.Random(99))
        ranked = policy.ranked(st, "red", (3, 5))
        assert len(ranked) > 2
        picks = [policy.choose(st, "red", (3, 5)) for _ in range(3000)]
        second = sum(p.moves == ranked[1].moves for p in picks) / len(picks)
        assert 0.17 < second < 0.23
        assert all(p.moves in (ranked[0].moves, ranked[1].moves) for p in picks)

    def test_single_option_is_always_played(self):
        st = duel([206, GOAL, GOAL, JAIL], [JAIL] * 4)
        policy = NormalPolicy(random.Random(3))
        assert all(policy.choose(st, "red", (1, 5)).moves[0].dest == 207
                   for _ in range(50))

    def test_no_legal_move_returns_none(self):
        st = duel([JAIL] * 4, [JAIL] * 4)
        assert NormalPolicy().choose(st, "red", (2, 5)) is None

    def test_ranking_is_by_immediate_score(self):
        st = make_state(DENSE, ORDER)
        scores = [opportunist_score("red", p)
                  for p in NormalPolicy().ranked(st, "red", (4, 2))]
        assert scores == sorted(scores, reverse=True)


# ── Bot Difícil ─────────────────────────────────────────────────────

class TestHard:
    def test_captures_instead_of_plain_advance(self):
        st = duel([10, 30, GOAL, GOAL], [13, 100, 100, 100])
        assert HardPolicy(200).choose(st, "red", (3, 1)).captured == ("green",)

    def test_rescues_the_threatened_token(self):
        # ficha en 20 con verde 2 casillas atrás (12 de 36 tiros la capturan);
        # con el 4 puede asegurarla en 24 o avanzar la que está tranquila
        st = duel([20, 34, GOAL, GOAL], [18, 100, 100, 100])
        plan = HardPolicy(200).choose(st, "red", (4, 6), [4])
        assert (plan.moves[0].origin, plan.moves[0].dest) == (20, 24)

    def test_winning_move_is_chosen(self):
        st = duel([206, GOAL, GOAL, GOAL], [13, 14, 15, 16])
        plan = HardPolicy(200).choose(st, "red", (1, 1))
        assert plan.state.has_won("red")

    def test_splits_dice_when_it_is_better(self):
        # con 5 y 3: capturar con el 3 y jugar el 5 con OTRA ficha (la que
        # capturó se queda) vale más que mover 8 de largo
        st = duel([10, 30, GOAL, GOAL], [13, 100, 100, 100])
        plan = HardPolicy(200).choose(st, "red", (5, 3))
        assert plan.captured == ("green",) and len(plan.moves) == 2
        assert plan.moves[1].token == 1

    def test_four_players_legal_and_within_time_budget(self):
        st = make_state(DENSE, ORDER)
        for dice in [(3, 5), (6, 6), (1, 2), (4, 4)]:
            t0 = time.perf_counter()
            res = search(st, "red", dice, budget_ms=300)
            assert (time.perf_counter() - t0) < 0.5
            legal = {p.state.tokens for p in turn_plans(st, "red", dice)}
            assert res.best.state.tokens in legal
            assert res.options[0].value >= res.options[-1].value or \
                not res.options[-1].searched

    def test_anytime_zero_budget_still_returns_best_static_plan(self):
        st = make_state(DENSE, ORDER)
        res = search(st, "red", (3, 5), budget_ms=0)
        assert res.depth == 0 and res.timed_out
        assert res.options[0].static == max(o.static for o in res.options)

    def test_full_search_reaches_rival_replies_for_all_36_rolls(self):
        st = make_state(DENSE, ORDER)
        res = search(st, "red", (3, 5), budget_ms=10_000)
        assert res.depth == 2 and not res.timed_out
        assert sum(o.searched for o in res.options) >= 3

    def test_deterministic_and_uses_only_public_information(self):
        st = make_state(DENSE, ORDER)
        a = search(st, "red", (2, 6), budget_ms=10_000).best
        b = search(st, "red", (2, 6), budget_ms=10_000).best
        assert a.moves == b.moves
        # entradas: estado público y dados ya lanzados (sin motor ni RNG)
        assert list(inspect.signature(search).parameters) == [
            "state", "color", "dice", "remaining", "budget_ms"]
        assert not hasattr(HardPolicy(), "rng")

    def test_crown_choice_is_a_crownable_token(self):
        st = duel([10, 40, JAIL, GOAL], [20, 100, 100, 100])
        assert HardPolicy().choose_crown(st, "red", [0, 1]) in (0, 1)
        assert NormalPolicy().choose_crown(st, "red", [0, 1]) == 0  # la más atrasada


# ── Partidas completas (validadas por el BoardEngine real) ──────────

class TestFullGames:
    def test_factory(self):
        assert make_policy(HARD).difficulty == HARD
        assert make_policy(NORMAL).difficulty == NORMAL

    @pytest.mark.parametrize("seed", [1, 2, 3])
    def test_games_finish_without_illegal_moves(self, seed):
        rng = random.Random(seed)
        res = play_game({"red": HardPolicy(5), "yellow": NormalPolicy(rng),
                         "blue": NormalPolicy(rng), "green": HardPolicy(0)}, rng)
        assert res["winner"] in ORDER

    def test_hard_beats_normal_in_most_games(self):
        # política Difícil con evaluación exacta (presupuesto 0: determinista)
        res = tournament(lambda rng: {
            "red": HardPolicy(0),
            "green": NormalPolicy(random.Random(rng.random()))}, 80, seed=5)
        assert res["wins"].get("red", 0) >= 48      # ≥ 60 % de 80 partidas

    def test_hard_above_fair_share_against_three_normals(self):
        res = tournament(lambda rng: {
            "red": HardPolicy(0),
            "yellow": NormalPolicy(random.Random(rng.random())),
            "blue": NormalPolicy(random.Random(rng.random())),
            "green": NormalPolicy(random.Random(rng.random()))}, 80, seed=9)
        assert res["wins"].get("red", 0) >= 26      # > 25 % esperado al azar
