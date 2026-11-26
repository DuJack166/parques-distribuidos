# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/stats_flow.py – Consultas de estadísticas (``STATS_QUERY``).
"""Mixin compartido por el concentrador (``ParquesServer``) y por cada
sala (``GameRoom``).  Las consultas solo leen la base de datos; la sala
añade la foto de su partida en curso (``_live_snapshot``), que fuera de una
sala no existe.  P(ganar) en vivo = 0.4 · historial + 0.6 · tablero
simulado (``win_model.blend`` y ``win_sim``); los Bots usan su historial real."""
from __future__ import annotations

from server import win_model, win_sim
from server.protocol import make_msg


class StatsMixin:
    """Ranking, historial y probabilidad de victoria (requiere ``stats``)."""

    def _live_snapshot(self) -> dict | None:
        """Partida en curso (``None`` fuera de una sala)."""
        return None

    def _live_rows(self) -> list[dict]:
        """P(ganar) en vivo de los jugadores de la partida (suman 100 %)."""
        snap = self._live_snapshot()
        if not snap:
            return []
        rows = []
        for pl in snap["players"]:
            name, color = pl["username"], pl["color"]
            hist = self.stats.bot_stats(name) if pl.get("bot") else self.stats.player_stats(name)
            row = win_model.describe(hist, self.stats._compute_progress(snap["positions"][color], color))
            rows.append({"color": color, "bot": pl.get("bot"), **row})
        board, games = win_sim.board_shares(snap["positions"], snap["order"], snap["current"])
        return win_model.blend(rows, board, games)

    def _on_stats(self, session: dict, p: dict) -> None:
        q = str(p.get("query_type", ""))
        raw = str(p.get("username") or session["username"] or "").strip()
        if q == "player_probability":   # privada: solo la propia (no se buscan otros jugadores)
            raw = str(session["username"] or "").strip()
        user = self.stats.canonical_username(raw) or raw
        d: dict = {}
        if q == "top_winners":
            d = {"results": self.stats.top_winners()}
        elif q == "registered_users":
            d = {"results": self.stats.all_usernames()}
        elif q in ("player_stats", "match_history", "player_probability") \
                and not self.stats.user_exists(user):
            d = {"username": raw, "error": "Usuario no registrado"
                 if raw else "Inicia sesión para ver tus estadísticas"}
        elif q == "player_stats":
            d = self.stats.player_stats(user)
        elif q == "match_history":
            d = {"username": user, "history": self.stats.match_history(user)}
        elif q == "player_probability":
            # Jugando ahora: historial + partida en vivo (0.4 · historial + 0.6 · tablero);
            # fuera de una partida, solo su historial (Laplace).
            rows = self._live_rows()
            key = user.casefold()
            d = next((r for r in rows if r["username"].casefold() == key), None) \
                or win_model.describe(self.stats.player_stats(user), None)
        elif q in ("win_probability", "live_probabilities"):
            # En vivo: solo el tablero (partidas simuladas desde la posición actual)
            rows = [win_model.board_only(r) for r in self._live_rows()]
            mine = next((r for r in rows if r["username"] == user), None)
            d = {"results": rows,
                 "probability": mine["probability"] if mine else 0.0}
        self._send(session, make_msg("STATS_RESPONSE", {"query_type": q, **d}))
