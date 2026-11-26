# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/ai/simulate.py – Partidas simuladas entre políticas (pruebas y torneos).
"""Juega partidas completas con el ``BoardEngine`` real.

Replica el flujo de ``game_flow`` (3 intentos de cárcel, salida
obligatoria con pares, tiro extra, coronación por 3 pares, descarte de
dados) y **valida cada movimiento con el motor**: si una política
propone una jugada ilegal, la simulación falla.  Se usa para medir la
fuerza relativa de los Bots (``tools/bot_tournament.py``) y en tests.
"""
from __future__ import annotations

import random

from server.ai.state import from_engine
from server.board_engine import BoardEngine
from server.board_rules import single_die_turn

MAX_ROLLS: int = 20_000


def play_game(policies: dict, rng: random.Random,
              order: list[str] | None = None) -> dict:
    """Juega hasta que alguien gana.  ``policies``: ``{color: política}``.

    Devuelve ``{winner, rolls, captures: {color: n}}`` (``winner`` es
    ``None`` solo si se alcanza el límite de tiros).
    """
    order = list(order or policies)
    engine = BoardEngine()
    for color in order:
        engine.add_player(color)
    captures = {c: 0 for c in order}
    rolls, turn = 0, 0
    while rolls < MAX_ROLLS:
        color = order[turn % len(order)]
        engine.reset_turn_state(color)
        while rolls < MAX_ROLLS:
            rolls += 1
            if not _roll(engine, order, color, policies[color], rng, captures):
                break
            if engine.has_won(color):
                return {"winner": color, "rolls": rolls, "captures": captures}
        if engine.has_won(color):
            return {"winner": color, "rolls": rolls, "captures": captures}
        turn += 1
    return {"winner": None, "rolls": rolls, "captures": captures}


def _roll(engine: BoardEngine, order, color: str, policy, rng, captures) -> bool:
    """Un lanzamiento de *color*.  ``True`` si conserva el turno."""
    single = single_die_turn(color, engine.get_positions(color))   # SPEC §3
    dice = (rng.randint(1, 6),) if single else (rng.randint(1, 6), rng.randint(1, 6))
    pair = not single and dice[0] == dice[1]
    info = engine.register_dice_roll(color, dice)
    jail = None
    if engine.none_on_board(color):
        jail = engine.attempt_jail_exit(color, dice)
    elif pair and engine.jail_count(color):
        engine.release_from_jail(color, dice)
        jail = {"released": True, "turn_lost": False}
    crownable = engine.crownable_tokens(color)
    if info["crown_reward"] and crownable:
        state = from_engine(engine, order)
        engine.crown_token(color, policy.choose_crown(state, color, crownable))
        return False
    if jail is not None:
        return not jail["turn_lost"]
    plan = policy.choose(from_engine(engine, order), color, dice)
    if plan is None:
        return pair
    for m in plan.moves:
        res = engine.move_token(color, m.token, m.origin, m.dest, m.die)
        if not res["valid"]:
            raise AssertionError(f"Jugada ilegal de {color}: {m} con {dice}")
        captures[color] += int(res["captured"])
    return pair and not engine.has_won(color)


def tournament(make_policies, games: int, seed: int = 0) -> dict:
    """Juega *games* partidas rotando el orden de salida.

    ``make_policies(rng)`` devuelve ``{color: política}``.  Resultado:
    ``{wins: {color: n}, games, avg_rolls}``.
    """
    rng = random.Random(seed)
    wins: dict[str, int] = {}
    total_rolls = 0
    for g in range(games):
        policies = make_policies(rng)
        order = list(policies)
        order = order[g % len(order):] + order[:g % len(order)]
        res = play_game(policies, rng, order)
        total_rolls += res["rolls"]
        if res["winner"]:
            wins[res["winner"]] = wins.get(res["winner"], 0) + 1
    return {"wins": wins, "games": games, "avg_rolls": total_rolls / max(1, games)}
