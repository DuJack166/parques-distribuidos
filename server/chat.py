# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/chat.py – Chat de la partida por el mismo socket TCP.
"""Mixin de ``ParquesServer``: ``CHAT_SEND`` → ``CHAT_MSG``.

El chat viaja por la conexión TCP de cada jugador (los Bots son
clientes TCP y chatean igual que un humano).  Controles del servidor:
texto saneado y con tope de longitud, un mensaje cada 1.2 s por
jugador humano (los Bots se limitan solos: ``chat_brain``) y descarte
de duplicados por ``client_id``.
"""
from __future__ import annotations

import time
from collections import deque

from server.llm.guard import clean_chat
from server.protocol import make_msg

MAX_CHARS: int = 200
MIN_INTERVAL_S: float = 1.2
_RECENT_IDS: int = 200


class ChatMixin:
    """Mensajes de chat entre los jugadores registrados (humanos y Bots)."""

    def _init_chat(self) -> None:
        self._chat_seq = 0
        self._chat_seen: deque = deque(maxlen=_RECENT_IDS)

    def _on_chat(self, session: dict, p: dict) -> None:
        text = clean_chat(p.get("text"), MAX_CHARS)
        if not text:
            return
        now, is_bot = time.monotonic(), bool(session.get("bot"))
        if not is_bot and now - session.get("chat_at", -1e9) < MIN_INTERVAL_S:
            self._send(session, make_msg("ERROR", {
                "reason": "Espera un momento antes de escribir otra vez"}))
            return
        client_id = str(p.get("client_id") or "")[:40]
        key = (session["username"], client_id)
        with self._lock:
            if client_id and key in self._chat_seen:
                return  # reenvío del mismo mensaje
            self._chat_seen.append(key)
            self._chat_seq += 1
            seq = self._chat_seq
        session["chat_at"] = now
        self._bcast(make_msg("CHAT_MSG", {
            "id": seq, "username": session["username"],
            "color": session["color"], "text": text,
            "kind": "bot" if is_bot else "human",
            "ts": time.time()}))
