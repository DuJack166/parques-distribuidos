# Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
# server/voice.py – Chat de voz de la sala: señalización WebRTC por el socket TCP.
"""Mixin de ``GameRoom``.  El audio **no** pasa por el servidor: viaja
directo entre los navegadores (WebRTC, malla P2P de hasta 4 humanos).  El
servidor solo hace de *señalizador*, reenviando por el mismo socket TCP las
ofertas/respuestas SDP y los candidatos ICE entre los miembros de la voz
de **la misma sala**:

* ``VOICE_JOIN`` → ``VOICE_PEERS {peers, ice_servers}`` al que entra (él
  llama a cada miembro, así nunca hay dos ofertas cruzadas) y
  ``VOICE_STATE {members}`` a toda la sala.
* ``VOICE_SIGNAL {to, data}`` → ``VOICE_SIGNAL {from, data}`` solo si los
  dos están en la voz de esta sala (tope de tamaño y de frecuencia).
* ``VOICE_LEAVE`` o salir de la sala → ``VOICE_STATE`` sin ese miembro.

Los Bots no usan voz.  Servidores ICE: STUN públicos gratuitos y, si se
configura, un TURN propio (``TURN_URL``, ``TURN_USERNAME``, ``TURN_CREDENTIAL``).
"""
from __future__ import annotations

import json
import os
import time

from server.protocol import make_msg

MAX_SIGNAL_BYTES: int = 16_000      # una oferta SDP de solo audio ≈ 3–6 KB
MAX_SIGNALS_PER_10S: int = 120      # candidatos ICE de 3 conexiones sobran
_STUN = ["stun:stun.l.google.com:19302", "stun:stun.cloudflare.com:3478"]


def ice_servers() -> list[dict]:
    """STUN gratuitos + TURN opcional desde variables de entorno."""
    servers: list[dict] = [{"urls": _STUN}]
    turn = os.getenv("TURN_URL", "").strip()
    if turn:
        servers.append({"urls": [u.strip() for u in turn.split(",") if u.strip()],
                        "username": os.getenv("TURN_USERNAME", ""),
                        "credential": os.getenv("TURN_CREDENTIAL", "")})
    return servers


class VoiceMixin:
    """Quién está en la voz de la sala y reenvío de la señalización."""

    def _init_voice(self) -> None:
        self.voice: set[str] = set()

    def _voice_members(self) -> list[str]:
        with self._lock:
            return sorted(self.voice)

    def _bcast_voice(self) -> None:
        self._bcast(make_msg("VOICE_STATE", {"members": self._voice_members()}))

    def _on_voice_join(self, session: dict) -> None:
        if session.get("bot"):
            return
        user = session["username"]
        with self._lock:
            peers = sorted(self.voice - {user})
            self.voice.add(user)
        self._send(session, make_msg("VOICE_PEERS", {
            "peers": peers, "ice_servers": ice_servers()}))
        self._bcast_voice()

    def _on_voice_leave(self, session: dict) -> None:
        self._voice_drop(session["username"])

    def _voice_drop(self, user: str | None) -> None:
        """Saca a *user* de la voz (también al salir de la sala)."""
        with self._lock:
            if user not in self.voice:
                return
            self.voice.discard(user)
        self._bcast_voice()

    def _voice_rate_ok(self, session: dict) -> bool:
        now = time.monotonic()
        stamps = [t for t in session.get("voice_sig", []) if now - t < 10]
        stamps.append(now)
        session["voice_sig"] = stamps
        return len(stamps) <= MAX_SIGNALS_PER_10S

    def _on_voice_signal(self, session: dict, p: dict) -> None:
        user, to, data = session["username"], str(p.get("to") or ""), p.get("data")
        if not isinstance(data, dict) or to == user:
            return
        with self._lock:
            if user not in self.voice or to not in self.voice:
                return
        if len(json.dumps(data)) > MAX_SIGNAL_BYTES or not self._voice_rate_ok(session):
            return
        target = self._session_of(to)
        if target is not None:
            self._send(target, make_msg("VOICE_SIGNAL", {"from": user, "data": data}))
