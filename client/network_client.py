# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# client/network_client.py – Cliente TCP para Parqués distribuido.
"""
Se conecta al servidor por socket TCP, escucha mensajes en un hilo
daemon en segundo plano, responde automáticamente a ``SYNC_REQUEST``
con el reloj local y expone métodos limpios para la interfaz gráfica:
``roll_dice``, ``drag_move``, ``query_stats``, etc.
"""

from __future__ import annotations

import json
import logging
import socket
import threading
import time
from typing import Any, Callable

logging.basicConfig(level=logging.INFO, format="[%(threadName)s] %(message)s")
log = logging.getLogger(__name__)

_BUFSZ = 4096


class NetworkClient:
    """Cliente TCP para el juego de Parqués distribuido."""

    def __init__(
        self,
        on_message: Callable[[str, dict], None] | None = None,
    ) -> None:
        # Estado de conexión
        self._sock: socket.socket | None = None
        self._stop = threading.Event()
        self.connected: bool = False

        # Identidad
        self.username: str = ""
        self.color: str = ""

        # Estado del juego (actualizado por el hilo de escucha)
        self.players: list[dict[str, str]] = []
        self.positions: dict[str, list[int]] = {}
        self.current_turn: str = ""
        self.dice_result: dict | None = None
        self.recommendation: dict | None = None
        self.clock_offset: float = 0.0
        self.game_started: bool = False
        self.stats_response: dict | None = None
        # Bug-1: estado de reintento de cárcel y auto-skip
        self.jail_attempts_left: int = 3
        self.no_legal_moves: bool = False
        # Dados pendientes por mover en el turno actual
        self.remaining_dice: list[int] = []
        # Dados consumidos por salida de cárcel (no mover, re-lanzar)
        self.jail_consumed: bool = False

        # Callback opcional para la UI
        self._on_message = on_message

    # ── Conexión / Desconexión ──────────────────────────────────────

    def connect(self, host: str = "127.0.0.1", port: int = 65432) -> None:
        """Conecta al servidor e inicia el hilo de escucha daemon."""
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.connect((host, port))
        self.connected = True
        self._stop.clear()
        threading.Thread(target=self._listen_loop, daemon=True).start()
        log.info("Conectado a %s:%d", host, port)

    def disconnect(self) -> None:
        """Cierra la conexión de forma limpia."""
        self._stop.set()
        self.connected = False
        if self._sock:
            try:
                self._sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self._sock.close()
            self._sock = None
        log.info("Desconectado del servidor")

    # ── Envío de mensajes ───────────────────────────────────────────

    def _send(self, msg: dict) -> None:
        if not self._sock or not self.connected:
            return
        try:
            data = json.dumps(msg, ensure_ascii=False) + "\n"
            self._sock.sendall(data.encode("utf-8"))
        except OSError as exc:
            log.warning("Error al enviar: %s", exc)
            self.connected = False

    def _make_msg(self, mtype: str, payload: dict | None = None) -> dict:
        return {"type": mtype, "sender": self.username,
                "timestamp": time.time(), "payload": payload or {}}

    # ── Métodos públicos para la UI ─────────────────────────────────

    def login(self, username: str, color: str, pin: str = "") -> None:
        """Envía ``AUTH_LOGIN`` con el PIN de 4 dígitos de la cuenta."""
        self.username = username
        self.color = color
        self._send(self._make_msg("AUTH_LOGIN", {
            "username": username, "color": color, "pin": pin}))

    def request_start(self) -> None:
        """Solicita inicio de partida (``GAME_START``)."""
        self._send(self._make_msg("GAME_START"))

    def roll_dice(self) -> None:
        """Solicita lanzar los dados (``ROLL_DICE``)."""
        self._send(self._make_msg("ROLL_DICE"))

    def drag_move(
        self, token_index: int, origin: int,
        destination: int, dice_value: int,
    ) -> None:
        """Envía intención de movimiento (``DRAG_MOVE``)."""
        self._send(self._make_msg("DRAG_MOVE", {
            "token_index": token_index,
            "origin": origin,
            "destination": destination,
            "dice_value": dice_value,
        }))

    def crown_select(self, token_index: int) -> None:
        """Elige ficha a coronar tras premio de 3 pares."""
        self._send(self._make_msg("CROWN_SELECT", {
            "token_index": token_index,
        }))

    def query_stats(self, query_type: str, **kwargs: Any) -> None:
        """Envía consulta de estadísticas (``STATS_QUERY``)."""
        self._send(self._make_msg("STATS_QUERY", {
            "query_type": query_type, **kwargs,
        }))

    # ── Hilo de escucha (daemon) ────────────────────────────────────

    def _listen_loop(self) -> None:
        buf = ""
        try:
            while not self._stop.is_set() and self._sock:
                chunk = self._sock.recv(_BUFSZ)
                if not chunk:
                    break
                buf += chunk.decode("utf-8")
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    if not line.strip():
                        continue
                    msg = json.loads(line)
                    self._handle(msg)
        except (ConnectionResetError, OSError):
            pass
        finally:
            self.connected = False
            log.info("Hilo de escucha finalizado")

    # ── Despacho interno de mensajes recibidos ──────────────────────

    def _handle(self, msg: dict) -> None:
        mtype = msg.get("type", "")
        payload = msg.get("payload", {})

        if mtype == "AUTH_OK":
            self.players = payload.get("players", [])
            self.color = payload.get("your_color", self.color)

        elif mtype == "AUTH_FAIL":
            log.warning("Login fallido: %s", payload.get("reason"))

        elif mtype == "PLAYER_JOINED":
            entry = {"username": payload.get("username", ""),
                      "color": payload.get("color", "")}
            if entry not in self.players:
                self.players.append(entry)

        elif mtype == "GAME_STARTED":
            self.game_started = True

        elif mtype == "SYNC_REQUEST":
            self._send(self._make_msg("SYNC_RESPONSE", {
                "local_time": time.time(),
            }))

        elif mtype == "SYNC_RESULT":
            self.clock_offset = payload.get("offset", 0.0)
            log.info("Berkeley offset: %.4f s", self.clock_offset)

        elif mtype == "INITIAL_DICE":
            log.info("Dado inicial: %s → %s",
                     payload.get("color"), payload.get("value"))

        elif mtype == "TURN_ORDER":
            log.info("Orden de turnos: %s", payload.get("order"))

        elif mtype == "TURN_START":
            self.current_turn = payload.get("color", "")

        elif mtype == "DICE_RESULT":
            self.dice_result = payload
            self.recommendation = payload.get("recommendation")
            self.no_legal_moves = payload.get("no_legal_moves", False)
            self.remaining_dice = payload.get("remaining_dice", [])
            self.jail_consumed = payload.get("jail_consumed", False)
            jail_r = payload.get("jail_result")
            if jail_r and "attempts_left" in jail_r:
                self.jail_attempts_left = jail_r["attempts_left"]
            if "positions" in payload:
                color = payload.get("color", "")
                self.positions[color] = payload["positions"]

        elif mtype == "RECOMMENDATION":   # privada, del motor estratégico
            self.recommendation = payload
        elif mtype == "BOARD_STATE":
            # Bug-2: recibir posiciones de TODOS los jugadores al inicio
            pos = payload.get("positions", {})
            self.positions.update(pos)

        elif mtype == "MOVE_OK":
            pos = payload.get("positions", {})
            self.positions.update(pos)
            self.remaining_dice = payload.get("remaining_dice", [])

        elif mtype == "MOVE_FAIL":
            log.warning("Movimiento rechazado: %s", payload.get("reason"))

        elif mtype == "CROWN_OK":
            pos = payload.get("positions", {})
            self.positions.update(pos)

        elif mtype == "STATS_RESPONSE":
            self.stats_response = payload

        elif mtype == "ERROR":
            log.warning("Error del servidor: %s", payload.get("reason"))

        # Notificar a la UI
        if self._on_message:
            try:
                self._on_message(mtype, payload)
            except Exception:
                log.exception("Error en callback on_message")

