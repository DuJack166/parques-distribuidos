# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/game_setup.py – Inicio de partida (Berkeley + dado inicial), fin y estadísticas.
"""Mixin de ``ParquesServer`` con el ciclo de vida de la partida:

* ``GAME_START`` validado (2-4 jugadores) y bloqueo del lobby.  En las
  salas públicas no se acepta: la partida inicia sola cuando todos dan
  «Listo para jugar» (``ready``).
* Sincronización de relojes con el Algoritmo de Berkeley usando un
  reloj maestro externo (NTP / HTTP, ver ``sync_berkeley``).
* Arranque de la fase interactiva de dado inicial (``initial_roll``).
* Fin de partida: ``GAME_OVER``, ``save_match`` y sala vacía de nuevo.
"""
from __future__ import annotations

import logging
import random
import threading
import time

from server.board_engine import BoardEngine
from server.board_rules import single_die_turn
from server.initial_roll import PHASE_INITIAL
from server.protocol import make_msg
from server.sync_berkeley import (FALLBACK_SOURCE, calculate_offsets,
                                  get_master_time)

log = logging.getLogger(__name__)
_SYNC_TIMEOUT = 5.0


class GameSetupMixin:
    """Arranque, sincronización, cierre y consultas de la partida."""

    # ── GAME_START ──────────────────────────────────────────────────

    def _on_game_start(self, session: dict) -> None:
        if self._needs_ready and not session.get("bot"):
            self._send(session, make_msg("ERROR", {"reason":
                "En las salas públicas la partida inicia cuando todos dan «Listo para jugar»"}))
            return
        self._start_game(session)

    def _start_game(self, session: dict | None) -> None:
        """Inicia la partida (*session* = quien la pidió, o ``None`` si la
        inició la cuenta regresiva de una sala pública)."""
        def error(reason: str) -> None:
            msg = make_msg("ERROR", {"reason": reason})
            self._send(session, msg) if session else self._bcast(msg)

        with self._state_lock:
            if self.game_started or (session and session.get("bot")):
                return error("La partida ya inició")
            if self.bots.pending():
                return error("Espera un momento: un Alien se está conectando")
            try:
                self.turns.start_game()
            except ValueError:
                return error("Se requieren mínimo 2 jugadores para iniciar")
            self.game_started, self.phase = True, "SYNC"
            self._ready_reset()
            self._vote_cancel("La partida inició")
            # Participantes fijados al iniciar: quien abandone también
            # queda registrado en el historial (cuenta como derrota).
            self._match_players = [
                {"username": pl["username"], "color": pl["color"],
                 "is_bot": bool(pl["bot"])} for pl in self._players()]
            self.llm.new_game()
        self._bcast(make_msg("GAME_STARTED", {
            "players": self._players(), "ai": self.llm.status()}))
        self._bcast_lobby()  # el listado de salas la muestra «En curso»
        threading.Thread(target=self._startup_seq, daemon=True,
                         name="startup").start()

    def _startup_seq(self) -> None:
        """Berkeley y luego la fase interactiva de dado inicial (sin
        lanzamientos automáticos: cada jugador pulsa «Lanzar dados»)."""
        try:
            self._berkeley_sync()
        except Exception:
            log.exception("Fallo en la sincronización de Berkeley")
        self._begin_initial_roll()

    # ── Berkeley ────────────────────────────────────────────────────

    def _on_sync_response(self, session: dict, p: dict) -> None:
        try:
            local = float(p.get("local_time", 0.0))
        except (TypeError, ValueError):
            return
        self._sync_responses[session["username"]] = (local, time.time())
        with self._lock:
            done = len(self._sync_responses) >= len(self.clients)
        if done:
            self._sync_event.set()

    def _berkeley_sync(self) -> None:
        """Berkeley: el maestro consulta los relojes, promedia y envía
        a cada nodo el ajuste que debe aplicar."""
        self._sync_responses.clear()
        self._sync_event.clear()
        master: dict = {}

        def fetch() -> None:
            t, src = get_master_time()
            master.update(time=t, source=src, at=time.time())

        fetcher = threading.Thread(target=fetch, daemon=True)
        fetcher.start()  # en paralelo con el sondeo a los clientes
        sent_at = time.time()
        self._bcast(make_msg("SYNC_REQUEST", {"server_time": sent_at}))
        self._sync_event.wait(timeout=_SYNC_TIMEOUT)
        fetcher.join(timeout=_SYNC_TIMEOUT)

        ref_at = master.get("at", time.time())
        master_time = master.get("time", ref_at)
        source = master.get("source", FALLBACK_SOURCE)
        # Normalizar cada lectura al instante de referencia (compensa RTT/2)
        readings = {}
        for user, (local, recv) in list(self._sync_responses.items()):
            rtt = max(0.0, recv - sent_at)
            readings[user] = local + rtt / 2 - (recv - ref_at)
        offsets = calculate_offsets(master_time, readings)
        self.sync_info = {"source": source, "master_time": master_time,
                          "server_offset": offsets["server"]}
        with self._lock:
            targets = list(self.clients.items())
        for user, sess in targets:
            self._send(sess, make_msg("SYNC_RESULT", {
                "offset": float(offsets.get(user, 0.0)), **self.sync_info}))
        log.info("Berkeley (%s): %s", source, offsets)

    # ── Dados y anuncio de turno ────────────────────────────────────

    def _roll_dice(self) -> tuple[int, int]:
        return random.randint(1, 6), random.randint(1, 6)

    def _bcast_turn_start(self) -> None:
        with self._state_lock:
            initial = self.phase == PHASE_INITIAL
            if not (self.playing or initial) or self.turns.player_count() == 0:
                return
            color = self.turns.current_turn_color()
            user = next((p["username"] for p in self.turns.get_players()
                         if p["color"] == color), "")
            payload = {"color": color, "username": user,
                       "phase": "initial" if initial else "game",
                       "jail_attempts_left":
                           self.engine.get_jail_attempts_left(color)}
            if initial:
                payload.update(self.initial_info())
            else:   # SPEC §3: última ficha a ≤ 6 de la Meta → un solo dado
                payload["single_die"] = single_die_turn(color, self.engine.get_positions(color))
            # Límite de tiempo (turn_timer): también en el dado inicial
            payload["turn_seconds"] = int(self.turn_timeout)
            self._arm_turn_timer(color)
        self._bcast(make_msg("TURN_START", payload))

    # ── Fin de partida ──────────────────────────────────────────────

    def _finish_game(self, winner: str | None, reason: str = "meta",
                     record_as: str | None = None) -> None:
        """*record_as*: ganador que se guarda en el historial cuando la
        partida termina sin ganador visible (todos los humanos se fueron y
        quedan Bots): así el abandono cuenta como derrota."""
        with self._state_lock:
            players = self.turns.get_players()
            color = next((p["color"] for p in players
                          if p["username"] == winner), None)
            participants = getattr(self, "_match_players", None) or players
            if winner or record_as:
                try:
                    self.stats.save_match(winner or record_as, participants)
                except Exception:
                    log.exception("No se pudo guardar la partida")
            log.info("Fin de partida: ganador=%s (%s)", winner, reason)
            self._bcast_all(make_msg("GAME_OVER", {
                "winner": winner, "color": color, "reason": reason,
                "positions": self.engine.get_all_positions(),
                "bot_lines": self.bots.final_lines(winner)}))
            self._reset_game()

    def _reset_game(self) -> None:
        """Deja la sala vacía y abierta para una partida nueva."""
        self.engine = BoardEngine()
        self.turns.reset()
        self.remaining_dice.clear()
        self._pending_dice.clear()
        self.pending_crown.clear()
        self.game_started = self.playing = False
        self.phase, self._initial, self._match_players = "LOBBY", {}, []
        self._invalidate_recommendation()
        self._cancel_turn_timer()
        with self._lock:   # los jugadores vuelven al menú: sala en 0/4
            for s in self.clients.values():
                s["color"] = s["room"] = None
            self.clients.clear()
            self.voice.clear()
            self.away.clear()
        self.bots.clear()   # los Bots cierran su socket al terminar
        self._bcast_lobby()

    # ── Estadísticas en vivo (ver server/stats_flow.py) ─────────────

    def _live_snapshot(self) -> dict | None:
        """Foto de la partida en curso para P(ganar): jugadores (con ``bot``),
        posiciones, orden y a quién le toca.  La simulación corre fuera del
        candado (``stats_flow``), así consultar no frena la partida."""
        with self._state_lock:
            if not (self.playing or self.phase == PHASE_INITIAL) or not self.turns.player_count():
                return None
            players, pos = self._players(), self.engine.get_all_positions()
            order = [p["color"] for p in players]
            return {"players": players, "order": order,
                    "positions": {c: list(pos.get(c, [-1] * 4)) for c in order},
                    "current": self.turns.current_turn_color() if self.playing else order[0]}
