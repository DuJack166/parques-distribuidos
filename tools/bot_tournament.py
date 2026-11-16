# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tools/bot_tournament.py – Mide la fuerza de los Bots con partidas simuladas.
"""Torneo entre políticas con el ``BoardEngine`` real (sin red).

    python tools/bot_tournament.py                 # 200 partidas, 2 jugadores
    python tools/bot_tournament.py --players 4 --games 100 --budget-ms 50

``--budget-ms`` es el tiempo de búsqueda del Bot Difícil por jugada
(0 = solo evaluación exacta inmediata; el servidor usa ``AI_SEARCH_MS``).
"""
from __future__ import annotations

import argparse
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.ai.policies import HardPolicy, NormalPolicy  # noqa: E402
from server.ai.simulate import tournament  # noqa: E402

COLORS = ["red", "yellow", "blue", "green"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--games", type=int, default=200)
    ap.add_argument("--players", type=int, default=2, choices=(2, 3, 4))
    ap.add_argument("--budget-ms", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    seats = COLORS[:args.players] if args.players > 2 else ["red", "green"]

    def policies(rng: random.Random) -> dict:
        out = {seats[0]: HardPolicy(args.budget_ms)}
        for color in seats[1:]:
            out[color] = NormalPolicy(random.Random(rng.random()))
        return out

    start = time.time()
    res = tournament(policies, args.games, args.seed)
    hard = res["wins"].get(seats[0], 0)
    print(f"{args.games} partidas, {args.players} jugadores "
          f"(Difícil = {seats[0]}, resto Normal), {time.time() - start:.1f} s")
    print(f"  Bot Difícil: {hard} victorias ({100 * hard / args.games:.1f} %); "
          f"al azar sería {100 / args.players:.1f} %")
    print(f"  Victorias por color: {res['wins']}")
    print(f"  Tiros por partida (promedio): {res['avg_rolls']:.0f}")


if __name__ == "__main__":
    main()
