# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/bots/chat_brain.py – Qué dice un Bot en el chat y cuándo.
"""Reacciones a eventos públicos y respuestas a los jugadores.

* ``react``: frase de plantilla según la personalidad (instantánea, sin
  API) ante capturas, pares, salidas de cárcel, seguros, jugadas
  arriesgadas, coronaciones, victoria o derrota.
* ``reply``: cuando un humano escribe, **un** Bot responde con el modelo
  de lenguaje y el contexto público de la partida; si no hay proveedor,
  tarda demasiado o falla, usa una frase de respaldo.

Controles: enfriamiento por Bot, un solo Bot por evento o mensaje
(``ChatCoordinator``) y probabilidad de reacción por tipo de evento.
"""
from __future__ import annotations

import os
import random
import threading
import time
from collections import deque

from server.bots.personalities import BOT_PREFIX, Personality
from server.llm import prompts
from server.llm.guard import check_chat

COOLDOWN_S: float = float(os.getenv("BOT_CHAT_COOLDOWN_S", "8"))
REPLY_COOLDOWN_S: float = 2.0
# Probabilidad de comentar cada tipo de evento (los ausentes: siempre)
_CHANCE = {"my_pair": 0.35, "rival_pair": 0.15, "rival_exit": 0.3,
           "my_safe": 0.25, "my_hallway": 0.5, "saw_capture": 0.4,
           "rival_goal": 0.5, "my_exit": 0.7, "my_jail_fail": 0.5}
_ALWAYS = {"win", "lose", "greet"}   # ignoran el enfriamiento


class ChatCoordinator:
    """Compartido por los Bots de una sala: evita respuestas duplicadas."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._seen: deque = deque(maxlen=300)
        self.names: set[str] = set()   # nombres cortos de los Bots de la sala

    def mentioned(self, text: str) -> set[str]:
        low = text.casefold()
        return {n for n in self.names if n in low}

    def claim(self, key) -> bool:
        """``True`` solo para el primer Bot que reclama *key*."""
        with self._lock:
            if key in self._seen:
                return False
            self._seen.append(key)
            return True


class ChatBrain:
    def __init__(self, name: str, personality: Personality, llm=None,
                 coordinator: ChatCoordinator | None = None,
                 rng: random.Random | None = None, clock=time.monotonic) -> None:
        self.name, self.personality = name, personality
        self.llm, self.coordinator = llm, coordinator or ChatCoordinator()
        self.rng, self.clock = rng or random.Random(), clock
        self.short = name[len(BOT_PREFIX):].casefold() \
            if name.startswith(BOT_PREFIX) else name.casefold()
        self.coordinator.names.add(self.short)
        self._last_react = self._last_reply = -1e9

    # ── Reacciones a eventos de la partida ──────────────────────────

    def react(self, event: str, key=None, **ctx) -> str | None:
        """Frase para *event* o ``None`` (enfriamiento, azar o repetido)."""
        lines = self.personality.lines.get(event)
        if not lines:
            return None
        now = self.clock()
        if event not in _ALWAYS:
            if now - self._last_react < COOLDOWN_S:
                return None
            if self.rng.random() > _CHANCE.get(event, 1.0):
                return None
        if key is not None and event not in _ALWAYS \
                and not self.coordinator.claim(("event", key)):
            return None  # otro Bot ya comentó este evento
        self._last_react = now
        try:
            return self.rng.choice(lines).format(**ctx)
        except (KeyError, IndexError):
            return None

    # ── Respuesta a un mensaje humano ───────────────────────────────

    def addressed(self, text: str) -> bool:
        return self.short in text.casefold()

    def reply(self, msg: dict, context: dict, send) -> bool:
        """Responde a un ``CHAT_MSG`` humano llamando ``send(texto)``.

        Devuelve ``False`` si este Bot no contesta (otro Bot lo hará, o
        está en enfriamiento).
        """
        text = str(msg.get("text", ""))
        now = self.clock()
        if now - self._last_reply < REPLY_COOLDOWN_S:
            return False
        key = ("msg", msg.get("id"))
        if self.addressed(text):
            self.coordinator.claim(key)        # le hablan a este Bot
        elif self.coordinator.mentioned(text) or not self.coordinator.claim(key):
            return False                       # le hablan a otro / ya respondieron
        self._last_reply = now
        fallback = self.rng.choice(self.personality.replies)
        ctx = {**context, "jugador": msg.get("username"), "mensaje": text[:200]}

        def deliver(answer: str | None) -> None:
            send(answer or fallback)   # None: falló o inventó cifras

        if self.llm is None or not self.llm.request(
                prompts.chat_system(self.personality.style, self.name),
                prompts.chat_prompt(ctx), deliver, max_tokens=256,
                transform=lambda t: check_chat(t, ctx)):
            send(fallback)
        return True
