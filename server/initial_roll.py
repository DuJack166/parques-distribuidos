# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/initial_roll.py – Fase interactiva «TIRO_INICIAL» (SPEC.md §2).
"""Mixin de ``ParquesServer`` para decidir quién abre la partida.

Tras la sincronización de Berkeley la partida entra en la fase
``TIRO_INICIAL``: el ``TurnManager`` habilita a **un jugador a la vez**
(``set_current`` + ``Semaphore(1)``) para que pulse «Lanzar dados»; los
demás reciben «Bloqueado por semáforo».  Si hay empate en el puntaje
mayor, solo los empatados relanzan (``INITIAL_TIE``).  El ganador abre
el juego (``TURN_ORDER``) con sus 3 intentos para sacar pares.
"""
from __future__ import annotations

import logging

from server.board_rules import VALID_COLORS
from server.protocol import make_msg

log = logging.getLogger(__name__)

PHASE_INITIAL = "TIRO_INICIAL"
PHASE_GAME = "JUEGO"


class InitialRollMixin:
    """Ronda de dado inicial por turnos (requiere ``ParquesServer``)."""

    def _seats(self) -> list[str]:
        taken = {p["color"] for p in self.turns.get_players()}
        return [c for c in VALID_COLORS if c in taken]

    def _begin_initial_roll(self) -> None:
        """Abre la fase y da el semáforo al primer jugador por asiento."""
        with self._state_lock:
            if not self.game_started or self.turns.player_count() < 2:
                return
            seats = self._seats()
            self.phase = PHASE_INITIAL
            self._initial = {"contenders": seats, "pending": list(seats),
                             "totals": {}, "best": {}, "round": 1}
            self.turns.set_current(seats[0])
        log.info("Tiro inicial: contendientes %s", seats)
        self._bcast_turn_start()

    def initial_info(self) -> dict:
        st = getattr(self, "_initial", None) or {}
        return {"round": st.get("round", 1),
                "contenders": list(st.get("contenders", [])),
                "results": dict(st.get("best", {}))}

    # ── ROLL_DICE durante la fase (dentro de _turn_action) ──────────

    def _do_initial_roll(self, session: dict, color: str) -> None:
        st = self._initial
        if color not in st["pending"]:
            return self._fail(session, "Ya lanzaste en esta ronda", "ERROR")
        d1, d2 = self._roll_dice()
        st["totals"][color] = st["best"][color] = d1 + d2
        st["pending"].remove(color)
        self._bcast(make_msg("INITIAL_DICE", {
            "username": session["username"], "color": color,
            "dice": [d1, d2], "total": d1 + d2, "round": st["round"]}))
        self._next_initial_step()

    def _next_initial_step(self) -> None:
        """Pasa al siguiente contendiente, resuelve empates o termina."""
        st = self._initial
        if st["pending"]:
            self.turns.set_current(st["pending"][0])
            self._defer_or_announce()
            return
        best = max(st["totals"][c] for c in st["contenders"])
        tied = [c for c in st["contenders"] if st["totals"][c] == best]
        if len(tied) == 1:
            self._finish_initial_roll(tied[0])
            return
        self._bcast(make_msg("INITIAL_TIE", {"colors": tied,
                                             "round": st["round"]}))
        st.update(contenders=tied, pending=list(tied), totals={},
                  round=st["round"] + 1)
        self.turns.set_current(tied[0])
        self._defer_or_announce()

    def _defer_or_announce(self) -> None:
        if self._in_action:  # se anuncia al liberar el semáforo
            self._defer_turn_start = True
        else:
            self._bcast_turn_start()

    def _finish_initial_roll(self, winner: str) -> None:
        """El ganador abre; el turno rota por asientos desde él."""
        seats = self._seats()
        k = seats.index(winner)
        order = seats[k:] + seats[:k]
        self.turns.set_turn_order({c: len(order) - i
                                   for i, c in enumerate(order)})
        log.info("Orden de turnos: %s (dados %s)", order, self._initial["best"])
        self._bcast(make_msg("TURN_ORDER", {
            "order": order, "dice_results": dict(self._initial["best"]),
            "first": order[0]}))
        self.phase, self.playing = PHASE_GAME, True
        self.engine.reset_turn_state(order[0])  # 3 intentos de cárcel
        self._bcast(make_msg("BOARD_STATE", {
            "positions": self.engine.get_all_positions()}))
        self._defer_or_announce()

    # ── Desconexión durante la fase ─────────────────────────────────

    def _initial_on_leave(self, color: str, was_turn: bool) -> None:
        """(Con ``_state_lock``) quita a *color* de la ronda en curso."""
        st = self._initial
        for key in ("contenders", "pending"):
            if color in st[key]:
                st[key].remove(color)
        st["totals"].pop(color, None)
        st["best"].pop(color, None)
        if self.turns.player_count() < 2:
            return  # el llamador termina la partida por abandono
        if not st["contenders"]:  # se fue el único que quedaba en desempate
            st["contenders"] = self._seats()
            st.update(pending=list(st["contenders"]), totals={},
                      round=st["round"] + 1)
        if was_turn or not st["pending"]:
            self._next_initial_step()
