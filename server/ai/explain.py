# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/ai/explain.py – Consejo en lenguaje cotidiano de una recomendación.
"""Texto en español construido solo con datos del motor.

El tablero no muestra números de casilla, así que el consejo habla como
un jugador de parqués: qué ficha (el número que lleva pintado), con qué
dado y para qué (capturar, llegar al seguro, entrar al pasillo, coronar
o avanzar).  El riesgo se resume en un nivel (ninguno/bajo/medio/alto).

Es el texto que se muestra de inmediato (y el único si no hay IA
generativa).  El modelo de lenguaje, cuando existe, solo lo reescribe a
partir de estos mismos datos (``facts``): nunca decide la jugada.
"""
from __future__ import annotations

from server.ai.state import Move
from server.board_rules import (_ALL_SAFE, _EXITS, COMMON_TRACK, GOAL,
                                progress_ratio)

COLOR_ES = {"red": "Rojo", "green": "Verde", "blue": "Azul",
            "yellow": "Amarillo"}
CATEGORY_LABEL = {"crown": "Coronar", "capture": "Captura", "safe": "Seguro",
                  "jail": "Salir de cárcel", "advance": "Avanzar",
                  "none": "Sin jugadas"}
# Riesgo de que capturen la ficha movida en la próxima ronda
_RISK_LEVELS = ((0.10, "bajo"), (0.25, "medio"), (1.01, "alto"))


def pct(p: float) -> int:
    return int(round(100 * p))


def names(colors) -> str:
    return ", ".join(COLOR_ES.get(c, c) for c in colors)


def risk_level(p: float) -> str:
    if p <= 0:
        return "ninguno"
    return next(label for top, label in _RISK_LEVELS if p < top)


def risk_text(p: float) -> str:
    level = risk_level(p)
    return "Sin riesgo de captura" if level == "ninguno" else f"Riesgo {level}"


def category_of(moves: tuple[Move, ...]) -> str:
    if any(m.dest == GOAL for m in moves):
        return "crown"
    if any(m.captured for m in moves):
        return "capture"
    last = moves[-1].dest
    if last >= COMMON_TRACK or last in _ALL_SAFE:
        return "safe"
    return "advance"


def _die_words(die: int, left: list[int]) -> str:
    """«el 3» o «la suma de los dados (7)» (descuenta el dado usado)."""
    if die in left:
        left.remove(die)
        return f"el {die}"
    left.clear()
    return f"la suma de los dados ({die})"


def _clause(m: Move, die: str, token: str, lead: bool) -> str:
    if m.dest == GOAL:
        return f"{die} con {token} para coronarla en la Meta"
    if m.captured:
        return f"{die} con {token} para capturar a {names(m.captured)}"
    if m.dest >= COMMON_TRACK:
        what = "acercarla a la Meta" if m.origin >= COMMON_TRACK else \
            "meterla en tu pasillo, donde nadie la captura"
        return f"{die} con {token} para {what}"
    if m.dest in _EXITS.values():
        return f"{die} con {token} para dejarla protegida en una Salida"
    if m.dest in _ALL_SAFE:
        return f"{die} con {token} para llevarla al seguro"
    return f"{die} para avanzar {token}" + (", la más adelantada" if lead else "")


def _leader(color: str, positions) -> int | None:
    """Índice de la ficha más adelantada en el recorrido común."""
    track = [(progress_ratio(color, p), i) for i, p in enumerate(positions)
             if 0 <= p < COMMON_TRACK]
    return max(track)[1] if len(track) > 1 else None


def advice(moves: tuple[Move, ...], color: str, positions, dice) -> str:
    """«Usa el 3 con la ficha 1 para llevarla al seguro y luego el 4…»."""
    left, parts, prev = list(dice), [], None
    lead = _leader(color, positions)
    for m in moves:
        token = "la misma ficha" if m.token == prev else f"la ficha {m.token + 1}"
        parts.append(_clause(m, _die_words(m.die, left), token,
                             m.token == lead and m.token != prev))
        prev = m.token
    return "Usa " + " y luego ".join(parts) + "."


def why(category: str, metrics: dict, moves: tuple[Move, ...] = ()) -> str:
    """Una razón corta (la más importante) sin cifras."""
    enters = any(m.origin < COMMON_TRACK <= m.dest != GOAL for m in moves)
    before, after = metrics["risk_before"], metrics["risk_after"]
    if category == "crown":
        return "¡Una ficha menos para ganar!"
    if category == "capture":
        return f"{names(metrics['captured'])} vuelve a la cárcel."
    if before - after >= 0.08 and after < 0.10:
        return "Así sacas tu ficha del peligro."
    if metrics["safe"] and not enters:   # el pasillo ya lo dice el consejo
        return "Ahí ningún rival puede capturarla."
    if metrics["capture_chance_next"] >= 0.25:
        return "Además quedas cerca para capturar en tu próximo tiro."
    return ""


def discarded_note(discarded: int | None) -> str:
    return "" if not discarded else \
        f"El {discarded} no tiene jugada legal y se pierde."


def short_option(moves: tuple[Move, ...], dice) -> str:
    """Resumen de una alternativa (sin casillas)."""
    left = list(dice)
    text = " y ".join(_clause(m, _die_words(m.die, left),
                              f"la ficha {m.token + 1}", False) for m in moves)
    return text[:1].upper() + text[1:]
