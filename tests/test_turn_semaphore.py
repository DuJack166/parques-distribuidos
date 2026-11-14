# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_turn_semaphore.py – Pruebas unitarias para turn_manager.py
"""
Valida:
  - La partida solo inicia con mínimo 2 y máximo 4 jugadores de distinto color.
  - Se bloquea el acceso a un 5.° jugador cuando la partida ya inició.
  - El semáforo (threading.Semaphore) bloquea las jugadas de quienes
    no tienen el turno activo.
"""

import threading
import time

import pytest

from server.turn_manager import TurnManager


# ─── Constantes de referencia ───────────────────────────────────────

VALID_COLORS = ("red", "green", "yellow", "blue")


# ─── Fixture ────────────────────────────────────────────────────────

@pytest.fixture
def manager():
    """TurnManager sin jugadores registrados."""
    return TurnManager()


@pytest.fixture
def manager_2p():
    """TurnManager con 2 jugadores (rojo, verde) – mínimo para iniciar."""
    tm = TurnManager()
    tm.add_player("player1", "red")
    tm.add_player("player2", "green")
    return tm


@pytest.fixture
def manager_4p():
    """TurnManager con 4 jugadores – máximo permitido."""
    tm = TurnManager()
    tm.add_player("p1", "red")
    tm.add_player("p2", "green")
    tm.add_player("p3", "yellow")
    tm.add_player("p4", "blue")
    return tm


# ═══════════════════════════════════════════════════════════════════
# 1. REGISTRO Y LÍMITES DE JUGADORES
# ═══════════════════════════════════════════════════════════════════

class TestPlayerRegistration:
    """Mínimo 2, máximo 4 jugadores de distinto color."""

    def test_cannot_start_with_zero_players(self, manager):
        """No se puede iniciar partida sin jugadores."""
        with pytest.raises(ValueError, match="mínimo 2"):
            manager.start_game()

    def test_cannot_start_with_one_player(self, manager):
        """No se puede iniciar partida con un solo jugador."""
        manager.add_player("solo", "red")
        with pytest.raises(ValueError, match="mínimo 2"):
            manager.start_game()

    def test_start_with_two_players(self, manager_2p):
        """2 jugadores: mínimo válido para iniciar."""
        manager_2p.start_game()
        assert manager_2p.is_game_started() is True

    def test_start_with_three_players(self, manager):
        """3 jugadores: inicio válido."""
        manager.add_player("p1", "red")
        manager.add_player("p2", "green")
        manager.add_player("p3", "yellow")
        manager.start_game()
        assert manager.is_game_started() is True

    def test_start_with_four_players(self, manager_4p):
        """4 jugadores: máximo válido para iniciar."""
        manager_4p.start_game()
        assert manager_4p.is_game_started() is True

    def test_reject_fifth_player_before_start(self, manager_4p):
        """No se admite un 5.° jugador (ya hay 4 colores ocupados)."""
        with pytest.raises(ValueError, match="máximo 4"):
            manager_4p.add_player("p5", "red")

    def test_reject_duplicate_color(self, manager):
        """No se admite repetir color."""
        manager.add_player("p1", "red")
        with pytest.raises(ValueError, match="color ya está ocupado"):
            manager.add_player("p2", "red")

    def test_reject_duplicate_username(self, manager):
        """No se admite repetir username."""
        manager.add_player("p1", "red")
        with pytest.raises(ValueError, match="ya está en uso"):
            manager.add_player("p1", "green")

    def test_reject_duplicate_username_case_insensitive(self, manager):
        """«Juan» y «JUAN» son el mismo nombre en la sala."""
        manager.add_player("Juan", "red")
        with pytest.raises(ValueError, match="ya está en uso"):
            manager.add_player("JUAN", "green")

    def test_set_current_gives_turn(self, manager):
        """set_current fija el turno en el color indicado (tiro inicial)."""
        manager.add_player("p1", "red")
        manager.add_player("p2", "green")
        manager.start_game()
        manager.set_current("green")
        assert manager.current_turn_color() == "green"
        assert manager.try_acquire_turn("green")
        assert not manager.try_acquire_turn("red")
        manager.release_turn("green")

    def test_reject_invalid_color(self, manager):
        """Solo se admiten los 4 colores válidos."""
        with pytest.raises(ValueError, match="Color inválido"):
            manager.add_player("p1", "purple")


# ═══════════════════════════════════════════════════════════════════
# 2. BLOQUEO DE ENTRADA TRAS INICIO DE PARTIDA
# ═══════════════════════════════════════════════════════════════════

class TestGameLock:
    """Una vez iniciada la partida, no entran nuevos jugadores."""

    def test_block_new_player_after_start(self, manager_2p):
        """Rechazar 3.er jugador tras iniciar con 2."""
        manager_2p.start_game()
        with pytest.raises(RuntimeError, match="partida ya inició"):
            manager_2p.add_player("late", "yellow")

    def test_block_fifth_player_after_start(self, manager_4p):
        """Rechazar 5.° jugador tras iniciar con 4."""
        manager_4p.start_game()
        with pytest.raises(RuntimeError, match="partida ya inició"):
            manager_4p.add_player("p5", "red")


# ═══════════════════════════════════════════════════════════════════
# 3. TURNO ACTIVO Y ROTACIÓN
# ═══════════════════════════════════════════════════════════════════

class TestTurnRotation:
    """El turno rota y solo el jugador activo puede jugar."""

    def test_first_turn_is_first_registered(self, manager_2p):
        """El turno inicial lo tiene el primer jugador registrado."""
        manager_2p.start_game()
        assert manager_2p.current_turn_color() == "red"

    def test_advance_turn_rotates(self, manager_2p):
        """Avanzar turno pasa al siguiente jugador."""
        manager_2p.start_game()
        manager_2p.advance_turn()
        assert manager_2p.current_turn_color() == "green"

    def test_turn_wraps_around(self, manager_2p):
        """El turno vuelve al primer jugador tras el último."""
        manager_2p.start_game()
        manager_2p.advance_turn()  # → green
        manager_2p.advance_turn()  # → red
        assert manager_2p.current_turn_color() == "red"

    def test_four_player_rotation(self, manager_4p):
        """Rotación completa con 4 jugadores."""
        manager_4p.start_game()
        order = []
        for _ in range(5):
            order.append(manager_4p.current_turn_color())
            manager_4p.advance_turn()
        # Debe repetir el ciclo completo
        assert order == ["red", "green", "yellow", "blue", "red"]


# ═══════════════════════════════════════════════════════════════════
# 4. SEMÁFORO: BLOQUEO DE JUGADAS FUERA DE TURNO
# ═══════════════════════════════════════════════════════════════════

class TestSemaphoreBlocking:
    """El semáforo (threading.Semaphore) bloquea jugadas fuera de turno."""

    def test_acquire_turn_succeeds_for_active_player(self, manager_2p):
        """El jugador con turno activo adquiere el semáforo."""
        manager_2p.start_game()
        assert manager_2p.try_acquire_turn("red") is True
        manager_2p.release_turn("red")

    def test_acquire_turn_fails_for_inactive_player(self, manager_2p):
        """Un jugador sin turno NO puede adquirir el semáforo."""
        manager_2p.start_game()
        assert manager_2p.try_acquire_turn("green") is False

    def test_blocked_player_waits_for_turn(self, manager_2p):
        """Un hilo bloqueado por acquire_turn se desbloquea
        cuando llega su turno."""
        manager_2p.start_game()
        results = {"green_acquired": False, "green_time": 0.0}

        def green_waits():
            t0 = time.monotonic()
            manager_2p.acquire_turn("green")  # bloquea
            results["green_acquired"] = True
            results["green_time"] = time.monotonic() - t0
            manager_2p.release_turn("green")

        t = threading.Thread(target=green_waits)
        t.start()
        time.sleep(0.15)  # dejar que green se bloquee

        # Green todavía no adquirió
        assert results["green_acquired"] is False

        # Red termina su turno → avanza a green
        manager_2p.advance_turn()
        t.join(timeout=2)

        assert results["green_acquired"] is True
        assert results["green_time"] >= 0.1  # estuvo bloqueado

    def test_concurrent_players_serialized(self, manager_4p):
        """4 hilos intentando jugar: solo uno a la vez adquiere."""
        manager_4p.start_game()
        log = []
        lock = threading.Lock()

        def player_action(color):
            manager_4p.acquire_turn(color)
            with lock:
                log.append(f"{color}_start")
            time.sleep(0.05)
            with lock:
                log.append(f"{color}_end")
            manager_4p.release_turn(color)

        threads = []
        for color in VALID_COLORS:
            t = threading.Thread(target=player_action, args=(color,))
            threads.append(t)
            t.start()

        # Dar tiempo a que todos se bloqueen
        time.sleep(0.2)

        # Solo red (turno actual) debería haber empezado
        with lock:
            started = [e for e in log if e.endswith("_start")]
        assert len(started) == 1
        assert started[0] == "red_start"

        # Avanzar turnos para desbloquear a los demás
        for _ in range(3):
            time.sleep(0.1)
            manager_4p.advance_turn()

        for t in threads:
            t.join(timeout=3)

        # Todos deben haber ejecutado
        with lock:
            starts = [e for e in log if e.endswith("_start")]
            ends = [e for e in log if e.endswith("_end")]
        assert len(starts) == 4
        assert len(ends) == 4

    def test_semaphore_is_threading_semaphore(self, manager_2p):
        """Verificar que internamente se usa threading.Semaphore."""
        assert hasattr(manager_2p, '_semaphore')
        assert isinstance(manager_2p._semaphore, threading.Semaphore)

    def test_lock_is_threading_lock(self, manager_2p):
        """Verificar que internamente se usa threading.Lock."""
        assert hasattr(manager_2p, '_lock')
        assert isinstance(manager_2p._lock, type(threading.Lock()))


# ═══════════════════════════════════════════════════════════════════
# 5. SET_TURN_ORDER – Ronda de dado inicial
# ═══════════════════════════════════════════════════════════════════

class TestTurnOrder:
    """El orden de turnos se puede establecer por ronda de dados."""

    def test_set_order_from_dice(self, manager_4p):
        """Fijar orden según resultados de ronda de dados."""
        # blue sacó más, luego yellow, green, red
        dice_results = {"blue": 12, "yellow": 10, "green": 7, "red": 3}
        manager_4p.set_turn_order(dice_results)
        manager_4p.start_game()
        assert manager_4p.current_turn_color() == "blue"



# ═══════════════════════════════════════════════════════════════════
# SEMÁFORO REAL, DESCONEXIONES Y REINICIO (corrección integral)
# ═══════════════════════════════════════════════════════════════════

class TestSemaphoreTokenAndRemoval:
    """El semáforo es el testigo del turno y no es reentrante."""

    def test_start_game_leaves_semaphore_free(self, manager_2p):
        manager_2p.start_game()
        assert manager_2p._semaphore.acquire(blocking=False) is True
        manager_2p._semaphore.release()

    def test_second_action_blocked_until_release(self, manager_2p):
        manager_2p.start_game()
        assert manager_2p.try_acquire_turn("red") is True
        assert manager_2p.try_acquire_turn("red") is False  # acción en curso
        manager_2p.release_turn("red")
        assert manager_2p.try_acquire_turn("red") is True
        manager_2p.release_turn("red")

    def test_release_by_non_holder_is_noop(self, manager_2p):
        manager_2p.start_game()
        assert manager_2p.try_acquire_turn("red") is True
        manager_2p.release_turn("green")
        assert manager_2p.try_acquire_turn("red") is False
        manager_2p.release_turn("red")

    def test_remove_player_frees_color_and_name(self, manager_2p):
        assert manager_2p.remove_player("player1") == "red"
        manager_2p.add_player("player1", "red")
        assert manager_2p.player_count() == 2

    def test_remove_active_player_passes_turn(self, manager_4p):
        manager_4p.start_game()
        manager_4p.remove_player("p1")  # red tenía el turno
        assert manager_4p.current_turn_color() == "green"

    def test_remove_earlier_player_keeps_current(self, manager_4p):
        manager_4p.start_game()
        manager_4p.advance_turn()
        manager_4p.advance_turn()  # turno de yellow
        manager_4p.remove_player("p1")
        assert manager_4p.current_turn_color() == "yellow"

    def test_remove_unknown_returns_none(self, manager_2p):
        assert manager_2p.remove_player("nadie") is None

    def test_reset_reopens_lobby(self, manager_2p):
        manager_2p.start_game()
        manager_2p.try_acquire_turn("red")
        manager_2p.reset()
        assert manager_2p.is_game_started() is False
        assert manager_2p.player_count() == 0
        assert manager_2p._semaphore.acquire(blocking=False) is True
        manager_2p._semaphore.release()

    def test_empty_username_rejected(self, manager):
        with pytest.raises(ValueError):
            manager.add_player("   ", "red")
