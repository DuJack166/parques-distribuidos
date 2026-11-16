# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/board_engine.py – Motor del tablero de Parqués colombiano.
"""
Autoridad del servidor: toda validación de movimientos, dados,
capturas y turnos reside aquí. El cliente solo pinta y arrastra.

Geometría y ``compute_destination`` viven en ``server/board_rules.py``
y se re-exportan aquí para mantener la API pública.
"""
from __future__ import annotations

from server.board_rules import (  # noqa: F401  (re-exportados)
    GOAL,
    HALLWAY_LEN,
    JAIL,
    TOKENS_PER_PLAYER as _TOKENS_PER_PLAYER,
    _ALL_SAFE,
    _EXITS,
    _HALLWAY_BASE,
    _HALLWAY_ENTRY,
    _SAFES,
    compute_destination,
    is_hallway_of,
    jail_release_count,
)


class BoardEngine:
    """Motor de reglas del tablero de Parqués (4 jugadores máximo)."""

    COMMON_TRACK_SIZE: int = 68
    HALLWAY_SIZE: int = HALLWAY_LEN

    def __init__(self) -> None:
        self._positions: dict[str, list[int]] = {}   # color → 4 posiciones
        self._pairs_count: dict[str, int] = {}       # pares seguidos en turno
        self._jail_attempts: dict[str, int] = {}     # intentos de cárcel
        self._first_exit_done: dict[str, bool] = {}  # ¿ya salió la 1.ª vez?
        self.MAX_JAIL_ATTEMPTS: int = 3

    # ── Registro de jugadores ───────────────────────────────────────

    def add_player(self, color: str) -> None:
        """Registra un jugador; sus 4 fichas inician en la cárcel."""
        if color not in _EXITS:
            raise ValueError(f"Color inválido: {color}")
        self._positions[color] = [JAIL] * _TOKENS_PER_PLAYER
        self._pairs_count[color] = 0
        self._jail_attempts[color] = 0
        self._first_exit_done[color] = False

    def remove_player(self, color: str) -> None:
        """Elimina un jugador (desconexión); sus fichas salen del tablero."""
        self._positions.pop(color, None)
        self._pairs_count.pop(color, None)
        self._jail_attempts.pop(color, None)
        self._first_exit_done.pop(color, None)

    # ── Consulta de estado ──────────────────────────────────────────

    def get_positions(self, color: str) -> list[int]:
        """Devuelve copia de las posiciones de las 4 fichas."""
        return list(self._positions[color])

    def get_all_positions(self) -> dict[str, list[int]]:
        """Devuelve copia de las posiciones de todos los jugadores."""
        return {c: list(ps) for c, ps in self._positions.items()}

    def all_in_jail(self, color: str) -> bool:
        """¿Todas las fichas de *color* están en la cárcel?"""
        return all(p == JAIL for p in self._positions[color])

    def none_on_board(self, color: str) -> bool:
        """¿0 fichas activas en el recorrido (todas en cárcel o meta, ≥1
        en cárcel)?  Solo entonces hay 3 intentos para sacar pares; con al
        menos una ficha en juego el turno es un lanzamiento normal."""
        ps = self._positions[color]
        return JAIL in ps and all(p in (JAIL, GOAL) for p in ps)

    def has_won(self, color: str) -> bool:
        """¿Las 4 fichas de *color* llegaron a la Meta?"""
        return color in self._positions and all(
            p == GOAL for p in self._positions[color])

    def hallway_start(self, color: str) -> int:
        """Primera casilla del pasillo de color (base + 1)."""
        return _HALLWAY_BASE[color] + 1

    def is_safe_position(self, color: str, position: int) -> bool:
        """¿La posición es inmune a capturas para esta ficha?"""
        return position in _ALL_SAFE or is_hallway_of(color, position)

    # ── Estado de turno ─────────────────────────────────────────────

    def reset_turn_state(self, color: str) -> None:
        """Reinicia pares consecutivos e intentos de cárcel (cambio de turno)."""
        if color in self._positions:
            self._pairs_count[color] = 0
            self._jail_attempts[color] = 0

    def get_jail_attempts_left(self, color: str) -> int:
        """Devuelve cuántos intentos de salida de cárcel le quedan."""
        return self.MAX_JAIL_ATTEMPTS - self._jail_attempts.get(color, 0)

    # ── Salida de cárcel (SPEC §3) ──────────────────────────────────

    def jail_count(self, color: str) -> int:
        """Número de fichas de *color* en la cárcel."""
        return self._positions[color].count(JAIL)

    def jail_release_count(self, color: str, dice: tuple[int, int]) -> int:
        """Fichas que salen **obligatoriamente** con este tiro (solo pares).

        * Primera salida de la partida: cualquier par saca las 4.
        * Tras capturas: 1-1 y 6-6 sacan todas las encarceladas;
          2-2, 3-3, 4-4 y 5-5 sacan máximo 2.
        """
        if dice[0] != dice[1]:
            return 0
        return jail_release_count(self.jail_count(color), dice[0],
                                  self._first_exit_done.get(color, False))

    def release_from_jail(self, color: str, dice: tuple[int, int]) -> list[int]:
        """Saca a la Salida las fichas que exige :meth:`jail_release_count`
        (las de menor índice) y devuelve sus índices.  La Salida es
        casilla protegida, por lo que nunca hay captura."""
        n = self.jail_release_count(color, dice)
        released = [i for i, p in enumerate(self._positions[color])
                    if p == JAIL][:n]
        for i in released:
            self._positions[color][i] = _EXITS[color]
        if released:
            self._first_exit_done[color] = True
        return released

    def first_exit_done(self, color: str) -> bool:
        """¿El jugador ya hizo su primera salida de la cárcel?"""
        return self._first_exit_done.get(color, False)

    def attempt_jail_exit(self, color: str, dice: tuple[int, int]) -> dict:
        """Tiro con todas las fichas disponibles en la cárcel (3 intentos).

        Con pares saca las fichas que marca la regla de presadas.
        Devuelve ``released``, ``released_count``, ``turn_lost`` y
        ``attempts_left``.
        """
        if dice[0] == dice[1]:
            released = len(self.release_from_jail(color, dice))
            self._jail_attempts[color] = 0
            return {"released": released > 0, "released_count": released,
                    "turn_lost": False,
                    "attempts_left": self.MAX_JAIL_ATTEMPTS}

        self._jail_attempts[color] += 1
        turn_lost = self._jail_attempts[color] >= self.MAX_JAIL_ATTEMPTS
        if turn_lost:
            self._jail_attempts[color] = 0
        attempts_left = 0 if turn_lost else (
            self.MAX_JAIL_ATTEMPTS - self._jail_attempts[color])
        return {"released": False, "released_count": 0,
                "turn_lost": turn_lost, "attempts_left": attempts_left}

    # ── Registro de dados (pares consecutivos) ──────────────────────

    def register_dice_roll(self, color: str, dice: tuple[int, int]) -> dict:
        """Registra un lanzamiento y evalúa pares consecutivos.

        Returns ``extra_roll`` (el par da otro tiro) y ``crown_reward``
        (3 pares seguidos → puede coronar una ficha).
        """
        if dice[0] != dice[1]:
            self._pairs_count[color] = 0
            return {"extra_roll": False, "crown_reward": False}

        self._pairs_count[color] += 1
        if self._pairs_count[color] >= 3:
            self._pairs_count[color] = 0
            return {"extra_roll": True, "crown_reward": True}
        return {"extra_roll": True, "crown_reward": False}

    # ── Coronar ficha (premio 3 pares) ──────────────────────────────

    def crownable_tokens(self, color: str) -> list[int]:
        """Índices de fichas que pueden coronarse (ni en cárcel ni en meta)."""
        return [i for i, p in enumerate(self._positions[color])
                if p not in (JAIL, GOAL)]

    def crown_token(self, color: str, token_index: int) -> dict:
        """Envía la ficha seleccionada directamente a la Meta."""
        if self._positions[color][token_index] in (JAIL, GOAL):
            return {"success": False, "reason": "Ficha no elegible"}
        self._positions[color][token_index] = GOAL
        return {"success": True}

    # ── Movimiento validado ─────────────────────────────────────────

    def move_token(self, color: str, token_index: int, origin: int,
                   destination: int, dice_value: int) -> dict:
        """Valida (con ``compute_destination``) y ejecuta un movimiento.

        Returns ``valid`` y ``captured`` (¿se envió un rival a la cárcel?).
        """
        if not 0 <= token_index < _TOKENS_PER_PLAYER:
            return {"valid": False, "captured": False}
        if self._positions[color][token_index] != origin:
            return {"valid": False, "captured": False}

        expected = compute_destination(color, origin, dice_value)
        if expected is None or expected != destination:
            return {"valid": False, "captured": False}

        self._positions[color][token_index] = destination
        captured = False
        if destination != GOAL:
            captured = self._try_capture(color, destination)
        return {"valid": True, "captured": captured}

    def force_position(self, color: str, token_index: int,
                       position: int) -> None:
        """Coloca una ficha en una posición arbitraria (uso en tests).

        Poner una ficha fuera de la cárcel simula que el jugador ya hizo
        su primera salida (las siguientes siguen la regla tras captura)."""
        self._positions[color][token_index] = position
        if position != JAIL:
            self._first_exit_done[color] = True

    # ── Lógica interna de captura ───────────────────────────────────

    def _try_capture(self, moving_color: str, square: int) -> bool:
        """Si hay fichas rivales en *square* y no es seguro, captúralas."""
        if self.is_safe_position(moving_color, square):
            return False
        captured = False
        for rival, positions in self._positions.items():
            # Protección explícita: una ficha en su propio pasillo nunca
            # puede ser capturada (aunque el destino no fuese seguro
            # para quien mueve).
            if rival == moving_color or is_hallway_of(rival, square):
                continue
            for i, pos in enumerate(positions):
                if pos == square:
                    positions[i] = JAIL
                    captured = True
        return captured
