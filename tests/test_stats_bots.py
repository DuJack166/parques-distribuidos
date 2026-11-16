# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_stats_bots.py – Estadísticas con Bots: cuentan para humanos, no para el ranking.
from __future__ import annotations

import sqlite3

from server.stats_db import StatsDB

PLAYERS = [{"username": "Juan", "color": "red"},
           {"username": "Bot Estratega", "color": "green", "is_bot": True},
           {"username": "Bot Pacho", "color": "blue", "is_bot": True}]


def test_bot_wins_count_as_human_losses_but_not_in_ranking():
    db = StatsDB(":memory:")
    db.save_match("Bot Estratega", PLAYERS)
    db.save_match("Juan", PLAYERS)
    db.save_match("Bot Pacho", PLAYERS)
    assert db.top_winners() == [{"username": "Juan", "wins": 1, "matches": 3}]
    assert db.player_stats("Juan") == {"username": "Juan", "total_matches": 3,
                                       "wins": 1, "win_rate": 1 / 3}
    for bot in ("Bot Estratega", "Bot Pacho"):
        assert db.player_stats(bot)["total_matches"] == 0
        assert db.player_stats(bot)["wins"] == 0
        assert db.match_history(bot) == []


def test_history_marks_bots():
    db = StatsDB(":memory:")
    db.save_match("Bot Estratega", PLAYERS)
    (row,) = db.match_history("juan")
    assert row["participants"] == "🤖 Bot Estratega, 🤖 Bot Pacho, Juan"
    assert row["won"] is False and row["winner"] == "Bot Estratega"


def test_human_with_a_bot_like_name_still_counts():
    # una cuenta antigua llamada igual que un Bot no pierde su historial
    db = StatsDB(":memory:")
    db.save_match("Bot Pacho", [{"username": "Bot Pacho", "color": "red"},
                                {"username": "Ana", "color": "green"}])
    assert db.player_stats("Bot Pacho")["wins"] == 1
    assert db.top_winners()[0]["username"] == "Bot Pacho"


def test_old_database_gets_the_is_bot_column(tmp_path):
    path = str(tmp_path / "old.db")
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE users (username TEXT PRIMARY KEY COLLATE NOCASE, pin_hash TEXT,
                            created TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE matches (match_id INTEGER PRIMARY KEY AUTOINCREMENT,
                              winner TEXT NOT NULL,
                              played_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE match_players (match_id INTEGER NOT NULL, username TEXT NOT NULL,
                                    color TEXT NOT NULL, PRIMARY KEY (match_id, username));
        INSERT INTO matches (winner) VALUES ('Ana');
        INSERT INTO match_players VALUES (1, 'Ana', 'red'), (1, 'Luis', 'green');
    """)
    con.commit()
    con.close()
    db = StatsDB(path)
    assert db.top_winners() == [{"username": "Ana", "wins": 1, "matches": 1}]
    db.save_match("Bot Pacho", [{"username": "Ana", "color": "red"},
                                {"username": "Bot Pacho", "color": "blue", "is_bot": True}])
    assert db.player_stats("Ana")["total_matches"] == 2
    assert db.top_winners() == [{"username": "Ana", "wins": 1, "matches": 2}]
    db.close()
