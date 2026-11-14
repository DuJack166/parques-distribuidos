# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_stats_db.py – Pruebas unitarias para stats_db.py
"""
Cubre:
  - Registro de usuarios (nuevo / duplicado).
  - Guardado de partidas con ganador y participantes.
  - Top de jugadores con más victorias.
  - Historial de partidas de un jugador.
  - Cálculo de probabilidad de victoria en vivo (fórmula SPEC.md).
"""

import pytest

from server.stats_db import StatsDB


# ─── Fixture ────────────────────────────────────────────────────────

@pytest.fixture
def db(tmp_path):
    """StatsDB con base de datos temporal."""
    sdb = StatsDB(str(tmp_path / "test_stats.db"))
    yield sdb
    sdb.close()


# ═══════════════════════════════════════════════════════════════════
# 1. REGISTRO DE USUARIOS
# ═══════════════════════════════════════════════════════════════════

class TestUserRegistration:

    def test_register_new_user(self, db):
        assert db.register_user("alice") is True
        assert db.user_exists("alice") is True

    def test_register_duplicate_returns_false(self, db):
        db.register_user("alice")
        assert db.register_user("alice") is False

    def test_user_not_exists(self, db):
        assert db.user_exists("nobody") is False


# ═══════════════════════════════════════════════════════════════════
# 2. GUARDADO DE PARTIDAS
# ═══════════════════════════════════════════════════════════════════

class TestSaveMatch:

    def test_save_match_returns_id(self, db):
        db.register_user("alice")
        db.register_user("bob")
        players = [
            {"username": "alice", "color": "red"},
            {"username": "bob", "color": "blue"},
        ]
        match_id = db.save_match("alice", players)
        assert isinstance(match_id, int)
        assert match_id >= 1

    def test_save_multiple_matches(self, db):
        db.register_user("alice")
        db.register_user("bob")
        players = [
            {"username": "alice", "color": "red"},
            {"username": "bob", "color": "blue"},
        ]
        id1 = db.save_match("alice", players)
        id2 = db.save_match("bob", players)
        assert id2 > id1


# ═══════════════════════════════════════════════════════════════════
# 3. TOP DE GANADORES
# ═══════════════════════════════════════════════════════════════════

class TestTopWinners:

    def test_top_winners_order(self, db):
        db.register_user("alice")
        db.register_user("bob")
        players = [
            {"username": "alice", "color": "red"},
            {"username": "bob", "color": "blue"},
        ]
        db.save_match("alice", players)
        db.save_match("alice", players)
        db.save_match("bob", players)

        top = db.top_winners(limit=10)
        assert len(top) == 2
        assert top[0]["username"] == "alice"
        assert top[0]["wins"] == 2
        assert top[1]["username"] == "bob"
        assert top[1]["wins"] == 1

    def test_top_winners_empty(self, db):
        assert db.top_winners() == []

    def test_top_winners_limit(self, db):
        db.register_user("a")
        db.register_user("b")
        db.register_user("c")
        players = [{"username": "a", "color": "red"},
                    {"username": "b", "color": "blue"}]
        db.save_match("a", players)
        db.save_match("b", players)
        db.save_match("c", [{"username": "c", "color": "green"}])

        top = db.top_winners(limit=2)
        assert len(top) == 2


# ═══════════════════════════════════════════════════════════════════
# 4. ESTADÍSTICAS DE JUGADOR
# ═══════════════════════════════════════════════════════════════════

class TestPlayerStats:

    def test_stats_with_games(self, db):
        db.register_user("alice")
        db.register_user("bob")
        players = [
            {"username": "alice", "color": "red"},
            {"username": "bob", "color": "blue"},
        ]
        db.save_match("alice", players)
        db.save_match("alice", players)
        db.save_match("bob", players)

        stats = db.player_stats("alice")
        assert stats["total_matches"] == 3
        assert stats["wins"] == 2
        assert stats["win_rate"] == pytest.approx(2 / 3)

    def test_stats_no_games(self, db):
        db.register_user("newbie")
        stats = db.player_stats("newbie")
        assert stats["total_matches"] == 0
        assert stats["wins"] == 0
        assert stats["win_rate"] == 0.0


# ═══════════════════════════════════════════════════════════════════
# 5. HISTORIAL DE PARTIDAS
# ═══════════════════════════════════════════════════════════════════

class TestMatchHistory:

    def test_history_returns_recent(self, db):
        db.register_user("alice")
        db.register_user("bob")
        players = [
            {"username": "alice", "color": "red"},
            {"username": "bob", "color": "blue"},
        ]
        db.save_match("alice", players)
        db.save_match("bob", players)

        history = db.match_history("alice", limit=10)
        assert len(history) == 2
        assert all("match_id" in h for h in history)
        assert all("winner" in h for h in history)

    def test_history_empty(self, db):
        db.register_user("ghost")
        assert db.match_history("ghost") == []


# ═══════════════════════════════════════════════════════════════════
# 6. PROBABILIDAD DE VICTORIA EN VIVO
# ═══════════════════════════════════════════════════════════════════

class TestWinProbability:

    def test_all_in_jail_no_history(self, db):
        """Sin historial y todas en cárcel → P = 0."""
        db.register_user("newbie")
        prob = db.win_probability("newbie", [-1, -1, -1, -1])
        assert prob == pytest.approx(0.0)

    def test_all_at_goal(self, db):
        """Sin historial y todas en meta → P = 0.6 * 1.0 = 0.6."""
        db.register_user("pro")
        prob = db.win_probability("pro", [100, 100, 100, 100])
        assert prob == pytest.approx(0.6)

    def test_with_win_history_and_progress(self, db):
        """Combinación de historial y progreso en tablero."""
        db.register_user("alice")
        db.register_user("bob")
        players = [
            {"username": "alice", "color": "red"},
            {"username": "bob", "color": "blue"},
        ]
        # Alice ganó 1 de 2
        db.save_match("alice", players)
        db.save_match("bob", players)

        # 2 fichas a mitad de camino (pos ~37), 2 en cárcel
        # progreso ≈ (37/75 + 37/75 + 0 + 0) / 4
        positions = [37, 37, -1, -1]
        prob = db.win_probability("alice", positions)

        win_rate = 0.5
        progress = (37 / 75 + 37 / 75 + 0 + 0) / 4
        expected = 0.4 * win_rate + 0.6 * progress
        assert prob == pytest.approx(expected)

    def test_hallway_progress(self, db):
        """Ficha en pasillo tiene progreso alto."""
        db.register_user("test")
        # Ficha en pasillo rojo posición 205 (offset 5 de 7)
        # progreso = (68 + 5) / 75 = 73/75
        positions = [205, -1, -1, -1]
        prob = db.win_probability("test", positions)
        progress = ((68 + 5) / 75) / 4
        expected = 0.4 * 0.0 + 0.6 * progress
        assert prob == pytest.approx(expected)



class TestProgressByColor:
    """El progreso se mide desde la Salida propia de cada color."""

    def test_token_on_own_exit_has_zero_progress(self, db):
        db.register_user("g")
        assert db.win_probability("g", [51, -1, -1, -1], "green") == 0.0

    def test_same_distance_same_progress_for_all_colors(self, db):
        db.register_user("x")
        red = db.win_probability("x", [10, -1, -1, -1], "red")
        green = db.win_probability("x", [61, -1, -1, -1], "green")
        assert red == pytest.approx(green)

    def test_goal_is_full_progress(self, db):
        db.register_user("y")
        assert db.win_probability("y", [100] * 4, "blue") == pytest.approx(0.6)

    def test_hallway_beats_track(self, db):
        db.register_user("z")
        track = db.win_probability("z", [5, -1, -1, -1], "yellow")
        hall = db.win_probability("z", [403, -1, -1, -1], "yellow")
        assert hall > track
