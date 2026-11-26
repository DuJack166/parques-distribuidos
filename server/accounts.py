# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/accounts.py – Registro, inicio y cierre de sesión por el socket TCP.
"""Mixin de ``ParquesServer`` (el concentrador): mensajes ``AUTH_*``.

La cuenta se asocia a la **conexión** tras ``AUTH_OK``; entrar a una sala
es un paso aparte (``server/rooms.py``).  Toda validación se hace contra
la base de datos (``server/auth.py``): nombre único sin distinguir
mayúsculas, contraseña con hash PBKDF2 y token de sesión.
"""
from __future__ import annotations

import logging

from server import auth
from server.protocol import make_msg

log = logging.getLogger(__name__)
_DB_DOWN = "Base de datos no disponible; intenta de nuevo."


class AccountsMixin:
    """Cuentas de usuario (requiere ``stats``, ``throttle`` y ``_send``)."""

    def _auth_fail(self, session: dict, reason: str, **extra) -> None:
        self._send(session, make_msg("AUTH_FAIL", {"reason": reason, **extra}))

    def _on_auth_check(self, session: dict, p: dict) -> None:
        """``AUTH_CHECK``: aviso en vivo de si el nombre está libre."""
        user = auth.clean_username(p.get("username"))
        try:
            result = auth.check_username(self.stats, user)
        except Exception:
            log.exception("No se pudo consultar el nombre %s", user)
            result = {"username": user, "available": False, "reason": _DB_DOWN}
        self._send(session, make_msg("AUTH_CHECK_RESULT", result))

    def _on_register(self, session: dict, p: dict) -> None:
        self._authenticate(session, p, new=True)

    def _on_login(self, session: dict, p: dict) -> None:
        if p.get("bot_ticket"):      # un Bot entra directo a su sala
            return self._bot_login(session, p)
        self._authenticate(session, p, new=False)

    def _authenticate(self, session: dict, p: dict, new: bool) -> None:
        if session["username"]:
            return self._auth_fail(session, "Esta conexión ya inició sesión")
        user = auth.clean_username(p.get("username"))
        password, token = str(p.get("password") or ""), str(p.get("token") or "")
        try:
            if new:
                res = auth.register(self.stats, user, password)
            else:
                res = auth.login(self.stats, self.throttle, user, password,
                                 token)
            if res["ok"] and not res.get("token"):
                res["token"] = auth.new_token()
                self.stats.add_token(res["username"],
                                     auth.hash_token(res["token"]))
        except Exception:
            log.exception("Fallo de base de datos autenticando a %s", user)
            return self._auth_fail(session, _DB_DOWN)
        if not res.pop("ok"):
            return self._auth_fail(session, **res)
        session["username"] = res["username"]

        def auth_ok(resume: bool) -> None:
            self._send(session, make_msg("AUTH_OK", {
                "username": res["username"], "token": res["token"],
                "new_user": new, "ai": self.llm.status(), "resume": resume}))
        # ¿Tenía una partida en curso (se cayó su conexión)? Vuelve a su asiento.
        room = next((r for r in self._all_rooms() if r.has_seat(res["username"])), None)
        if room is not None and room.resume(session, before=lambda: auth_ok(True)):
            log.info("Sesión retomada: %s vuelve a %s", res["username"], room.room_id)
            return
        auth_ok(False)
        self._send(session, make_msg("ROOMS_STATE", self.rooms_state()))
        log.info("Sesión iniciada: %s%s", res["username"],
                 " [cuenta nueva]" if new else "")

    def _on_logout(self, session: dict, p: dict) -> None:
        """``AUTH_LOGOUT``: sale de la sala, revoca el token y cierra sesión."""
        token = str(p.get("token") or "")
        if token:
            try:
                self.stats.revoke_token(auth.hash_token(token))
            except Exception:
                log.exception("No se pudo revocar el token")
        if session.get("bot"):
            return
        room = session.get("room")
        if room is not None:
            room.leave(session)
        session["username"] = None
