# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/disconnect.py – Qué pasa cuando un jugador (humano o Bot) se desconecta.
"""Mixin de ``ParquesServer``.  En el lobby libera el color; en partida
avisa ``PLAYER_LEFT``, ajusta turnos y termina por abandono si queda un
solo jugador o **ningún humano** (los Bots no juegan solos)."""
from __future__ import annotations

from server.initial_roll import PHASE_INITIAL
from server.protocol import make_msg


class DisconnectMixin:
    """Limpieza de sesión, turnos y estado al cerrar una conexión."""

    def _on_disconnect(self, session: dict) -> None:
        with self._lock:
            if session in self.sessions:
                self.sessions.remove(session)
            user = session["username"]
            if not user or self.clients.get(user) is not session:
                return
            del self.clients[user]
        with self._state_lock:
            color = session["color"]
            in_turns = self.playing or self.phase == PHASE_INITIAL
            was_turn = in_turns and self.turns.player_count() > 0 \
                and self.turns.current_turn_color() == color
            self.turns.remove_player(user)
            self.engine.remove_player(color)
            for d in (self.remaining_dice, self._pending_dice,
                      self.pending_crown, self._sync_responses):
                d.pop(color, None)
                d.pop(user, None)
            session["username"] = session["color"] = None
            self._invalidate_recommendation()
            humans = self._human_count()
            if not self.game_started:
                if humans == 0:
                    self.bots.clear()   # sala sin humanos: los Bots se van
                self._bcast_lobby()
                return
            self._bcast(make_msg("PLAYER_LEFT", {"username": user,
                                                 "color": color}))
            remaining = self.turns.get_players()
            if len(remaining) < 2 or humans == 0:
                # Queda un solo jugador, o solo Bots: fin por abandono
                winner = remaining[0]["username"] \
                    if len(remaining) == 1 and humans else None
                self._finish_game(winner, reason="abandono")
                return
            if self.phase == PHASE_INITIAL:
                self._initial_on_leave(color, was_turn)
                return
            self._bcast(make_msg("BOARD_STATE", {
                "positions": self.engine.get_all_positions()}))
            if was_turn:
                nc = self.turns.current_turn_color()
                self.engine.reset_turn_state(nc)
                self._bcast_turn_start()
