# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/bots/bot_client.py – Bot como cliente TCP real (un hilo por Bot).
"""Cada Bot abre su propio ``socket`` TCP contra el servidor y juega con
el mismo protocolo que un humano (``docs/PROTOCOL.md``): pasa por el
semáforo de turnos, responde a Berkeley y el servidor valida todas sus
jugadas.  Solo conoce la información **pública** que llega por la red:
no accede al motor del servidor ni a su generador aleatorio.

Las decisiones las toma una política de ``server/ai/policies.py``
(Normal u oportunista / Difícil o Expecti-Maxⁿ); el chat, ``ChatBrain``.
"""
from __future__ import annotations

import json
import logging
import os
import socket
import threading
import time
import uuid

from server.ai.policies import make_policy
from server.ai.state import make_state
from server.bots.chat_brain import ChatBrain
from server.bots.events import (describe_dice, describe_move,
                                public_context)
from server.bots.personalities import PERSONALITIES
from server.protocol import send

log = logging.getLogger(__name__)
_MAX_RETRIES = 3


class BotClient(threading.Thread):
    def __init__(self, host: str, port: int, name: str, color: str,
                 difficulty: str, ticket: str, llm=None, coordinator=None,
                 rng=None, delay_ms: float | None = None, on_exit=None) -> None:
        super().__init__(daemon=True, name=f"bot-{color}")
        self.addr, self.bot_name, self.color = (host, port), name, color
        self.difficulty, self.ticket, self.on_exit = difficulty, ticket, on_exit
        self.login = {"bot_ticket": ticket}   # credencial de registro
        self.policy = make_policy(difficulty, rng)
        self.brain = ChatBrain(name, PERSONALITIES[difficulty], llm,
                               coordinator, rng)
        self.delay = (float(os.getenv("BOT_DELAY_MS", "900"))
                      if delay_ms is None else delay_ms) / 1000.0
        self.positions: dict[str, list[int]] = {}
        self.order, self.exited = [], set()
        self.names: dict[str, str] = {}       # color → nombre
        self.turn, self.last_event = "", ""
        self.dice: tuple[int, int] = (0, 0)
        self.remaining: list[int] = []
        self.plan: list = []
        self._sock: socket.socket | None = None
        self._wlock = threading.Lock()
        self._alive, self._retries, self._last_action = True, 0, None
        self._t0, self._ts = time.monotonic(), 0.0

    # ── Red ─────────────────────────────────────────────────────────

    def run(self) -> None:
        try:
            self._sock = socket.create_connection(self.addr, timeout=5)
            self._sock.settimeout(None)
            self._send("AUTH_LOGIN", {"username": self.bot_name,
                                      "color": self.color, **self.login})
            buf = b""
            while self._alive:
                chunk = self._sock.recv(4096)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if line.strip():
                        self._on_line(line)
        except OSError as exc:
            log.info("Bot %s desconectado: %s", self.bot_name, exc)
        except Exception:
            log.exception("Bot %s falló", self.bot_name)
        finally:
            self.stop()
            if self.on_exit:
                self.on_exit(self)

    def stop(self) -> None:
        self._alive = False
        sock, self._sock = self._sock, None
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()

    def _send(self, mtype: str, payload: dict | None = None) -> None:
        sock = self._sock
        if sock is not None:
            with self._wlock:
                send(sock, {"type": mtype, "sender": self.bot_name,
                            "timestamp": time.time(), "payload": payload or {}})

    def _on_line(self, line: bytes) -> None:
        try:
            msg = json.loads(line.decode("utf-8", "replace"))
        except ValueError:
            return
        self._t0, self._ts = time.monotonic(), msg.get("timestamp", 0.0)
        handler = getattr(self, "_h_" + str(msg.get("type", "")).lower(), None)
        if handler:
            handler(msg.get("payload") or {})

    # ── Acciones de juego (con pausa para que se vea la jugada) ─────

    def _act(self, mtype: str, payload: dict | None = None) -> None:
        wait = self.delay - (time.monotonic() - self._t0)
        if wait > 0:
            time.sleep(wait)
        self._last_action = (mtype, payload)
        self._send(mtype, payload)

    def _mine(self) -> bool:
        return self.turn == self.color

    def _state(self):   # solo información pública recibida por la red
        return make_state(self.positions, self.order, self.exited)

    def _set_positions(self, positions: dict | None) -> None:
        if positions:
            self.positions = {c: list(p) for c, p in positions.items()}
            self.exited |= {c for c, p in self.positions.items()
                            if any(x != -1 for x in p)}

    def _play_next(self) -> None:
        """Envía la siguiente jugada del plan (o lo recalcula)."""
        mine = self.positions.get(self.color, [])
        nxt = self.plan[0] if self.plan else None
        ok = nxt is not None and nxt.token < len(mine) \
            and mine[nxt.token] == nxt.origin \
            and (nxt.die in self.remaining or nxt.die == sum(self.remaining))
        if not ok:
            plan = self.policy.choose(self._state(), self.color, self.dice,
                                      self.remaining)
            self.plan = list(plan.moves) if plan else []
        if not self.plan:
            return
        m = self.plan.pop(0)
        self._act("DRAG_MOVE", {"token_index": m.token, "origin": m.origin,
                                "destination": m.dest, "dice_value": m.die})

    # ── Mensajes del servidor ───────────────────────────────────────

    def _h_auth_fail(self, p: dict) -> None:
        log.warning("Bot %s rechazado: %s", self.bot_name, p.get("reason"))
        self._alive = False

    def _h_sync_request(self, p: dict) -> None:   # Berkeley: reloj local
        self._send("SYNC_RESPONSE", {"local_time": time.time()})

    def _h_game_started(self, p: dict) -> None:
        self.names = {x["color"]: x["username"] for x in p.get("players", [])}
        self.order = list(self.names)
        self._say(self.brain.react("greet"))

    def _h_turn_order(self, p: dict) -> None:
        self.order = list(p.get("order") or self.order)

    def _h_board_state(self, p: dict) -> None:
        self._set_positions(p.get("positions"))

    def _h_turn_start(self, p: dict) -> None:
        self.turn, self.remaining, self.plan = p.get("color", ""), [], []
        self._retries = 0
        if self._mine():
            self._act("ROLL_DICE")

    def _h_dice_result(self, p: dict) -> None:
        self._set_positions(p.get("all_positions"))
        self._comment(describe_dice(p, self.color, self.names))
        if p.get("color") != self.color:
            return
        self.dice = tuple(p.get("dice") or (0, 0))
        self.remaining, self.plan = list(p.get("remaining_dice") or []), []
        if p.get("crown_reward"):
            idx = self.policy.choose_crown(self._state(), self.color,
                                           p.get("crownable") or [0])
            self._act("CROWN_SELECT", {"token_index": idx})
        elif self.remaining:
            self._play_next()
        elif not p.get("turn_over"):
            self._act("ROLL_DICE")      # otro intento, salida o pares

    def _h_move_ok(self, p: dict) -> None:
        before = self.positions
        self._set_positions(p.get("positions"))
        self._comment(describe_move(p, before, self.positions, self.color,
                                    self.names))
        if p.get("color") != self.color:
            return
        self.remaining = list(p.get("remaining_dice") or [])
        if self.remaining:
            self._play_next()
        elif p.get("extra_roll"):
            self._act("ROLL_DICE")

    def _h_crown_ok(self, p: dict) -> None:
        self._set_positions(p.get("positions"))
        if p.get("color") == self.color:
            self._comment(("crown", {}, f"{self.bot_name} coronó una ficha"))

    def _h_move_fail(self, p: dict) -> None:
        self._retry(lambda: (self.plan.clear(), self._play_next()))

    def _h_error(self, p: dict) -> None:   # solo el choque transitorio
        if self._last_action and "en curso" in str(p.get("reason", "")):
            self._retry(lambda: self._act(*self._last_action))

    def _retry(self, action) -> None:
        if self._mine() and self._retries < _MAX_RETRIES:
            self._retries += 1
            self._t0 = time.monotonic()
            action()

    def _h_player_left(self, p: dict) -> None:
        color = p.get("color")
        self.positions.pop(color, None)
        self.names.pop(color, None)
        self.order = [c for c in self.order if c != color]

    def _h_game_over(self, p: dict) -> None:
        self._alive = False   # la frase final la incluye el servidor en GAME_OVER

    # ── Chat ────────────────────────────────────────────────────────

    def _say(self, text: str | None) -> None:
        if text:
            self._send("CHAT_SEND", {"text": text,
                                     "client_id": uuid.uuid4().hex})

    def _comment(self, event: tuple | None) -> None:
        if event:
            kind, ctx, self.last_event = event
            self._say(self.brain.react(kind, key=self._ts, **ctx))

    def _h_chat_msg(self, p: dict) -> None:
        if p.get("kind") == "human":
            self.brain.reply(p, public_context(
                self.bot_name, self.names.get(self.turn, ""),
                self.last_event, self.names, self.positions), self._say)
