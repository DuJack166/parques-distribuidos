# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/ai/state.py – Estado inmutable y planes de turno con las reglas reales.
"""Simulación pura de las reglas del servidor para la búsqueda.

``GameState`` guarda solo información **pública**: posiciones, orden de
turnos y la ficha que capturó con un solo dado (``frozen``).  ``turn_plans``
enumera los planes completos de un tiro tal como los acepta
``game_flow._do_move``: la suma en una ficha, o cada dado por separado
(en cualquier orden, con la misma ficha u otra); un dado sin jugada
legal se descarta.  Las capturas ocurren al **terminar** un movimiento
en una casilla común no protegida; si se capturó con un solo dado, esa
ficha no puede usar el dado restante (SPEC §3).
"""
from __future__ import annotations

from dataclasses import dataclass, replace as _with
from typing import NamedTuple

from server.board_rules import (_ALL_SAFE, _EXITS, COMMON_TRACK, GOAL, JAIL,
                                VALID_COLORS, compute_destination,
                                jail_release_count)


class Move(NamedTuple):
    token: int
    origin: int
    dest: int
    die: int          # valor usado: d1, d2 o d1 + d2
    captured: tuple = ()   # colores enviados a la cárcel


@dataclass(frozen=True)
class GameState:
    """Posiciones por color (en orden de turno) y ficha bloqueada."""
    order: tuple[str, ...]
    tokens: tuple[tuple[int, ...], ...]
    frozen: tuple | None = None    # (color, ficha) que capturó con un dado

    def of(self, color: str) -> tuple[int, ...]:
        return self.tokens[self.order.index(color)]

    def replace(self, changes: dict[str, tuple[int, ...]]) -> "GameState":
        """Nuevo estado con *changes* (sin ficha bloqueada)."""
        tokens = tuple(changes.get(c, t) for c, t in zip(self.order, self.tokens))
        return GameState(self.order, tokens)

    def rivals_after(self, color: str) -> tuple[str, ...]:
        """Rivales en el orden en que jugarán después de *color*."""
        k = self.order.index(color)
        return self.order[k + 1:] + self.order[:k]

    def has_won(self, color: str) -> bool:
        return all(p == GOAL for p in self.of(color))


@dataclass(frozen=True)
class Plan:
    """Jugadas de un tiro completo y el estado resultante."""
    moves: tuple[Move, ...]
    state: GameState
    discarded: int | None = None

    @property
    def captured(self) -> tuple[str, ...]:
        return tuple(c for m in self.moves for c in m.captured)


def make_state(positions: dict[str, list[int]], order=None,
               frozen=None) -> GameState:
    """Construye el estado desde ``{color: [p0..p3]}`` (mensajes públicos).

    *frozen*: ``(color, ficha)`` que capturó con un dado (``MOVE_OK.locked_token``).
    """
    seq = [c for c in (order or VALID_COLORS) if c in positions]
    seq += [c for c in positions if c not in seq]
    return GameState(tuple(seq), tuple(tuple(positions[c]) for c in seq),
                     tuple(frozen) if frozen else None)


def from_engine(engine, order=None) -> GameState:
    pos = engine.get_all_positions()
    frozen = next(((c, engine.locked_token(c)) for c in pos
                   if engine.locked_token(c) is not None), None)
    return make_state(pos, order, frozen)


def none_on_board(tokens) -> bool:
    """¿0 fichas activas y al menos una en la cárcel? (3 intentos)."""
    return JAIL in tokens and all(p in (JAIL, GOAL) for p in tokens)


def _values(remaining) -> list[int]:
    vals = list(dict.fromkeys(remaining))
    if len(remaining) == 2:
        vals.append(remaining[0] + remaining[1])
    return vals


def legal_moves(state: GameState, color: str, values) -> list[tuple[int, int, int]]:
    """``[(ficha, valor, destino)]`` legales para cada valor de dado."""
    out = []
    for idx, origin in enumerate(state.of(color)):
        if origin in (JAIL, GOAL) or state.frozen == (color, idx):
            continue
        for dv in values:
            dest = compute_destination(color, origin, dv)
            if dest is not None:
                out.append((idx, dv, dest))
    return out


def has_legal_move(state: GameState, color: str, remaining) -> bool:
    return bool(legal_moves(state, color, _values(list(remaining))))


def apply_move(state: GameState, color: str, token: int, dv: int,
               dest: int) -> tuple[GameState, Move]:
    """Ejecuta un movimiento ya validado y resuelve la captura."""
    mine = list(state.of(color))
    origin = mine[token]
    mine[token] = dest
    changes = {color: tuple(mine)}
    captured = []
    if dest < COMMON_TRACK and dest not in _ALL_SAFE:
        for rival, toks in zip(state.order, state.tokens):
            if rival != color and dest in toks:
                changes[rival] = tuple(JAIL if p == dest else p for p in toks)
                captured.append(rival)
    return state.replace(changes), Move(token, origin, dest, dv, tuple(captured))


def turn_plans(state: GameState, color: str, dice,
               remaining=None) -> list[Plan]:
    """Planes completos para los dados pendientes (sin duplicar estados).

    Primero las jugadas con la suma (una sola ficha), luego las que
    juegan cada dado por separado.
    """
    rem = list(dice) if remaining is None else list(remaining)
    plans: dict[tuple, Plan] = {}

    def keep(moves, st, discarded=None) -> None:
        st = GameState(st.order, st.tokens)        # el bloqueo dura un tiro
        plans.setdefault(st.tokens, Plan(tuple(moves), st, discarded))

    if len(rem) == 2:
        total = rem[0] + rem[1]
        firsts = legal_moves(state, color, _values(rem))
        for idx, dv, dest in sorted(firsts, key=lambda m: m[1] != total):
            s1, m1 = apply_move(state, color, idx, dv, dest)
            if dv == total or s1.has_won(color):
                keep([m1], s1)
                continue
            other = rem[1] if dv == rem[0] else rem[0]
            if m1.captured:     # capturó con un dado: esa ficha se queda
                s1 = _with(s1, frozen=(color, idx))
            seconds = legal_moves(s1, color, [other])
            if not seconds:
                keep([m1], s1, other)
            for idx2, dv2, dest2 in seconds:
                s2, m2 = apply_move(s1, color, idx2, dv2, dest2)
                keep([m1, m2], s2)
    elif len(rem) == 1:
        for idx, dv, dest in legal_moves(state, color, rem):
            s1, m1 = apply_move(state, color, idx, dv, dest)
            keep([m1], s1)
    return list(plans.values())


def release(state: GameState, color: str, pair_value: int) -> tuple[GameState, int]:
    """Salida obligatoria de la cárcel con un par (regla del servidor)."""
    toks = list(state.of(color))
    n = jail_release_count(toks.count(JAIL), pair_value)
    left = n
    for i, p in enumerate(toks):
        if p == JAIL and left:
            toks[i] = _EXITS[color]
            left -= 1
    return state.replace({color: tuple(toks)}), n


def crown(state: GameState, color: str, token: int) -> GameState:
    toks = list(state.of(color))
    toks[token] = GOAL
    return state.replace({color: tuple(toks)})
