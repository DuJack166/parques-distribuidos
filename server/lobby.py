# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/lobby.py – Pre-sala en tiempo real y registro (AUTH_LOGIN).
"""Mixin de ``ParquesServer`` con el lobby:

* ``LOBBY_STATE`` se difunde a **todas** las conexiones (incluidas las
  pestañas que aún están en el formulario) con quién ocupa cada color.
* Nombres únicos en la sala sin distinguir mayúsculas (``TurnManager``)
  y con el nombre canónico de la base de datos para el historial.
* Cuentas con PIN de 4 dígitos y token de sesión (``server/auth.py``).
* Sala bloqueada mientras haya una partida en curso.
* Bots: ``BOT_ADD`` / ``BOT_REMOVE`` (1 a 3, con dificultad); entran con
  un ticket de un solo uso en vez de PIN (``server/bots``).
"""
from __future__ import annotations

import logging
import re

from server import auth
from server.board_rules import VALID_COLORS
from server.bots.bot_manager import MAX_BOTS
from server.bots.personalities import is_reserved_name
from server.protocol import make_msg

log = logging.getLogger(__name__)
_MAX_NAME = 20
_NAME_RE = re.compile(r"^[\w .\-áéíóúÁÉÍÓÚñÑüÜ]+$")


class LobbyMixin:
    """Estado del lobby y registro de jugadores."""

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

    def lobby_state(self) -> dict:
        players = self._players()
        owner = {p["color"]: p for p in players}
        return {"players": players, "count": len(players),
                "taken_colors": [p["color"] for p in players],
                "slots": [{"color": c,
                           "username": owner[c]["username"] if c in owner else None,
                           "bot": owner[c]["bot"] if c in owner else None}
                          for c in VALID_COLORS],
                "started": self.game_started, "phase": self.phase,
                "bots": sum(1 for p in players if p["bot"]),
                "max_bots": MAX_BOTS, "min": 2, "max": 4}

    # ── Bots (solo jugadores registrados, antes de iniciar) ─────────

    def _on_bot_add(self, session: dict, p: dict) -> None:
        if session.get("bot"):
            return
        error = self.bots.add(str(p.get("color", "")),
                              str(p.get("difficulty", "normal")))
        if error:
            self._send(session, make_msg("ERROR", {"reason": error}))

    def _on_bot_remove(self, session: dict, p: dict) -> None:
        if session.get("bot") or self.game_started:
            return
        if not self.bots.remove(str(p.get("color", ""))):
            self._send(session, make_msg("ERROR", {
                "reason": "No hay un Bot en ese color"}))

    def _bcast_lobby(self) -> None:
        self._bcast_all(make_msg("LOBBY_STATE", self.lobby_state()))

    @staticmethod
    def _validate_name(user: str) -> str | None:
        """Mensaje de error o ``None`` si el nombre es aceptable."""
        if not user:
            return "El nombre de usuario no puede estar vacío."
        if len(user) > _MAX_NAME:
            return f"El nombre admite máximo {_MAX_NAME} caracteres."
        if not _NAME_RE.match(user):
            return "Usa solo letras, números, espacios, punto, guion o guion bajo."
        return None

    def _on_login(self, session: dict, user, p: dict) -> None:
        if session["username"]:
            self._send(session, make_msg("AUTH_FAIL", {
                "reason": "Esta conexión ya está registrada"}))
            return
        user = " ".join(str(user or "").split())
        color = str(p.get("color", ""))
        ticket = str(p.get("bot_ticket") or "")
        error = self._validate_name(user)
        if not error and not ticket and is_reserved_name(user):
            error = "Los nombres que empiezan por «Bot» están reservados."
        if error:
            self._send(session, make_msg("AUTH_FAIL", {"reason": error}))
            return
        with self._state_lock:
            if self.game_started:
                self._send(session, make_msg("AUTH_FAIL", {
                    "reason": "Partida en curso: la sala está bloqueada "
                              "hasta que termine.", "locked": True}))
                return
            if ticket:  # Bot: ticket de un solo uso, sin cuenta en la base
                level = self.bots.redeem(ticket, user, color)
                if level is None:
                    self._send(session, make_msg("AUTH_FAIL", {
                        "reason": "Ticket de Bot inválido"}))
                    return
                res = {"ok": True, "username": user, "new_user": False}
            elif self.bots.reserved(color):
                self._send(session, make_msg("AUTH_FAIL", {
                    "reason": "Ese color lo tiene un Bot. Elige otro."}))
                return
            elif self.turns.player_count() + self.bots.pending() >= 4:
                self._send(session, make_msg("AUTH_FAIL", {
                    "reason": "La sala está llena (máximo 4 jugadores)."}))
                return
            else:
                res = auth.authenticate(self.stats, self.throttle, user,
                                        str(p.get("pin") or ""),
                                        str(p.get("token") or ""))
            if not res["ok"]:
                res.pop("ok")
                self._send(session, make_msg("AUTH_FAIL", res))
                return
            user = res["username"]
            try:
                self.turns.add_player(user, color)
            except (ValueError, RuntimeError) as e:
                self._send(session, make_msg("AUTH_FAIL", {"reason": str(e)}))
                return
            try:
                token = None if ticket else self._persist_account(res)
            except Exception:
                log.exception("No se pudo guardar la cuenta de %s", user)
                self.turns.remove_player(user)
                self._send(session, make_msg("AUTH_FAIL", {
                    "reason": "Base de datos no disponible; intenta de nuevo."}))
                return
            self.engine.add_player(color)
            session["username"], session["color"] = user, color
            session["bot"] = level if ticket else None
            with self._lock:
                self.clients[user] = session
        self._send(session, make_msg("AUTH_OK", {
            "players": self._players(), "your_color": color,
            "username": user, "token": token,
            "new_user": res["new_user"], "ai": self.llm.status()}))
        self._bcast(make_msg("PLAYER_JOINED", {
            "username": user, "color": color,
            "player_count": self.turns.player_count()}))
        self._bcast_lobby()
        log.info("Registrado: %s (%s)%s", user, color,
                 " [cuenta nueva]" if res["new_user"] else "")

    def _persist_account(self, res: dict) -> str:
        """Crea la cuenta o adopta el PIN y devuelve el token de sesión
        (el recibido si se entró con token; si no, uno nuevo)."""
        user = res["username"]
        if res["new_user"]:
            self.stats.register_user(user, res["pin_hash"])
        elif res.get("pin_hash"):
            self.stats.set_pin_hash(user, res["pin_hash"])
        if res.get("token"):
            return res["token"]
        token = auth.new_token()
        self.stats.add_token(user, auth.hash_token(token))
        return token

    def _on_forget(self, p: dict) -> None:
        """``AUTH_FORGET``: «cambiar de cuenta» revoca el token guardado."""
        token = str(p.get("token") or "")
        if token:
            self.stats.revoke_token(auth.hash_token(token))
