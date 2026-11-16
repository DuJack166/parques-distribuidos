# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/ai/explain.py – Explicación técnica (determinista) de una recomendación.
"""Texto en español construido solo con los números del motor.

Es la explicación de respaldo que se muestra de inmediato (y la única
si no hay proveedor de IA generativa).  El modelo de lenguaje, cuando
existe, redacta a partir de los mismos datos (``facts``): nunca decide
la jugada ni aporta cifras propias.
"""
from __future__ import annotations

from server.ai.state import Move
from server.board_rules import _ALL_SAFE, COMMON_TRACK, GOAL

COLOR_ES = {"red": "Rojo", "green": "Verde", "blue": "Azul",
            "yellow": "Amarillo"}
CATEGORY_LABEL = {"crown": "Coronar", "capture": "Captura", "safe": "Seguro",
                  "jail": "Salir de cárcel", "advance": "Avanzar",
                  "none": "Sin jugadas"}


def pct(p: float) -> int:
    return int(round(100 * p))


def names(colors) -> str:
    return ", ".join(COLOR_ES.get(c, c) for c in colors)


def category_of(moves: tuple[Move, ...]) -> str:
    if any(m.dest == GOAL for m in moves):
        return "crown"
    if any(m.captured for m in moves):
        return "capture"
    last = moves[-1].dest
    if last >= COMMON_TRACK or last in _ALL_SAFE:
        return "safe"
    return "advance"


def move_phrase(m: Move) -> str:
    n = m.token + 1
    if m.dest == GOAL:
        return f"Coronar ficha {n}: llega a la Meta con el dado {m.die}"
    if m.captured:
        return (f"Capturar: la ficha {n} cae en la casilla {m.dest} con el "
                f"dado {m.die} y envía a {names(m.captured)} a la cárcel")
    if m.dest >= COMMON_TRACK:
        return (f"Mover la ficha {n} a su pasillo de llegada (dado {m.die}): "
                "allí ningún rival puede capturarla")
    if m.dest in _ALL_SAFE:
        return (f"Mover la ficha {n} a la casilla segura {m.dest} "
                f"(dado {m.die})")
    return f"Avanzar ficha {n} de {m.origin} a {m.dest} (dado {m.die})"


def short_move(m: Move) -> str:
    dest = "Meta" if m.dest == GOAL else \
        f"pasillo {m.dest % 100}" if m.dest >= COMMON_TRACK else str(m.dest)
    extra = f" ✕{names(m.captured)}" if m.captured else ""
    return f"Ficha {m.token + 1}: {m.origin}→{dest} ({m.die}){extra}"


def summary(moves: tuple[Move, ...]) -> str:
    text = "; luego ".join(
        p if i == 0 else p[0].lower() + p[1:]
        for i, p in enumerate(move_phrase(m) for m in moves))
    return text + "."


def benefits(metrics: dict) -> list[str]:
    out = []
    if metrics["crowned"]:
        out.append(f"Corona {metrics['crowned']} ficha(s) en la Meta.")
    if metrics["captured"]:
        out.append(f"Captura a {names(metrics['captured'])} y lo devuelve "
                   "a la cárcel.")
    if metrics["safe"]:
        out.append("La ficha queda en una casilla protegida.")
    if metrics["risk_before"] > metrics["risk_after"]:
        out.append(f"Reduce el riesgo de captura de {pct(metrics['risk_before'])} % "
                   f"a {pct(metrics['risk_after'])} %.")
    if metrics["capture_chance_next"] > 0:
        out.append(f"Deja {pct(metrics['capture_chance_next'])} % de opción de "
                   "capturar en tu próximo tiro.")
    out.append(f"Avanza {metrics['steps']} casilla(s).")
    return out


def risk_sentence(metrics: dict) -> str:
    after, hits = metrics["risk_after"], metrics["risk_hits"]
    if after <= 0:
        return "Sin riesgo: ningún rival puede capturarla en su próximo tiro."
    before = metrics["risk_before"]
    text = (f"Riesgo de captura tras la jugada: {pct(after)} % "
            f"({hits} de 36 tiros del rival más cercano)")
    if before > 0:
        text += f"; antes era {pct(before)} %"
    return text + "."


def comparison_sentence(n_legal: int, margin: float | None) -> str:
    if n_legal <= 1:
        return "Es la única jugada legal."
    text = f"Es la mejor de {n_legal} jugadas legales"
    if margin is not None and margin >= 0.05:
        text += (f": supera a la siguiente opción por {margin:.1f} puntos de "
                 "valor esperado")
    return text + "."


def technical_reason(moves, metrics: dict, n_legal: int,
                     margin: float | None) -> str:
    return " ".join([summary(moves), comparison_sentence(n_legal, margin),
                     risk_sentence(metrics)])
