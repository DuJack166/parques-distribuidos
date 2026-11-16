# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/turn_timer.py – Límite de tiempo por turno (1:30 por defecto).
"""Mixin de ``ParquesServer``: cada ``TURN_START`` de la fase de juego
arma un ``threading.Timer``.  Si el jugador no termina su turno a tiempo,
el servidor (que sigue siendo la autoridad) toma el semáforo del turno,
mueve sus fichas **al azar** con los dados que tenga pendientes (o elige
al azar la ficha a coronar), difunde ``TURN_TIMEOUT`` y cede el turno.
Si aún no había lanzado, simplemente pierde el turno.

Cada turno tiene un número de generación: un temporizador viejo (de un
turno que ya terminó) no hace nada al dispararse.
"""
from __future__ import annotations

import logging
import os
import random
import threading

from server.ai.state import from_engine, legal_moves
from server.protocol import make_msg

log = logging.getLogger(__name__)
_RETRY_S = 0.5   # reintento si hay una acción del jugador en curso


class TurnTimerMixin:
    """Temporizador del turno (requiere los atributos de ``ParquesServer``)."""

    def _init_turn_timer(self) -> None:
        self.turn_timeout = float(os.getenv("TURN_TIMEOUT_S", "90"))
        self._turn_gen = 0
        self._turn_timer: threading.Timer | None = None

    def _arm_turn_timer(self, color: str) -> None:
        """Reinicia el temporizador para el turno de *color*."""
        with self._state_lock:
            self._cancel_turn_timer()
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
        return (gen == self._turn_gen and self.playing
                and self.turns.player_count() > 0
                and self.turns.current_turn_color() == color)

    # ── Jugada automática al azar ───────────────────────────────────

    def _auto_play(self, gen: int, color: str) -> None:
        if not self._timer_current(gen, color):
            return
        user = next((p["username"] for p in self.turns.get_players()
                     if p["color"] == color), "")
        moved = 0
        if self.pending_crown.pop(color, None):
            crownable = self.engine.crownable_tokens(color)
            if crownable:
                idx = random.choice(crownable)
                self.engine.crown_token(color, idx)
                self._bcast(make_msg("CROWN_OK", {
                    "success": True, "color": color, "username": user,
                    "token_index": idx,
                    "positions": self.engine.get_all_positions()}))
                if self.engine.has_won(color):
                    self._finish_game(user, reason="meta")
                    return
        remaining = list(self.remaining_dice.get(color, []))
        while remaining:
            values = list(dict.fromkeys(remaining))
            if len(remaining) == 2:
                values.append(remaining[0] + remaining[1])
            options = legal_moves(from_engine(self.engine), color, values)
            if not options:
                break
            idx, dv, dest = random.choice(options)
            origin = self.engine.get_positions(color)[idx]
            res = self.engine.move_token(color, idx, origin, dest, dv)
            if not res["valid"]:
                break
            if len(remaining) == 2 and dv == remaining[0] + remaining[1]:
                remaining.clear()
            else:
                remaining.remove(dv)
            moved += 1
            self.remaining_dice[color] = list(remaining)
            self._bcast(make_msg("MOVE_OK", {
                "color": color, "username": user, "token_index": idx,
                "origin": origin, "destination": dest,
                "positions": self.engine.get_all_positions(),
                "captured": res["captured"], "remaining_dice": list(remaining),
                "discarded_die": None, "recommendation": None,
                "extra_roll": False, "turn_over": not remaining,
                "auto": True}))
            if self.engine.has_won(color):
                self._finish_game(user, reason="meta")
                return
        log.info("Tiempo agotado para %s (%s): %d movimiento(s) al azar",
                 user, color, moved)
        self._bcast(make_msg("TURN_TIMEOUT", {
            "color": color, "username": user, "moves": moved,
            "seconds": int(self.turn_timeout)}))
        self._advance()
