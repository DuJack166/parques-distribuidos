# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/stats_flow.py – Consultas de estadísticas (``STATS_QUERY``).
"""Mixin compartido por el concentrador (``ParquesServer``) y por cada
sala (``GameRoom``).  Las consultas solo leen la base de datos; la sala
añade el progreso en vivo de su partida (``_live_players`` /
``_live_progress``), que fuera de una sala no existe."""
from __future__ import annotations

from contextlib import nullcontext

from server import win_model
from server.protocol import make_msg


class StatsMixin:
    """Ranking, historial y probabilidad de victoria (requiere ``stats``)."""

    def _live_players(self) -> list[dict]:
        """Jugadores de la partida en curso (vacío fuera de una sala)."""
        return []

    def _live_progress(self, username: str) -> float | None:
        """Progreso 0..1 de *username* en la partida en curso, o ``None``."""
        return None

    def _live_rows(self) -> list[dict]:
        """P(ganar) en vivo de los jugadores de la partida (suman 100 %)."""
        rows = [{"color": pl["color"], **win_model.describe(
            self.stats.player_stats(pl["username"]),
            self._live_progress(pl["username"]) or 0.0)}
            for pl in self._live_players()]
        return win_model.normalize(rows) if rows else []

    def _on_stats(self, session: dict, p: dict) -> None:
        q = str(p.get("query_type", ""))
        raw = str(p.get("username") or session["username"] or "").strip()
        user = self.stats.canonical_username(raw) or raw
        guard = getattr(self, "_state_lock", None) or nullcontext()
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
            with guard:   # jugando ahora: su parte de la sala; si no, solo Laplace
                rows = self._live_rows() if self._live_progress(user) is not None else []
            key = user.casefold()
            d = next((r for r in rows if r["username"].casefold() == key), None) \
                or win_model.describe(self.stats.player_stats(user), None)
        elif q in ("win_probability", "live_probabilities"):
            with guard:
                rows = self._live_rows()
            mine = next((r for r in rows if r["username"] == user), None)
            d = {"results": rows,
                 "probability": mine["probability"] if mine else 0.0}
        self._send(session, make_msg("STATS_RESPONSE", {"query_type": q, **d}))
