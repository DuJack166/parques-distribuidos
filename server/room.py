# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/room.py – Una sala de juego: una partida de Parqués (2-4 jugadores).
"""``GameRoom`` reúne todo el estado de **una** partida: motor del
tablero, ``TurnManager`` (``Semaphore(1)`` + ``Lock`` propios), Bots,
Berkeley, temporizador de turno, chat y recomendador.  El concentrador
(``server/main.py``) crea una sala por cada sala pública, privada o de
Bots y le enruta los mensajes de sus jugadores, de modo que varias
partidas corren a la vez sin compartir estado.

Las reglas viven en los mixins (``lobby``, ``game_setup``, ``game_flow``,
``initial_roll``, ``turn_timer``, ``disconnect``, ``chat``,
``recommend_flow``, ``bot_vote``, ``ready``, ``voice``, ``reconnect``); aquí solo están el estado, el envío y el despacho.
"""
from __future__ import annotations

import os
import threading

from server.board_engine import BoardEngine
from server.bot_vote import BotVoteMixin
from server.bots.bot_manager import BotManager
from server.chat import ChatMixin
from server.disconnect import DisconnectMixin
from server.game_flow import GameFlowMixin
from server.game_setup import GameSetupMixin
from server.initial_roll import InitialRollMixin
from server.lobby import LobbyMixin
from server.protocol import make_msg, send
from server.ready import ReadyMixin
from server.reconnect import ReconnectMixin
from server.recommend_flow import RecommendMixin
from server.stats_db import StatsDB
from server.stats_flow import StatsMixin
from server.turn_manager import TurnManager
from server.turn_timer import TurnTimerMixin
from server.voice import VoiceMixin

_AUTO_TYPES = {"DICE_RESULT", "MOVE_OK", "CROWN_OK", "INITIAL_DICE"}
_DEFAULT_DB = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "data", "parques_stats.db")


def open_stats() -> StatsDB:
    """PostgreSQL si hay ``DATABASE_URL`` (Neon/Supabase); si no, SQLite."""
    return StatsDB(os.getenv("DATABASE_URL")
                   or os.getenv("STATS_DB_PATH", _DEFAULT_DB))


class GameRoom(LobbyMixin, InitialRollMixin, GameSetupMixin, GameFlowMixin,
               DisconnectMixin, ChatMixin, RecommendMixin, TurnTimerMixin,
               BotVoteMixin, ReadyMixin, VoiceMixin, ReconnectMixin, StatsMixin):
    """Sala con una partida.  ``kind`` ∈ ``public``, ``private``, ``bots``."""

    def __init__(self, room_id: str = "sala", kind: str = "private",
                 name: str = "Sala", code: str | None = None, *,
                 stats: StatsDB | None = None, llm=None, port: int | None = None,
                 allow_bots: bool = True, on_change=None) -> None:
        self.room_id, self.kind, self.name, self.code = room_id, kind, name, code
        self.allow_bots, self.on_change = allow_bots, on_change
        self.host: str | None = None   # primer humano en entrar (creador)
        self.port = port if port is not None \
            else int(os.getenv("TCP_PORT", "65432"))   # donde entran los Bots
        self.stats = stats or open_stats()
        self.engine = BoardEngine()
        self.turns = TurnManager()
        self.clients: dict[str, dict] = {}    # username → sesión en la sala
        self._lock = threading.Lock()         # protege clients
        self._state_lock = threading.RLock()  # serializa cambios de estado
        self._sync_responses: dict[str, tuple[float, float]] = {}
        self._sync_event = threading.Event()
        self._pending_dice: dict[str, tuple[int, int]] = {}
        self.remaining_dice: dict[str, list[int]] = {}
        self.pending_crown: dict[str, bool] = {}
        self.sync_info: dict = {}
        self.game_started = False   # sala cerrada a nuevos jugadores
        self.playing = False        # turnos habilitados (tras sync + dados)
        self.phase = "LOBBY"        # LOBBY → SYNC → TIRO_INICIAL → JUEGO
        self._initial: dict = {}
        self._in_action = False
        self._defer_turn_start = False
        self._init_chat()
        self._init_voice()              # chat de voz (señalización WebRTC)
        self._init_reconnect()          # volver tras perder la conexión
        self._init_vote()               # votación de Bots (salas públicas)
        self._init_ready()              # «Listo para jugar» (salas públicas)
        self._init_turn_timer()         # 1:30 por turno (TURN_TIMEOUT_S)
        self._init_ai(llm)              # recomendador + IA generativa
        self.bots = BotManager(self)    # Bots: clientes TCP de este servidor

    # ── Envío ───────────────────────────────────────────────────────

    def _send(self, session: dict, msg: dict) -> None:
        with session["wlock"]:
            send(session["sock"], msg)

    def _bcast(self, msg: dict) -> None:
        """Envía a los jugadores de la sala."""
        if self._auto and msg["type"] in _AUTO_TYPES:
            msg["payload"]["auto"] = True   # jugada hecha por el servidor
        with self._lock:
            targets = list(self.clients.values())
        for s in targets:
            self._send(s, msg)

    _bcast_all = _bcast   # en la sala todos los presentes son jugadores

    def _session_of(self, username: str) -> dict | None:
        with self._lock:
            return self.clients.get(username)

    # ── Despacho de los mensajes de la sala ─────────────────────────

    def _dispatch(self, session: dict, msg: dict) -> None:
        t = msg.get("type", "")
        p = msg.get("payload") or {}
        if not isinstance(p, dict):
            p = {}
        if t == "LOBBY_QUERY":
            self._send(session, make_msg("LOBBY_STATE", self.lobby_state()))
            return
        if t == "STATS_QUERY":  # solo lectura
            self._on_stats(session, p)
            return
        if self._session_of(session["username"] or "") is not session:
            self._send(session, make_msg("ERROR", {
                "reason": "Debes entrar a la sala primero"}))
            return
        handlers = {
            "COLOR_SELECT": lambda: self._on_color(session, p),
            "GAME_START": lambda: self._on_game_start(session),
            "SYNC_RESPONSE": lambda: self._on_sync_response(session, p),
            "ROLL_DICE": lambda: self._turn_action(session, self._do_roll),
            "DRAG_MOVE": lambda: self._turn_action(session, self._do_move, p),
            "CROWN_SELECT": lambda: self._turn_action(session, self._do_crown, p),
            "CHAT_SEND": lambda: self._on_chat(session, p),
            "BOT_ADD": lambda: self._on_bot_add(session, p),
            "BOT_REMOVE": lambda: self._on_bot_remove(session, p),
            "BOT_VOTE_START": lambda: self._on_vote_start(session, p),
            "BOT_VOTE_CAST": lambda: self._on_vote_cast(session, p),
            "READY_SET": lambda: self._on_ready(session, p),
            "VOICE_JOIN": lambda: self._on_voice_join(session),
            "VOICE_LEAVE": lambda: self._on_voice_leave(session),
            "VOICE_SIGNAL": lambda: self._on_voice_signal(session, p),
        }
        handler = handlers.get(t)
        if handler:
            handler()
