# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/turn_timer.py – Límite de tiempo por turno (1:30 por defecto).
"""Mixin de ``ParquesServer``: cada ``TURN_START`` arma un
``threading.Timer``.  Si el jugador no termina su turno a tiempo, el
servidor (que sigue siendo la autoridad) toma el semáforo del turno,
difunde ``TURN_TIMEOUT`` y **juega el turno por él, todo al azar**:

* si no había lanzado, lanza los dados (también el dado inicial);
* mueve una ficha cualquiera con cada dado pendiente, sin evaluar si
  la jugada es buena o mala (``random.choice`` sobre las legales);
* si le toca coronar por 3 pares, elige la ficha al azar;
* sigue las reglas normales (intentos de cárcel, salida y relanzamiento
  con pares) hasta que el turno pasa al siguiente jugador.

Usa las mismas acciones que un jugador (``_do_roll``, ``_do_move``,
``_do_crown``), así que el motor valida todo y los mensajes son los de
siempre, marcados con ``auto: true``.

Cada turno tiene un número de generación: un temporizador viejo (de un
turno que ya terminó) no hace nada al dispararse.
"""
from __future__ import annotations

import logging
import os
import random
import threading
import time

from server.ai.state import _values, from_engine, legal_moves
from server.initial_roll import PHASE_INITIAL
from server.protocol import make_msg

log = logging.getLogger(__name__)
_RETRY_S = 0.5     # reintento si hay una acción del jugador en curso
_MAX_STEPS = 60    # tope de acciones automáticas por turno (seguridad)


class TurnTimerMixin:
    """Temporizador del turno (requiere los atributos de ``ParquesServer``)."""

    def _init_turn_timer(self) -> None:
        self.turn_timeout = float(os.getenv("TURN_TIMEOUT_S", "90"))
        self._turn_gen = 0
        self._turn_timer: threading.Timer | None = None
        self._auto = False   # True mientras el servidor juega por alguien
        self._turn_started = time.monotonic()   # para el tiempo restante al reconectarse

    def _arm_turn_timer(self, color: str) -> None:
        """Reinicia el temporizador para el turno de *color*."""
        with self._state_lock:
            self._cancel_turn_timer()
            self._turn_started = time.monotonic()
            if self.turn_timeout > 0:
                self._start_timer(self.turn_timeout, self._turn_gen, color)

    def _cancel_turn_timer(self) -> None:
        with self._state_lock:
            self._turn_gen += 1
            if self._turn_timer is not None:
                self._turn_timer.cancel()
                self._turn_timer = None

    def _start_timer(self, delay: float, gen: int, color: str) -> None:
        t = threading.Timer(delay, self._on_turn_timeout, args=(gen, color))
        t.daemon, t.name = True, f"turn-timer-{color}"
        self._turn_timer = t
        t.start()

    def _on_turn_timeout(self, gen: int, color: str) -> None:
        with self._state_lock:
            if not self._timer_current(gen, color):
                return
        ran = self._run_turn(color, self._auto_play, gen, color)
        if not ran:   # el jugador está ejecutando una acción: reintentar
            with self._state_lock:
                if self._timer_current(gen, color):
                    self._start_timer(_RETRY_S, gen, color)

    def _timer_current(self, gen: int, color: str) -> bool:
        return (gen == self._turn_gen
                and (self.playing or self.phase == PHASE_INITIAL)
                and self.turns.player_count() > 0
                and self.turns.current_turn_color() == color)

    # ── El servidor juega el turno al azar ──────────────────────────

    def _auto_play(self, gen: int, color: str) -> None:
        """(Con el semáforo del turno) juega por *color* hasta ceder el turno."""
        if not self._timer_current(gen, color):
            return
        user = next((p["username"] for p in self.turns.get_players()
                     if p["color"] == color), "")
        session = self._session_of(user) or {"username": user, "color": color,
                                             "bot": None}
        initial = self.phase == PHASE_INITIAL
        log.info("Tiempo agotado para %s (%s): el servidor juega al azar",
                 user, color)
        self._bcast(make_msg("TURN_TIMEOUT", {
            "color": color, "username": user,
            "seconds": int(self.turn_timeout),
            "phase": "initial" if initial else "game"}))
        self._auto = True
        try:
            if initial:
                self._do_initial_roll(session, color)
                return
            for _ in range(_MAX_STEPS):
                if self._defer_turn_start or not self.playing:
                    return          # el turno ya pasó o la partida terminó
                self._auto_step(session, color)
            self._advance()
        finally:
            self._auto = False

    def _auto_step(self, session: dict, color: str) -> None:
        """Una acción al azar: coronar, mover un dado pendiente o lanzar."""
        if self.pending_crown.get(color):
            crownable = self.engine.crownable_tokens(color)
            if not crownable:
                return self._advance()
            return self._do_crown(session, color,
                                  {"token_index": random.choice(crownable)})
        remaining = list(self.remaining_dice.get(color, []))
        if not remaining:
            return self._do_roll(session, color)
        options = legal_moves(from_engine(self.engine), color,
                              _values(remaining))
        if not options:
            return self._advance()
        idx, dv, dest = random.choice(options)   # sin evaluar la jugada
        self._do_move(session, color, {
            "token_index": idx, "origin": self.engine.get_positions(color)[idx],
            "destination": dest, "dice_value": dv})
        if self.playing and not self._defer_turn_start \
                and self.remaining_dice.get(color) == remaining:
            self._advance()   # jugada rechazada: no quedarse en bucle
