# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/main.py – Servidor TCP multihilo para Parqués distribuido.
"""Capa de red y lobby: ``socket`` + ``threading`` (un hilo por cliente).

Cada conexión tiene una *sesión* propia; el username solo se asocia
tras un ``AUTH_OK`` y todas las acciones usan el usuario de la sesión
(nunca el campo ``sender`` del mensaje), evitando suplantaciones y
jugadores fantasma.  Las reglas viven en ``game_setup``/``game_flow``.
"""
from __future__ import annotations

import codecs
import json
import logging
import os
import socket
import threading

from server.auth import LoginThrottle
from server.board_engine import BoardEngine
from server.bots.bot_manager import BotManager
from server.chat import ChatMixin
from server.disconnect import DisconnectMixin
from server.game_flow import GameFlowMixin
from server.game_setup import GameSetupMixin
from server.initial_roll import InitialRollMixin
from server.lobby import LobbyMixin
from server.protocol import make_msg, send
from server.recommend_flow import RecommendMixin
from server.stats_db import StatsDB
from server.turn_manager import TurnManager
from server.turn_timer import TurnTimerMixin

logging.basicConfig(level=logging.INFO, format="[%(threadName)s] %(message)s")
log = logging.getLogger(__name__)
_HOST = os.getenv("TCP_BIND_HOST", os.getenv("HOST", "0.0.0.0"))
_PORT, _BUF = int(os.getenv("TCP_PORT", "65432")), 4096
_MAX_LINE = 64 * 1024
_AUTO_TYPES = {"DICE_RESULT", "MOVE_OK", "CROWN_OK", "INITIAL_DICE"}
_DEFAULT_DB = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "data", "parques_stats.db")


class ParquesServer(LobbyMixin, InitialRollMixin, GameSetupMixin,
                    GameFlowMixin, DisconnectMixin, ChatMixin,
                    RecommendMixin, TurnTimerMixin):
    """Servidor TCP para una partida de Parqués (2-4 jugadores)."""

    def __init__(self, host: str = _HOST, port: int = _PORT) -> None:
        self.host, self.port = host, port
        self.engine = BoardEngine()
        self.turns = TurnManager()
        # PostgreSQL si hay DATABASE_URL (Neon/Supabase); si no, SQLite local
        self.stats = StatsDB(os.getenv("DATABASE_URL")
                             or os.getenv("STATS_DB_PATH", _DEFAULT_DB))
        self.throttle = LoginThrottle()     # anti fuerza bruta del PIN
        log.info("Base de estadísticas: %s", "PostgreSQL (DATABASE_URL)"
                 if self.stats.backend == "postgres" else "SQLite local")
        self.sessions: list[dict] = []        # todas las conexiones abiertas
        self.clients: dict[str, dict] = {}    # username → sesión registrada
        self._lock = threading.Lock()         # protege sessions/clients
        self._state_lock = threading.RLock()  # serializa cambios de estado
        self._sync_responses: dict[str, tuple[float, float]] = {}
        self._sync_event = threading.Event()
        self._pending_dice: dict[str, tuple[int, int]] = {}
        self.remaining_dice: dict[str, list[int]] = {}
        self.pending_crown: dict[str, bool] = {}
        self.sync_info: dict = {}
        self.game_started = False   # lobby cerrado
        self.playing = False        # turnos habilitados (tras sync + dados)
        self.phase = "LOBBY"        # LOBBY → SYNC → TIRO_INICIAL → JUEGO
        self._initial: dict = {}
        self._in_action = False
        self._defer_turn_start = False
        self._init_chat()
        self._init_turn_timer()         # 1:30 por turno (TURN_TIMEOUT_S)
        self._init_ai()                 # recomendador + IA generativa
        self.bots = BotManager(self)    # Bots: clientes TCP de este servidor

    # ── Envío ───────────────────────────────────────────────────────

    def _send(self, session: dict, msg: dict) -> None:
        with session["wlock"]:
            send(session["sock"], msg)

    def _bcast(self, msg: dict) -> None:
        """Envía a los jugadores registrados."""
        if self._auto and msg["type"] in _AUTO_TYPES:
            msg["payload"]["auto"] = True   # jugada hecha por el servidor
        with self._lock:
            targets = list(self.clients.values())
        for s in targets:
            self._send(s, msg)

    def _bcast_all(self, msg: dict) -> None:
        """Envía a todas las conexiones (incluye pestañas sin registrar)."""
        with self._lock:
            targets = list(self.sessions)
        for s in targets:
            self._send(s, msg)

    def _session_of(self, username: str) -> dict | None:
        with self._lock:
            return self.clients.get(username)

    # ── Recepción por cliente ───────────────────────────────────────

    def _recv_loop(self, sock: socket.socket, addr: tuple) -> None:
        session = {"sock": sock, "username": None, "color": None,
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
        if t == "LOBBY_QUERY":
            self._send(session, make_msg("LOBBY_STATE", self.lobby_state()))
            return
        if t == "STATS_QUERY":  # solo lectura: permitido sin registro
            self._on_stats(session, p)
            return
        if t == "AUTH_FORGET":  # cerrar sesión / cambiar de cuenta
            self._on_forget(p)
            return
        if t == "AUTH_LOGIN":
            self._on_login(session, p.get("username") or msg.get("sender"), p)
            return
        if not session["username"]:
            self._send(session, make_msg("ERROR", {
                "reason": "Debes registrarte en el lobby primero"}))
            return
        handlers = {
            "GAME_START": lambda: self._on_game_start(session),
            "SYNC_RESPONSE": lambda: self._on_sync_response(session, p),
            "ROLL_DICE": lambda: self._turn_action(session, self._do_roll),
            "DRAG_MOVE": lambda: self._turn_action(session, self._do_move, p),
            "CROWN_SELECT": lambda: self._turn_action(session, self._do_crown, p),
            "CHAT_SEND": lambda: self._on_chat(session, p),
            "BOT_ADD": lambda: self._on_bot_add(session, p),
            "BOT_REMOVE": lambda: self._on_bot_remove(session, p),
        }
        handler = handlers.get(t)
        if handler:
            handler()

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
