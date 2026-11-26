# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/win_model.py – Modelo de probabilidad de victoria (Laplace + SPEC §5).
"""
Probabilidad de victoria de un jugador registrado.

* **Tasa suavizada (regla de sucesión de Laplace):**
  ``(victorias + 1) / (partidas + 2)``.  Un jugador nuevo parte de 50 %
  y la estimación converge a su tasa real a medida que juega; evita los
  extremos 0 % / 100 % con pocas partidas.
* **En partida (SPEC.md §5):** el *puntaje* ``0.4 · tasa + 0.6 · progreso``
  se sigue mostrando como referencia, pero la probabilidad de **ganar esta
  partida** usa los mismos pesos sobre dos partes que sí son probabilidades
  y suman 100 % entre los jugadores de la sala (``blend``):
  ``P(i) = 0.4 · tasa(i) / Σ tasas + 0.6 · tablero(i)``, donde *tablero* es
  la fracción de partidas simuladas desde la posición actual que gana
  (``server/win_sim.py``).  El progreso promedio de las 4 fichas, en cambio,
  aplanaba todo: con 3 fichas en la Meta y la última cerca daba ≈ 45 %.
"""
from __future__ import annotations

W_HISTORY: float = 0.4
W_PROGRESS: float = 0.6


def laplace_rate(wins: int, matches: int) -> float:
    """Tasa de victorias suavizada con Laplace (0 < r < 1)."""
    wins, matches = max(0, int(wins)), max(0, int(matches))
    return (min(wins, matches) + 1) / (matches + 2)


def win_probability(rate: float, progress: float | None = None) -> float:
    """Probabilidad final: solo la tasa si no está jugando, o la
    combinación SPEC §5 si hay *progress* (0..1) en vivo."""
    if progress is None:
        return rate
    return W_HISTORY * rate + W_PROGRESS * max(0.0, min(1.0, progress))


def normalize(rows: list[dict]) -> list[dict]:
    """P(ganar) de cada jugador de una partida: su puntaje entre la suma de
    todos (suman 100 %).  *rows*: salidas de ``describe`` con progreso."""
    total = sum(r["score"] for r in rows)
    for r in rows:
        r["probability"] = r["score"] / total if total > 0 else 1 / len(rows)
        r["method"] = (f"puntaje {r['score']:.1%} = 0.4 · {r['smoothed_rate']:.1%} (Laplace) "
                       f"+ 0.6 · {r['live_progress']:.1%} (progreso); "
                       f"P = {r['score']:.1%} / {total:.1%} (suma de la sala) = {r['probability']:.1%}")
    return rows


def blend(rows: list[dict], board: dict, games: int) -> list[dict]:
    """P(ganar) en vivo: 0.4 · parte del historial + 0.6 · parte del tablero.

    *rows*: salidas de ``describe`` con ``color``; *board*: ``{color:
    fracción de partidas simuladas que gana}`` (``win_sim.board_shares``)."""
    total_rate = sum(r["smoothed_rate"] for r in rows) or 1.0
    for r in rows:
        hist = r["smoothed_rate"] / total_rate
        sim = board.get(r["color"], 0.0)
        r.update(history_share=hist, board_share=sim, simulations=games,
                 probability=W_HISTORY * hist + W_PROGRESS * sim)
        r["method"] = (f"P = 0.4 · {hist:.1%} (historial: su tasa Laplace {r['smoothed_rate']:.1%} "
                       f"entre las de la sala) + 0.6 · {sim:.1%} (gana {sim:.0%} de {games} partidas "
                       f"simuladas desde aquí) = {r['probability']:.1%}.  Puntaje SPEC (referencia): "
                       f"0.4 · {r['smoothed_rate']:.1%} + 0.6 · {r['live_progress']:.1%} = {r['score']:.1%}")
    return rows


def board_only(row: dict) -> dict:
    """«P(ganar) en vivo»: solo lo que dice el tablero (la fracción de partidas
    simuladas desde la posición actual que gana); el historial no cuenta aquí."""
    sim, games = row["board_share"], row["simulations"]
    return {**row, "probability": sim,
            "method": f"Gana {sim:.1%} de {games} partidas simuladas desde la posición actual"}


def describe(stats: dict, progress: float | None) -> dict:
    """Desglose completo para ``STATS_RESPONSE``/``player_probability``.

    *stats*: salida de ``StatsDB.player_stats``.
    """
    matches, wins = stats["total_matches"], stats["wins"]
    rate = laplace_rate(wins, matches)
    prob = win_probability(rate, progress)
    if progress is None:
        method = (f"Laplace: ({wins} + 1) / ({matches} + 2) = {rate:.1%}")
    else:
        method = (f"0.4 · {rate:.1%} (Laplace) + 0.6 · {progress:.1%} "
                  f"(progreso en vivo) = {prob:.1%}")
    return {"username": stats["username"], "matches": matches, "wins": wins,
            "win_rate": stats["win_rate"], "smoothed_rate": rate,
            "live_progress": progress, "score": prob, "probability": prob,
            "method": method}
