# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_ai_advice.py – Consejo del recomendador en lenguaje cotidiano.
"""El consejo nombra ficha, dado y objetivo (capturar, seguro, pasillo,
Meta…) sin números de casilla ni porcentajes, en cualquier situación."""
from __future__ import annotations

import random

import pytest

from server.ai import explain
from server.ai.recommender import facts_for_llm, recommend
from server.ai.state import Move, make_state
from server.board_rules import _HALLWAY_BASE, GOAL, JAIL
from server.llm.guard import check_explanation, numbers_in


def duel(red, green):
    return make_state({"red": red, "green": green}, ["red", "green"])


class TestPhrases:
    @pytest.mark.parametrize("move, words", [
        (Move(0, 206, GOAL, 1, ()), "el 1 con la ficha 1 para coronarla en la Meta"),
        (Move(1, 10, 13, 3, ("green",)), "el 3 con la ficha 2 para capturar a Verde"),
        (Move(0, 62, 202, 3, ()), "meterla en tu pasillo, donde nadie la captura"),
        (Move(0, 201, 204, 3, ()), "el 3 con la ficha 1 para acercarla a la Meta"),
        (Move(0, 14, 17, 3, ()), "dejarla protegida en una Salida"),
        (Move(0, 20, 24, 4, ()), "el 4 con la ficha 1 para llevarla al seguro"),
        (Move(2, 30, 33, 3, ()), "el 3 para avanzar la ficha 3"),
    ])
    def test_each_kind_of_move(self, move, words):
        assert words in explain.advice((move,), "red", [move.origin] * 4, [move.die, 6])

    def test_sum_same_token_and_leader(self):
        sum_move = (Move(0, 30, 37, 7, ()),)
        assert explain.advice(sum_move, "red", [30, JAIL, JAIL, JAIL], [3, 4]) == \
            "Usa la suma de los dados (7) para avanzar la ficha 1."
        two = (Move(1, 10, 13, 3, ("green",)), Move(1, 13, 18, 5, ()))
        assert explain.advice(two, "red", [5, 10, JAIL, JAIL], [3, 5]) == (
            "Usa el 3 con la ficha 2 para capturar a Verde y luego el 5 "
            "para avanzar la misma ficha.")
        lead = (Move(1, 40, 43, 3, ()),)
        assert explain.advice(lead, "red", [5, 40, JAIL, JAIL], [3, 2]) == \
            "Usa el 3 para avanzar la ficha 2, la más adelantada."

    def test_risk_levels(self):
        assert [explain.risk_level(p) for p in (0, 0.03, 0.15, 0.4)] == \
            ["ninguno", "bajo", "medio", "alto"]
        assert explain.risk_text(0) == "Sin riesgo de captura"
        assert explain.risk_text(0.3) == "Riesgo alto"

    def test_discarded_die_is_explained(self):
        rec = recommend(duel([203, GOAL, GOAL, GOAL], [30, 100, 100, 100]),
                        "red", (6, 2), budget_ms=2000)
        assert "El 6 no tiene jugada legal y se pierde." in rec["reason"]


class TestNoSquareNumbers:
    def test_random_boards_only_mention_tokens_and_dice(self):
        rng = random.Random(7)
        def square(color):
            k = rng.random()
            if k < 0.15:
                return rng.choice((JAIL, GOAL))
            if k < 0.3:
                return _HALLWAY_BASE[color] + rng.randint(1, 7)
            return rng.randrange(68)
        for _ in range(250):
            pos = {c: [square(c) for _ in range(4)]
                   for c in ("red", "yellow", "blue", "green")}
            dice = (rng.randint(1, 6), rng.randint(1, 6))
            rec = recommend(make_state(pos), "red", dice, budget_ms=0)
            if rec is None:
                continue
            allowed = {str(n) for n in (*dice, sum(dice), 1, 2, 3, 4)}
            assert numbers_in(rec["reason"]) <= allowed, rec["reason"]
            assert "%" not in rec["reason"] and "casilla" not in rec["reason"]
            facts = facts_for_llm(rec)
            assert check_explanation(rec["reason"], facts)   # el guard acepta sus cifras

    def test_ai_text_with_squares_or_percentages_is_rejected(self):
        facts = {"consejo": "Usa el 3 con la ficha 1 para llevarla al seguro.",
                 "fichas_y_dados": [{"ficha": 1, "dado": 3}]}
        assert check_explanation("Mueve la ficha 1 a la casilla 3, al seguro.", facts) is None
        assert check_explanation("Con el 3 tu ficha 1 queda 3 % expuesta.", facts) is None
        assert check_explanation("Mejor mueve la ficha 4: es más segura.", facts) is None   # ficha ajena
        ok = "¡Usa el 3 con tu ficha 1 y ponla a salvo en el seguro!"
        assert check_explanation(ok, facts) == ok
