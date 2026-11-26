# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/main.py – Servidor TCP multihilo para Parqués distribuido.
"""Concentrador de red: ``socket`` + ``threading`` (un hilo por cliente).

Cada conexión tiene una *sesión* propia.  El usuario se asocia a la
conexión tras ``AUTH_OK`` (``server/accounts.py``) y todas las acciones
usan el usuario de la sesión (nunca el campo ``sender`` del mensaje),
evitando suplantaciones.  Desde el menú el usuario entra a una sala
(``server/rooms.py``); a partir de ahí sus mensajes se enrutan a esa
``GameRoom`` (``server/room.py``), que contiene la partida.
"""
from __future__ import annotations

import codecs
import json
import logging
import os
import socket
import threading

from server.accounts import AccountsMixin
from server.auth import LoginThrottle
from server.llm.service import LLMService
from server.protocol import make_msg, send
from server.room import open_stats
from server.rooms import RoomsMixin
from server.stats_flow import StatsMixin

logging.basicConfig(level=logging.INFO, format="[%(threadName)s] %(message)s")
log = logging.getLogger(__name__)
_HOST = os.getenv("TCP_BIND_HOST", os.getenv("HOST", "0.0.0.0"))
_PORT, _BUF = int(os.getenv("TCP_PORT", "65432")), 4096
_MAX_LINE = 64 * 1024
_ROOM_ONLY = {"LOBBY_QUERY", "COLOR_SELECT", "GAME_START", "SYNC_RESPONSE",
              "ROLL_DICE", "DRAG_MOVE", "CROWN_SELECT", "CHAT_SEND",
              "BOT_ADD", "BOT_REMOVE", "VOICE_JOIN", "VOICE_LEAVE",
              "VOICE_SIGNAL"}


class ParquesServer(AccountsMixin, RoomsMixin, StatsMixin):
    """Servidor TCP: cuentas, salas y enrutamiento a cada partida."""

    def __init__(self, host: str = _HOST, port: int = _PORT) -> None:
        self.host, self.port = host, port
        self.stats = open_stats()           # PostgreSQL o SQLite
        self.throttle = LoginThrottle()     # anti fuerza bruta
        log.info("Base de estadísticas: %s", "PostgreSQL (DATABASE_URL)"
                 if self.stats.backend == "postgres" else "SQLite local")
        self.llm = LLMService()             # IA generativa (compartida)
        self.sessions: list[dict] = []      # todas las conexiones abiertas
        self._lock = threading.RLock()      # protege sessions y rooms
        self._init_rooms()                  # 10 salas públicas

    # ── Envío ───────────────────────────────────────────────────────

    def _send(self, session: dict, msg: dict) -> None:
        with session["wlock"]:
            send(session["sock"], msg)

    # ── Recepción por cliente ───────────────────────────────────────

    def _recv_loop(self, sock: socket.socket, addr: tuple) -> None:
        session = {"sock": sock, "username": None, "color": None, "room": None,
                   "wlock": threading.Lock(), "addr": addr, "bot": None}
        try:   # mensajes cortos: sin la espera del algoritmo de Nagle
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
        with self._lock:
            self.sessions.append(session)
        buf, dec = "", codecs.getincrementaldecoder("utf-8")("replace")
        try:
            while True:
                chunk = sock.recv(_BUF)
                if not chunk:
                    break
                buf += dec.decode(chunk)
                if len(buf) > _MAX_LINE and "\n" not in buf:
                    break  # línea abusiva: cerrar conexión
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    if line.strip():
                        self._handle_line(session, line)
        except OSError:
            pass
        finally:
            log.info("Desconectado: %s %s", session["username"] or "-", addr)
            self._on_disconnect(session)
            try:
                sock.close()
            except OSError:
                pass

    def _on_disconnect(self, session: dict) -> None:
        with self._lock:
            if session in self.sessions:
                self.sessions.remove(session)
        room = session.get("room")
        if room is not None:   # pre-sala: deja su asiento; en partida: queda ausente
            room.disconnect(session)

    def _handle_line(self, session: dict, line: str) -> None:
        try:
            msg = json.loads(line)
            if not isinstance(msg, dict):
                raise ValueError("mensaje no es objeto")
        except ValueError:
            self._send(session, make_msg("ERROR", {"reason": "JSON inválido"}))
            return
        try:
            self._dispatch(session, msg)
        except Exception:  # un error de lógica no debe matar el hilo
            log.exception("Error procesando %s", msg.get("type"))
            self._send(session, make_msg("ERROR", {"reason": "Error interno"}))

    # ── Despacho ────────────────────────────────────────────────────

    def _dispatch(self, session: dict, msg: dict) -> None:
        t = msg.get("type", "")
        p = msg.get("payload") or {}
        if not isinstance(p, dict):
            p = {}
        room = session.get("room")
        public = {   # permitidos sin iniciar sesión
            "AUTH_CHECK": lambda: self._on_auth_check(session, p),
            "AUTH_REGISTER": lambda: self._on_register(session, p),
            "AUTH_LOGIN": lambda: self._on_login(session, p),
            "AUTH_LOGOUT": lambda: self._on_logout(session, p),
            "STATS_QUERY": lambda: (room or self)._on_stats(session, p),
            "PING": lambda: self._send(session, make_msg("PONG", {})),
        }
        if t in public:
            return public[t]()
        if not session["username"]:
            self._send(session, make_msg("ERROR", {
                "reason": "Debes iniciar sesión primero"}))
            return
        menu = {
            "ROOMS_QUERY": lambda: self._send(session, make_msg(
                "ROOMS_STATE", self.rooms_state())),
            "ROOM_JOIN": lambda: self._on_room_join(session, p),
            "ROOM_CREATE": lambda: self._on_room_create(session, p),
            "ROOM_LEAVE": lambda: self._on_room_leave(session),
        }
        if t in menu:
            return menu[t]()
        if room is not None:
            room._dispatch(session, msg)
        elif t in _ROOM_ONLY:
            self._send(session, make_msg("ERROR", {
                "reason": "No estás en ninguna sala"}))

    def serve(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((self.host, self.port))
            s.listen()
            log.info("Servidor TCP en %s:%d", self.host, self.port)
            while True:
                conn, addr = s.accept()
                threading.Thread(target=self._recv_loop, args=(conn, addr),
                                 daemon=True).start()


if __name__ == "__main__":
    ParquesServer().serve()
