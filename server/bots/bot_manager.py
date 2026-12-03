# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/bots/bot_manager.py – Alta y baja de Bots en la pre-sala.
"""``BOT_ADD`` / ``BOT_REMOVE``: en una sala «Jugar con Bots» el jugador
añade de 1 a 3 Bots eligiendo color libre y dificultad.

Cada Bot es un ``BotClient`` (hilo + socket TCP propio) que se conecta
a este mismo servidor y se registra con un **ticket de un solo uso**
guardado en memoria: los Bots no tienen cuenta, contraseña ni token en la
base de datos, y nadie más puede usar su nombre.

``add`` espera (sin tener ningún candado) a que el Bot quede registrado:
quien lo pidió recibe la confirmación o un error claro, y mientras se
conecta su color queda reservado (ni humanos ni otro Bot lo toman, y la
partida no puede iniciar).  Los Bots juegan solo con el motor
matemático: no usan la IA generativa (ni para jugar ni para el chat).
"""
from __future__ import annotations

import logging
import secrets
import threading

from server.ai.policies import DIFFICULTIES
from server.board_rules import VALID_COLORS
from server.bots.bot_client import BotClient
from server.bots.chat_brain import ChatCoordinator
from server.bots.personalities import bot_name

log = logging.getLogger(__name__)
MAX_BOTS: int = 3
MAX_PLAYERS: int = 4
JOIN_TIMEOUT_S: float = 5.0


class BotManager:
    def __init__(self, server) -> None:
        self.server = server
        self.coordinator = ChatCoordinator()
        self._lock = threading.Lock()
        self._bots: dict[str, BotClient] = {}     # color → Bot (o reservado)
        self._tickets: dict[str, dict] = {}

    def count(self) -> int:
        with self._lock:
            return len(self._bots)

    def add(self, color: str, difficulty: str) -> str | None:
        """Crea un Bot.  Devuelve un mensaje de error o ``None``."""
        srv = self.server
        if difficulty not in DIFFICULTIES:
            return "Dificultad inválida (normal o hard)"
        if color not in VALID_COLORS:
            return "Color inválido"
        with srv._state_lock, self._lock:
            if srv.game_started:
                return "La partida ya inició"
            players = srv.turns.get_players()
            if color in self._bots or any(p["color"] == color for p in players):
                return "Ese color ya está ocupado"
            humans = sum(1 for p in players
                         if p["color"] not in self._bots)
            if len(self._bots) >= MAX_BOTS \
                    or humans + len(self._bots) >= MAX_PLAYERS:
                return "La sala ya está completa (máximo 3 Aliens y 4 jugadores)"
            taken = [p["username"] for p in players] + \
                [b.bot_name for b in self._bots.values()]
            name = bot_name(difficulty, taken, srv.stats.user_exists)
            ticket = secrets.token_urlsafe(24)
            self._tickets[ticket] = {"username": name, "color": color,
                                     "difficulty": difficulty}
            bot = BotClient("127.0.0.1", srv.port, name, color, difficulty,
                            ticket, coordinator=self.coordinator,
                            on_exit=self._on_bot_exit)
            self._bots[color] = bot
        bot.start()
        if not bot.joined.wait(JOIN_TIMEOUT_S) or not bot.is_alive():
            self.remove(color)
            log.warning("Bot %s no pudo registrarse", name)
            return "No se pudo conectar el Alien; inténtalo de nuevo"
        log.info("Bot %s (%s, %s) en la sala", name, color, difficulty)
        return None

    def reserved(self, color: str) -> bool:
        """Color tomado por un Bot (aunque aún se esté conectando)."""
        with self._lock:
            return color in self._bots

    def pending(self) -> int:
        """Bots creados que todavía no terminan de registrarse."""
        with self._lock:
            return sum(1 for b in self._bots.values() if not b.joined.is_set())

    def has_ticket(self, ticket: str) -> bool:
        """¿Este ticket lo emitió esta sala? (el concentrador enruta al Bot)."""
        with self._lock:
            return ticket in self._tickets

    def redeem(self, ticket: str, username: str, color: str) -> str | None:
        """Valida el ticket (un solo uso) y devuelve la dificultad."""
        with self._lock:
            info = self._tickets.pop(ticket, None)
        if not info or info["username"] != username or info["color"] != color:
            return None
        return info["difficulty"]

    def remove(self, color: str) -> bool:
        """Desconecta el Bot de *color* (el servidor libera su puesto)."""
        with self._lock:
            bot = self._bots.pop(color, None)
        if bot is None:
            return False
        bot.stop()
        return True

    def clear(self) -> None:
        """Desconecta todos los Bots (fin de partida o sala sin humanos)."""
        with self._lock:
            bots, self._bots = list(self._bots.values()), {}
            self._tickets.clear()
        for bot in bots:
            bot.stop()

    def final_lines(self, winner: str | None) -> list[dict]:
        """Frase de victoria o derrota de cada Bot (va en ``GAME_OVER``)."""
        with self._lock:
            bots = list(self._bots.values())
        out = []
        for bot in bots:
            line = bot.brain.react("win" if bot.bot_name == winner else "lose")
            if winner and line:
                out.append({"username": bot.bot_name, "color": bot.color,
                            "text": line})
        return out

    def _on_bot_exit(self, bot: BotClient) -> None:
        with self._lock:
            if self._bots.get(bot.color) is bot:
                del self._bots[bot.color]
            self._tickets.pop(bot.ticket, None)
