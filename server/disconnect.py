# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/disconnect.py – Qué pasa cuando un jugador (humano o Bot) sale de la sala.
"""Mixin de ``GameRoom``.  ``leave`` se usa al salir de la sala
(``ROOM_LEAVE``), al cerrar sesión, al cortarse la conexión en la pre-sala
y cuando un ausente no vuelve a tiempo (``reconnect``).  En la
pre-sala libera el color; en partida avisa ``PLAYER_LEFT``, ajusta turnos
y termina por abandono si queda un solo jugador o **ningún humano** (los
Bots no juegan solos).  La cuenta (``session["username"]``) no se toca."""
from __future__ import annotations

from server.initial_roll import PHASE_INITIAL
from server.protocol import make_msg


class DisconnectMixin:
    """Limpieza de asiento, turnos y estado al salir de la sala."""

    def leave(self, session: dict) -> None:
        with self._lock:
            user = session["username"]
            if not user or self.clients.get(user) is not session:
                return
            del self.clients[user]
            self.away.pop(user, None)
            if self.host == user:   # el rol de creador pasa al siguiente humano
                self.host = next((u for u, s in self.clients.items()
                                  if not s.get("bot")), None)
        self._voice_drop(user)      # deja la voz de la sala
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
            session["color"] = session["room"] = None
            self._invalidate_recommendation()
            humans = self._human_count()
            if not self.game_started:
                if humans == 0:
                    self.bots.clear()   # sala sin humanos: los Bots se van
                self._ready_check(broadcast=False)
                self._bcast_lobby()
                if not session.get("bot"):
                    self._vote_check()  # recalcula la mayoría (o la cancela)
                return
            self._bcast(make_msg("PLAYER_LEFT", {"username": user,
                                                 "color": color}))
            remaining = self.turns.get_players()
            if len(remaining) < 2 or humans == 0:
                # Queda un solo jugador, o solo Bots: fin por abandono
                winner = remaining[0]["username"] \
                    if len(remaining) == 1 and humans else None
                # Sin humanos: el Bot más adelantado queda como ganador en el
                # historial (los humanos que se fueron suman una derrota).
                leader = None if winner or not remaining else max(
                    remaining, key=lambda pl: self.stats._compute_progress(
                        self.engine.get_positions(pl["color"]), pl["color"]))["username"]
                self._finish_game(winner, reason="abandono", record_as=leader)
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

    _on_disconnect = leave   # nombre histórico
