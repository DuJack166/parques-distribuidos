# Archivo generado con asistencia de IA (Claude Code, Opus 5.5) – Trazabilidad académica.
# server/win_sim.py – Parte «tablero» de P(ganar): simulación Monte Carlo con el motor real.
"""¿Quién gana desde la posición actual?  Se juega el resto de la partida
cientos de veces con el ``BoardEngine`` real (dados al azar, 3 intentos en la
cárcel, salida obligatoria con pares, tiro extra, coronación por 3 pares,
capturas, seguros, llegada exacta y último tramo con un solo dado) y se cuenta
qué fracción gana cada color.  Así una ficha a punto de coronar pesa lo que
debe: con 3 fichas en la Meta y la última cerca, la parte del tablero se
acerca al 100 %, cosa que un promedio lineal del progreso no captura.

Cada jugador simulado elige con una regla rápida y razonable (capturar,
coronar, entrar al pasillo o a un seguro y, si no, avanzar la ficha más
atrasada o una al azar): es una estimación, no la jugada óptima.  El
resultado se guarda por posición: si nada cambió, se reutiliza (y la semilla
sale de la posición, así que no «tiembla» al reabrir las estadísticas).
"""
from __future__ import annotations

import random
import threading
import time
from collections import OrderedDict

from server.board_engine import BoardEngine
from server.board_rules import (GOAL, JAIL, _ALL_SAFE, compute_destination,
                                is_hallway_of, single_die_turn)

BUDGET_S: float = 0.45       # tiempo máximo por cálculo
MAX_GAMES: int = 600         # tope de partidas simuladas
MIN_GAMES: int = 60          # mínimo aunque se pase un poco del tiempo
MAX_ROLLS: int = 4000        # una partida simulada nunca se alarga más
_cache: OrderedDict = OrderedDict()
_lock = threading.Lock()


def _pick(engine: BoardEngine, color: str, values: list[int], locked, rng) -> tuple | None:
    """Mejor (ficha, valor, destino) con una regla rápida, o ``None``."""
    best, best_score = None, -1e9
    for idx, origin in enumerate(engine.get_positions(color)):
        if origin in (JAIL, GOAL) or idx == locked:
            continue
        for dv in values:
            dest = compute_destination(color, origin, dv)
            if dest is None:
                continue
            score = rng.random()                        # desempate al azar
            if dest == GOAL:
                score += 50
            elif is_hallway_of(color, dest):
                score += 20
            elif dest not in _ALL_SAFE and any(
                    dest in ps for c, ps in engine.get_all_positions().items() if c != color):
                score += 40                              # captura
            elif dest in _ALL_SAFE:
                score += 10
            score += dv * 0.5                            # avanzar más
            if score > best_score:
                best, best_score = (idx, dv, dest), score
    return best


def _turn(engine: BoardEngine, color: str, rng) -> bool:
    """Un lanzamiento.  ``True`` si *color* conserva el turno."""
    single = single_die_turn(color, engine.get_positions(color))
    dice = (rng.randint(1, 6),) if single else (rng.randint(1, 6), rng.randint(1, 6))
    pair = not single and dice[0] == dice[1]
    info = engine.register_dice_roll(color, dice)
    if engine.none_on_board(color):
        return not engine.attempt_jail_exit(color, dice)["turn_lost"]
    if pair and engine.jail_count(color):
        engine.release_from_jail(color, dice)
        return True
    crownable = engine.crownable_tokens(color)
    if info["crown_reward"] and crownable:
        engine.crown_token(color, max(crownable, key=lambda i: -engine.get_positions(color)[i]))
        return False
    rem = list(dice)
    while rem:
        values = rem + ([rem[0] + rem[1]] if len(rem) == 2 else [])
        move = _pick(engine, color, values, engine.locked_token(color), rng)
        if move is None:
            break
        idx, dv, dest = move
        res = engine.move_token(color, idx, engine.get_positions(color)[idx], dest, dv)
        if dv not in rem:
            rem.clear()
        else:
            rem.remove(dv)
            if res["captured"] and rem:
                engine.lock_token(color, idx)
        if engine.has_won(color):
            return False
    return pair


def _play(positions: dict, order: list[str], current: str, rng) -> str | None:
    engine = BoardEngine()
    for c in order:
        engine.add_player(c)
        for i, p in enumerate(positions[c]):
            engine.force_position(c, i, p)
    turn = order.index(current)
    for _ in range(MAX_ROLLS):
        color = order[turn % len(order)]
        engine.reset_turn_state(color)
        while _turn(engine, color, rng):
            pass
        if engine.has_won(color):
            return color
        turn += 1
    return None


def board_shares(positions: dict, order: list[str], current: str) -> tuple[dict, int]:
    """``({color: fracción de partidas simuladas que gana}, partidas)``."""
    key = (tuple((c, tuple(positions[c])) for c in order), current)
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    rng = random.Random(hash(key) & 0xFFFFFFFF)
    wins = {c: 0 for c in order}
    games, deadline = 0, time.perf_counter() + BUDGET_S
    while games < MAX_GAMES and (games < MIN_GAMES or time.perf_counter() < deadline):
        winner = _play(positions, order, current, rng)
        games += 1
        if winner:
            wins[winner] += 1
    done = sum(wins.values()) or 1
    result = ({c: wins[c] / done for c in order}, games)
    with _lock:
        _cache[key] = result
        while len(_cache) > 64:
            _cache.popitem(last=False)
    return result
