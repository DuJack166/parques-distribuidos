# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/bot_vote.py – Votación para añadir un Bot en una sala pública.
"""Mixin de ``GameRoom`` (solo salas ``public``, en la pre-sala).

* ``BOT_VOTE_START {difficulty}``: un jugador propone añadir **un** Bot;
  su voto cuenta como «sí».  Solo hay una votación a la vez.
* ``BOT_VOTE_CAST {id, yes}``: los demás humanos votan Sí / No.
* Se aprueba con **mayoría** de los humanos presentes en ese momento
  (más de la mitad: 1 de 1, 2 de 2, 2 de 3, 3 de 4); entonces entra un
  Bot en el primer color libre.  Se rechaza en cuanto la mayoría ya no
  es alcanzable y caduca a los ``VOTE_SECONDS``.  Si alguien entra o sale
  se recalcula; al iniciar la partida o vaciarse la sala se cancela.
* ``BOT_VOTE`` difunde el estado (también va en ``LOBBY_STATE.vote``).
"""
from __future__ import annotations

import threading
import time

from server.ai.policies import DIFFICULTIES
from server.bots.bot_manager import MAX_BOTS
from server.protocol import make_msg

VOTE_SECONDS: float = 30.0


class BotVoteMixin:
    """Votación de Bots de la pre-sala pública."""

    def _init_vote(self) -> None:
        self._vote: dict | None = None
        self._vote_seq = 0
        self._vote_thread: threading.Thread | None = None

    def _humans(self) -> set[str]:
        with self._lock:
            return {u for u, s in self.clients.items() if not s.get("bot")}

    def _vote_payload(self, status: str = "open", reason: str = "") -> dict | None:
        v = self._vote
        if v is None:
            return None
        voters = len(self._humans())
        return {"id": v["id"], "status": status, "proposer": v["proposer"],
                "difficulty": v["difficulty"], "yes": sorted(v["yes"]),
                "no": sorted(v["no"]), "needed": voters // 2 + 1,
                "voters": voters, "reason": reason,
                "seconds_left": max(0, round(v["deadline"] - time.monotonic()))}

    def _vote_error(self, session: dict, reason: str) -> None:
        self._send(session, make_msg("ERROR", {"reason": reason}))

    def _on_vote_start(self, session: dict, p: dict) -> None:
        if session.get("bot"):
            return
        difficulty = str(p.get("difficulty", "normal"))
        with self._state_lock:
            if self.kind != "public":
                error = "La votación de Aliens es solo para las salas públicas"
            elif self.game_started:
                error = "La partida ya inició"
            elif difficulty not in DIFFICULTIES:
                error = "Dificultad inválida (normal o hard)"
            elif self._vote is not None:
                error = "Ya hay una votación en curso"
            elif self._free_color() is None or self.bots.pending() \
                    or self.bots.count() >= MAX_BOTS:
                error = "No hay puesto libre para otro Alien"
            else:
                error = None
                self._vote_seq += 1
                vid = self._vote_seq
                timer = threading.Timer(VOTE_SECONDS, self._vote_expire, (vid,))
                timer.daemon = True
                self._vote = {"id": vid, "proposer": session["username"],
                              "difficulty": difficulty, "timer": timer,
                              "yes": {session["username"]}, "no": set(),
                              "deadline": time.monotonic() + VOTE_SECONDS}
                timer.start()
        if error:
            return self._vote_error(session, error)
        self._vote_check()

    def _on_vote_cast(self, session: dict, p: dict) -> None:
        if session.get("bot"):
            return
        user = session["username"]
        with self._state_lock:
            v = self._vote
            if v is None or str(p.get("id")) != str(v["id"]):
                return self._vote_error(session, "Esa votación ya terminó")
            yes = bool(p.get("yes"))
            (v["yes"] if yes else v["no"]).add(user)
            (v["no"] if yes else v["yes"]).discard(user)
        self._vote_check()

    def _vote_check(self) -> None:
        """Recalcula la mayoría con los humanos presentes y cierra la
        votación si ya está decidida (añade el Bot si se aprobó)."""
        with self._state_lock:
            v = self._vote
            if v is None:
                return
            humans = self._humans()
            v["yes"] &= humans
            v["no"] &= humans
            needed = len(humans) // 2 + 1
            if not humans:
                return self._vote_close("cancelled", "La sala quedó vacía")
            if len(v["yes"]) >= needed:
                difficulty = v["difficulty"]
                self._vote_close("approved")
            elif len(humans) - len(v["no"]) < needed:
                return self._vote_close("rejected")
            else:
                return self._bcast(make_msg("BOT_VOTE", self._vote_payload()))
            color = self._free_color()
        # Aprobada: el Bot se conecta en otro hilo, sin candados tomados
        # (su AUTH_LOGIN entra a la sala por otra conexión).
        self._vote_thread = threading.Thread(
            target=self._vote_add_bot, args=(color, difficulty), daemon=True,
            name=f"vote-bot-{self.room_id}")
        self._vote_thread.start()

    def _vote_add_bot(self, color: str | None, difficulty: str) -> None:
        error = self.bots.add(color, difficulty) if color else \
            "No hay puesto libre para otro Alien"
        if error:
            self._bcast(make_msg("ERROR", {"reason": f"No se pudo añadir el Alien: {error}"}))

    def _vote_close(self, status: str, reason: str = "") -> None:
        """(Con ``_state_lock``) difunde el resultado y cierra la votación."""
        payload = self._vote_payload(status, reason)
        self._vote["timer"].cancel()
        self._vote = None
        self._bcast(make_msg("BOT_VOTE", payload))

    def _vote_cancel(self, reason: str) -> None:
        with self._state_lock:
            if self._vote is not None:
                self._vote_close("cancelled", reason)

    def _vote_expire(self, vid: int) -> None:
        with self._state_lock:
            if self._vote is not None and self._vote["id"] == vid:
                self._vote_close("expired", "Se acabó el tiempo para votar")
