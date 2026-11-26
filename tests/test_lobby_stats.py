# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_lobby_stats.py – Pre-sala en vivo, nombres únicos y estadísticas.
from __future__ import annotations

import pytest

from server.room import GameRoom
from server.stats_db import StatsDB
from server.win_model import laplace_rate, win_probability
from tests.test_server_flow import login, mk, msgs, send


@pytest.fixture()
def srv():
    return GameRoom()


class TestPreSala:
    def test_players_see_who_owns_each_color(self, srv):
        a = login(srv, "juan", "green")
        st = msgs(a, "LOBBY_STATE")[-1]["payload"]
        slots = {s["color"]: s["username"] for s in st["slots"]}
        assert slots == {"red": None, "yellow": None, "blue": None,
                         "green": "juan"}
        assert st["phase"] == "LOBBY"

    def test_duplicate_name_case_insensitive(self, srv):
        login(srv, "juan", "green")
        s = login(srv, "JUAN", "red")
        fail = msgs(s, "ROOM_FAIL")[-1]["payload"]["reason"]
        assert "ya está en uso" in fail
        assert srv.turns.player_count() == 1

    def test_first_free_color_is_assigned_and_can_be_changed(self, srv):
        a, b = login(srv, "ana"), login(srv, "beto")
        assert msgs(a, "ROOM_JOINED")[-1]["payload"]["your_color"] == "red"
        assert b["color"] == "yellow"            # siguiente color libre
        send(srv, b, "COLOR_SELECT", {"color": "red"})      # ocupado
        assert "ocupado" in msgs(b, "ERROR")[-1]["payload"]["reason"]
        send(srv, b, "COLOR_SELECT", {"color": "green"})
        st = msgs(a, "LOBBY_STATE")[-1]["payload"]
        assert st["taken_colors"] == ["red", "green"] and b["color"] == "green"
        assert sorted(srv.engine.get_all_positions()) == ["green", "red"]
        assert [p["username"] for p in st["players"]] == ["ana", "beto"]

    def test_color_cannot_change_after_start(self, srv):
        a, b = login(srv, "ana", "red"), login(srv, "beto", "green")
        srv.turns.start_game()
        srv.game_started = True
        send(srv, b, "COLOR_SELECT", {"color": "blue"})
        assert msgs(b, "ERROR") and b["color"] == "green"

    def test_room_is_full_with_four_players(self, srv):
        for name in ("a", "b", "c", "d"):
            login(srv, name)
        fifth = login(srv, "e")
        assert "llena" in msgs(fifth, "ROOM_FAIL")[-1]["payload"]["reason"]
        assert srv.summary()["count"] == 4 and fifth["room"] is None

    def test_locked_room_after_start(self, srv):
        login(srv, "a", "red")
        login(srv, "b", "green")
        srv.game_started = True
        s = login(srv, "c", "blue")
        assert msgs(s, "ROOM_FAIL")[-1]["payload"]["locked"] is True


class TestStatsQueries:
    def _seed(self, srv):
        for u in ("Ana", "Beto"):
            srv.stats.register_user(u)
        pl = [{"username": "Ana", "color": "red"},
              {"username": "Beto", "color": "green"}]
        srv.stats.save_match("Ana", pl)
        srv.stats.save_match("Ana", pl)
        srv.stats.save_match("Beto", pl)

    def test_stats_without_registration(self, srv):
        self._seed(srv)
        s = mk(srv)
        send(srv, s, "STATS_QUERY", {"query_type": "top_winners"})
        res = msgs(s, "STATS_RESPONSE")[-1]["payload"]["results"]
        assert res[0] == {"username": "Ana", "wins": 2, "matches": 3}

    def test_player_probability_laplace(self, srv):
        self._seed(srv)
        s = mk(srv)
        s["username"] = "Beto"
        send(srv, s, "STATS_QUERY", {"query_type": "player_probability"})
        p = msgs(s, "STATS_RESPONSE")[-1]["payload"]
        assert p["username"] == "Beto"
        assert p["probability"] == pytest.approx((1 + 1) / (3 + 2))
        assert p["live_progress"] is None and "Laplace" in p["method"]

    def test_probability_is_private(self, srv):
        """Solo la propia: pedir la de otro jugador devuelve la suya."""
        self._seed(srv)
        s = mk(srv)
        s["username"] = "Beto"
        send(srv, s, "STATS_QUERY", {"query_type": "player_probability",
                                     "username": "ana"})
        assert msgs(s, "STATS_RESPONSE")[-1]["payload"]["username"] == "Beto"

    def test_probability_needs_a_session(self, srv):
        s = mk(srv)
        send(srv, s, "STATS_QUERY", {"query_type": "player_probability",
                                     "username": "nadie"})
        assert msgs(s, "STATS_RESPONSE")[-1]["payload"]["error"]

    def test_registered_users_and_history(self, srv):
        self._seed(srv)
        s = mk(srv)
        send(srv, s, "STATS_QUERY", {"query_type": "registered_users"})
        assert msgs(s, "STATS_RESPONSE")[-1]["payload"]["results"] == \
            ["Ana", "Beto"]
        send(srv, s, "STATS_QUERY", {"query_type": "match_history",
                                     "username": "ana"})
        hist = msgs(s, "STATS_RESPONSE")[-1]["payload"]["history"]
        assert [h["won"] for h in hist] == [False, True, True]  # reciente 1.º
        assert "Beto" in hist[0]["participants"]


class TestAbandonHistory:
    def test_player_who_leaves_is_recorded_as_loss(self, srv):
        a, b = login(srv, "Ana", "red"), login(srv, "Beto", "green")
        srv._on_game_start(a)          # fija los participantes
        srv._on_disconnect(b)          # Beto abandona → gana Ana
        assert srv.stats.player_stats("Beto") == {
            "username": "Beto", "total_matches": 1, "wins": 0, "win_rate": 0.0}
        hist = srv.stats.match_history("Ana")
        assert "Beto" in hist[0]["participants"]


class TestWinModel:
    def test_laplace(self):
        assert laplace_rate(0, 0) == 0.5
        assert laplace_rate(3, 3) == pytest.approx(0.8)
        assert laplace_rate(0, 8) == pytest.approx(0.1)

    def test_live_combination(self):
        assert win_probability(0.5, None) == 0.5
        assert win_probability(0.5, 1.0) == pytest.approx(0.8)


class TestPersistence:
    def test_data_survives_reopen(self, tmp_path):
        path = str(tmp_path / "sub" / "stats.db")
        db = StatsDB(path)
        db.register_user("Ana")
        db.save_match("Ana", [{"username": "Ana", "color": "red"}])
        db.close()
        db2 = StatsDB(path)
        assert db2.user_exists("ANA")
        assert db2.register_user("ana") is False
        assert db2.player_stats("ana")["wins"] == 1
        db2.close()
