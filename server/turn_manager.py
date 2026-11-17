# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/turn_manager.py – Gestión de turnos con semáforo y bloqueo.
"""
Controla el acceso concurrente a los turnos del juego de Parqués.

* ``threading.Lock()`` protege el estado interno compartido.
* ``threading.Semaphore(1)`` es el «testigo» del turno: solo el
  jugador activo puede adquirirlo y solo una acción suya se ejecuta
  a la vez; los demás jugadores quedan bloqueados.
* ``threading.Condition`` (sobre el mismo lock) despierta al hilo del
  siguiente jugador cuando el turno avanza.
"""
from __future__ import annotations

import threading

_VALID_COLORS: frozenset[str] = frozenset({"red", "green", "yellow", "blue"})
_MAX_PLAYERS: int = 4
_MIN_PLAYERS: int = 2


class TurnManager:
    """Registro de jugadores, inicio de partida y rotación de turnos
    con exclusión mutua por semáforo."""

    def __init__(self) -> None:
        self._players: list[dict[str, str]] = []  # [{username, color}, …]
        self._started: bool = False
        self._turn_index: int = 0

        self._semaphore: threading.Semaphore = threading.Semaphore(1)
        self._lock: threading.Lock = threading.Lock()
        self._holder: str | None = None  # color que posee el semáforo
        self._conditions: dict[str, threading.Condition] = {}

    # ── Registro de jugadores ───────────────────────────────────────

    def add_player(self, username: str, color: str) -> None:
        """Registra un jugador con *username* único y *color* distinto.

        Raises ``ValueError`` (dato inválido/repetido o sala llena) o
        ``RuntimeError`` (la partida ya inició).
        """
        with self._lock:
            if self._started:
                raise RuntimeError("La partida ya inició; no se admiten jugadores.")
            if color not in _VALID_COLORS:
                raise ValueError(f"Color inválido: {color}")
            if not username or not username.strip():
                raise ValueError("El username no puede estar vacío.")
            if len(self._players) >= _MAX_PLAYERS:
                raise ValueError("Ya hay máximo 4 jugadores registrados.")
            if any(p["color"] == color for p in self._players):
                raise ValueError(f"El color ya está ocupado: {color}")
            key = username.casefold()
            if any(p["username"].casefold() == key for p in self._players):
                raise ValueError(f"El nombre «{username}» ya está en uso en la "
                                 "sala (no distingue mayúsculas).")
            self._players.append({"username": username, "color": color})
            self._conditions[color] = threading.Condition(self._lock)

    def remove_player(self, username: str) -> str | None:
        """Quita a *username* (desconexión). Devuelve su color o ``None``.

        Si la partida está en curso, el índice de turno se ajusta para
        que la rotación continúe con el jugador correcto.
        """
        with self._lock:
            idx = next((i for i, p in enumerate(self._players)
                        if p["username"] == username), None)
            if idx is None:
                return None
            color = self._players.pop(idx)["color"]
            self._conditions.pop(color, None)
            if self._holder == color:
                self._holder = None
                self._semaphore.release()
            if self._players:
                if idx < self._turn_index:
                    self._turn_index -= 1
                self._turn_index %= len(self._players)
                self._notify_current()
            else:
                self._turn_index = 0
            return color

    def change_color(self, username: str, color: str) -> None:
        """Cambia el color de *username* en la pre-sala (conserva su puesto)."""
        with self._lock:
            if self._started:
                raise ValueError("La partida ya inició.")
            if color not in _VALID_COLORS:
                raise ValueError(f"Color inválido: {color}")
            if any(p["color"] == color for p in self._players):
                raise ValueError(f"El color ya está ocupado: {color}")
            player = next((p for p in self._players
                           if p["username"] == username), None)
            if player is None:
                raise ValueError(f"Jugador no registrado: {username}")
            self._conditions.pop(player["color"], None)
            player["color"] = color
            self._conditions[color] = threading.Condition(self._lock)

    # ── Orden de turnos ─────────────────────────────────────────────

    def set_turn_order(self, dice_results: dict[str, int]) -> None:
        """Ordena jugadores por puntaje del dado inicial (mayor primero)."""
        with self._lock:
            self._players.sort(key=lambda p: dice_results.get(p["color"], 0),
                               reverse=True)
            self._turn_index = 0

    def set_current(self, color: str) -> None:
        """Da el turno a *color* (fase de tiro inicial) y despierta su hilo."""
        with self._lock:
            idx = next((i for i, p in enumerate(self._players)
                        if p["color"] == color), None)
            if idx is None:
                raise ValueError(f"Color no registrado: {color}")
            self._turn_index = idx
            self._notify_current()

    # ── Inicio de partida ───────────────────────────────────────────

    def start_game(self) -> None:
        """Inicia la partida si hay entre 2 y 4 jugadores."""
        with self._lock:
            if len(self._players) < _MIN_PLAYERS:
                raise ValueError(f"Se requiere mínimo 2 jugadores "
                                 f"(hay {len(self._players)}).")
            self._started = True
            self._turn_index = 0

    def is_game_started(self) -> bool:
        with self._lock:
            return self._started

    # ── Consulta de turno ───────────────────────────────────────────

    def current_turn_color(self) -> str:
        """Color del jugador que tiene el turno activo."""
        with self._lock:
            return self._players[self._turn_index]["color"]

    def get_turn_index(self) -> int:
        with self._lock:
            return self._turn_index

    # ── Adquisición y liberación del turno ──────────────────────────

    def try_acquire_turn(self, color: str) -> bool:
        """Intento NO bloqueante: ``True`` solo si *color* tiene el turno
        y ninguna otra acción está en curso (semáforo libre)."""
        with self._lock:
            if not self._players or \
                    self._players[self._turn_index]["color"] != color:
                return False
            if not self._semaphore.acquire(blocking=False):
                return False
            self._holder = color
            return True

    def acquire_turn(self, color: str) -> None:
        """Bloquea al hilo hasta que sea el turno de *color* y adquiere
        el semáforo (sin busy-wait, vía ``Condition``)."""
        while True:
            with self._lock:
                cond = self._conditions[color]
                while self._players[self._turn_index]["color"] != color:
                    cond.wait()
            # El semáforo se toma FUERA del lock para evitar deadlock.
            self._semaphore.acquire()
            with self._lock:
                if self._players[self._turn_index]["color"] == color:
                    self._holder = color
                    return
            self._semaphore.release()  # el turno cambió mientras esperaba

    def release_turn(self, color: str) -> None:
        """Libera el semáforo tras la acción del jugador *color*."""
        with self._lock:
            if self._holder != color:
                return
            self._holder = None
        self._semaphore.release()

    # ── Avance de turno ─────────────────────────────────────────────

    def advance_turn(self) -> str:
        """Pasa el turno al siguiente jugador (hacia la derecha) y
        despierta su hilo. Devuelve el color del nuevo jugador activo."""
        with self._lock:
            self._turn_index = (self._turn_index + 1) % len(self._players)
            self._notify_current()
            return self._players[self._turn_index]["color"]

    def _notify_current(self) -> None:
        """(Con lock tomado) señaliza al hilo del jugador activo."""
        cond = self._conditions.get(self._players[self._turn_index]["color"])
        if cond is not None:
            cond.notify_all()

    # ── Utilidades ──────────────────────────────────────────────────

    def reset(self) -> None:
        """Vuelve al estado de lobby vacío (fin de partida)."""
        with self._lock:
            self._players.clear()
            self._conditions.clear()
            self._started = False
            self._turn_index = 0
            if self._holder is not None:
                self._holder = None
                self._semaphore.release()

    def player_count(self) -> int:
        with self._lock:
            return len(self._players)

    def get_players(self) -> list[dict[str, str]]:
        with self._lock:
            return [dict(p) for p in self._players]
