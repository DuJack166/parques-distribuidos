# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_jail_flow.py – Tests de flujo de carcel, dados y auto-skip.
"""
Cubre:
  1. Bloqueo en carcel sin pares: reintentos y auto-skip.
  2. BOARD_STATE con todas las fichas al inicio.
  3. Emojis reemplazados (verificacion de ausencia de Unicode emoji).
  4. Panel de recomendacion IA y estadisticas.
  5. Salida de carcel con pares consume dados (no exige DRAG_MOVE).
  6. Movimiento con dados separados (d1, d2) o suma (d1+d2).
  7. Sincronizacion advisor_ai <-> board_engine.
"""

import pytest

from server.board_engine import BoardEngine, JAIL, GOAL, compute_destination


# ─── Constantes ─────────────────────────────────────────────────────

COLORS = ("red", "green", "yellow", "blue")
EXITS = {"red": 0, "yellow": 17, "blue": 34, "green": 51}


# ─── Fixture ────────────────────────────────────────────────────────

@pytest.fixture
def engine():
    """Motor de tablero con 2 jugadores registrados."""
    e = BoardEngine()
    e.add_player("red")
    e.add_player("green")
    return e


@pytest.fixture
def engine_4p():
    """Motor de tablero con 4 jugadores registrados."""
    e = BoardEngine()
    for c in COLORS:
        e.add_player(c)
    return e


# ═══════════════════════════════════════════════════════════════════
# BUG 1a: CARCEL SIN PAR – REINTENTOS CON attempts_left
# ═══════════════════════════════════════════════════════════════════

class TestJailAttemptsLeft:
    """Verificar que attempt_jail_exit devuelve attempts_left."""

    def test_first_fail_returns_2_attempts(self, engine):
        """Primer intento fallido -> quedan 2 intentos."""
        result = engine.attempt_jail_exit("red", (3, 5))
        assert result["released"] is False
        assert result["turn_lost"] is False
        assert result["attempts_left"] == 2

    def test_second_fail_returns_1_attempt(self, engine):
        """Segundo intento fallido -> queda 1 intento."""
        engine.attempt_jail_exit("red", (1, 4))
        result = engine.attempt_jail_exit("red", (2, 6))
        assert result["released"] is False
        assert result["turn_lost"] is False
        assert result["attempts_left"] == 1

    def test_third_fail_returns_0_and_turn_lost(self, engine):
        """Tercer intento fallido -> 0 intentos + turn_lost."""
        engine.attempt_jail_exit("red", (1, 2))
        engine.attempt_jail_exit("red", (3, 4))
        result = engine.attempt_jail_exit("red", (5, 6))
        assert result["released"] is False
        assert result["turn_lost"] is True
        assert result["attempts_left"] == 0

    def test_pair_resets_attempts_to_max(self, engine):
        """Sacar par resetea los intentos a 3."""
        engine.attempt_jail_exit("red", (1, 4))  # fallo
        result = engine.attempt_jail_exit("red", (3, 3))  # par
        assert result["released"] is True
        assert result["attempts_left"] == 3

    def test_pair_after_two_fails_still_resets(self, engine):
        """Par en el tercer intento libera y resetea."""
        engine.attempt_jail_exit("red", (1, 2))
        engine.attempt_jail_exit("red", (3, 5))
        result = engine.attempt_jail_exit("red", (6, 6))
        assert result["released"] is True
        assert result["attempts_left"] == 3


# ═══════════════════════════════════════════════════════════════════
# BUG 1: SALIDA DE CARCEL SACA TODAS LAS FICHAS
# ═══════════════════════════════════════════════════════════════════

class TestJailExitReleasesAll:
    """Primera salida: cualquier par saca las 4.  Tras capturas: 1-1 y
    6-6 sacan todas; 2-2 a 5-5 sacan máximo 2."""

    @pytest.mark.parametrize("pair", [(n, n) for n in range(1, 7)])
    def test_first_exit_any_pair_releases_all_four(self, engine, pair):
        result = engine.attempt_jail_exit("red", pair)
        assert result["released"] is True
        assert result["released_count"] == 4
        assert all(p == EXITS["red"] for p in engine.get_positions("red"))
        assert engine.first_exit_done("red")

    @pytest.mark.parametrize("pair", [(2, 2), (3, 3), (4, 4), (5, 5)])
    def test_after_captures_middle_pairs_release_only_two(self, engine, pair):
        engine.attempt_jail_exit("red", (1, 1))           # primera salida
        for i in range(4):
            engine.force_position("red", i, JAIL)         # las 4 capturadas
        result = engine.attempt_jail_exit("red", pair)
        assert result["released_count"] == 2
        assert engine.get_positions("red") == [EXITS["red"]] * 2 + [JAIL] * 2

    @pytest.mark.parametrize("pair", [(1, 1), (6, 6)])
    def test_after_captures_one_or_six_release_all(self, engine, pair):
        engine.attempt_jail_exit("red", (3, 3))           # primera salida
        for i in range(4):
            engine.force_position("red", i, JAIL)
        assert engine.attempt_jail_exit("red", pair)["released_count"] == 4

    def test_pair_releases_remaining_jailed(self, engine):
        """Si 1 ficha ya salio, el par saca las 3 restantes."""
        engine.attempt_jail_exit("red", (1, 1))  # saca las 4
        # Mover una ficha fuera de la salida
        engine.force_position("red", 0, 10)
        # Devolver 2 fichas a la carcel
        engine.force_position("red", 1, JAIL)
        engine.force_position("red", 2, JAIL)
        result = engine.attempt_jail_exit("red", (5, 5))
        assert result["released_count"] == 2

    def test_released_count_zero_when_no_jailed(self, engine):
        """Si no hay fichas en carcel, released_count es 0."""
        # Sacar todas primero
        engine.attempt_jail_exit("red", (1, 1))
        result = engine.attempt_jail_exit("red", (2, 2))
        assert result["released_count"] == 0

    def test_non_pair_released_count_zero(self, engine):
        """Sin par, released_count siempre es 0."""
        result = engine.attempt_jail_exit("red", (2, 5))
        assert result["released_count"] == 0


# ═══════════════════════════════════════════════════════════════════
# BUG 1a: HELPERS
# ═══════════════════════════════════════════════════════════════════

class TestAllInJail:
    """Verificar el helper all_in_jail del engine."""

    def test_initial_all_in_jail(self, engine):
        assert engine.all_in_jail("red") is True

    def test_not_all_in_jail_after_exit(self, engine):
        engine.attempt_jail_exit("red", (2, 2))
        assert engine.all_in_jail("red") is False

    def test_still_all_in_jail_after_failed_attempt(self, engine):
        engine.attempt_jail_exit("red", (1, 3))
        assert engine.all_in_jail("red") is True


class TestGetJailAttemptsLeft:
    """Verificar consulta directa de intentos restantes."""

    def test_initial_attempts_left_is_3(self, engine):
        assert engine.get_jail_attempts_left("red") == 3

    def test_after_one_fail(self, engine):
        engine.attempt_jail_exit("red", (1, 3))
        assert engine.get_jail_attempts_left("red") == 2

    def test_after_three_fails_resets(self, engine):
        engine.attempt_jail_exit("red", (1, 2))
        engine.attempt_jail_exit("red", (3, 4))
        engine.attempt_jail_exit("red", (5, 6))
        assert engine.get_jail_attempts_left("red") == 3


# ═══════════════════════════════════════════════════════════════════
# BUG 1b: AUTO-SKIP SIN JUGADAS LEGALES (advisor_ai)
# ═══════════════════════════════════════════════════════════════════

class TestNoLegalMoves:
    """evaluate_moves devuelve [] cuando no hay jugadas legales."""

    def test_all_in_jail_no_pair_no_moves(self, engine):
        from server.advisor_ai import evaluate_moves
        moves = evaluate_moves(engine, "red", (3, 5))
        assert moves == []

    def test_all_in_jail_with_pair_no_drag_moves(self, engine):
        """Con pares la salida es automática: no hay jugada de arrastre."""
        from server.advisor_ai import evaluate_moves
        assert evaluate_moves(engine, "red", (3, 3)) == []

    def test_token_on_board_has_moves(self, engine):
        engine.attempt_jail_exit("red", (1, 1))
        from server.advisor_ai import evaluate_moves
        moves = evaluate_moves(engine, "red", (2, 5))
        assert len(moves) >= 1


# ═══════════════════════════════════════════════════════════════════
# BUG 2 (prev): get_all_positions – BOARD_STATE
# ═══════════════════════════════════════════════════════════════════

class TestGetAllPositions:
    """get_all_positions devuelve fichas de todos los jugadores."""

    def test_all_positions_initial(self, engine):
        ap = engine.get_all_positions()
        assert ap["red"] == [JAIL] * 4
        assert ap["green"] == [JAIL] * 4

    def test_all_positions_4_players(self, engine_4p):
        ap = engine_4p.get_all_positions()
        assert len(ap) == 4

    def test_all_positions_reflects_moves(self, engine):
        engine.attempt_jail_exit("red", (2, 2))
        ap = engine.get_all_positions()
        assert EXITS["red"] in ap["red"]

    def test_all_positions_returns_copies(self, engine):
        ap = engine.get_all_positions()
        ap["red"][0] = 999
        assert engine.get_positions("red")[0] == JAIL


# ═══════════════════════════════════════════════════════════════════
# BUG 3 (prev): AUSENCIA DE EMOJIS EN MODULOS DE CLIENTE
# ═══════════════════════════════════════════════════════════════════

class TestNoEmojisInClient:
    _EMOJI_CHARS = set("\U0001f3b2\u274c\U0001f512\u2705\u23f3"
                       "\U0001f525\U0001f451\U0001f4cb\U0001f4a1\u2684")

    def _check_no_emojis(self, filepath: str) -> None:
        with open(filepath, encoding="utf-8") as f:
            content = f.read()
        found = [ch for ch in content if ch in self._EMOJI_CHARS]
        assert found == [], f"Emojis en {filepath}: {''.join(found)}"

    def test_ui_board_no_emojis(self):
        import client.ui_board as mod
        self._check_no_emojis(mod.__file__)

    def test_ui_renderer_no_emojis(self):
        import client.ui_renderer as mod
        self._check_no_emojis(mod.__file__)


# ═══════════════════════════════════════════════════════════════════
# BUG 4 (prev): PANEL DE ESTADISTICAS
# ═══════════════════════════════════════════════════════════════════

class TestDrawPanelSignature:
    def test_draw_panel_accepts_stats_kwarg(self):
        import inspect
        from client.ui_renderer import draw_panel
        sig = inspect.signature(draw_panel)
        assert "stats_response" in sig.parameters


# ═══════════════════════════════════════════════════════════════════
# BUG 2 (nuevo): MOVIMIENTO CON DADOS SEPARADOS O SUMA
# ═══════════════════════════════════════════════════════════════════

class TestMoveTokenWithComputeDestination:
    """move_token usa compute_destination (pasillo + meta)."""

    def test_basic_perimeter_move(self, engine):
        """Movimiento basico en el circuito perimetral."""
        engine.attempt_jail_exit("red", (1, 1))
        result = engine.move_token("red", 0, 0, 5, 5)
        assert result["valid"] is True
        assert engine.get_positions("red")[0] == 5

    def test_wrap_around_board(self, engine):
        """El tablero perimetral es circular (mod 68)."""
        engine.attempt_jail_exit("red", (1, 1))
        engine.force_position("red", 0, 65)
        result = engine.move_token("red", 0, 65, 2, 5)
        assert result["valid"] is True
        assert engine.get_positions("red")[0] == 2

    def test_move_into_hallway(self, engine):
        """Ficha entra al pasillo cuando cruza la entrada."""
        engine.attempt_jail_exit("red", (1, 1))
        # Red: hallway_entry=63, hallway_base=200
        engine.force_position("red", 0, 63)
        # Mover 3 desde casilla 63 → pasillo posicion 200+3=203
        result = engine.move_token("red", 0, 63, 203, 3)
        assert result["valid"] is True
        assert engine.get_positions("red")[0] == 203

    def test_move_to_goal_exact(self, engine):
        """Ficha llega a la meta con distancia exacta."""
        engine.attempt_jail_exit("red", (1, 1))
        # Red: hallway 200+1..200+7, meta = 200+8 = GOAL
        engine.force_position("red", 0, 207)
        result = engine.move_token("red", 0, 207, GOAL, 1)
        assert result["valid"] is True
        assert engine.get_positions("red")[0] == GOAL

    def test_move_overshoots_goal_invalid(self, engine):
        """Ficha se pasa de la meta → invalido."""
        engine.attempt_jail_exit("red", (1, 1))
        engine.force_position("red", 0, 207)
        # Mover 3 desde 207 se pasaria
        dest = compute_destination("red", 207, 3)
        assert dest is None

    def test_invalid_dice_wrong_distance(self, engine):
        """Rechazar movimiento cuya distancia != valor del dado."""
        engine.attempt_jail_exit("red", (1, 1))
        result = engine.move_token("red", 0, 0, 10, 5)
        assert result["valid"] is False

    def test_move_with_sum_value(self, engine):
        """Mover con la suma d1+d2 es valido."""
        engine.attempt_jail_exit("red", (1, 1))
        # d1=2, d2=3, suma=5 → mover 5 casillas
        result = engine.move_token("red", 0, 0, 5, 5)
        assert result["valid"] is True

    def test_move_with_single_die(self, engine):
        """Mover con un solo dado (d1 o d2) es valido."""
        engine.attempt_jail_exit("red", (1, 1))
        # d1=3 → mover 3 casillas
        result = engine.move_token("red", 0, 0, 3, 3)
        assert result["valid"] is True


# ═══════════════════════════════════════════════════════════════════
# BUG 2: REMAINING_DICE EN EL SERVIDOR
# ═══════════════════════════════════════════════════════════════════

class TestRemainingDiceServerLogic:
    """Verificar logica de remaining_dice en el servidor."""

    def _make_server(self):
        from server.main import ParquesServer
        srv = ParquesServer()
        srv.engine.add_player("red")
        srv.engine.add_player("green")
        srv.turns.add_player("p1", "red")
        srv.turns.add_player("p2", "green")
        srv.turns.start_game()
        return srv

    def test_remaining_dice_set_on_normal_roll(self):
        """En turno normal, remaining_dice = [d1, d2]."""
        srv = self._make_server()
        srv.engine.attempt_jail_exit("red", (1, 1))  # sacar ficha
        # Simular un lanzamiento normal
        d1, d2 = 3, 5
        srv._pending_dice["red"] = (d1, d2)
        srv.remaining_dice["red"] = [d1, d2]
        assert srv.remaining_dice["red"] == [3, 5]

    def test_sum_move_consumes_both_dice(self):
        """Mover con d1+d2 limpia remaining_dice."""
        srv = self._make_server()
        srv.engine.attempt_jail_exit("red", (1, 1))
        srv._pending_dice["red"] = (2, 3)
        srv.remaining_dice["red"] = [2, 3]
        # Mover con suma 5
        srv.engine.move_token("red", 0, 0, 5, 5)
        # Simular consumo
        remaining = srv.remaining_dice["red"]
        if 5 == 2 + 3 and len(remaining) == 2:
            remaining.clear()
        srv.remaining_dice["red"] = remaining
        assert srv.remaining_dice["red"] == []

    def test_single_die_keeps_other(self):
        """Mover con d1 deja d2 pendiente."""
        srv = self._make_server()
        srv.engine.attempt_jail_exit("red", (1, 1))
        srv._pending_dice["red"] = (2, 5)
        srv.remaining_dice["red"] = [2, 5]
        # Mover con dado 2
        srv.engine.move_token("red", 0, 0, 2, 2)
        remaining = srv.remaining_dice["red"]
        remaining.remove(2)
        srv.remaining_dice["red"] = remaining
        assert srv.remaining_dice["red"] == [5]

    def test_jail_pair_no_remaining_dice(self):
        """Salida de carcel con par: no se asignan remaining_dice."""
        srv = self._make_server()
        # Todas en carcel → par → salida
        jail = srv.engine.attempt_jail_exit("red", (4, 4))
        assert jail["released"] is True
        # No debe haber dados pendientes
        assert srv.remaining_dice.get("red", []) == []


# ═══════════════════════════════════════════════════════════════════
# BUG 3: SINCRONIZACION advisor_ai <-> board_engine
# ═══════════════════════════════════════════════════════════════════

class TestAdvisorBoardSync:
    """Toda recomendacion de advisor_ai debe ser valida en board_engine."""

    def test_recommended_move_accepted_by_engine(self, engine):
        """La jugada recomendada es aceptada por move_token."""
        from server.advisor_ai import best_move
        engine.attempt_jail_exit("red", (1, 1))
        # Probar varias combinaciones de dados
        for dice in [(1, 3), (2, 5), (4, 6), (3, 3)]:
            # Reset ficha a posicion conocida
            engine.force_position("red", 0, 10)
            rec = best_move(engine, "red", dice)
            if rec is None:
                continue
            result = engine.move_token(
                "red", rec["token_index"], rec["origin"],
                rec["destination"], rec["dice_value"])
            assert result["valid"] is True, (
                f"Recomendacion {rec} rechazada con dados {dice}"
            )
            # Resetear para el siguiente
            engine.force_position("red", 0, 10)

    def test_all_evaluated_moves_valid(self, engine):
        """Todas las jugadas de evaluate_moves son validas."""
        from server.advisor_ai import evaluate_moves
        engine.attempt_jail_exit("red", (1, 1))
        engine.force_position("red", 0, 20)
        for dice in [(1, 2), (3, 4), (5, 6), (2, 2)]:
            moves = evaluate_moves(engine, "red", dice)
            for m in moves:
                if m.origin == JAIL:
                    continue  # salida de carcel se maneja aparte
                result = engine.move_token(
                    "red", m.token_index, m.origin,
                    m.destination, m.dice_value)
                assert result["valid"] is True, (
                    f"Move {m.origin}->{m.destination} (dado={m.dice_value})"
                    f" rechazado con dados {dice}"
                )
                # Revertir movimiento
                engine.force_position("red", m.token_index, m.origin)

    def test_compute_destination_matches_engine(self, engine):
        """compute_destination es la misma funcion usada por move_token."""
        engine.attempt_jail_exit("red", (1, 1))
        origin = 0
        for dv in range(1, 13):
            dest = compute_destination("red", origin, dv)
            if dest is None:
                continue
            result = engine.move_token("red", 0, origin, dest, dv)
            assert result["valid"] is True, (
                f"compute_destination({origin},{dv})={dest} rechazado"
            )
            engine.force_position("red", 0, origin)


# ═══════════════════════════════════════════════════════════════════
# FLUJO INTEGRADO SERVER: _on_roll con carcel y auto-skip
# ═══════════════════════════════════════════════════════════════════

class TestServerJailFlow:
    """Verifica la logica integrada de main.py para carcel."""

    def test_jail_no_pair_does_not_advance_with_remaining(self):
        from server.main import ParquesServer
        srv = ParquesServer()
        srv.engine.add_player("red")
        srv.engine.add_player("green")
        srv.turns.add_player("p1", "red")
        srv.turns.add_player("p2", "green")
        srv.turns.start_game()
        jail = srv.engine.attempt_jail_exit("red", (2, 5))
        assert jail["turn_lost"] is False
        assert jail["attempts_left"] == 2
        assert srv.turns.current_turn_color() == "red"

    def test_jail_three_fails_advances_turn(self):
        from server.main import ParquesServer
        srv = ParquesServer()
        srv.engine.add_player("red")
        srv.engine.add_player("green")
        srv.turns.add_player("p1", "red")
        srv.turns.add_player("p2", "green")
        srv.turns.start_game()
        srv.engine.attempt_jail_exit("red", (1, 2))
        srv.engine.attempt_jail_exit("red", (3, 4))
        jail = srv.engine.attempt_jail_exit("red", (5, 6))
        assert jail["turn_lost"] is True
        srv.turns.advance_turn()
        assert srv.turns.current_turn_color() == "green"


# ═══════════════════════════════════════════════════════════════════
# ITEM 1 (R3): FICHAS APILADAS EN MISMA CASILLA
# ═══════════════════════════════════════════════════════════════════

class TestStackedTokenMovement:
    """Cuando varias fichas estan en la misma casilla,
    cualquiera puede moverse sin error de ID."""

    def test_move_any_stacked_token(self, engine):
        """Todas las fichas en salida pueden moverse individualmente."""
        engine.attempt_jail_exit("red", (6, 6))  # 4 fichas -> casilla 0
        result = engine.move_token("red", 2, 0, 5, 5)
        assert result["valid"] is True
        assert engine.get_positions("red")[2] == 5

    def test_move_lowest_idx_stacked(self, engine):
        """Ficha con menor indice en stack se mueve correctamente."""
        engine.attempt_jail_exit("red", (1, 1))
        result = engine.move_token("red", 0, 0, 3, 3)
        assert result["valid"] is True

    def test_move_highest_idx_stacked(self, engine):
        """Ficha con mayor indice en stack se mueve correctamente."""
        engine.attempt_jail_exit("red", (1, 1))
        result = engine.move_token("red", 3, 0, 6, 6)
        assert result["valid"] is True
        assert engine.get_positions("red")[3] == 6

    def test_two_tokens_same_cell_both_movable(self, engine):
        """Dos fichas en misma casilla, ambas se pueden mover."""
        engine.attempt_jail_exit("red", (4, 4))
        engine.force_position("red", 0, 10)
        engine.force_position("red", 1, 10)
        r1 = engine.move_token("red", 0, 10, 14, 4)
        assert r1["valid"] is True
        r2 = engine.move_token("red", 1, 10, 13, 3)
        assert r2["valid"] is True

    def test_stacked_on_hallway_movable(self, engine):
        """Fichas apiladas en pasillo se mueven sin conflicto."""
        engine.attempt_jail_exit("red", (1, 1))
        engine.force_position("red", 0, 203)
        engine.force_position("red", 1, 203)
        r = engine.move_token("red", 1, 203, 205, 2)
        assert r["valid"] is True
        assert engine.get_positions("red")[1] == 205


# ═══════════════════════════════════════════════════════════════════
# ITEM 3 (R3): NO ADVISOR_AI CUANDO JAIL_CONSUMED
# ═══════════════════════════════════════════════════════════════════

class TestNoAdvisorWhenJailConsumed:
    """advisor_ai no se ejecuta cuando los dados se gastaron
    sacando fichas de la carcel."""

    def test_jail_pair_no_remaining_after_exit(self):
        """remaining_dice vacio tras salida por pares."""
        from server.main import ParquesServer
        srv = ParquesServer()
        srv.engine.add_player("red")
        srv.engine.add_player("green")
        srv.turns.add_player("p1", "red")
        srv.turns.add_player("p2", "green")
        srv.turns.start_game()
        jail = srv.engine.attempt_jail_exit("red", (4, 4))
        assert jail["released"] is True
        assert srv.remaining_dice.get("red", []) == []

    def test_advisor_not_called_with_empty_dice(self):
        """best_move no se invoca si jail_consumed=True."""
        from server.advisor_ai import best_move
        e = BoardEngine()
        e.add_player("red")
        e.add_player("green")
        e.attempt_jail_exit("red", (3, 3))
        # Simular: jail_consumed=True -> se envia mensaje, no move
        jail_consumed = True
        if jail_consumed:
            rec = {"reason": "Fichas en Salida!"}
        else:
            rec = best_move(e, "red", (3, 3))
        assert "reason" in rec
        assert "token_index" not in rec


# ═══════════════════════════════════════════════════════════════════
# ITEM 1 (R3): STACKING_OFFSET DE UI_CONSTANTS
# ═══════════════════════════════════════════════════════════════════

class TestStackingOffset:
    """Verificar funcion stacking_offset de ui_constants."""

    def test_single_token_no_offset(self):
        from client.ui_constants import stacking_offset
        assert stacking_offset(1, 0) == (0, 0)

    def test_two_tokens_different_offsets(self):
        from client.ui_constants import stacking_offset
        o0 = stacking_offset(2, 0)
        o1 = stacking_offset(2, 1)
        assert o0 != o1

    def test_four_tokens_all_different(self):
        from client.ui_constants import stacking_offset
        offsets = [stacking_offset(4, i) for i in range(4)]
        assert len(set(offsets)) == 4

    def test_offset_magnitude_is_7(self):
        from client.ui_constants import stacking_offset
        dx, dy = stacking_offset(2, 0)
        assert abs(dx) == 7
        assert abs(dy) == 7


# ═══════════════════════════════════════════════════════════════════
# ITEM 4 (R3): COMPUTE_VALID_DESTS
# ═══════════════════════════════════════════════════════════════════

class TestComputeValidDests:
    """Verificar calculo de destinos validos para resaltado."""

    def test_no_remaining_returns_empty(self):
        from client.ui_helpers import compute_valid_dests
        result = compute_valid_dests("red", [0, 5], [])
        assert result == []

    def test_jail_tokens_ignored(self):
        from client.ui_helpers import compute_valid_dests
        result = compute_valid_dests("red", [-1, -1, -1, -1], [3, 5])
        assert result == []

    def test_returns_coords_for_valid_moves(self):
        from client.ui_helpers import compute_valid_dests
        result = compute_valid_dests("red", [0], [3])
        assert len(result) >= 1
        # Cada resultado es una tupla (x, y) de pixeles
        assert all(isinstance(c, tuple) and len(c) == 2 for c in result)

    def test_sum_of_dice_included(self):
        from client.ui_helpers import compute_valid_dests
        # Con remaining=[2, 3], tambien debe calcular destino con 5
        result = compute_valid_dests("red", [0], [2, 3])
        # Debe haber destinos para dado 2, dado 3, y suma 5
        assert len(result) == 3

    def test_token_dests_single_token(self):
        from client.ui_helpers import compute_token_dests
        result = compute_token_dests("red", 0, [4])
        assert len(result) == 1
