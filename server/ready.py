# Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
# server/ready.py – «Listo para jugar» y cuenta regresiva de las salas públicas.
"""Mixin de ``GameRoom`` (solo salas ``public``, en la pre-sala).

En una sala pública nadie inicia la partida por los demás:

* ``READY_SET {ready}``: cada humano marca o quita «Listo para jugar».
  Los Bots (añadidos por votación) cuentan siempre como listos.
* Cuando hay 2 o más jugadores y **todos** los humanos están listos,
  empieza una cuenta regresiva de ``COUNTDOWN_S`` segundos y la partida
  inicia sola.  Si alguien quita su «Listo», entra o sale, se cancela.
* Mientras haya al menos un humano listo, cada humano que no lo esté
  tiene ``READY_GRACE_S`` segundos para darle «Listo»; si no, el
  servidor lo saca de la sala (``ROOM_LEFT {kicked: true}``).
* ``LOBBY_STATE.ready`` lleva quién está listo, el tiempo que le queda a
  cada uno y la cuenta regresiva.
"""
from __future__ import annotations

import logging
import threading
import time

from server.protocol import make_msg

log = logging.getLogger(__name__)
READY_GRACE_S: float = 60.0
COUNTDOWN_S: float = 5.0
KICK_REASON = "Te sacamos de la sala: no le diste «Listo para jugar» a tiempo."


class ReadyMixin:
    """Botón «Listo para jugar» de la pre-sala pública."""

    def _init_ready(self) -> None:
        self._ready: set[str] = set()
        self._ready_deadline: dict[str, tuple[float, threading.Timer]] = {}
        self._countdown: tuple[float, threading.Timer] | None = None
        self._ready_seq = 0

    @property
    def _needs_ready(self) -> bool:
        return self.kind == "public"

    def _ready_payload(self) -> dict | None:
        if not self._needs_ready:
            return None
        now = time.monotonic()
        return {"players": sorted(self._ready),
                "deadlines": {u: max(0, round(t - now))
                              for u, (t, _) in self._ready_deadline.items()},
                "countdown": None if self._countdown is None
                else max(0.0, round(self._countdown[0] - now, 1)),
                "grace": READY_GRACE_S, "seconds": COUNTDOWN_S}

    def _on_ready(self, session: dict, p: dict) -> None:
        if session.get("bot"):
            return
        with self._state_lock:
            error = None if self._needs_ready else \
                "«Listo para jugar» es solo para las salas públicas"
            if not error and self.game_started:
                error = "La partida ya inició"
            if error:
                self._send(session, make_msg("ERROR", {"reason": error}))
                return
            user = session["username"]
            if p.get("ready", True):
                self._ready.add(user)
            else:
                self._ready.discard(user)
        self._ready_check()

    def _timer(self, seconds: float, fn, *args) -> threading.Timer:
        t = threading.Timer(seconds, fn, args)
        t.daemon = True
        t.start()
        return t

    def _ready_check(self, broadcast: bool = True) -> None:
        """Recalcula cuenta regresiva y plazos tras cualquier cambio."""
        if not self._needs_ready:
            return
        with self._state_lock:
            if self.game_started:
                return
            humans = self._humans()
            self._ready &= humans
            all_ready = bool(humans) and humans <= self._ready \
                and self.turns.player_count() >= 2 and not self.bots.pending()
            if all_ready and self._countdown is None:
                self._ready_seq += 1
                self._countdown = (time.monotonic() + COUNTDOWN_S, self._timer(
                    COUNTDOWN_S, self._ready_go, self._ready_seq))
            elif not all_ready and self._countdown is not None:
                self._countdown[1].cancel()
                self._countdown = None
            waiting = humans - self._ready if self._ready else set()
            for user in list(self._ready_deadline):
                if user not in waiting:
                    self._ready_deadline.pop(user)[1].cancel()
            for user in waiting - set(self._ready_deadline):
                self._ready_seq += 1
                self._ready_deadline[user] = (
                    time.monotonic() + READY_GRACE_S,
                    self._timer(READY_GRACE_S, self._ready_kick, user, self._ready_seq))
        if broadcast:
            self._bcast_lobby()

    def _ready_reset(self) -> None:
        """(Con ``_state_lock``) al iniciar la partida: sin plazos ni cuenta."""
        for _, t in self._ready_deadline.values():
            t.cancel()
        if self._countdown is not None:
            self._countdown[1].cancel()
        self._ready.clear()
        self._ready_deadline.clear()
        self._countdown = None

    def _ready_go(self, seq: int) -> None:
        """Fin de la cuenta regresiva: inicia la partida si sigue todo listo."""
        with self._state_lock:
            if self._countdown is None or seq != self._ready_seq \
                    or self.game_started:
                return
            self._countdown = None
        self._start_game(None)

    def _ready_kick(self, user: str, seq: int) -> None:
        """Se acabó el minuto: el jugador que no dio «Listo» sale de la sala."""
        with self._state_lock:
            entry = self._ready_deadline.get(user)
            if self.game_started or entry is None or entry[1].args[1] != seq:
                return
            self._ready_deadline.pop(user)
            session = self._session_of(user)
        if session is None:
            return
        log.info("%s: %s sale por no dar «Listo» a tiempo", self.name, user)
        self.leave(session)
        self._send(session, make_msg("ROOM_LEFT", {"kicked": True,
                                                   "reason": KICK_REASON}))
