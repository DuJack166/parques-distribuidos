# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/game_flow.py – Turnos: dados, cárcel, movimientos, coronación.
"""Mixin de ``ParquesServer`` con las acciones del jugador en turno.

Cada acción (``ROLL_DICE``, ``DRAG_MOVE``, ``CROWN_SELECT``) se ejecuta
dentro de :meth:`_turn_action`, que adquiere el ``threading.Semaphore``
del ``TurnManager``: solo el jugador activo juega y los demás quedan
bloqueados.  La validación la hace siempre ``BoardEngine``.
"""
from __future__ import annotations

from server.advisor_ai import best_move
from server.board_rules import _EXITS, JAIL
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
        if not self.turns.try_acquire_turn(color):
            mine = self.turns.current_turn_color() == color
            self._send(session, make_msg("ERROR", {
                "reason": "Acción en curso, espera" if mine
                else "Bloqueado por semáforo: no es tu turno"}))
            return
        try:
            with self._state_lock:
                self._in_action, self._defer_turn_start = True, False
                try:
                    fn(session, color, *args)
                finally:
                    self._in_action = False
                deferred = self._defer_turn_start
        finally:
            self.turns.release_turn(color)
        if deferred:  # se anuncia el nuevo turno con el semáforo libre
            self._bcast_turn_start()

    def _advance(self) -> None:
        """Cede el turno al siguiente jugador."""
        with self._state_lock:
            color = self.turns.current_turn_color()
            for d in (self.remaining_dice, self._pending_dice,
                      self.pending_crown):
                d.pop(color, None)
            self.engine.reset_turn_state(color)
            nxt = self.turns.advance_turn()
            self.engine.reset_turn_state(nxt)
            if self._in_action:
                self._defer_turn_start = True
                return
        self._bcast_turn_start()

    def _fail(self, session: dict, reason: str, mtype: str = "MOVE_FAIL") -> None:
        self._send(session, make_msg(mtype, {"reason": reason}))

    # ── ROLL_DICE ───────────────────────────────────────────────────

    def _do_roll(self, session: dict, color: str) -> None:
        if self.pending_crown.get(color):
            return self._fail(session, "Primero elige la ficha a coronar", "ERROR")
        if self.remaining_dice.get(color):
            return self._fail(session, "Aún tienes dados pendientes por mover",
                              "ERROR")
        d1, d2 = self._roll_dice()
        dice, is_pair = (d1, d2), d1 == d2
        self._pending_dice[color] = dice
        ri = self.engine.register_dice_roll(color, dice)
        out = {"color": color, "username": session["username"],
               "dice": [d1, d2], "is_pair": is_pair,
               "extra_roll": ri["extra_roll"], "crown_reward": False,
               "crownable": [], "jail_result": None, "recommendation": None,
               "remaining_dice": [], "no_legal_moves": False,
               "jail_consumed": False, "turn_over": False}

        crownable = self.engine.crownable_tokens(color)
        if ri["crown_reward"] and crownable:
            # Premio por 3 pares seguidos: elegir ficha a coronar
            self.pending_crown[color] = True
            out.update(crown_reward=True, crownable=crownable,
                       recommendation={
                           "category": "crown", "label": "Coronar",
                           "reason": "¡Tres pares seguidos! Elige una ficha "
                                     "para coronarla: conviene la que esté "
                                     "más expuesta o más lejos de la Meta."})
        elif self.engine.none_on_board(color):
            jail = self.engine.attempt_jail_exit(color, dice)
            out["jail_result"] = jail
            if jail["released"]:
                out["jail_consumed"] = True
                msg = (f"¡Pares! {jail['released_count']} ficha(s) a la "
                       "Salida. Lanza de nuevo para mover.")
            elif jail["turn_lost"]:
                out["turn_over"] = True
                msg = "Sin pares en 3 intentos: pierdes el turno."
            else:
                msg = (f"No sacaste pares. Te quedan "
                       f"{jail['attempts_left']} intento(s).")
            out["recommendation"] = {"reason": msg, "category": "jail",
                                     "label": "Salir de cárcel"}
        else:
            rec = best_move(self.engine, color, dice)
            if rec is None:
                out["no_legal_moves"] = True
                out["turn_over"] = not is_pair
                out["recommendation"] = {
                    "category": "none", "label": "Sin jugadas",
                    "reason": "Sin jugadas legales con estos dados. " + (
                        "Lanza de nuevo (pares)." if is_pair
                        else "Turno cedido.")}
            else:
                self.remaining_dice[color] = [d1, d2]
                out["remaining_dice"] = [d1, d2]
                out["recommendation"] = rec

        out["positions"] = self.engine.get_positions(color)
        out["all_positions"] = self.engine.get_all_positions()
        self._bcast(make_msg("DICE_RESULT", out))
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
            # Sacar una ficha de la cárcel consume el par completo
            if not (both and dice[0] == dice[1] and dv == dice[0] + dice[1]
                    and dest == _EXITS[color]):
                return self._fail(session, "Para salir de la cárcel necesitas "
                                  "pares sin usar")
            res = self.engine.exit_jail_token(color, idx)
            used_all = True
        else:
            used_all = both and dv == remaining[0] + remaining[1]
            if not used_all and dv not in remaining:
                return self._fail(session, "Valor de dado no disponible")
            res = self.engine.move_token(color, idx, origin, dest, dv)
        if not res["valid"]:
            return self._fail(session, "Movimiento inválido")

        if used_all:
            remaining.clear()
        else:
            remaining.remove(dv)
        discarded = None
        if remaining and best_move(self.engine, color, dice, remaining) is None:
            discarded = remaining.pop()  # dado sobrante sin jugada legal
        self.remaining_dice[color] = remaining
        rec = best_move(self.engine, color, dice, remaining) if remaining else None
        won = self.engine.has_won(color)
        pair_again = not remaining and dice[0] == dice[1] and not won
        self._bcast(make_msg("MOVE_OK", {
            "color": color, "username": session["username"],
            "token_index": idx, "origin": origin, "destination": dest,
            "positions": self.engine.get_all_positions(),
            "captured": res["captured"], "remaining_dice": list(remaining),
            "discarded_die": discarded, "recommendation": rec,
            "extra_roll": pair_again, "turn_over": not remaining and not pair_again}))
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
