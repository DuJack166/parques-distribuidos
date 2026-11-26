# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/win_model.py – Modelo de probabilidad de victoria (Laplace + SPEC §5).
"""
Probabilidad de victoria de un jugador registrado.

* **Tasa suavizada (regla de sucesión de Laplace):**
  ``(victorias + 1) / (partidas + 2)``.  Un jugador nuevo parte de 50 %
  y la estimación converge a su tasa real a medida que juega; evita los
  extremos 0 % / 100 % con pocas partidas.
* **En partida:** se combina con el progreso de sus 4 fichas según la
  fórmula de SPEC.md §5: ``puntaje = 0.4 · tasa + 0.6 · progreso``.
  Como es una probabilidad de **ganar esta partida**, los puntajes de los
  jugadores de la sala se normalizan para que sumen 100 %:
  ``P(i) = puntaje(i) / Σ puntajes`` (``normalize``).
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
