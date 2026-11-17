# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/bots/bot_socket.py – Conexión TCP de un Bot (hilo + socket propios).
"""Parte de red de ``BotClient``: abre un ``socket`` TCP contra el
servidor, se registra con ``AUTH_LOGIN`` y despacha cada línea JSON al
método ``_h_<tipo>`` correspondiente, igual que un cliente humano."""
from __future__ import annotations

import json
import logging
import socket
import threading
import time

from server.protocol import send

log = logging.getLogger(__name__)


class BotSocket(threading.Thread):
    login: dict = {}

    def __init__(self, host: str, port: int, name: str, color: str) -> None:
        super().__init__(daemon=True, name=f"bot-{color}")
        self.addr, self.bot_name, self.color = (host, port), name, color
        self.on_exit = None
        self._sock: socket.socket | None = None
        self._wlock = threading.Lock()
        self._alive = True
        self._t0, self._ts = time.monotonic(), 0.0   # recepción del último mensaje

    # ── Red ─────────────────────────────────────────────────────────

    def run(self) -> None:
        try:
            self._sock = socket.create_connection(self.addr, timeout=5)
            self._sock.settimeout(None)
            self._hello()
            buf = b""
            while self._alive:
                chunk = self._sock.recv(4096)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if line.strip():
                        self._on_line(line)
        except OSError as exc:
            log.info("Bot %s desconectado: %s", self.bot_name, exc)
        except Exception:
            log.exception("Bot %s falló", self.bot_name)
        finally:
            self.stop()
            if self.on_exit:
                self.on_exit(self)

    def _hello(self) -> None:
        """Primer mensaje: el Bot entra a su sala con el ticket de un uso."""
        self._send("AUTH_LOGIN", {"username": self.bot_name,
                                  "color": self.color, **self.login})

    def stop(self) -> None:
        self._alive = False
        sock, self._sock = self._sock, None
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()

    def _send(self, mtype: str, payload: dict | None = None) -> None:
        sock = self._sock
        if sock is not None:
            with self._wlock:
                send(sock, {"type": mtype, "sender": self.bot_name,
                            "timestamp": time.time(), "payload": payload or {}})

    def _on_line(self, line: bytes) -> None:
        try:
            msg = json.loads(line.decode("utf-8", "replace"))
        except ValueError:
            return
        self._t0, self._ts = time.monotonic(), msg.get("timestamp", 0.0)
        handler = getattr(self, "_h_" + str(msg.get("type", "")).lower(), None)
        if handler:
            handler(msg.get("payload") or {})
