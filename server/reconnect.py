# Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
# server/reconnect.py – Volver a una partida en curso tras perder la conexión.
"""Mixin de ``GameRoom``.

Perder la conexión **no** es abandonar.  Si el socket de un humano se cae
con la partida iniciada (sin internet, cambio de wifi a datos, la app
del celular en segundo plano, recargar la pestaña), el jugador queda
*ausente*: conserva su asiento y sus fichas, y la partida sigue (si le
toca, el límite de tiempo juega su turno al azar como siempre).  Al
volver a iniciar sesión (con su token, automático en la pestaña) retoma
la partida donde la dejó con ``GAME_RESUME``.

* ``PLAYER_AWAY {username, color, seconds}`` / ``PLAYER_BACK`` avisan a la sala.
* Si no vuelve en ``RECONNECT_GRACE_S`` (2 min por defecto) cuenta como
  abandono (``leave``): si queda un solo jugador, gana.
* «Salir de la partida» (``ROOM_LEAVE``) y «Cerrar sesión» sí son abandono
  inmediato y no se puede volver.
* Si la cuenta se abre en otra pestaña o dispositivo, la conexión vieja
  recibe ``SESSION_REPLACED`` (y no intenta reconectarse sola).
Los Bots no usan esto: si su socket se cae, abandonan.
"""
from __future__ import annotations

import os
import threading
import time

from server.board_rules import single_die_turn
from server.protocol import make_msg


def grace_seconds() -> float:
    return float(os.getenv("RECONNECT_GRACE_S", "120"))


class ReconnectMixin:
    """Asientos reservados de los jugadores que perdieron la conexión."""

    def _init_reconnect(self) -> None:
        self.away: dict[str, int] = {}   # username → generación de su ausencia
        self._away_gen = 0

    def disconnect(self, session: dict) -> None:
        """Se cortó la conexión: en partida queda ausente; si no, sale."""
        if session.get("bot") or not self.game_started:
            return self.leave(session)
        grace = grace_seconds()
        with self._lock:
            user = session["username"]
            if not user or self.clients.get(user) is not session:
                return
            self._away_gen += 1
            gen = self.away[user] = self._away_gen
        self._voice_drop(user)
        self._bcast(make_msg("PLAYER_AWAY", {"username": user,
                                             "color": session["color"],
                                             "seconds": int(grace)}))
        t = threading.Timer(grace, self._away_expired, args=(user, gen))
        t.daemon, t.name = True, f"away-{user}"
        t.start()

    def _away_expired(self, user: str, gen: int) -> None:
        with self._lock:
            if self.away.get(user) != gen:
                return   # ya volvió (o terminó la partida)
            del self.away[user]
            session = self.clients.get(user)
        if session is not None:
            self.leave(session)   # abandono: si queda uno solo, gana

    def has_seat(self, username: str) -> bool:
        """¿*username* tiene asiento en la partida en curso de esta sala?"""
        with self._lock:
            s = self.clients.get(username)
            return bool(self.game_started and s is not None and not s.get("bot"))

    def resume(self, session: dict, before=None) -> bool:
        """La misma cuenta vuelve con una conexión nueva: ocupa su asiento.
        *before()* se ejecuta justo antes de ``GAME_RESUME`` (``AUTH_OK``), con
        el estado bloqueado para que ningún mensaje de la partida se adelante."""
        user = session["username"]
        with self._state_lock:
            with self._lock:
                old = self.clients.get(user)
                if not self.game_started or old is None or old.get("bot"):
                    return False
                self.away.pop(user, None)
                session["color"], session["room"] = old["color"], self
                self.clients[user] = session
                old["room"] = old["color"] = None   # su cierre tardío ya no afecta
            if old is not session:   # otra pestaña o la conexión vieja aún abierta
                self._send(old, make_msg("SESSION_REPLACED", {"reason":
                    "Abriste esta partida en otra pestaña o dispositivo"}))
            if before is not None:
                before()
            self._send(session, make_msg("GAME_RESUME", self.resume_state(session)))
            color = session["color"]
            if (self.playing and self.turns.current_turn_color() == color
                    and self.remaining_dice.get(color)):
                self._schedule_recommendation(session, color)   # su consejo, otra vez
        self._bcast(make_msg("PLAYER_BACK", {"username": user,
                                             "color": session["color"]}))
        return True

    def resume_state(self, session: dict) -> dict:
        """Todo lo que el cliente necesita para seguir jugando."""
        color = session["color"]
        players = self._players()
        turn = None
        if (self.playing or self.phase == "TIRO_INICIAL") and self.turns.player_count():
            cur = self.turns.current_turn_color()
            left = self.turn_timeout - (time.monotonic() - self._turn_started) \
                if self.turn_timeout > 0 else 0
            turn = {"color": cur,
                    "username": next((p["username"] for p in players
                                      if p["color"] == cur), ""),
                    "phase": "game" if self.playing else "initial",
                    "jail_attempts_left": self.engine.get_jail_attempts_left(cur),
                    "seconds_left": max(0, int(left))}
            if not self.playing:
                turn.update(self.initial_info())
            else:
                turn["single_die"] = single_die_turn(cur, self.engine.get_positions(cur))
        mine = bool(turn and turn["color"] == color)
        with self._lock:
            away = sorted(self.away)
        return {"room": self.info(), "your_color": color, "username": session["username"],
                "players": players, "phase": self.phase, "playing": self.playing,
                "order": [p["color"] for p in self.turns.get_players()] if self.playing else [],
                "positions": self.engine.get_all_positions(), "turn": turn,
                "last_dice": list(self._pending_dice.get(turn["color"], ())) if turn else [],
                "remaining_dice": list(self.remaining_dice.get(color, [])) if mine else [],
                "locked_token": self.engine.locked_token(color) if mine else None,
                "pending_crown": bool(self.pending_crown.get(color)) and mine,
                "crownable": self.engine.crownable_tokens(color)
                if mine and self.pending_crown.get(color) else [],
                "away": away, "sync": dict(self.sync_info),
                "ai": self.llm.status()}
