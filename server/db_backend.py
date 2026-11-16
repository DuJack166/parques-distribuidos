# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/db_backend.py – Conexión a la base de estadísticas: PostgreSQL o SQLite.
"""
Capa mínima de acceso a datos para ``StatsDB``.

* Si el destino es una URL ``postgres://`` / ``postgresql://`` (variable
  ``DATABASE_URL``: Neon, Supabase, Render Postgres…) se usa PostgreSQL
  con ``psycopg`` 3; los datos sobreviven a reinicios y despliegues.
* En cualquier otro caso se usa SQLite (archivo o ``:memory:``).

Las consultas se escriben con marcadores ``?`` y SQL portable
(``LOWER()``, ``RETURNING``); aquí se adaptan al dialecto.  Una sola
conexión compartida, protegida con ``threading.RLock`` (el servidor
atiende un hilo por cliente).  Si PostgreSQL cierra la conexión por
inactividad, se reconecta y se reintenta la consulta una vez.
"""
from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager

_SQLITE_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS users (
        username TEXT PRIMARY KEY COLLATE NOCASE,
        pin_hash TEXT,
        created  TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""",
    """CREATE TABLE IF NOT EXISTS matches (
        match_id  INTEGER PRIMARY KEY AUTOINCREMENT,
        winner    TEXT NOT NULL,
        played_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""",
    """CREATE TABLE IF NOT EXISTS match_players (
        match_id INTEGER NOT NULL, username TEXT NOT NULL,
        color TEXT NOT NULL, is_bot INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (match_id, username))""",
    """CREATE TABLE IF NOT EXISTS user_tokens (
        token_hash TEXT PRIMARY KEY, username TEXT NOT NULL,
        created TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""",
)

_PG_NOW = "(now() AT TIME ZONE 'utc')"
_PG_SCHEMA = (
    f"""CREATE TABLE IF NOT EXISTS users (
        username TEXT PRIMARY KEY, pin_hash TEXT,
        created  TIMESTAMP DEFAULT {_PG_NOW})""",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS pin_hash TEXT",
    "CREATE UNIQUE INDEX IF NOT EXISTS users_lower_idx ON users (LOWER(username))",
    f"""CREATE TABLE IF NOT EXISTS matches (
        match_id  SERIAL PRIMARY KEY, winner TEXT NOT NULL,
        played_at TIMESTAMP DEFAULT {_PG_NOW})""",
    """CREATE TABLE IF NOT EXISTS match_players (
        match_id INTEGER NOT NULL, username TEXT NOT NULL,
        color TEXT NOT NULL, is_bot INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (match_id, username))""",
    "ALTER TABLE match_players ADD COLUMN IF NOT EXISTS "
    "is_bot INTEGER NOT NULL DEFAULT 0",
    f"""CREATE TABLE IF NOT EXISTS user_tokens (
        token_hash TEXT PRIMARY KEY, username TEXT NOT NULL,
        created TIMESTAMP DEFAULT {_PG_NOW})""",
)


def is_postgres_url(target: str) -> bool:
    return target.startswith(("postgres://", "postgresql://"))


class Database:
    """Conexión única (SQLite o PostgreSQL) con API de diccionarios."""

    def __init__(self, target: str) -> None:
        self.target = target
        self.dialect = "postgres" if is_postgres_url(target) else "sqlite"
        self._lock = threading.RLock()
        self._in_tx = False
        self._conn = None
        self._connect()
        self._create_schema()

    # ── Conexión ────────────────────────────────────────────────────

    def _connect(self) -> None:
        if self.dialect == "postgres":
            import psycopg  # dependencia solo necesaria con DATABASE_URL
            from psycopg.rows import dict_row
            # prepare_threshold=None: compatible con los poolers en modo
            # transacción de Neon (-pooler) y Supabase (Supavisor).
            self._conn = psycopg.connect(self.target, autocommit=True,
                                         row_factory=dict_row,
                                         connect_timeout=10,
                                         prepare_threshold=None)
            return
        folder = os.path.dirname(self.target)
        if self.target != ":memory:" and folder:
            os.makedirs(folder, exist_ok=True)
        self._conn = sqlite3.connect(self.target, check_same_thread=False,
                                     isolation_level=None)  # autocommit
        self._conn.row_factory = sqlite3.Row

    def _create_schema(self) -> None:
        if self.dialect == "postgres":
            for stmt in _PG_SCHEMA:
                self.execute(stmt)
            return
        for stmt in _SQLITE_SCHEMA:
            self.execute(stmt)
        cols = {r["name"] for r in self.query("PRAGMA table_info(users)")}
        if "pin_hash" not in cols:  # migración de bases anteriores
            self.execute("ALTER TABLE users ADD COLUMN pin_hash TEXT")
        cols = {r["name"] for r in self.query("PRAGMA table_info(match_players)")}
        if "is_bot" not in cols:    # partidas con Bots
            self.execute("ALTER TABLE match_players ADD COLUMN "
                         "is_bot INTEGER NOT NULL DEFAULT 0")

    def _disconnect_errors(self) -> tuple[type[BaseException], ...]:
        if self.dialect != "postgres":
            return ()
        import psycopg
        return (psycopg.OperationalError, psycopg.InterfaceError)

    # ── Consultas ───────────────────────────────────────────────────

    def _run(self, sql: str, args: tuple) -> list[dict]:
        if self.dialect == "postgres":
            sql = sql.replace("?", "%s")
        cur = self._conn.execute(sql, args)
        rows = cur.fetchall() if cur.description else []
        return [dict(r) for r in rows]

    def query(self, sql: str, args: tuple = ()) -> list[dict]:
        """Ejecuta *sql* y devuelve las filas como diccionarios."""
        with self._lock:
            try:
                return self._run(sql, args)
            except self._disconnect_errors():
                if self._in_tx:
                    raise
                self._connect()  # Postgres cerró la conexión inactiva
                return self._run(sql, args)

    execute = query  # mismas semántica; se usa para escrituras

    @contextmanager
    def transaction(self):
        """Agrupa varias escrituras de forma atómica."""
        with self._lock:
            if self.dialect == "postgres":
                self.query("SELECT 1")  # reconecta si la conexión murió
                with self._conn.transaction():
                    self._in_tx = True
                    try:
                        yield
                    finally:
                        self._in_tx = False
                return
            self._conn.execute("BEGIN")
            try:
                yield
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise
            self._conn.execute("COMMIT")

    def close(self) -> None:
        with self._lock:
            self._conn.close()
