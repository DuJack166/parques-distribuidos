# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/lobby.py – Pre-sala de una sala: entrar, elegir color y Bots.
"""Mixin de ``GameRoom`` con la vista de preparación de la sala:

* ``join``: un usuario ya autenticado entra a la sala y ocupa el primer
  color libre (los Bots entran con un ticket de un solo uso y su color).
* ``COLOR_SELECT``: cambia a otro color libre antes de iniciar.
* ``LOBBY_STATE`` se difunde a los jugadores de la sala con quién ocupa
  cada color; el concentrador actualiza el listado de salas públicas.
* Nombres únicos en la sala sin distinguir mayúsculas (``TurnManager``).
* Sala bloqueada mientras haya una partida en curso.
* Salas públicas: «Listo para jugar» y cuenta regresiva (``ready``).
* Bots: ``BOT_ADD`` / ``BOT_REMOVE`` (1 a 3, con dificultad) solo en las
  salas que los admiten (``allow_bots``: «Jugar con Bots» y salas
  privadas, donde solo el creador —``host``— los añade o quita); en las
  públicas se añaden por votación (``bot_vote``).
"""
from __future__ import annotations

import logging

from server.board_rules import VALID_COLORS
from server.bots.bot_manager import MAX_BOTS
from server.protocol import make_msg

log = logging.getLogger(__name__)
_LOCKED = "Partida en curso: la sala está bloqueada hasta que termine."


class LobbyMixin:
    """Estado de la pre-sala y asientos de los jugadores."""

    def _players(self) -> list[dict]:
        """Jugadores en orden de turno con ``bot``: ``None`` (humano),
        ``"normal"`` o ``"hard"``."""
        with self._lock:
            level = {u: s.get("bot") for u, s in self.clients.items()}
        return [{**p, "bot": level.get(p["username"])}
                for p in self.turns.get_players()]

    def _human_count(self) -> int:
        with self._lock:
            return sum(1 for s in self.clients.values() if not s.get("bot"))

    def has_user(self, username: str) -> bool:
        key = username.casefold()
        return any(p["username"].casefold() == key
                   for p in self.turns.get_players())

    def info(self) -> dict:
        return {"id": self.room_id, "kind": self.kind, "name": self.name,
                "code": self.code, "bots_allowed": self.allow_bots,
                "bot_vote": self.kind == "public", "host": self.host}

    def summary(self) -> dict:
        """Fila del listado de salas (``ROOMS_STATE``)."""
        players = self.turns.get_players()
        return {"id": self.room_id, "name": self.name, "kind": self.kind,
                "count": len(players), "max": 4,
                "players": [p["username"] for p in players],
                "started": self.game_started, "phase": self.phase}

    def lobby_state(self) -> dict:
        players = self._players()
        owner = {p["color"]: p for p in players}
        return {"room": self.info(), "players": players, "count": len(players),
                "taken_colors": [p["color"] for p in players],
                "slots": [{"color": c,
                           "username": owner[c]["username"] if c in owner else None,
                           "bot": owner[c]["bot"] if c in owner else None}
                          for c in VALID_COLORS],
                "started": self.game_started, "phase": self.phase,
                "bots": sum(1 for p in players if p["bot"]),
                "max_bots": MAX_BOTS, "min": 2, "max": 4,
                "vote": self._vote_payload(), "ready": self._ready_payload()}

    def _bcast_lobby(self) -> None:
        self._bcast(make_msg("LOBBY_STATE", self.lobby_state()))
        if self.on_change is not None:   # listado de salas del concentrador
            self.on_change(self)

    # ── Entrar a la sala ────────────────────────────────────────────

    def _free_color(self) -> str | None:
        taken = {p["color"] for p in self.turns.get_players()}
        return next((c for c in VALID_COLORS
                     if c not in taken and not self.bots.reserved(c)), None)

    def join(self, session: dict, color: str | None = None,
             ticket: str = "") -> str | None:
        """Sienta a ``session["username"]`` en la sala.  Devuelve ``None``
        o el motivo del rechazo (que también se envía a la conexión:
        ``ROOM_FAIL``, o ``AUTH_FAIL`` si es un Bot)."""
        user = session["username"]

        def fail(reason: str, **extra) -> str:
            self._send(session, make_msg("AUTH_FAIL" if ticket else "ROOM_FAIL",
                                         {"reason": reason, **extra}))
            return reason

        with self._state_lock:
            if self.game_started:
                return fail(_LOCKED, locked=True)
            level = None
            if ticket:  # Bot: ticket de un solo uso, sin cuenta en la base
                level = self.bots.redeem(ticket, user, color)
                if level is None:
                    return fail("Ticket de Alien inválido")
            elif self.kind == "bots" and self._human_count() >= 1:
                return fail("Esta sala es individual (un jugador y sus Aliens).")
            elif self.turns.player_count() + self.bots.pending() >= 4:
                return fail("La sala está llena (máximo 4 jugadores).")
            elif color is None:
                color = self._free_color()
            elif self.bots.reserved(color):
                return fail("Ese color lo tiene un Alien. Elige otro.")
            if not color:
                return fail("La sala está llena (máximo 4 jugadores).")
            try:
                self.turns.add_player(user, color)
            except (ValueError, RuntimeError) as e:
                return fail(str(e))
            self.engine.add_player(color)
            session["color"], session["bot"], session["room"] = color, level, self
            with self._lock:
                self.clients[user] = session
            if not ticket and self.host is None:
                self.host = user            # creador de la sala
        payload = {"room": self.info(), "your_color": color, "username": user,
                   "players": self._players(), "ai": self.llm.status()}
        self._send(session, make_msg("AUTH_OK" if ticket else "ROOM_JOINED",
                                     payload))
        self._bcast(make_msg("PLAYER_JOINED", {
            "username": user, "color": color,
            "player_count": self.turns.player_count()}))
        self._ready_check(broadcast=False)   # el nuevo aún no está listo
        self._bcast_lobby()
        if not ticket:
            self._vote_check()          # cambia la mayoría necesaria
        log.info("%s: entra %s (%s)", self.name, user, color)
        return None

    def _on_color(self, session: dict, p: dict) -> None:
        """``COLOR_SELECT``: cambia a otro color libre antes de iniciar."""
        color, user = str(p.get("color", "")), session["username"]
        with self._state_lock:
            old, error = session["color"], None
            if self.game_started:
                error = "La partida ya inició"
            elif color == old:
                return
            elif color not in VALID_COLORS:
                error = "Color inválido"
            elif self.bots.reserved(color):
                error = "Ese color lo tiene un Alien. Elige otro."
            else:
                try:
                    self.turns.change_color(user, color)
                except ValueError as e:
                    error = str(e)
            if error:
                self._send(session, make_msg("ERROR", {"reason": error}))
                return
            self.engine.remove_player(old)
            self.engine.add_player(color)
            session["color"] = color
        self._bcast_lobby()

    # ── Bots (solo antes de iniciar, en salas que los admiten) ──────

    def _on_bot_add(self, session: dict, p: dict) -> None:
        if session.get("bot"):
            return
        error = "En las salas públicas los Aliens se añaden por votación" \
            if self.kind == "public" else \
            "Los Aliens solo se añaden en «Jugar con Aliens», en salas privadas o votando en sala pública" \
            if not self.allow_bots else self._not_host(session) or self.bots.add(
                str(p.get("color", "")), str(p.get("difficulty", "normal")))
        if error:
            self._send(session, make_msg("ERROR", {"reason": error}))

    def _not_host(self, session: dict) -> str | None:
        """En sala privada solo el creador maneja los Bots."""
        if self.kind == "private" and session["username"] != self.host:
            return "Solo el creador de la sala puede añadir o quitar Aliens"
        return None

    def _on_bot_remove(self, session: dict, p: dict) -> None:
        if session.get("bot") or self.game_started:
            return
        error = self._not_host(session)
        if error:
            self._send(session, make_msg("ERROR", {"reason": error}))
            return
        if not self.bots.remove(str(p.get("color", ""))):
            self._send(session, make_msg("ERROR", {
                "reason": "No hay un Alien en ese color"}))
