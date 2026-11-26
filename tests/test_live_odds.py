# Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
# tests/test_live_odds.py – P(ganar) en vivo que refleja quién va ganando.
"""Regresión: con una ficha azul a punto de coronar el Bot azul salía con
32.9 % (el progreso promediaba las 4 fichas y los puntajes se repartían en
proporción, aplanándolo todo) y los Bots partían de un 50 % inventado.
Ahora P(ganar) = 0.4 · historial + 0.6 · tablero simulado con el motor real,
los Bots usan su historial real y todo suma 100 %."""
from __future__ import annotations

from server import win_model, win_sim
from server.board_rules import GOAL, JAIL
from server.room import GameRoom
from server.stats_db import StatsDB
from tests.test_server_flow import login, msgs, send, start_playing

ORDER = ["red", "yellow", "blue", "green"]


def test_three_crowned_and_last_close_is_almost_certain():
    pos = {"red": [10, 30, JAIL, JAIL], "yellow": [20, 25, JAIL, JAIL],
           "blue": [GOAL, GOAL, GOAL, 505], "green": [55, 60, JAIL, JAIL]}
    board, games = win_sim.board_shares(pos, ORDER, "red")
    assert games >= win_sim.MIN_GAMES and board["blue"] > 0.9
    assert abs(sum(board.values()) - 1) < 1e-9


def test_a_token_about_to_crown_leads_the_board():
    pos = {"red": [10, JAIL, JAIL, JAIL], "yellow": [20, JAIL, JAIL, JAIL],
           "blue": [505, JAIL, JAIL, JAIL], "green": [55, JAIL, JAIL, JAIL]}
    board, _ = win_sim.board_shares(pos, ORDER, "red")
    assert board["blue"] == max(board.values())


def test_same_position_gives_the_same_numbers():
    pos = {c: [JAIL] * 4 for c in ORDER}
    assert win_sim.board_shares(pos, ORDER, "red") == win_sim.board_shares(pos, ORDER, "red")


def test_blend_weights_history_and_board_and_adds_up():
    rows = [{"color": "red", **win_model.describe(
                {"username": "Ana", "total_matches": 10, "wins": 9, "win_rate": .9}, 0.2)},
            {"color": "blue", **win_model.describe(
                {"username": "Bot", "total_matches": 0, "wins": 0, "win_rate": 0}, 0.9)}]
    out = win_model.blend(rows, {"red": 0.1, "blue": 0.9}, 200)
    assert abs(sum(r["probability"] for r in out) - 1) < 1e-9
    red = out[0]
    assert abs(red["probability"] - (0.4 * red["history_share"] + 0.6 * 0.1)) < 1e-9
    assert out[1]["probability"] > red["probability"]
    assert "simuladas" in red["method"] and "Puntaje SPEC" in red["method"]


def test_bots_use_their_real_record():
    db = StatsDB(":memory:")
    db.save_match("Bot Pacho", [{"username": "Ana", "color": "red"},
                                {"username": "Bot Pacho", "color": "blue", "is_bot": True}])
    db.save_match("Ana", [{"username": "Ana", "color": "red"},
                          {"username": "Bot Pacho", "color": "blue", "is_bot": True}])
    assert db.bot_stats("Bot Pacho") == {"username": "Bot Pacho", "total_matches": 2,
                                         "wins": 1, "win_rate": 0.5}
    assert db.player_stats("Bot Pacho")["total_matches"] == 0   # fuera del ranking de humanos
    assert db.top_winners() == [{"username": "Ana", "wins": 1, "matches": 2}]


def test_live_query_in_a_room():
    room = GameRoom(stats=StatsDB(":memory:"))
    for u in ("Ana", "Beto"):
        room.stats.register_user(u)
    a, b = login(room, "Ana", "red"), login(room, "Beto", "blue")
    start_playing(room)
    for i, p in enumerate([GOAL, GOAL, GOAL, 505]):
        room.engine.force_position("blue", i, p)
    send(room, a, "STATS_QUERY", {"query_type": "live_probabilities"})
    res = msgs(a, "STATS_RESPONSE")[-1]["payload"]["results"]
    probs = {r["username"]: r["probability"] for r in res}
    assert abs(sum(probs.values()) - 1) < 1e-9
    assert probs["Beto"] > 0.9                                  # en vivo: solo el tablero
    assert all(r["probability"] == r["board_share"] for r in res)
    send(room, b, "STATS_QUERY", {"query_type": "player_probability"})
    mine = msgs(b, "STATS_RESPONSE")[-1]["payload"]            # privada: historial + en vivo
    assert mine["username"] == "Beto"
    assert abs(mine["probability"] - (0.4 * mine["history_share"] + 0.6 * mine["board_share"])) < 1e-9
