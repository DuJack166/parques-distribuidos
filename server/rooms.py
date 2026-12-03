# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/rooms.py – Directorio de salas: públicas, privadas y de Bots.
"""Mixin de ``ParquesServer`` (el concentrador).

* **Públicas**: exactamente 10 salas fijas («Sala Pública #1» … «#10»).
  Su estado (jugadores, nombres, «en curso») se difunde con
  ``ROOMS_STATE`` a los usuarios que están en el menú.  Al terminar la
  partida la sala vuelve sola a 0/4.
* **Privadas**: ``ROOM_CREATE {kind: "private"}`` crea una sala con un
  código único de 4 caracteres; se entra con ``ROOM_JOIN {code}``.
* **Con Bots**: ``ROOM_CREATE {kind: "bots"}`` crea una sala individual
  donde se añaden de 1 a 3 Bots.
Las salas privadas y de Bots se eliminan cuando no queda ningún humano.
Un usuario solo puede estar en una sala a la vez.
"""
from __future__ import annotations

import logging
import secrets
import threading

from server import auth
from server.protocol import make_msg
from server.room import GameRoom

log = logging.getLogger(__name__)
PUBLIC_ROOMS: int = 10
CODE_LEN: int = 4
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # sin 0/O ni 1/I


class RoomsMixin:
    """Salas del servidor (requiere ``sessions``, ``_lock`` y ``_send``)."""

    def _init_rooms(self) -> None:
        self.rooms: dict[str, GameRoom] = {}
        self._join_lock = threading.Lock()   # «una sala a la vez» por usuario
        self._room_seq = 0
        for i in range(1, PUBLIC_ROOMS + 1):
            self._new_room(f"public-{i}", "public", f"Sala Pública #{i}")

    def _new_room(self, room_id: str, kind: str, name: str,
                  code: str | None = None) -> GameRoom:
        room = GameRoom(room_id, kind, name, code, stats=self.stats,
                        llm=self.llm, port=self.port,
                        allow_bots=kind in ("bots", "private"), on_change=self._room_changed)
        with self._lock:
            self.rooms[room_id] = room
        return room

    def _all_rooms(self) -> list[GameRoom]:
        with self._lock:
            return list(self.rooms.values())

    # ── Listado de salas públicas ───────────────────────────────────

    def rooms_state(self) -> dict:
        return {"rooms": [r.summary() for r in self._all_rooms()
                          if r.kind == "public"]}

    def _room_changed(self, room: GameRoom) -> None:
        """Una sala cambió (entró/salió alguien, empezó o terminó)."""
        if room.kind != "public":
            if room._human_count() == 0:     # privada o de Bots vacía
                with self._lock:
                    self.rooms.pop(room.room_id, None)
            return
        msg = make_msg("ROOMS_STATE", self.rooms_state())
        with self._lock:   # solo a quienes están en el menú
            targets = [s for s in self.sessions
                       if s["username"] and s.get("room") is None]
        for s in targets:
            self._send(s, msg)

    # ── Entrar, crear y salir ───────────────────────────────────────

    def _room_fail(self, session: dict, reason: str, **extra) -> None:
        self._send(session, make_msg("ROOM_FAIL", {"reason": reason, **extra}))

    def _enter(self, session: dict, room: GameRoom) -> bool:
        with self._join_lock:
            user = session["username"]
            if session.get("room") is not None:
                self._room_fail(session, "Ya estás en una sala")
                return False
            if any(r.has_user(user) for r in self._all_rooms()):
                self._room_fail(session, "Tu usuario ya está en una sala "
                                         "(¿otra pestaña abierta?)")
                return False
            return room.join(session) is None

    def _on_room_join(self, session: dict, p: dict) -> None:
        """``ROOM_JOIN {room_id}`` (pública) o ``{code}`` (privada)."""
        code = "".join(str(p.get("code") or "").split()).upper()
        if code:
            room = next((r for r in self._all_rooms()
                         if r.kind == "private" and r.code == code), None)
            if room is None:
                return self._room_fail(session, "No existe una sala con el "
                                                f"código «{code[:8]}»")
        else:
            with self._lock:
                room = self.rooms.get(str(p.get("room_id") or ""))
            if room is None or room.kind != "public":
                return self._room_fail(session, "Esa sala no existe")
        self._enter(session, room)

    def _on_room_create(self, session: dict, p: dict) -> None:
        """``ROOM_CREATE {kind}``: sala privada (con código) o de Bots."""
        kind = str(p.get("kind") or "")
        if kind not in ("private", "bots"):
            return self._room_fail(session, "Tipo de sala inválido")
        if session.get("room") is not None:
            return self._room_fail(session, "Ya estás en una sala")
        with self._lock:
            self._room_seq += 1
            seq = self._room_seq
            used = {r.code for r in self.rooms.values()}
        code = None
        if kind == "private":
            while code is None or code in used:
                code = "".join(secrets.choice(_CODE_ALPHABET)
                               for _ in range(CODE_LEN))
        room = self._new_room(f"{kind}-{seq}", kind,
                              f"Sala Privada {code}" if code
                              else "Partida con Aliens", code)
        if not self._enter(session, room):
            with self._lock:
                self.rooms.pop(room.room_id, None)

    def _on_room_leave(self, session: dict) -> None:
        room = session.get("room")
        if room is not None:
            room.leave(session)
        self._send(session, make_msg("ROOM_LEFT", {}))
        self._send(session, make_msg("ROOMS_STATE", self.rooms_state()))

    # ── Bots: clientes TCP que entran con su ticket ─────────────────

    def _bot_login(self, session: dict, p: dict) -> None:
        ticket = str(p.get("bot_ticket") or "")
        room = next((r for r in self._all_rooms()
                     if r.bots.has_ticket(ticket)), None)
        if room is None or session["username"]:
            self._send(session, make_msg("AUTH_FAIL", {
                "reason": "Ticket de Alien inválido"}))
            return
        session["username"] = auth.clean_username(p.get("username"))
        if room.join(session, str(p.get("color", "")), ticket) is not None:
            session["username"] = None
