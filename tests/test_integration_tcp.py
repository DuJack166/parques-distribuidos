# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_integration_tcp.py – Prueba de integración con sockets TCP.
"""
Verifica que 2 clientes pueden:
  1. Conectarse al servidor TCP.
  2. Registrarse (AUTH_REGISTER → AUTH_OK) y entrar a una sala pública
     (ROOM_JOIN → ROOM_JOINED) eligiendo color (COLOR_SELECT).
  3. Iniciar la partida: en la sala pública cada uno da «Listo para jugar»
     (READY_SET) y tras la cuenta regresiva llega GAME_STARTED.
  4. Sincronizar relojes con Berkeley (SYNC_REQUEST → SYNC_RESULT).
  5. Jugar la fase interactiva de dado inicial: cada jugador lanza en
     su turno de semáforo (INITIAL_DICE, TURN_ORDER).
  6. Jugar un turno sin deadlocks (ROLL_DICE → DICE_RESULT).

Usa sockets reales sobre localhost con un puerto efímero.
"""

from __future__ import annotations

import socket
import threading
import time

import pytest

from server.main import ParquesServer
from client.network_client import NetworkClient as _DesktopClient


class NetworkClient(_DesktopClient):
    """Cliente de red con el flujo actual: crea su cuenta, entra a la
    «Sala Pública #1» y elige su color (el cliente de escritorio usa el
    protocolo anterior; aquí solo se reutiliza su socket y su estado)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._seated = threading.Event()

    def login(self, username, color, password="secreta1"):
        self.username, self.color = username, color
        for mtype, payload in (
                ("AUTH_REGISTER", {"username": username, "password": password}),
                ("ROOM_JOIN", {"room_id": "public-1"}),
                ("COLOR_SELECT", {"color": color}),
                ("READY_SET", {"ready": True})):
            self._send(self._make_msg(mtype, payload))
        self._seated.wait(5)     # sentado con su color, o rechazado

    def request_start(self):
        """Sala pública: no hay «Iniciar partida»; ya dio «Listo» al entrar
        y la partida arranca sola cuando todos lo están."""

    def _handle(self, msg):
        payload = msg.get("payload") or {}
        if msg.get("type") == "LOBBY_STATE":
            self.players = payload.get("players", [])
            if any(p["username"] == self.username and p["color"] == self.color
                   for p in self.players):
                self._seated.set()
        elif msg.get("type") in ("AUTH_FAIL", "ROOM_FAIL"):
            self._seated.set()
        super()._handle(msg)


# ─── Utilidades ─────────────────────────────────────────────────────

def _free_port() -> int:
    """Obtiene un puerto TCP libre asignado por el SO."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_for(predicate, timeout=5.0, step=0.05) -> bool:
    """Espera hasta que *predicate()* sea verdadero o venza el timeout."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(step)
    return predicate()


def _turn_starts(msgs) -> list[dict]:
    return [p for t, p in list(msgs) if t == "TURN_START"]


def _play_initial_roll(c1, c2, msgs1, timeout=12.0) -> bool:
    """Cada cliente pulsa «Lanzar dados» cuando el servidor le da el
    turno de la fase TIRO_INICIAL, hasta recibir TURN_ORDER."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if any(t == "TURN_ORDER" for t, _ in list(msgs1)):
            return True
        starts = _turn_starts(msgs1)
        if starts and starts[-1].get("phase") == "initial":
            n = len(starts)
            (c1 if starts[-1]["color"] == c1.color else c2).roll_dice()
            _wait_for(lambda: len(_turn_starts(msgs1)) > n, timeout=3)
        else:
            time.sleep(0.05)
    return False


# ─── Fixture: servidor + 2 clientes ────────────────────────────────

@pytest.fixture()
def server_and_clients(monkeypatch):
    """Levanta un servidor TCP en un hilo daemon y devuelve
    ``(server, client1, client2, port)``."""
    monkeypatch.setattr("server.ready.COUNTDOWN_S", 0.2)   # cuenta regresiva corta
    port = _free_port()
    srv = ParquesServer(host="127.0.0.1", port=port)

    # Hilo daemon para el accept-loop del servidor
    srv_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv_sock.bind(("127.0.0.1", port))
    srv_sock.listen()

    def _accept_loop():
        while True:
            try:
                conn, addr = srv_sock.accept()
            except OSError:
                break
            t = threading.Thread(target=srv._recv_loop,
                                 args=(conn, addr), daemon=True)
            t.start()

    accept_t = threading.Thread(target=_accept_loop, daemon=True)
    accept_t.start()

    # Mensajes recibidos por cada cliente (para aserciones)
    msgs1: list[tuple[str, dict]] = []
    msgs2: list[tuple[str, dict]] = []

    c1 = NetworkClient(on_message=lambda t, p: msgs1.append((t, p)))
    c2 = NetworkClient(on_message=lambda t, p: msgs2.append((t, p)))

    yield srv, c1, c2, port, msgs1, msgs2

    # Cleanup
    c1.disconnect()
    c2.disconnect()
    srv_sock.close()


# ═══════════════════════════════════════════════════════════════════
# TESTS DE INTEGRACIÓN
# ═══════════════════════════════════════════════════════════════════

class TestConnectionAndAuth:
    """2 clientes se conectan y se registran correctamente."""

    def test_two_clients_connect_and_login(self, server_and_clients):
        srv, c1, c2, port, msgs1, msgs2 = server_and_clients

        c1.connect("127.0.0.1", port)
        c1.login("Alice", "red")
        assert _wait_for(lambda: any(t == "AUTH_OK" for t, _ in msgs1))

        c2.connect("127.0.0.1", port)
        c2.login("Bob", "green")
        assert _wait_for(lambda: any(t == "AUTH_OK" for t, _ in msgs2))

        # Ambos ven al otro jugador
        assert _wait_for(lambda: len(c1.players) >= 1)
        assert _wait_for(lambda: len(c2.players) >= 1)

    def test_duplicate_username_rejected(self, server_and_clients):
        srv, c1, c2, port, msgs1, msgs2 = server_and_clients

        c1.connect("127.0.0.1", port)
        c1.login("Alice", "red")
        assert _wait_for(lambda: any(t == "AUTH_OK" for t, _ in msgs1))

        c2.connect("127.0.0.1", port)
        c2.login("Alice", "green")  # mismo username
        assert _wait_for(lambda: any(t == "AUTH_FAIL" for t, _ in msgs2))


class TestBerkeleySync:
    """Sincronización de relojes con Berkeley al iniciar partida."""

    def test_berkeley_sync_completes(self, server_and_clients):
        srv, c1, c2, port, msgs1, msgs2 = server_and_clients

        c1.connect("127.0.0.1", port)
        c1.login("Alice", "red")
        assert _wait_for(lambda: any(t == "AUTH_OK" for t, _ in msgs1))

        c2.connect("127.0.0.1", port)
        c2.login("Bob", "green")
        assert _wait_for(lambda: any(t == "AUTH_OK" for t, _ in msgs2))

        # Iniciar partida
        c1.request_start()
        assert _wait_for(lambda: c1.game_started, timeout=5)
        assert _wait_for(lambda: c2.game_started, timeout=5)

        # Verificar que ambos recibieron SYNC_RESULT
        assert _wait_for(
            lambda: any(t == "SYNC_RESULT" for t, _ in msgs1), timeout=5,
        )
        assert _wait_for(
            lambda: any(t == "SYNC_RESULT" for t, _ in msgs2), timeout=5,
        )

        # El offset debe ser un número (puede ser ~0 en local)
        assert isinstance(c1.clock_offset, float)
        assert isinstance(c2.clock_offset, float)


class TestInitialDiceAndTurnStart:
    """Ronda de dados inicial y asignación de primer turno."""

    def test_initial_dice_and_turn_order(self, server_and_clients):
        srv, c1, c2, port, msgs1, msgs2 = server_and_clients

        c1.connect("127.0.0.1", port)
        c1.login("Alice", "red")
        assert _wait_for(lambda: any(t == "AUTH_OK" for t, _ in msgs1))

        c2.connect("127.0.0.1", port)
        c2.login("Bob", "green")
        assert _wait_for(lambda: any(t == "AUTH_OK" for t, _ in msgs2))

        c1.request_start()

        # Fase TIRO_INICIAL: el primer anuncio es un turno «initial»
        assert _wait_for(lambda: _turn_starts(msgs1), timeout=8)
        assert _turn_starts(msgs1)[0]["phase"] == "initial"
        assert not any(t == "TURN_ORDER" for t, _ in msgs1)  # no automático
        assert _play_initial_roll(c1, c2, msgs1)
        assert any(t == "INITIAL_DICE" for t, _ in msgs2)

        # Ambos deben recibir TURN_ORDER
        assert _wait_for(
            lambda: any(t == "TURN_ORDER" for t, _ in msgs1), timeout=8,
        )
        assert _wait_for(
            lambda: any(t == "TURN_ORDER" for t, _ in msgs2), timeout=8,
        )

        # Ambos deben recibir TURN_START
        assert _wait_for(
            lambda: any(t == "TURN_START" for t, _ in msgs1), timeout=8,
        )
        assert c1.current_turn in ("red", "green")
        assert c2.current_turn in ("red", "green")
        assert c1.current_turn == c2.current_turn


class TestPlayOneTurnNoPanic:
    """El jugador activo lanza dados sin provocar deadlock."""

    def test_active_player_rolls_dice(self, server_and_clients):
        srv, c1, c2, port, msgs1, msgs2 = server_and_clients

        c1.connect("127.0.0.1", port)
        c1.login("Alice", "red")
        assert _wait_for(lambda: any(t == "AUTH_OK" for t, _ in msgs1))

        c2.connect("127.0.0.1", port)
        c2.login("Bob", "green")
        assert _wait_for(lambda: any(t == "AUTH_OK" for t, _ in msgs2))

        c1.request_start()
        assert _wait_for(lambda: _turn_starts(msgs1), timeout=8)
        assert _play_initial_roll(c1, c2, msgs1)

        # Esperar primer turno oficial
        assert _wait_for(
            lambda: _turn_starts(msgs1)[-1].get("phase") == "game", timeout=5,
        )
        assert _wait_for(
            lambda: c1.current_turn == _turn_starts(msgs1)[-1]["color"],
        )

        # El jugador en turno lanza dados
        if c1.current_turn == "red":
            c1.roll_dice()
            assert _wait_for(
                lambda: any(t == "DICE_RESULT" for t, _ in msgs1),
                timeout=5,
            )
        else:
            c2.roll_dice()
            assert _wait_for(
                lambda: any(t == "DICE_RESULT" for t, _ in msgs2),
                timeout=5,
            )

        # Ambos clientes deben haber recibido el DICE_RESULT
        assert _wait_for(
            lambda: any(t == "DICE_RESULT" for t, _ in msgs1), timeout=3,
        )
        assert _wait_for(
            lambda: any(t == "DICE_RESULT" for t, _ in msgs2), timeout=3,
        )

    def test_wrong_player_roll_rejected(self, server_and_clients):
        srv, c1, c2, port, msgs1, msgs2 = server_and_clients

        c1.connect("127.0.0.1", port)
        c1.login("Alice", "red")
        assert _wait_for(lambda: any(t == "AUTH_OK" for t, _ in msgs1))

        c2.connect("127.0.0.1", port)
        c2.login("Bob", "green")
        assert _wait_for(lambda: any(t == "AUTH_OK" for t, _ in msgs2))

        c1.request_start()
        assert _wait_for(
            lambda: c1.current_turn in ("red", "green"), timeout=8,
        )

        # El jugador que NO tiene el turno intenta lanzar
        if c1.current_turn == "red":
            c2.roll_dice()
            assert _wait_for(
                lambda: any(t == "ERROR" for t, _ in msgs2), timeout=3,
            )
        else:
            c1.roll_dice()
            assert _wait_for(
                lambda: any(t == "ERROR" for t, _ in msgs1), timeout=3,
            )

