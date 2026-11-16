# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_advisor_ai.py – Pruebas unitarias para advisor_ai.py
"""
Cubre:
  - Prioridad de coronación sobre captura.
  - Prioridad de captura sobre llegar a seguro.
  - Salida de cárcel cuando hay pares.
  - Sin jugadas posibles devuelve None.
  - Justificación en español.
"""

import pytest

from server.board_engine import BoardEngine, JAIL, GOAL
from server.advisor_ai import best_move, evaluate_moves


# ─── Fixture ────────────────────────────────────────────────────────

@pytest.fixture
def engine():
    """Motor con 4 jugadores registrados."""
    e = BoardEngine()
    for c in ("red", "green", "yellow", "blue"):
        e.add_player(c)
    return e


# ═══════════════════════════════════════════════════════════════════
# 1. PRIORIDAD DE CORONACIÓN
# ═══════════════════════════════════════════════════════════════════

class TestCrownPriority:

    def test_crown_when_it_wins_the_game(self, engine):
        """Coronar la última ficha (ganar) domina a cualquier captura."""
        for i in range(3):
            engine.force_position("red", i, GOAL)
        engine.force_position("red", 3, 206)   # a 2 casillas de la Meta
        engine.force_position("green", 0, 5)

        rec = best_move(engine, "red", (1, 1))
        assert rec is not None
        assert rec["plan"][-1]["destination"] == GOAL
        assert rec["category"] == "crown"

    def test_engine_weighs_capture_against_crown(self, engine):
        """Con coronar y capturar disponibles decide el valor esperado:
        la captura quita más al rival de lo que suma coronar ya."""
        engine.force_position("red", 0, 206)
        engine.force_position("red", 1, 3)
        engine.force_position("green", 0, 5)   # verde lleva 22 casillas

        rec = best_move(engine, "red", (1, 1))
        assert rec["category"] in ("capture", "crown")
        assert rec["metrics"]["captured"] == ["green"]

    def test_crown_reason_in_spanish(self, engine):
        """La justificación de coronación es en español."""
        engine.force_position("red", 0, 206)
        rec = best_move(engine, "red", (1, 1))
        assert rec is not None
        assert "Meta" in rec["reason"] or "Coronar" in rec["reason"]


# ═══════════════════════════════════════════════════════════════════
# 2. PRIORIDAD DE CAPTURA
# ═══════════════════════════════════════════════════════════════════

class TestCapturePriority:

    def test_capture_over_safe(self, engine):
        """Capturar rival tiene prioridad sobre llegar a seguro."""
        engine.force_position("red", 0, 3)
        # Verde en casilla 5 (normal, capturable)
        engine.force_position("green", 0, 5)

        rec = best_move(engine, "red", (1, 1))
        assert rec is not None
        assert "Capturar" in rec["reason"] or "rival" in rec["reason"]

    def test_no_capture_on_safe_square(self, engine):
        """No recomienda captura si rival está en seguro."""
        engine.force_position("red", 0, 6)
        # Verde en casilla 7 (seguro) → no se puede capturar
        engine.force_position("green", 0, 7)

        rec = best_move(engine, "red", (1, 0))
        # No debería recomendar captura
        if rec is not None:
            assert "Capturar" not in rec.get("reason", "")


# ═══════════════════════════════════════════════════════════════════
# 3. LLEGADA A CASILLA SEGURA
# ═══════════════════════════════════════════════════════════════════

class TestSafePriority:

    def test_safe_destination_noted(self, engine):
        """Cuando destino es seguro, la razón lo indica."""
        # Casilla 5 → mover 2 → casilla 7 (seguro)
        engine.force_position("red", 0, 5)

        rec = best_move(engine, "red", (1, 1))
        assert rec is not None
        assert rec["destination"] == 7 or "segura" in rec["reason"]


# ═══════════════════════════════════════════════════════════════════
# 4. SALIDA DE CÁRCEL
# ═══════════════════════════════════════════════════════════════════

class TestJailExit:

    def test_jail_exit_is_not_a_drag_move(self, engine):
        """La salida con pares es automática y obligatoria (servidor):
        el recomendador no la ofrece como jugada de arrastre."""
        engine.force_position("red", 0, 10)
        moves = evaluate_moves(engine, "red", (3, 3))
        assert moves and all(m.origin != JAIL for m in moves)

    def test_no_jail_exit_without_pairs(self, engine):
        """Sin pares, no sugiere salir de cárcel."""
        moves = evaluate_moves(engine, "red", (2, 5))
        jail_moves = [m for m in moves if m.origin == JAIL]
        assert len(jail_moves) == 0


# ═══════════════════════════════════════════════════════════════════
# 5. SIN JUGADAS
# ═══════════════════════════════════════════════════════════════════

class TestNoMoves:

    def test_all_in_jail_no_pairs(self, engine):
        """Todas en cárcel y sin pares → None."""
        rec = best_move(engine, "red", (2, 5))
        assert rec is None

    def test_all_at_goal(self, engine):
        """Todas en meta → None."""
        for i in range(4):
            engine.force_position("red", i, GOAL)
        rec = best_move(engine, "red", (3, 4))
        assert rec is None


# ═══════════════════════════════════════════════════════════════════
# 6. AVANCE GENERAL
# ═══════════════════════════════════════════════════════════════════

class TestAdvance:

    def test_advance_returns_valid_move(self, engine):
        """Con ficha en tablero y dado, devuelve jugada válida."""
        engine.force_position("red", 0, 10)
        rec = best_move(engine, "red", (3, 2))
        assert rec is not None
        assert rec["origin"] == 10

    def test_reason_always_spanish(self, engine):
        """La justificación siempre contiene texto en español."""
        engine.force_position("red", 0, 10)
        rec = best_move(engine, "red", (2, 3))
        assert rec is not None
        # Verificar presencia de palabras en español
        spanish_words = ["ficha", "Avanzar", "Coronar",
                         "Capturar", "casilla", "Sacar", "Mover"]
        assert any(w in rec["reason"] for w in spanish_words)



# ═══════════════════════════════════════════════════════════════════
# 6. RIESGO Y JUSTIFICACIÓN (avanzar «sin arriesgar»)
# ═══════════════════════════════════════════════════════════════════

class TestRiskAndJustification:

    def test_threat_counts_rival_behind(self, engine):
        from server.advisor_risk import threat_at
        engine.force_position("green", 0, 20)
        assert threat_at(engine, "red", 25) == 1      # verde a 5 casillas
        assert threat_at(engine, "red", 24) == 0      # 24 es seguro
        assert threat_at(engine, "red", 40) == 0      # fuera de alcance

    def test_prefers_advance_without_risk(self, engine):
        """Con dos avances posibles elige el que no queda expuesto."""
        engine.force_position("red", 0, 13)   # 13+2 = 15 → amenazada
        engine.force_position("red", 1, 30)   # 30+2 = 32 → sin rivales cerca
        engine.force_position("green", 0, 14)
        rec = best_move(engine, "red", (2, 6), remaining=[2])
        assert rec["origin"] == 30 and rec["risk"] == 0
        assert "Sin riesgo" in rec["reason"]

    def test_payload_has_category_and_alternatives(self, engine):
        engine.force_position("red", 0, 3)
        engine.force_position("green", 0, 5)
        rec = best_move(engine, "red", (1, 1))
        assert rec["category"] == "capture" and rec["label"] == "Captura"
        assert rec["alternatives"] >= 2
        assert "Verde" in rec["reason"] and "mejor de" in rec["reason"]

    def test_entering_hallway_is_safe_category(self, engine):
        engine.force_position("red", 0, 62)
        rec = best_move(engine, "red", (4, 4), remaining=[4])
        assert rec["destination"] == 203 and rec["category"] == "safe"
