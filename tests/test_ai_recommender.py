# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_ai_recommender.py – Recomendación explicable (motor Difícil) y su entrega privada.
from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from server.ai import dice
from server.ai.evaluate import state_threat
from server.ai.recommender import ENGINE_NAME, facts_for_llm, recommend
from server.ai.state import make_state
from server.board_rules import GOAL, JAIL
from server.llm.guard import numbers_in
from tests.test_server_flow import duo, msgs, send, srv  # noqa: F401

DENSE = {"red": [5, 20, 33, 61], "yellow": [22, 30, 45, 9],
         "blue": [40, 44, 50, 3], "green": [55, 60, 13, 27]}
ORDER = ["red", "yellow", "blue", "green"]


def duel(red, green):
    return make_state({"red": red, "green": green}, ["red", "green"])


class TestPayload:
    def test_fields_and_first_move_of_the_plan(self):
        rec = recommend(make_state(DENSE, ORDER), "red", (3, 5), budget_ms=5000)
        first = rec["plan"][0]
        assert (rec["token_index"], rec["origin"], rec["destination"],
                rec["dice_value"]) == (first["token_index"], first["origin"],
                                       first["destination"], first["dice_value"])
        assert rec["engine"]["name"] == ENGINE_NAME and rec["engine"]["depth"] == 2
        assert rec["category"] in ("crown", "capture", "safe", "advance")
        assert rec["reason"].startswith(rec["summary"]) and rec["risk_text"]
        assert rec["explanation_source"] == "motor"
        json.dumps(rec)   # serializable para el protocolo

    def test_capture_metrics_and_spanish_reason(self):
        rec = recommend(duel([10, GOAL, GOAL, GOAL], [13, 100, 100, 100]),
                        "red", (5, 3), budget_ms=5000)
        assert rec["category"] == "capture" and rec["label"] == "Captura"
        assert rec["metrics"]["captured"] == ["green"]
        assert "capturar a Verde" in rec["reason"]
        assert "Verde vuelve a la cárcel" in rec["reason"]

    def test_risk_numbers_come_from_the_exact_table(self):
        st = duel([20, 34, GOAL, GOAL], [18, 100, 100, 100])
        rec = recommend(st, "red", (1, 2), [1], budget_ms=5000)
        moved = rec["plan"][0]
        after = duel([p if i != moved["token_index"] else moved["destination"]
                      for i, p in enumerate([20, 34, GOAL, GOAL])],
                     [18, 100, 100, 100])
        dest = moved["destination"]
        assert rec["metrics"]["risk_after"] == round(100 * state_threat(after, "red", dest))
        assert rec["metrics"]["risk_hits"] == dice.hits("green", [18, 100, 100, 100], dest) \
            or rec["metrics"]["risk_after"] == 0
        assert rec["metrics"]["risk_before"] == round(
            100 * state_threat(st, "red", moved["origin"]))

    def test_safe_move_reports_no_risk(self):
        rec = recommend(duel([20, GOAL, GOAL, GOAL], [18, 100, 100, 100]),
                        "red", (4, 6), [4], budget_ms=5000)
        assert rec["destination"] == 24 and rec["metrics"]["safe"]
        assert rec["metrics"]["risk_after"] == 0 and rec["risk"] == 0
        assert rec["risk_level"] == "ninguno"
        assert rec["reason"] == ("Usa el 4 con la ficha 1 para llevarla al "
                                 "seguro. Así sacas tu ficha del peligro.")
        assert rec["metrics"]["risk_before"] > 0

    def test_alternatives_are_ranked_below_the_best(self):
        rec = recommend(make_state(DENSE, ORDER), "red", (3, 5), budget_ms=5000)
        assert 1 <= len(rec["options"]) <= 3
        assert [o["rank"] for o in rec["options"]] == [2, 3, 4][:len(rec["options"])]
        deltas = [o["delta"] for o in rec["options"] if o["delta"] is not None]
        assert deltas and all(d >= 0 for d in deltas)
        assert rec["alternatives"] >= len(rec["options"])

    def test_none_without_legal_moves(self):
        assert recommend(duel([JAIL] * 4, [JAIL] * 4), "red", (2, 5)) is None

    def test_llm_facts_only_contain_engine_numbers(self):
        rec = recommend(make_state(DENSE, ORDER), "red", (3, 5), budget_ms=5000)
        facts = facts_for_llm(rec)
        allowed = numbers_in(json.dumps(rec, ensure_ascii=False))
        assert numbers_in(json.dumps(facts, ensure_ascii=False)) <= allowed | {"36"}
        assert facts["jugada_elegida"]["consejo"] == rec["reason"]
        assert len(facts["otras_opciones"]) == len(rec["options"]) > 0     # para comparar
        for o in facts["otras_opciones"]:
            assert o["riesgo_despues"] in ("ninguno", "bajo", "medio", "alto")
            assert set(o) == {"jugada", "captura", "corona", "queda_en_seguro", "riesgo_despues"}
        assert "%" not in json.dumps(facts) and "casilla" not in json.dumps(facts)


class TestPrivateDelivery:
    def roll(self, srv, s, dice_):  # noqa: F811
        with patch.object(srv, "_roll_dice", return_value=dice_):
            send(srv, s, "ROLL_DICE")

    def test_only_the_player_in_turn_receives_it(self, duo):  # noqa: F811
        srv, a, b = duo
        srv.engine.force_position("red", 0, 10)
        self.roll(srv, a, (2, 5))
        rec = msgs(a, "RECOMMENDATION")[-1]["payload"]
        assert rec["origin"] == 10 and rec["engine"]["name"] == ENGINE_NAME
        assert rec["ai"] == {"enabled": False, "provider": "none", "model": "",
                             "pending": False}
        assert not msgs(b, "RECOMMENDATION")
        # el aviso público ya no revela la jugada sugerida
        assert msgs(b, "DICE_RESULT")[-1]["payload"]["recommendation"] is None

    def test_new_recommendation_after_each_move(self, duo):  # noqa: F811
        srv, a, _ = duo
        srv.engine.force_position("red", 0, 10)
        self.roll(srv, a, (2, 5))
        first = msgs(a, "RECOMMENDATION")[-1]["payload"]
        send(srv, a, "DRAG_MOVE", {"token_index": 0, "origin": 10,
                                   "destination": 12, "dice_value": 2})
        second = msgs(a, "RECOMMENDATION")[-1]["payload"]
        assert second["seq"] > first["seq"] and second["origin"] == 12
        assert second["dice_value"] == 5

    def test_bots_do_not_receive_recommendations(self, duo):  # noqa: F811
        srv, a, _ = duo
        a["bot"] = "hard"
        srv.engine.force_position("red", 0, 10)
        self.roll(srv, a, (2, 5))
        assert not msgs(a, "RECOMMENDATION")

    @pytest.mark.parametrize("dice_,key", [((1, 2), "jail"), ((3, 3), "jail")])
    def test_public_status_messages_are_kept(self, duo, dice_, key):  # noqa: F811
        srv, a, b = duo
        self.roll(srv, a, dice_)
        assert msgs(b, "DICE_RESULT")[-1]["payload"]["recommendation"]["category"] == key
