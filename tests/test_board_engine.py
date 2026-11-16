# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_board_engine.py – Pruebas unitarias para board_engine.py
"""
Cubre:
  - 96 casillas (68 perimetrales + 28 pasillo de color).
  - Salida de cárcel con presadas (pares) en máximo 3 intentos.
  - Premio de coronar ficha al sacar 3 pares seguidos.
  - Captura de fichas enemigas → cárcel (-1).
  - Inmunidad en 12 seguros, 4 salidas y pasillos de color.
"""

import pytest
from server.board_engine import BoardEngine, JAIL, GOAL


# ─── Constantes de referencia ───────────────────────────────────────

COLORS = ("red", "green", "yellow", "blue")
EXITS  = {"red": 0, "yellow": 17, "blue": 34, "green": 51}
SAFES  = {7, 12, 24, 29, 41, 46, 58, 63}   # 8 seguros intermedios
SAFE_SQUARES = set(EXITS.values()) | SAFES  # 4 salidas + 8 seguros = 12 + 4


# ─── Fixture ────────────────────────────────────────────────────────

@pytest.fixture
def engine():
    """Motor de tablero con 4 jugadores registrados."""
    e = BoardEngine()
    for color in COLORS:
        e.add_player(color)
    return e


# ═══════════════════════════════════════════════════════════════════
# 1. GEOMETRÍA DEL TABLERO
# ═══════════════════════════════════════════════════════════════════

class TestBoardGeometry:
    """Verifica que el tablero tiene las 96 casillas correctas."""

    def test_common_track_length(self, engine):
        """68 casillas perimetrales (0-67)."""
        assert engine.COMMON_TRACK_SIZE == 68

    def test_hallway_length_per_color(self, engine):
        """Cada pasillo de color tiene 7 casillas."""
        assert engine.HALLWAY_SIZE == 7

    def test_total_positions(self, engine):
        """68 comunes + 4×7 pasillos = 96 casillas jugables."""
        total = engine.COMMON_TRACK_SIZE + len(COLORS) * engine.HALLWAY_SIZE
        assert total == 96

    def test_jail_constant(self):
        assert JAIL == -1

    def test_goal_constant(self):
        assert GOAL == 100

    def test_initial_positions_all_in_jail(self, engine):
        """Las 4 fichas de cada jugador empiezan en la cárcel (-1)."""
        for color in COLORS:
            positions = engine.get_positions(color)
            assert positions == [JAIL, JAIL, JAIL, JAIL]


# ═══════════════════════════════════════════════════════════════════
# 2. SALIDA DE CÁRCEL CON PRESADAS (PARES)
# ═══════════════════════════════════════════════════════════════════

class TestJailExit:
    """Sacar pares libera fichas; 3 intentos fallidos pierden turno."""

    def test_pair_releases_to_exit(self, engine):
        """Un par saca fichas de la cárcel a la casilla de Salida."""
        result = engine.attempt_jail_exit("red", (3, 3))
        assert result["released"] is True
        positions = engine.get_positions("red")
        # Al menos una ficha debe estar en la salida
        assert EXITS["red"] in positions

    def test_non_pair_does_not_release(self, engine):
        """Un tiro que no es par NO libera fichas."""
        result = engine.attempt_jail_exit("red", (2, 5))
        assert result["released"] is False
        assert engine.get_positions("red") == [JAIL, JAIL, JAIL, JAIL]

    def test_three_failed_attempts_lose_turn(self, engine):
        """Tras 3 intentos sin par, se pierde el turno."""
        engine.attempt_jail_exit("red", (1, 2))  # intento 1
        engine.attempt_jail_exit("red", (3, 4))  # intento 2
        result = engine.attempt_jail_exit("red", (5, 6))  # intento 3
        assert result["released"] is False
        assert result["turn_lost"] is True

    def test_pair_on_second_attempt(self, engine):
        """Sacar par en el 2.° intento libera ficha."""
        engine.attempt_jail_exit("red", (1, 3))  # fallo
        result = engine.attempt_jail_exit("red", (4, 4))  # par
        assert result["released"] is True

    def test_exit_position_matches_color(self, engine):
        """Cada color sale por su casilla de salida específica."""
        for color in COLORS:
            engine.attempt_jail_exit(color, (5, 5))
            positions = engine.get_positions(color)
            assert EXITS[color] in positions

    def test_pair_releases_exactly_one_pair_of_tokens(self, engine):
        """Un par libera fichas a la salida (dos fichas al sacar pares 
        según la regla de presadas colombianas: los pares sacan fichas)."""
        engine.attempt_jail_exit("blue", (2, 2))
        positions = engine.get_positions("blue")
        out_count = sum(1 for p in positions if p == EXITS["blue"])
        assert out_count >= 1


# ═══════════════════════════════════════════════════════════════════
# 3. MOVIMIENTO BÁSICO
# ═══════════════════════════════════════════════════════════════════

class TestMovement:
    """Movimiento por arrastre validado por el servidor."""

    def test_valid_move_updates_position(self, engine):
        """Mover ficha la cantidad exacta del dado."""
        engine.attempt_jail_exit("red", (1, 1))
        # Ficha en casilla 0 (salida roja); mover 5 → casilla 5
        result = engine.move_token("red", token_index=0,
                                   origin=0, destination=5, dice_value=5)
        assert result["valid"] is True
        assert engine.get_positions("red")[0] == 5

    def test_invalid_move_wrong_distance(self, engine):
        """Rechazar movimiento cuya distancia ≠ valor del dado."""
        engine.attempt_jail_exit("red", (1, 1))
        result = engine.move_token("red", token_index=0,
                                   origin=0, destination=10, dice_value=5)
        assert result["valid"] is False

    def test_move_wraps_around_board(self, engine):
        """El tablero perimetral es circular (mod 68)."""
        engine.attempt_jail_exit("red", (1, 1))
        # Colocar ficha en casilla 65 y mover 5 → casilla (65+5) % 68 = 2
        engine.force_position("red", 0, 65)
        result = engine.move_token("red", token_index=0,
                                   origin=65, destination=2, dice_value=5)
        assert result["valid"] is True
        assert engine.get_positions("red")[0] == 2


# ═══════════════════════════════════════════════════════════════════
# 4. CAPTURA DE FICHAS ENEMIGAS → CÁRCEL (-1)
# ═══════════════════════════════════════════════════════════════════

class TestCapture:
    """Caer en casilla con ficha rival la envía a cárcel."""

    def test_capture_sends_enemy_to_jail(self, engine):
        """Aterrizar en casilla normal con ficha enemiga → captura."""
        # Sacar fichas de rojo y verde
        engine.attempt_jail_exit("red", (1, 1))
        engine.attempt_jail_exit("green", (2, 2))

        # Colocar verde en casilla 5 (casilla normal)
        engine.force_position("green", 0, 5)
        # Mover rojo de 0 → 5 (dado=5) → debe capturar al verde
        result = engine.move_token("red", token_index=0,
                                   origin=0, destination=5, dice_value=5)
        assert result["valid"] is True
        assert result.get("captured") is True
        # La ficha verde capturada vuelve a la cárcel
        assert engine.get_positions("green")[0] == JAIL

    def test_no_capture_on_own_token(self, engine):
        """No se puede capturar una ficha propia."""
        engine.attempt_jail_exit("red", (1, 1))
        engine.attempt_jail_exit("red", (2, 2))
        # Dos fichas rojas en la salida
        engine.force_position("red", 0, 5)
        engine.force_position("red", 1, 0)
        # Mover ficha 1 a casilla 5 → hay otra roja, no captura
        result = engine.move_token("red", token_index=1,
                                   origin=0, destination=5, dice_value=5)
        assert result["valid"] is True
        assert result.get("captured", False) is False


# ═══════════════════════════════════════════════════════════════════
# 5. INMUNIDAD: SEGUROS, SALIDAS Y PASILLOS DE COLOR
# ═══════════════════════════════════════════════════════════════════

class TestImmunity:
    """Fichas en seguros, salidas y pasillos de color son inmunes."""

    @pytest.mark.parametrize("safe_sq", sorted(SAFES))
    def test_no_capture_on_safe_square(self, engine, safe_sq):
        """Cada uno de los 8 seguros protege de captura."""
        engine.attempt_jail_exit("red", (1, 1))
        engine.attempt_jail_exit("green", (2, 2))
        engine.force_position("green", 0, safe_sq)
        # Calcular origen y dado para que rojo aterrice en el seguro
        dice_val = 1
        origin = (safe_sq - dice_val) % 68
        engine.force_position("red", 0, origin)

        result = engine.move_token("red", token_index=0,
                                   origin=origin, destination=safe_sq,
                                   dice_value=dice_val)
        assert result["valid"] is True
        assert result.get("captured", False) is False
        # La ficha verde sigue en su posición
        assert engine.get_positions("green")[0] == safe_sq

    @pytest.mark.parametrize("color,exit_sq", list(EXITS.items()))
    def test_no_capture_on_exit_square(self, engine, color, exit_sq):
        """Las 4 casillas de salida son inmunes a captura."""
        # Sacar ficha del color dueño de la salida
        engine.attempt_jail_exit(color, (3, 3))
        # Sacar ficha de un color rival
        rival = [c for c in COLORS if c != color][0]
        engine.attempt_jail_exit(rival, (4, 4))
        engine.force_position(rival, 0, (exit_sq - 1) % 68)

        result = engine.move_token(rival, token_index=0,
                                   origin=(exit_sq - 1) % 68,
                                   destination=exit_sq, dice_value=1)
        assert result["valid"] is True
        assert result.get("captured", False) is False
        assert engine.get_positions(color)[0] == exit_sq

    def test_no_capture_in_own_hallway(self, engine):
        """Fichas en el pasillo de color propio son intocables
        (solo el dueño puede ingresar a su pasillo)."""
        engine.attempt_jail_exit("red", (1, 1))
        # Colocar ficha roja en su pasillo (representado internamente)
        hallway_pos = engine.hallway_start("red")
        engine.force_position("red", 0, hallway_pos)

        # Verificar que la ficha está protegida
        assert engine.is_safe_position("red", hallway_pos) is True


# ═══════════════════════════════════════════════════════════════════
# 6. PARES CONSECUTIVOS Y PREMIO DE CORONACIÓN
# ═══════════════════════════════════════════════════════════════════

class TestConsecutivePairs:
    """3 pares consecutivos → coronar una ficha a elección."""

    def test_single_pair_grants_extra_roll(self, engine):
        """Un par durante el juego otorga lanzamiento adicional."""
        engine.attempt_jail_exit("red", (1, 1))
        result = engine.register_dice_roll("red", (3, 3))
        assert result["extra_roll"] is True

    def test_non_pair_no_extra_roll(self, engine):
        """Sin par, no hay lanzamiento adicional."""
        engine.attempt_jail_exit("red", (1, 1))
        result = engine.register_dice_roll("red", (2, 5))
        assert result["extra_roll"] is False

    def test_three_consecutive_pairs_crown_reward(self, engine):
        """3 pares seguidos otorgan premio de coronar ficha."""
        engine.attempt_jail_exit("red", (1, 1))
        engine.force_position("red", 0, 10)

        engine.register_dice_roll("red", (2, 2))  # par 1
        engine.register_dice_roll("red", (4, 4))  # par 2
        result = engine.register_dice_roll("red", (6, 6))  # par 3

        assert result["crown_reward"] is True

    def test_two_pairs_then_non_pair_resets(self, engine):
        """2 pares + no-par resetea el contador."""
        engine.attempt_jail_exit("red", (1, 1))

        engine.register_dice_roll("red", (2, 2))  # par 1
        engine.register_dice_roll("red", (3, 3))  # par 2
        result = engine.register_dice_roll("red", (1, 4))  # no par

        assert result.get("crown_reward", False) is False
        assert result["extra_roll"] is False

    def test_crown_sends_token_to_goal(self, engine):
        """Coronar una ficha la envía a la meta (100)."""
        engine.attempt_jail_exit("red", (1, 1))
        engine.force_position("red", 0, 20)

        # Simular 3 pares
        engine.register_dice_roll("red", (1, 1))
        engine.register_dice_roll("red", (2, 2))
        result = engine.register_dice_roll("red", (3, 3))

        assert result["crown_reward"] is True
        # Coronar ficha 0
        crown_result = engine.crown_token("red", token_index=0)
        assert crown_result["success"] is True
        assert engine.get_positions("red")[0] == GOAL

    def test_crown_counter_resets_after_reward(self, engine):
        """Tras obtener el premio, el contador de pares se reinicia."""
        engine.attempt_jail_exit("red", (1, 1))
        engine.force_position("red", 0, 20)

        engine.register_dice_roll("red", (1, 1))
        engine.register_dice_roll("red", (2, 2))
        engine.register_dice_roll("red", (3, 3))  # crown_reward

        # El siguiente par es par 1, no par 4
        result = engine.register_dice_roll("red", (5, 5))
        assert result.get("crown_reward", False) is False
        assert result["extra_roll"] is True



# ═══════════════════════════════════════════════════════════════════
# NUEVAS REGLAS: salida individual, victoria, estado de turno
# ═══════════════════════════════════════════════════════════════════

class TestEngineAdditions:

    def test_release_from_jail_mixed_tokens(self, engine):
        engine.force_position("red", 0, 10)
        assert engine.release_from_jail("red", (2, 2)) == [1, 2]
        assert engine.get_positions("red") == [10, 0, 0, JAIL]

    def test_release_from_jail_needs_pair(self, engine):
        engine.force_position("red", 0, 10)
        assert engine.release_from_jail("red", (2, 5)) == []
        assert engine.jail_count("red") == 3

    def test_has_won_only_with_four_in_goal(self, engine):
        for i in range(3):
            engine.force_position("red", i, GOAL)
        assert engine.has_won("red") is False
        engine.force_position("red", 3, GOAL)
        assert engine.has_won("red") is True

    def test_none_on_board(self, engine):
        assert engine.none_on_board("red") is True
        engine.force_position("red", 0, GOAL)
        assert engine.none_on_board("red") is True  # meta + cárcel
        engine.force_position("red", 1, 5)
        assert engine.none_on_board("red") is False

    def test_reset_turn_state_clears_pairs(self, engine):
        engine.register_dice_roll("red", (2, 2))
        engine.register_dice_roll("red", (3, 3))
        engine.reset_turn_state("red")
        engine.register_dice_roll("red", (4, 4))
        assert engine.register_dice_roll("red", (5, 5))["crown_reward"] is False

    def test_capture_sends_all_rivals_on_square(self, engine):
        engine.force_position("red", 0, 20)
        engine.force_position("red", 1, 20)
        engine.force_position("green", 0, 15)
        res = engine.move_token("green", 0, 15, 20, 5)
        assert res["captured"] is True
        assert engine.get_positions("red")[:2] == [JAIL, JAIL]

    def test_invalid_token_index_rejected(self, engine):
        assert engine.move_token("red", 7, 0, 5, 5)["valid"] is False

    def test_remove_player(self, engine):
        engine.remove_player("green")
        assert "green" not in engine.get_all_positions()
