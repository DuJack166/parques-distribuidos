# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/ai/recommender.py – Recomendación explicable con el motor Difícil.
"""Convierte el resultado de ``search`` en una recomendación para la UI.

Siempre usa la búsqueda Expecti-Maxⁿ (el nivel más fuerte), sea cual
sea la dificultad de los Bots de la partida.  Todas las cifras
(probabilidad de captura, riesgo antes/después, comparación con otras
opciones) salen del motor; la redacción en lenguaje natural la puede
mejorar después un modelo de lenguaje, pero nunca la decisión.
"""
from __future__ import annotations

from server.ai import explain
from server.ai.dice import TOTAL, hit_mask, hits
from server.ai.evaluate import state_threat
from server.ai.search import Option, SearchResult, search
from server.ai.state import GameState, Plan, _values, legal_moves
from server.board_rules import (_ALL_SAFE, COMMON_TRACK, GOAL, JAIL,
                                is_protected)

ENGINE_NAME = "Expecti-Maxⁿ"
DEPTH_LABEL = {0: "evaluación exacta inmediata",
               1: "respuestas de todos los rivales (36 tiros)",
               2: "rivales + tu siguiente tiro"}


def _capture_chance(state: GameState, color: str) -> float:
    """P(capturar alguna ficha rival con mi próximo tiro) — exacta."""
    mine, mask = state.of(color), 0
    for rival, toks in zip(state.order, state.tokens):
        if rival == color:
            continue
        for sq in set(toks):
            if 0 <= sq < COMMON_TRACK and sq not in _ALL_SAFE:
                mask |= hit_mask(color, mine, sq)
    return mask.bit_count() / TOTAL


def _closest_hits(state: GameState, color: str, square: int) -> int:
    """Tiros (de 36) del rival que más fácil alcanza *square*."""
    if not 0 <= square < COMMON_TRACK or square in _ALL_SAFE:
        return 0
    return max((hits(r, t, square) for r, t in zip(state.order, state.tokens)
                if r != color), default=0)


def plan_metrics(state: GameState, color: str, plan: Plan) -> dict:
    """Cifras del plan: capturas, riesgo antes/después y beneficios."""
    after = plan.state
    moved = {m.token for m in plan.moves}
    before_sq = [state.of(color)[t] for t in moved]
    after_sq = [after.of(color)[t] for t in moved]
    worst = max(after_sq, key=lambda s: state_threat(after, color, s))
    exposed = [p for p in after.of(color) if p not in (JAIL, GOAL)]
    return {
        "captured": list(plan.captured),
        "crowned": sum(1 for m in plan.moves if m.dest == GOAL),
        "safe": all(is_protected(color, s) for s in after_sq),
        "risk_before": max(state_threat(state, color, s) for s in before_sq),
        "risk_after": state_threat(after, color, worst),
        "risk_hits": _closest_hits(after, color, worst),
        "team_risk_after": max((state_threat(after, color, p)
                                for p in exposed), default=0.0),
        "capture_chance_next": _capture_chance(after, color),
        "steps": sum(m.die for m in plan.moves),
        "discarded": plan.discarded,
    }


def _moves_payload(plan: Plan) -> list[dict]:
    return [{"token_index": m.token, "origin": m.origin, "destination": m.dest,
             "dice_value": m.die, "captured": list(m.captured)}
            for m in plan.moves]


def _option_payload(state, color, best: Option, o: Option, rank: int,
                    remaining) -> dict:
    m = plan_metrics(state, color, o.plan)
    comparable = o.searched == best.searched
    return {"rank": rank,
            "summary": explain.short_option(o.plan.moves, remaining),
            "moves": _moves_payload(o.plan),
            "delta": round(best.value - o.value, 1) if comparable else None,
            "risk_after": explain.pct(m["risk_after"]),
            "risk_level": explain.risk_level(m["risk_after"]),
            "captured": m["captured"], "safe": m["safe"],
            "crowned": m["crowned"]}


def build(state: GameState, color: str, result: SearchResult,
          remaining) -> dict:
    """Carga útil de la recomendación (compatible con el formato previo:
    ``token_index, origin, destination, dice_value, reason…`` describen
    la primera jugada del plan)."""
    best = result.options[0]
    plan, first = best.plan, best.plan.moves[0]
    metrics = plan_metrics(state, color, plan)
    n_legal = len(legal_moves(state, color, _values(list(remaining))))
    second = result.options[1] if len(result.options) > 1 else None
    margin = best.value - second.value \
        if second and second.searched == best.searched else None
    category = explain.category_of(plan.moves)
    pct = explain.pct
    advice = explain.advice(plan.moves, color, state.of(color), remaining)
    reason = " ".join(t for t in (
        advice, explain.why(category, metrics, plan.moves),
        explain.discarded_note(plan.discarded)) if t)
    return {
        "token_index": first.token, "origin": first.origin,
        "destination": first.dest, "dice_value": first.die,
        "plan": _moves_payload(plan),
        "category": category, "label": explain.CATEGORY_LABEL[category],
        "summary": advice,
        "reason": reason,
        "risk_level": explain.risk_level(metrics["risk_after"]),
        "risk_text": explain.risk_text(metrics["risk_after"]),
        "explanation_source": "motor",
        "metrics": {
            "captured": metrics["captured"],
            "risk_before": pct(metrics["risk_before"]),
            "risk_after": pct(metrics["risk_after"]),
            "risk_hits": metrics["risk_hits"],
            "team_risk_after": pct(metrics["team_risk_after"]),
            "capture_chance_next": pct(metrics["capture_chance_next"]),
            "steps": metrics["steps"], "safe": metrics["safe"],
            "crowned": metrics["crowned"], "discarded": metrics["discarded"],
        },
        "risk": metrics["risk_hits"],
        "alternatives": n_legal,
        "options": [_option_payload(state, color, best, o, k + 2, remaining)
                    for k, o in enumerate(result.options[1:4])],
        "margin": None if margin is None else round(margin, 1),
        "engine": {"name": ENGINE_NAME, "depth": result.depth,
                   "depth_label": DEPTH_LABEL[result.depth],
                   "plans": len(result.options), "nodes": result.nodes,
                   "ms": round(result.elapsed_ms)},
    }


def recommend(state: GameState, color: str, dice, remaining=None,
              budget_ms: float | None = None) -> dict | None:
    """Mejor jugada con sus cifras (``None`` si no hay jugadas legales)."""
    rem = list(dice) if remaining is None else list(remaining)
    result = search(state, color, dice, rem, budget_ms)
    if result is None:
        return None
    return build(state, color, result, rem)


def facts_for_llm(rec: dict) -> dict:
    """Datos que recibe el modelo de lenguaje para justificar la jugada: la
    que eligió el motor y las mejores que descartó, cada una con lo que logra
    (capturar, coronar, quedar en seguro) y el riesgo que deja.  Sin números
    de casilla ni porcentajes: solo fichas, dados y niveles de riesgo."""
    m = rec["metrics"]
    return {
        "jugada_elegida": {
            "consejo": rec["reason"],
            "tipo_de_jugada": rec["label"],
            "captura": bool(m["captured"]), "corona": bool(m["crowned"]),
            "queda_en_seguro": m["safe"],
            "riesgo_despues": rec["risk_level"],
            "fichas_y_dados": [{"ficha": mv["token_index"] + 1,
                                "dado": mv["dice_value"]} for mv in rec["plan"]],
        },
        "otras_opciones": [
            {"jugada": o["summary"], "captura": bool(o["captured"]),
             "corona": bool(o.get("crowned")), "queda_en_seguro": o["safe"],
             "riesgo_despues": o["risk_level"]}
            for o in rec.get("options", [])],
    }
