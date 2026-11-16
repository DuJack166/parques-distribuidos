# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_ai_explanation_flow.py – El motor decide; la IA generativa solo redacta.
"""Flujo en el servidor: ``RECOMMENDATION`` (motor) y después
``AI_EXPLANATION`` (modelo de lenguaje simulado), con respaldo técnico
cuando el proveedor falla o inventa cifras."""
from __future__ import annotations

import threading
from unittest.mock import patch

from server.llm.service import LLMService
from tests.test_llm_service import CFG, KEY, FakeProvider
from tests.test_server_flow import duo, msgs, send, srv  # noqa: F401


class TestServerFallback:
    """El motor decide; la IA solo redacta y puede fallar sin afectar."""

    def play(self, srv, a):  # noqa: F811
        srv.engine.force_position("red", 0, 10)
        with patch.object(srv, "_roll_dice", return_value=(2, 5)):
            send(srv, a, "ROLL_DICE")
        return msgs(a, "RECOMMENDATION")[-1]["payload"]

    def wait_fallback(self, s):
        for _ in range(300):
            if msgs(s, "AI_EXPLANATION"):
                return
            threading.Event().wait(0.01)

    def test_ai_text_arrives_after_the_engine_recommendation(self, duo):  # noqa: F811
        srv, a, b = duo
        fake = FakeProvider("Avanza con calma: tu ficha queda sin riesgo.")
        srv.llm = LLMService(CFG, fake)
        rec = self.play(srv, a)
        assert rec["ai"]["pending"] and rec["explanation_source"] == "motor"
        for _ in range(300):
            if msgs(a, "AI_EXPLANATION"):
                break
            threading.Event().wait(0.01)
        exp = msgs(a, "AI_EXPLANATION")[-1]["payload"]
        assert exp == {"seq": rec["seq"], "source": "gemini",
                       "text": "Avanza con calma: tu ficha queda sin riesgo."}
        assert not msgs(b, "AI_EXPLANATION")
        # el modelo recibió solo los datos del motor
        assert rec["summary"] in fake.calls[0][1]
        assert KEY.encode() not in a["sock"].data + b["sock"].data

    def test_invented_numbers_are_discarded(self, duo):  # noqa: F811
        srv, a, _ = duo
        fake = FakeProvider("Tienes 99 % de ganar si mueves la ficha 4.")
        srv.llm = LLMService(CFG, fake)
        rec = self.play(srv, a)
        self.wait_fallback(a)
        assert msgs(a, "AI_EXPLANATION")[-1]["payload"] == {
            "seq": rec["seq"], "text": None, "source": "motor"}
        assert rec["reason"] and fake.calls

    def test_provider_failure_keeps_technical_explanation(self, duo):  # noqa: F811
        srv, a, _ = duo
        fake = FakeProvider(error=RuntimeError("503"))
        srv.llm = LLMService(CFG, fake)
        rec = self.play(srv, a)
        self.wait_fallback(a)
        assert msgs(a, "AI_EXPLANATION")[-1]["payload"]["text"] is None
        assert "Avanzar" in rec["reason"] or "Mover" in rec["reason"]
        send(srv, a, "DRAG_MOVE", {"token_index": rec["token_index"],
                                   "origin": rec["origin"],
                                   "destination": rec["destination"],
                                   "dice_value": rec["dice_value"]})
        assert msgs(a, "MOVE_OK")              # la partida sigue normal

    def test_one_ai_request_per_roll(self, duo):  # noqa: F811
        srv, a, _ = duo
        fake = FakeProvider("Buena jugada.")
        srv.llm = LLMService(CFG, fake)
        self.play(srv, a)
        self.wait_fallback(a)
        send(srv, a, "DRAG_MOVE", {"token_index": 0, "origin": 10,
                                   "destination": 12, "dice_value": 2})
        second = msgs(a, "RECOMMENDATION")[-1]["payload"]
        assert second["ai"]["pending"] is False and len(fake.calls) == 1
