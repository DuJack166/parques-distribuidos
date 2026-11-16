# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/bots/events.py – Eventos de la partida vistos por un Bot (para el chat).
"""Traduce mensajes públicos (``DICE_RESULT``, ``MOVE_OK``) en eventos
comentables: ``(tipo, contexto, descripción)``.

Los tipos coinciden con las claves de ``personalities.*.lines``.  La
descripción en texto se pasa al modelo de lenguaje como «último
evento» cuando un jugador conversa con el Bot.
"""
from __future__ import annotations

from server.ai.dice import TOTAL, hits
from server.board_rules import _ALL_SAFE, COMMON_TRACK, GOAL, JAIL

RISKY_HITS: int = 9   # ≥ 9 de 36 tiros (25 %): jugada arriesgada


def _name(names: dict, color: str) -> str:
    return names.get(color, color)


def describe_dice(p: dict, me: str, names: dict) -> tuple | None:
    """Evento de un ``DICE_RESULT`` visto por el Bot de color *me*."""
    color = p.get("color", "")
    who, mine = _name(names, color), color == me
    jail = p.get("jail_result") or {}
    if p.get("jail_consumed"):
        n = jail.get("released_count", 0)
        return ("my_exit" if mine else "rival_exit", {"rival": who},
                f"{who} sacó pares y sacó {n} ficha(s) de la cárcel")
    if mine and jail.get("turn_lost"):
        return ("my_jail_fail", {}, f"{who} no sacó pares en 3 intentos")
    if p.get("is_pair"):
        return ("my_pair" if mine else "rival_pair", {"rival": who},
                f"{who} sacó pares ({p['dice'][0]}-{p['dice'][1]})")
    return None


def describe_move(p: dict, before: dict, after: dict, me: str,
                  names: dict) -> tuple | None:
    """Evento de un ``MOVE_OK`` (captura, Meta, pasillo, seguro o riesgo)."""
    color, dest = p.get("color", ""), p.get("destination", -1)
    who, mine = _name(names, color), color == me
    if p.get("captured"):
        victims = [c for c in after if c != color
                   and after[c].count(JAIL) > before.get(c, []).count(JAIL)]
        victim = me if me in victims else (victims[0] if victims else "")
        text = f"{who} capturó una ficha de {_name(names, victim)}"
        if mine:
            return ("my_capture", {"rival": _name(names, victim)}, text)
        if victim == me:
            return ("captured_me", {"rival": who}, text)
        return ("saw_capture", {"rival": _name(names, victim)}, text)
    if dest == GOAL:
        return ("my_goal" if mine else "rival_goal", {"rival": who},
                f"{who} coronó una ficha en la Meta")
    if mine:
        if dest >= COMMON_TRACK and p.get("origin", 0) < COMMON_TRACK:
            return ("my_hallway", {}, f"{who} entró a su pasillo de llegada")
        if dest in _ALL_SAFE:
            return ("my_safe", {}, f"{who} llegó a una casilla segura")
        return None
    if 0 <= dest < COMMON_TRACK and dest not in _ALL_SAFE:
        n = hits(me, after.get(me, []), dest)   # tiros con los que la capturo
        if n >= RISKY_HITS:
            pct = round(100 * n / TOTAL)
            return ("rival_risky", {"rival": who, "pct": pct},
                    f"{who} dejó una ficha al alcance de {_name(names, me)} "
                    f"({pct} % de captura)")
    return None


def public_context(me: str, turn_name: str, last_event: str, names: dict,
                   positions: dict) -> dict:
    """Resumen público de la partida para el modelo de lenguaje (chat)."""
    return {"yo": me, "turno_de": turn_name, "ultimo_evento": last_event,
            "jugadores": [
                {"nombre": names.get(c, c),
                 "en_meta": sum(1 for x in pos if x == GOAL),
                 "en_juego": sum(1 for x in pos if x not in (JAIL, GOAL)),
                 "en_carcel": sum(1 for x in pos if x == JAIL)}
                for c, pos in positions.items()]}
