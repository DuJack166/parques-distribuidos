# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/stats_db.py – Persistencia de usuarios, contraseñas, sesiones y partidas.
"""
Estadísticas del juego de Parqués sobre ``db_backend.Database``:

* ``StatsDB("postgresql://…")`` → PostgreSQL (``DATABASE_URL``).
* ``StatsDB("data/parques_stats.db")`` o ``":memory:"`` → SQLite.

Funcionalidades: usuarios (nombres sin distinguir mayúsculas) con el hash
de su contraseña (columna histórica ``pin_hash``) y tokens de sesión, historial de partidas, top de ganadores y
la probabilidad de SPEC.md §5:
    P(ganar) = 0.4 * tasa_victorias_histórica
             + 0.6 * progreso_porcentual_4_fichas_en_tablero
(el modelo suavizado con Laplace vive en ``server/win_model.py``).
"""

from __future__ import annotations

from server.board_rules import progress_ratio
from server.db_backend import Database

_DEFAULT_DB_PATH: str = "parques_stats.db"
_TOKENS_PER_PLAYER: int = 4
_MAX_PROGRESS_PER_TOKEN: int = 68 + 7  # fórmula heredada sin color
# Partidas ganadas por un humano (el ganador no está marcado como Bot)
_HUMAN_WINNER: str = (
    "NOT EXISTS (SELECT 1 FROM match_players b WHERE b.match_id = m.match_id "
    "AND LOWER(b.username) = LOWER(m.winner) AND b.is_bot = 1)")


def _ts(value) -> str:
    """Fecha uniforme ``AAAA-MM-DD HH:MM:SS`` (SQLite da texto, PG datetime)."""
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return str(value or "")[:19]


class StatsDB:
    """Interfaz de persistencia para usuarios y partidas."""

    def __init__(self, db_path: str = _DEFAULT_DB_PATH) -> None:
        self._db = Database(db_path)

    @property
    def backend(self) -> str:
        return self._db.dialect

    def _q(self, sql: str, args: tuple = ()) -> list[dict]:
        return self._db.query(sql, args)

    # ── Usuarios y credenciales ─────────────────────────────────────

    def canonical_username(self, username: str) -> str | None:
        """Nombre tal como se registró (sin distinguir mayúsculas)."""
        rows = self._q("SELECT username FROM users "
                       "WHERE LOWER(username) = LOWER(?)", (username,))
        return rows[0]["username"] if rows else None

    def register_user(self, username: str, pin_hash: str | None = None) -> bool:
        """``True`` si se creó, ``False`` si ya existía."""
        if self.canonical_username(username) is not None:
            return False
        try:
            self._q("INSERT INTO users (username, pin_hash) VALUES (?, ?)",
                    (username, pin_hash))
            return True
        except Exception:  # carrera: otro hilo lo creó (clave única)
            return False

    def user_exists(self, username: str) -> bool:
        return self.canonical_username(username) is not None

    def all_usernames(self, limit: int = 500) -> list[str]:
        rows = self._q("SELECT username FROM users "
                       "ORDER BY LOWER(username) LIMIT ?", (limit,))
        return [r["username"] for r in rows]

    def get_pin_hash(self, username: str) -> str | None:
        rows = self._q("SELECT pin_hash FROM users "
                       "WHERE LOWER(username) = LOWER(?)", (username,))
        return rows[0]["pin_hash"] if rows else None

    def set_pin_hash(self, username: str, pin_hash: str) -> None:
        self._q("UPDATE users SET pin_hash = ? "
                "WHERE LOWER(username) = LOWER(?)", (pin_hash, username))

    def add_token(self, username: str, token_hash: str) -> None:
        self._q("INSERT INTO user_tokens (token_hash, username) VALUES (?, ?)",
                (token_hash, username))

    def token_owner(self, token_hash: str) -> str | None:
        rows = self._q("SELECT username FROM user_tokens "
                       "WHERE token_hash = ?", (token_hash,))
        return rows[0]["username"] if rows else None

    def revoke_token(self, token_hash: str) -> None:
        self._q("DELETE FROM user_tokens WHERE token_hash = ?", (token_hash,))

    # ── Partidas ────────────────────────────────────────────────────

    def save_match(self, winner: str, players: list[dict[str, str]]) -> int:
        """Persiste una partida y devuelve su ID (transacción atómica).

        *players*: ``[{username, color, is_bot?}]``.  Los Bots quedan
        marcados: figuran en el historial de los humanos, pero no en el
        ranking ni en las estadísticas por jugador."""
        with self._db.transaction():
            match_id = int(self._q(
                "INSERT INTO matches (winner) VALUES (?) RETURNING match_id",
                (winner,))[0]["match_id"])
            for p in players:
                self._q("INSERT INTO match_players "
                        "(match_id, username, color, is_bot) VALUES (?, ?, ?, ?)",
                        (match_id, p["username"], p["color"],
                         1 if p.get("is_bot") else 0))
        return match_id

    # ── Consultas ───────────────────────────────────────────────────

    def top_winners(self, limit: int = 10) -> list[dict]:
        """``[{username, wins, matches}]`` ordenado por victorias."""
        rows = self._q(
            "SELECT MIN(m.winner) AS username, COUNT(*) AS wins FROM matches m "
            f"WHERE {_HUMAN_WINNER} "
            "GROUP BY LOWER(m.winner) ORDER BY wins DESC, LOWER(MIN(m.winner)) "
            "LIMIT ?", (limit,))
        return [{"username": r["username"], "wins": int(r["wins"]),
                 "matches": self.player_stats(r["username"])["total_matches"]}
                for r in rows]

    def player_stats(self, username: str) -> dict:
        """``{username, total_matches, wins, win_rate}`` (tasa cruda)."""
        total = int(self._q("SELECT COUNT(*) AS c FROM match_players "
                            "WHERE LOWER(username) = LOWER(?) AND is_bot = 0",
                            (username,))[0]["c"])
        wins = int(self._q("SELECT COUNT(*) AS c FROM matches m "
                           f"WHERE LOWER(m.winner) = LOWER(?) AND {_HUMAN_WINNER}",
                           (username,))[0]["c"])
        return {"username": username, "total_matches": total, "wins": wins,
                "win_rate": wins / total if total > 0 else 0.0}

    def bot_stats(self, username: str) -> dict:
        """Historial real de un Bot (por su nombre, p. ej. «Bot Pacho»): partidas
        jugadas como Bot y victorias.  No entra al ranking de humanos; sirve
        para su probabilidad en vivo (antes los Bots partían de un 50 % inventado)."""
        total = int(self._q("SELECT COUNT(*) AS c FROM match_players "
                            "WHERE LOWER(username) = LOWER(?) AND is_bot = 1",
                            (username,))[0]["c"])
        wins = int(self._q(
            "SELECT COUNT(*) AS c FROM matches m WHERE LOWER(m.winner) = LOWER(?) AND EXISTS "
            "(SELECT 1 FROM match_players b WHERE b.match_id = m.match_id "
            "AND LOWER(b.username) = LOWER(m.winner) AND b.is_bot = 1)", (username,))[0]["c"])
        return {"username": username, "total_matches": total, "wins": wins,
                "win_rate": wins / total if total > 0 else 0.0}

    def match_history(self, username: str, limit: int = 10) -> list[dict]:
        """Partidas recientes: ``{match_id, winner, played_at, color,
        won, participants}`` (la más reciente primero)."""
        rows = self._q(
            "SELECT m.match_id, m.winner, m.played_at, mp.color "
            "FROM matches m JOIN match_players mp ON m.match_id = mp.match_id "
            "WHERE LOWER(mp.username) = LOWER(?) AND mp.is_bot = 0 "
            "ORDER BY m.played_at DESC, m.match_id DESC LIMIT ?",
            (username, limit))
        out = []
        for r in rows:
            names = self._q("SELECT username, is_bot FROM match_players "
                            "WHERE match_id = ? ORDER BY LOWER(username)",
                            (r["match_id"],))
            out.append({"match_id": r["match_id"], "winner": r["winner"],
                        "played_at": _ts(r["played_at"]), "color": r["color"],
                        "won": str(r["winner"]).casefold() == username.casefold(),
                        "participants": ", ".join(
                            ("🤖 " if n["is_bot"] else "") + n["username"]
                            for n in names)})
        return out

    # ── Probabilidad de ganar en vivo (SPEC.md §5) ──────────────────

    def win_probability(self, username: str, token_positions: list[int],
                        color: str | None = None) -> float:
        """``P(ganar) = 0.4 * tasa_victorias + 0.6 * progreso``."""
        win_rate: float = self.player_stats(username)["win_rate"]
        progress = self._compute_progress(token_positions, color)
        return 0.4 * win_rate + 0.6 * progress

    @staticmethod
    def _compute_progress(token_positions: list[int],
                          color: str | None = None) -> float:
        """Progreso promedio de las 4 fichas (0.0 → 1.0).

        Con *color* se usa el recorrido real desde la Salida propia
        (``board_rules.progress_ratio``); sin color, la fórmula heredada
        (cárcel 0, meta 1, perimetral ``p / 75``, pasillo ``(68+k)/75``).
        """
        if color is not None:
            return sum(progress_ratio(color, p) for p in token_positions) \
                / _TOKENS_PER_PLAYER

        def legacy(pos: int) -> float:
            if pos == -1:
                return 0.0
            if pos == 100:
                return 1.0
            if pos >= 200:
                return min((68 + pos % 100) / _MAX_PROGRESS_PER_TOKEN, 1.0)
            return pos / _MAX_PROGRESS_PER_TOKEN

        return sum(legacy(p) for p in token_positions) / _TOKENS_PER_PLAYER

    def close(self) -> None:
        self._db.close()
