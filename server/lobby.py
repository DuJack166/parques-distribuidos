# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/lobby.py – Pre-sala en tiempo real y registro (AUTH_LOGIN).
"""Mixin de ``ParquesServer`` con el lobby:

* ``LOBBY_STATE`` se difunde a **todas** las conexiones (incluidas las
  pestañas que aún están en el formulario) con quién ocupa cada color.
* Nombres únicos en la sala sin distinguir mayúsculas (``TurnManager``)
  y con el nombre canónico de la base de datos para el historial.
* Cuentas con PIN de 4 dígitos y token de sesión (``server/auth.py``).
* Sala bloqueada mientras haya una partida en curso.
"""
from __future__ import annotations

import logging
import re

from server import auth
from server.board_rules import VALID_COLORS
from server.protocol import make_msg

log = logging.getLogger(__name__)
_MAX_NAME = 20
_NAME_RE = re.compile(r"^[\w .\-áéíóúÁÉÍÓÚñÑüÜ]+$")


class LobbyMixin:
    """Estado del lobby y registro de jugadores."""

    def lobby_state(self) -> dict:
        players = self.turns.get_players()
        owner = {p["color"]: p["username"] for p in players}
        return {"players": players, "count": len(players),
                "taken_colors": [p["color"] for p in players],
                "slots": [{"color": c, "username": owner.get(c)}
                          for c in VALID_COLORS],
                "started": self.game_started, "phase": self.phase,
                "min": 2, "max": 4}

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
        error = self._validate_name(user)
        if error:
            self._send(session, make_msg("AUTH_FAIL", {"reason": error}))
            return
        with self._state_lock:
            if self.game_started:
                self._send(session, make_msg("AUTH_FAIL", {
                    "reason": "Partida en curso: la sala está bloqueada "
                              "hasta que termine.", "locked": True}))
                return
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
                token = self._persist_account(res)
            except Exception:
                log.exception("No se pudo guardar la cuenta de %s", user)
                self.turns.remove_player(user)
                self._send(session, make_msg("AUTH_FAIL", {
                    "reason": "Base de datos no disponible; intenta de nuevo."}))
                return
            self.engine.add_player(color)
            session["username"], session["color"] = user, color
            with self._lock:
                self.clients[user] = session
        self._send(session, make_msg("AUTH_OK", {
            "players": self.turns.get_players(), "your_color": color,
            "username": user, "token": token,
            "new_user": res["new_user"]}))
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
