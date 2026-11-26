# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/game_flow.py – Turnos: dados, cárcel, movimientos, coronación.
"""Mixin de ``ParquesServer`` con las acciones del jugador en turno.

Cada acción (``ROLL_DICE``, ``DRAG_MOVE``, ``CROWN_SELECT``) se ejecuta
dentro de :meth:`_turn_action`, que adquiere el ``threading.Semaphore``
del ``TurnManager``: solo el jugador activo juega y los demás quedan
bloqueados.  La validación la hace siempre ``BoardEngine``; la jugada
sugerida llega en privado al jugador en turno (``recommend_flow``).
"""
from __future__ import annotations

from server.ai.state import from_engine, has_legal_move
from server.board_rules import JAIL, single_die_turn
from server.initial_roll import PHASE_INITIAL
from server.protocol import make_msg


def _as_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


class GameFlowMixin:
    """Lógica de turnos del servidor (requiere los atributos de
    ``ParquesServer``)."""

    # ── Envoltura con semáforo ──────────────────────────────────────

    def _turn_action(self, session: dict, fn, *args) -> None:
        color = session["color"]
        initial = self.phase == PHASE_INITIAL
        if not (self.playing or initial):
            self._send(session, make_msg("ERROR", {
                "reason": "La partida aún no ha comenzado"}))
            return
        if initial:  # fase TIRO_INICIAL: solo se permite lanzar
            if fn != self._do_roll:
                self._send(session, make_msg("ERROR", {
                    "reason": "Fase de tiro inicial: solo puedes lanzar "
                              "los dados"}))
                return
            fn = self._do_initial_roll
        if not self._run_turn(color, fn, session, color, *args):
            mine = self.turns.current_turn_color() == color
            self._send(session, make_msg("ERROR", {
                "reason": "Acción en curso, espera" if mine
                else "Bloqueado por semáforo: no es tu turno"}))

    def _run_turn(self, color: str, fn, *args) -> bool:
        """Ejecuta ``fn(*args)`` con el semáforo del turno de *color* (no
        bloqueante).  ``False`` si *color* no tiene el turno o hay otra
        acción en curso.  También lo usa el límite de tiempo (turn_timer)."""
        if not self.turns.try_acquire_turn(color):
            return False
        try:
            with self._state_lock:
                self._in_action, self._defer_turn_start = True, False
                try:
                    fn(*args)
                finally:
                    self._in_action = False
                deferred = self._defer_turn_start
        finally:
            self.turns.release_turn(color)
        if deferred:  # se anuncia el nuevo turno con el semáforo libre
            self._bcast_turn_start()
        return True

    def _advance(self) -> None:
        """Cede el turno al siguiente jugador."""
        with self._state_lock:
            color = self.turns.current_turn_color()
            for d in (self.remaining_dice, self._pending_dice,
                      self.pending_crown):
                d.pop(color, None)
            self.engine.reset_turn_state(color)
            self._invalidate_recommendation()
            nxt = self.turns.advance_turn()
            self.engine.reset_turn_state(nxt)
            if self._in_action:
                self._defer_turn_start = True
                return
        self._bcast_turn_start()

    def _fail(self, session: dict, reason: str, mtype: str = "MOVE_FAIL") -> None:
        if not self._auto:   # el servidor jugando por tiempo no avisa
            self._send(session, make_msg(mtype, {"reason": reason}))

    def _can_move(self, color: str, remaining) -> bool:
        """¿Hay alguna jugada legal con los dados pendientes?"""
        return has_legal_move(from_engine(self.engine), color, remaining)

    # ── ROLL_DICE ───────────────────────────────────────────────────

    def _do_roll(self, session: dict, color: str) -> None:
        if self.pending_crown.get(color):
            return self._fail(session, "Primero elige la ficha a coronar", "ERROR")
        if self.remaining_dice.get(color):
            return self._fail(session, "Aún tienes dados pendientes por mover",
                              "ERROR")
        single = single_die_turn(color, self.engine.get_positions(color))  # SPEC §3: 1 dado
        d1, d2 = self._roll_dice()
        dice = (d1,) if single else (d1, d2)
        is_pair = not single and d1 == d2
        self._pending_dice[color] = dice
        ri = self.engine.register_dice_roll(color, dice)
        out = {"color": color, "username": session["username"],
               "dice": list(dice), "is_pair": is_pair, "single_die": single,
               "extra_roll": ri["extra_roll"], "crown_reward": False,
               "crownable": [], "jail_result": None, "recommendation": None,
               "remaining_dice": [], "no_legal_moves": False,
               "jail_consumed": False, "turn_over": False}

        # Cárcel (SPEC §3): con 0 fichas en juego hay 3 intentos; con
        # pares y fichas encarceladas la salida es obligatoria.
        if self.engine.none_on_board(color):
            jail = self.engine.attempt_jail_exit(color, dice)
        elif is_pair and self.engine.jail_count(color):
            n = len(self.engine.release_from_jail(color, dice))
            jail = {"released": True, "released_count": n, "turn_lost": False,
                    "attempts_left": self.engine.MAX_JAIL_ATTEMPTS}
        else:
            jail = None
        out["jail_result"] = jail

        crownable = self.engine.crownable_tokens(color)
        if ri["crown_reward"] and crownable:
            # Premio por 3 pares seguidos: elegir ficha a coronar
            self.pending_crown[color] = True
            out.update(crown_reward=True, crownable=crownable,
                       jail_consumed=bool(jail and jail["released"]),
                       recommendation={
                           "category": "crown", "label": "Coronar",
                           "reason": "¡Tres pares seguidos! Elige una ficha "
                                     "para coronarla: conviene la que esté "
                                     "más expuesta o más lejos de la Meta."})
        elif jail is not None:
            if jail["released"]:
                out["jail_consumed"] = True
                pair = f"{dice[0]}-{dice[1]}"
                why = "todas" if dice[0] in (1, 6) else f"máximo 2 con {pair}"
                msg = (f"¡Pares {pair}! Salen obligatoriamente "
                       f"{jail['released_count']} ficha(s) a la Salida "
                       f"({why}). Lanza de nuevo para mover.")
            elif jail["turn_lost"]:
                out["turn_over"] = True
                msg = "Sin pares en 3 intentos: pierdes el turno."
            else:
                msg = (f"No sacaste pares. Te quedan "
                       f"{jail['attempts_left']} intento(s).")
            out["recommendation"] = {"reason": msg, "category": "jail",
                                     "label": "Salir de cárcel"}
        elif not self._can_move(color, dice):
            out["no_legal_moves"] = True
            out["turn_over"] = not is_pair
            out["recommendation"] = {
                "category": "none", "label": "Sin jugadas",
                "reason": "Sin jugadas legales con estos dados. " + (
                    "Lanza de nuevo (pares)." if is_pair
                    else "Turno cedido.")}
        else:
            self.remaining_dice[color] = list(dice)
            out["remaining_dice"] = list(dice)

        out["positions"] = self.engine.get_positions(color)
        out["all_positions"] = self.engine.get_all_positions()
        self._bcast(make_msg("DICE_RESULT", out))
        self._schedule_recommendation(session, color)  # privada, al jugador
        if out["turn_over"]:
            self._advance()

    # ── DRAG_MOVE ───────────────────────────────────────────────────

    def _do_move(self, session: dict, color: str, p: dict) -> None:
        idx, origin = _as_int(p.get("token_index")), _as_int(p.get("origin"))
        dest, dv = _as_int(p.get("destination")), _as_int(p.get("dice_value"))
        if None in (idx, origin, dest, dv) or not 0 <= idx < 4:
            return self._fail(session, "Movimiento mal formado")
        remaining = list(self.remaining_dice.get(color, []))
        if not remaining:
            return self._fail(session, "Primero lanza los dados")
        dice = self._pending_dice[color]
        both = len(remaining) == 2

        if origin == JAIL:
            # Las fichas salen de la cárcel solas al sacar pares (ROLL_DICE)
            return self._fail(session, "Las fichas salen de la cárcel "
                              "automáticamente al sacar pares")
        used_all = both and dv == remaining[0] + remaining[1]
        if not used_all and dv not in remaining:
            return self._fail(session, "Valor de dado no disponible")
        # Cada dado se juega por separado, pero la ficha que capturó con
        # un dado se queda: el otro dado va a otra ficha (SPEC §3).
        if self.engine.locked_token(color) == idx:
            return self._fail(session, "Esa ficha capturó con un dado: usa "
                              "el otro dado con otra ficha")
        res = self.engine.move_token(color, idx, origin, dest, dv)
        if not res["valid"]:
            return self._fail(session, "Movimiento inválido")

        if used_all:
            remaining.clear()
        else:
            remaining.remove(dv)
        if res["captured"] and remaining:
            self.engine.lock_token(color, idx)
        discarded = None
        if remaining and not self._can_move(color, remaining):
            discarded = remaining.pop()  # dado sobrante sin jugada legal
        self.remaining_dice[color] = remaining
        won = self.engine.has_won(color)
        pair_again = not remaining and len(dice) == 2 and dice[0] == dice[1] and not won
        self._bcast(make_msg("MOVE_OK", {
            "color": color, "username": session["username"],
            "token_index": idx, "origin": origin, "destination": dest,
            "positions": self.engine.get_all_positions(),
            "captured": res["captured"], "remaining_dice": list(remaining),
            "discarded_die": discarded, "recommendation": None,
            "locked_token": self.engine.locked_token(color) if remaining else None,
            "extra_roll": pair_again, "turn_over": not remaining and not pair_again}))
        self._schedule_recommendation(session, color)
        if won:
            self._finish_game(session["username"], reason="meta")
        elif not remaining and not pair_again:
            self._advance()

    # ── CROWN_SELECT ────────────────────────────────────────────────

    def _do_crown(self, session: dict, color: str, p: dict) -> None:
        if not self.pending_crown.get(color):
            return self._fail(session, "No tienes derecho a coronar", "ERROR")
        idx = _as_int(p.get("token_index"))
        if idx is None or not 0 <= idx < 4:
            return self._fail(session, "Ficha inválida", "ERROR")
        r = self.engine.crown_token(color, idx)
        if not r["success"]:
            return self._fail(session, r.get("reason", "Ficha no elegible"),
                              "ERROR")
        self.pending_crown.pop(color, None)
        self._bcast(make_msg("CROWN_OK", {
            "success": True, "color": color, "token_index": idx,
            "username": session["username"],
            "positions": self.engine.get_all_positions()}))
        if self.engine.has_won(color):
            self._finish_game(session["username"], reason="meta")
        else:
            self._advance()
