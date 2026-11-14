# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_lobby_stats.py – Pre-sala en vivo, nombres únicos y estadísticas.
from __future__ import annotations

import pytest

from server.main import ParquesServer
from server.stats_db import StatsDB
from server.win_model import laplace_rate, win_probability
from tests.test_server_flow import login, mk, msgs, send


@pytest.fixture()
def srv():
    return ParquesServer()


class TestPreSala:
    def test_unregistered_tab_sees_who_owns_each_color(self, srv):
        watcher = mk(srv)
        login(srv, "juan", "green")
        st = msgs(watcher, "LOBBY_STATE")[-1]["payload"]
        slots = {s["color"]: s["username"] for s in st["slots"]}
        assert slots == {"red": None, "yellow": None, "blue": None,
                         "green": "juan"}
        assert st["phase"] == "LOBBY"

    def test_duplicate_name_case_insensitive(self, srv):
        login(srv, "juan", "green")
        s = login(srv, "  JUAN ", "red")
        fail = msgs(s, "AUTH_FAIL")[-1]["payload"]["reason"]
        assert "ya está en uso" in fail
        assert srv.turns.player_count() == 1

    def test_invalid_name_rejected(self, srv):
        s = login(srv, "<script>", "red")
        assert msgs(s, "AUTH_FAIL")

    def test_canonical_name_from_db(self, srv):
        srv.stats.register_user("Juan")
        s = login(srv, "juan", "red")
        assert msgs(s, "AUTH_OK")[-1]["payload"]["username"] == "Juan"

    def test_locked_room_after_start(self, srv):
        login(srv, "a", "red")
        login(srv, "b", "green")
        srv.game_started = True
        s = login(srv, "c", "blue")
        assert msgs(s, "AUTH_FAIL")[-1]["payload"]["locked"] is True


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
        send(srv, s, "STATS_QUERY", {"query_type": "player_probability",
                                     "username": "beto"})
        p = msgs(s, "STATS_RESPONSE")[-1]["payload"]
        assert p["username"] == "Beto"
        assert p["probability"] == pytest.approx((1 + 1) / (3 + 2))
        assert p["live_progress"] is None and "Laplace" in p["method"]

    def test_unknown_user(self, srv):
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
