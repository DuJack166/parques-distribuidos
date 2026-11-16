# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/game_setup.py – Inicio de partida (Berkeley + dado inicial), fin y estadísticas.
"""Mixin de ``ParquesServer`` con el ciclo de vida de la partida:

* ``GAME_START`` validado (2-4 jugadores) y bloqueo del lobby.
* Sincronización de relojes con el Algoritmo de Berkeley usando un
  reloj maestro externo (NTP / HTTP, ver ``sync_berkeley``).
* Arranque de la fase interactiva de dado inicial (``initial_roll``).
* Fin de partida: ``GAME_OVER``, ``save_match`` y reapertura del lobby.
"""
from __future__ import annotations

import logging
import random
import threading
import time

from server import win_model
from server.board_engine import BoardEngine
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
        with self._state_lock:
            if self.game_started or session.get("bot"):
                self._send(session, make_msg("ERROR", {
                    "reason": "La partida ya inició"}))
                return
            if self.bots.pending():
                self._send(session, make_msg("ERROR", {
                    "reason": "Espera un momento: un Bot se está conectando"}))
                return
            try:
                self.turns.start_game()
            except ValueError:
                self._send(session, make_msg("ERROR", {
                    "reason": "Se requieren mínimo 2 jugadores para iniciar"}))
                return
            self.game_started, self.phase = True, "SYNC"
            # Participantes fijados al iniciar: quien abandone también
            # queda registrado en el historial (cuenta como derrota).
            self._match_players = [
                {"username": pl["username"], "color": pl["color"],
                 "is_bot": bool(pl["bot"])} for pl in self._players()]
            self.llm.new_game()
        self._bcast(make_msg("GAME_STARTED", {
            "players": self._players(), "ai": self.llm.status()}))
        self._bcast_lobby()  # las pestañas sin registrar ven «sala bloqueada»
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
            # Límite de tiempo (turn_timer): también en el dado inicial
            payload["turn_seconds"] = int(self.turn_timeout)
            self._arm_turn_timer(color)
        self._bcast(make_msg("TURN_START", payload))

    # ── Fin de partida ──────────────────────────────────────────────

    def _finish_game(self, winner: str | None, reason: str = "meta") -> None:
        with self._state_lock:
            players = self.turns.get_players()
            color = next((p["color"] for p in players
                          if p["username"] == winner), None)
            participants = getattr(self, "_match_players", None) or players
            if winner:
                try:
                    self.stats.save_match(winner, participants)
                except Exception:
                    log.exception("No se pudo guardar la partida")
            log.info("Fin de partida: ganador=%s (%s)", winner, reason)
            self._bcast_all(make_msg("GAME_OVER", {
                "winner": winner, "color": color, "reason": reason,
                "positions": self.engine.get_all_positions(),
                "bot_lines": self.bots.final_lines(winner)}))
            self._reset_game()

    def _reset_game(self) -> None:
        """Reabre el lobby: todos deben volver a registrarse."""
        self.engine = BoardEngine()
        self.turns.reset()
        self.remaining_dice.clear()
        self._pending_dice.clear()
        self.pending_crown.clear()
        self.game_started = self.playing = False
        self.phase, self._initial, self._match_players = "LOBBY", {}, []
        self._invalidate_recommendation()
        self._cancel_turn_timer()
        with self._lock:
            for s in self.clients.values():
                s["username"] = s["color"] = None
            self.clients.clear()
        self.bots.clear()   # los Bots cierran su socket al terminar
        self._bcast_lobby()

    # ── Estadísticas (permitidas sin registro: solo lectura) ────────

    def _live_progress(self, username: str) -> float | None:
        """Progreso 0..1 si *username* está en la partida en curso."""
        if not self.playing:
            return None
        pl = next((x for x in self.turns.get_players()
                   if x["username"].casefold() == username.casefold()), None)
        if pl is None:
            return None
        return self.stats._compute_progress(
            self.engine.get_positions(pl["color"]), pl["color"])

    def _on_stats(self, session: dict, p: dict) -> None:
        q = str(p.get("query_type", ""))
        raw = str(p.get("username") or session["username"] or "").strip()
        user = self.stats.canonical_username(raw) or raw
        d: dict = {}
        if q == "top_winners":
            d = {"results": self.stats.top_winners()}
        elif q == "registered_users":
            d = {"results": self.stats.all_usernames()}
        elif q in ("player_stats", "match_history", "player_probability") \
                and not self.stats.user_exists(user):
            d = {"username": raw, "error": "Usuario no registrado"
                 if raw else "Escribe un nombre de usuario"}
        elif q == "player_stats":
            d = self.stats.player_stats(user)
        elif q == "match_history":
            d = {"username": user, "history": self.stats.match_history(user)}
        elif q == "player_probability":
            with self._state_lock:
                d = win_model.describe(self.stats.player_stats(user),
                                       self._live_progress(user))
        elif q in ("win_probability", "live_probabilities"):
            with self._state_lock:
                rows = [{"color": pl["color"], **win_model.describe(
                    self.stats.player_stats(pl["username"]),
                    self._live_progress(pl["username"]) or 0.0)}
                    for pl in self.turns.get_players()]
            mine = next((r for r in rows if r["username"] == user), None)
            d = {"results": rows,
                 "probability": mine["probability"] if mine else 0.0}
        self._send(session, make_msg("STATS_RESPONSE", {"query_type": q, **d}))
