# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/recommend_flow.py – Recomendación privada y explicación con IA generativa.
"""Mixin de ``ParquesServer`` para el recomendador de jugadas.

1. Tras ``DICE_RESULT`` / ``MOVE_OK`` se toma una foto inmutable del
   estado y un hilo trabajador ejecuta el motor **Difícil**
   (``server.ai.recommender``) fuera del candado de la partida.
2. El resultado se envía como ``RECOMMENDATION`` **solo** al jugador
   humano en turno, con una explicación técnica inmediata.
3. Si hay proveedor de IA generativa, se le piden las razones de la
   jugada frente a las opciones que el motor descartó (una vez por tiro,
   para no gastar API) y, si llega a tiempo y la jugada sigue vigente,
   se envía ``AI_EXPLANATION``; el cliente la muestra como «¿Por qué?»
   debajo del consejo, que ya estaba visible.  La IA nunca cambia la
   jugada ni sus cifras; si falla, solo queda el consejo del motor.
"""
from __future__ import annotations

import logging
import os
import queue
import threading

from server.ai.recommender import facts_for_llm, recommend
from server.ai.state import from_engine
from server.llm import guard, prompts
from server.llm.service import LLMService
from server.protocol import make_msg

log = logging.getLogger(__name__)


class RecommendMixin:
    """Cola de recomendaciones (un hilo) + explicación asíncrona."""

    def _init_ai(self, llm: LLMService | None = None) -> None:
        self.llm = llm or LLMService()   # compartido entre las salas
        self._rec_seq = 0
        self._rec_inline = os.getenv("AI_INLINE") == "1"  # pruebas
        self._rec_queue: queue.Queue = queue.Queue()
        self._rec_worker: threading.Thread | None = None

    def _turn_order(self) -> list[str]:
        return [p["color"] for p in self.turns.get_players()]

    def _invalidate_recommendation(self) -> None:
        self._rec_seq += 1

    def _schedule_recommendation(self, session: dict, color: str) -> None:
        """(Con ``_state_lock``) agenda la recomendación del turno actual."""
        self._rec_seq += 1
        remaining = list(self.remaining_dice.get(color, []))
        if session.get("bot") or not remaining or self._auto:
            return  # Bots y turnos jugados por el servidor: sin consejo
        job = (self._rec_seq, session, color,
               from_engine(self.engine, self._turn_order()),
               tuple(self._pending_dice[color]), remaining)
        if self._rec_inline:
            self._recommend_job(job)
            return
        if self._rec_worker is None:
            self._rec_worker = threading.Thread(
                target=self._recommend_loop, daemon=True, name="recomendador")
            self._rec_worker.start()
        self._rec_queue.put(job)

    def _recommend_loop(self) -> None:
        while True:
            job = self._rec_queue.get()
            try:
                self._recommend_job(job)
            except Exception:
                log.exception("Fallo calculando la recomendación")

    def _recommend_job(self, job: tuple) -> None:
        seq, session, color, state, dice, remaining = job
        if seq != self._rec_seq:
            return  # la jugada ya cambió
        rec = recommend(state, color, dice, remaining)
        if rec is None or seq != self._rec_seq:
            return
        wants_ai = self.llm.enabled and len(remaining) == 2   # una por tiro
        rec["seq"] = seq
        rec["ai"] = {**self.llm.status(), "pending": wants_ai}
        self._send(session, make_msg("RECOMMENDATION", rec))
        if wants_ai:
            self._request_explanation(session, seq, rec)

    def _request_explanation(self, session: dict, seq: int, rec: dict) -> None:
        facts = facts_for_llm(rec)
        prompt = prompts.explain_prompt(facts)

        def deliver(text: str | None) -> None:
            if seq != self._rec_seq:
                return  # el jugador ya movió
            payload = {"seq": seq, "text": text, "source": self.llm.provider_name}
            if not text:    # falló o trajo cifras ajenas: queda la del motor
                payload = {"seq": seq, "text": None, "source": "motor"}
            self._send(session, make_msg("AI_EXPLANATION", payload))

        if not self.llm.request(
                prompts.EXPLAIN_SYSTEM, prompt, deliver,
                cache_key=("explain", prompt),
                transform=lambda t: guard.check_explanation(t, facts)):
            deliver(None)   # sin presupuesto o proveedor en pausa
