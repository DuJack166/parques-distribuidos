# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_stats_postgres.py – StatsDB sobre PostgreSQL real (DATABASE_URL).
"""Se ejecuta solo si existe ``TEST_DATABASE_URL`` (p. ej. una base vacía
de Neon o un Postgres local); en otro caso se omite.

    TEST_DATABASE_URL=postgresql://… python -m pytest tests/test_stats_postgres.py
"""
from __future__ import annotations

import os

import pytest

from server import auth
from server.stats_db import StatsDB

URL = os.getenv("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="sin TEST_DATABASE_URL")


@pytest.fixture()
def db():
    import psycopg
    with psycopg.connect(URL, autocommit=True) as con:
        con.execute("DROP TABLE IF EXISTS users, matches, match_players, "
                    "user_tokens CASCADE")
    d = StatsDB(URL)
    yield d
    d.close()


PLAYERS = [{"username": "Ana", "color": "red"},
           {"username": "Beto", "color": "green"}]


def test_backend_is_postgres(db):
    assert db.backend == "postgres"


def test_users_pin_and_tokens(db):
    assert db.register_user("Ana", auth.hash_pin("1234")) is True
    assert db.register_user("ANA") is False           # sin distinguir mayúsculas
    assert db.canonical_username("ana") == "Ana"
    assert auth.check_pin("1234", db.get_pin_hash("aNa"))
    db.add_token("Ana", auth.hash_token("t"))
    assert db.token_owner(auth.hash_token("t")) == "Ana"
    db.revoke_token(auth.hash_token("t"))
    assert db.token_owner(auth.hash_token("t")) is None


def test_matches_ranking_and_history(db):
    for u in ("Ana", "Beto"):
        db.register_user(u)
    first = db.save_match("Ana", PLAYERS)
    db.save_match("Ana", PLAYERS)
    db.save_match("Beto", PLAYERS)
    assert isinstance(first, int)
    assert db.top_winners()[0] == {"username": "Ana", "wins": 2, "matches": 3}
    assert db.player_stats("beto") == {"username": "beto", "total_matches": 3,
                                       "wins": 1, "win_rate": 1 / 3}
    hist = db.match_history("ana")
    assert [h["won"] for h in hist] == [False, True, True]
    assert hist[0]["participants"] == "Ana, Beto"
    assert len(hist[0]["played_at"]) == 19
    assert db.all_usernames() == ["Ana", "Beto"]


def test_data_survives_new_connection(db):
    db.register_user("Ana", auth.hash_pin("1234"))
    db.save_match("Ana", PLAYERS[:1])
    db2 = StatsDB(URL)                       # simula reinicio del servidor
    assert db2.player_stats("Ana")["wins"] == 1
    assert auth.check_pin("1234", db2.get_pin_hash("Ana"))
    db2.close()


def test_reconnects_after_server_drops_connection(db):
    import psycopg
    pid = db._db.query("SELECT pg_backend_pid() AS pid")[0]["pid"]
    with psycopg.connect(URL, autocommit=True) as admin:
        admin.execute("SELECT pg_terminate_backend(%s)", (pid,))
    assert db.register_user("Tras_reconexion") is True
    db.save_match("Tras_reconexion", [{"username": "Tras_reconexion",
                                       "color": "red"}])
    assert db.player_stats("Tras_reconexion")["wins"] == 1


def test_failed_transaction_rolls_back(db):
    with pytest.raises(Exception):
        db.save_match("Ana", [{"username": "Ana", "color": "red"},
                              {"username": "Ana", "color": "red"}])  # PK dup.
    assert db.top_winners() == []
