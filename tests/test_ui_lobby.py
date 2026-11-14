# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_ui_lobby.py – Tests unitarios del lobby (lógica, callbacks).
"""
Verifica la máquina de estados del lobby, callbacks de red, y lógica
de selección de color y login.  Los tests NO llaman a draw() para
evitar dependencia de pygame.font.SysFont() que requiere fc-list.

Para testear hit-detection, se configuran los _rects manualmente
simulando lo que draw() haría.
"""
from __future__ import annotations

import pygame
import pytest

from client.ui_constants import WIN_W, WIN_H
from client.ui_lobby import LobbyScreen


class _FakeNet:
    """Stub mínimo de NetworkClient para tests de lobby."""

    def __init__(self):
        self.players: list[dict] = []
        self.game_started = False
        self._login_called = False
        self._start_called = False
        self._stats_queries: list[str] = []

    def login(self, username, color, pin=""):
        self._login_called = True
        self.last_pin = pin

    def request_start(self):
        self._start_called = True

    def query_stats(self, qt, **kw):
        self._stats_queries.append(qt)


@pytest.fixture(autouse=True)
def _init_pygame():
    pygame.init()
    yield
    pygame.quit()


@pytest.fixture
def lobby():
    net = _FakeNet()
    return LobbyScreen(net)


def _setup_login_rects(lobby):
    """Simula lo que draw() establece para la pantalla de login."""
    cx = WIN_W // 2
    y = 226  # después de label + campo texto + label color
    lobby._color_rects = [
        (pygame.Rect(cx - 180 + i * 92, y, 82, 36), c)
        for i, c in enumerate(("red", "green", "yellow", "blue"))
    ]
    lobby._connect_rect = pygame.Rect(cx - 90, y + 60, 180, 38)


def _setup_sala_rects(lobby):
    """Simula lo que draw() establece para la pantalla de sala."""
    cx = WIN_W // 2
    n = len(lobby.net.players)
    by = 216 + n * 24
    lobby._start_rect = pygame.Rect(cx - 110, by, 220, 38)
    lobby._stats_rect = pygame.Rect(cx - 110, by + 55, 220, 34)


class TestLobbyLogin:
    """Tests de la pantalla de login."""

    def test_initial_state(self, lobby):
        assert not lobby.logged_in
        assert lobby.username == ""
        assert lobby.selected_color == ""

    def test_keyboard_input(self, lobby):
        ev = pygame.event.Event(
            pygame.KEYDOWN, key=pygame.K_a, unicode="a", mod=0)
        lobby.handle_event(ev)
        assert lobby.username == "a"

    def test_backspace_removes(self, lobby):
        lobby.username = "ab"
        ev = pygame.event.Event(
            pygame.KEYDOWN, key=pygame.K_BACKSPACE, unicode="", mod=0)
        lobby.handle_event(ev)
        assert lobby.username == "a"

    def test_max_length_20(self, lobby):
        lobby.username = "a" * 20
        ev = pygame.event.Event(
            pygame.KEYDOWN, key=pygame.K_b, unicode="b", mod=0)
        lobby.handle_event(ev)
        assert len(lobby.username) == 20

    def test_color_click_selects(self, lobby):
        _setup_login_rects(lobby)
        rect, color = lobby._color_rects[0]  # red
        cx, cy = rect.center
        ev = pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, pos=(cx, cy), button=1)
        lobby.handle_event(ev)
        assert lobby.selected_color == color

    def test_color_click_taken_ignored(self, lobby):
        lobby.net.players = [{"color": "red", "username": "X"}]
        _setup_login_rects(lobby)
        rect, color = lobby._color_rects[0]  # red (tomado)
        cx, cy = rect.center
        ev = pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, pos=(cx, cy), button=1)
        lobby.handle_event(ev)
        assert lobby.selected_color == ""

    def test_connect_requires_name_and_color(self, lobby):
        _setup_login_rects(lobby)
        cx, cy = lobby._connect_rect.center
        ev = pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, pos=(cx, cy), button=1)
        lobby.handle_event(ev)
        assert lobby.error_msg == "Ingresa nombre y elige color."
        assert not lobby.logged_in

    def test_connect_success(self, lobby):
        lobby.username = "TestUser"
        lobby.pin = "1234"
        lobby.selected_color = "blue"
        _setup_login_rects(lobby)
        cx, cy = lobby._connect_rect.center
        ev = pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, pos=(cx, cy), button=1)
        lobby.handle_event(ev)
        assert lobby.logged_in
        assert lobby.net._login_called and lobby.net.last_pin == "1234"

    def test_connect_requires_4_digit_pin(self, lobby):
        lobby.username = "TestUser"
        lobby.selected_color = "blue"
        lobby.pin = "12"
        lobby._try_login()
        assert not lobby.logged_in and "PIN" in lobby.error_msg

    def test_tab_switches_to_pin_and_only_digits(self, lobby):
        key = lambda k, u: lobby.handle_event(pygame.event.Event(  # noqa: E731
            pygame.KEYDOWN, key=k, unicode=u, mod=0))
        key(pygame.K_TAB, "\t")
        for ch in "1a23456":
            key(0, ch)
        assert lobby.pin == "1234" and lobby.username == ""

    def test_enter_triggers_login(self, lobby):
        lobby.username = "Player1"
        lobby.pin = "0000"
        lobby.selected_color = "green"
        ev = pygame.event.Event(
            pygame.KEYDOWN, key=pygame.K_RETURN, unicode="", mod=0)
        lobby.handle_event(ev)
        assert lobby.logged_in


class TestLobbySala:
    """Tests de la pantalla de sala (post-login)."""

    def test_start_click_with_enough_players(self, lobby):
        lobby.logged_in = True
        lobby.net.players = [
            {"username": "A", "color": "red"},
            {"username": "B", "color": "blue"},
        ]
        _setup_sala_rects(lobby)
        cx, cy = lobby._start_rect.center
        ev = pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, pos=(cx, cy), button=1)
        lobby.handle_event(ev)
        assert lobby.net._start_called

    def test_start_click_one_player_ignored(self, lobby):
        lobby.logged_in = True
        lobby.net.players = [{"username": "A", "color": "red"}]
        _setup_sala_rects(lobby)
        cx, cy = lobby._start_rect.center
        ev = pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, pos=(cx, cy), button=1)
        lobby.handle_event(ev)
        assert not lobby.net._start_called

    def test_stats_click(self, lobby):
        lobby.logged_in = True
        lobby.net.players = [{"username": "A", "color": "red"}]
        _setup_sala_rects(lobby)
        cx, cy = lobby._stats_rect.center
        ev = pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, pos=(cx, cy), button=1)
        lobby.handle_event(ev)
        assert "top_winners" in lobby.net._stats_queries
        assert "win_probability" in lobby.net._stats_queries

    def test_game_started_returns_game(self, lobby):
        lobby.logged_in = True
        lobby.net.game_started = True
        lobby.net.players = [
            {"username": "A", "color": "red"},
            {"username": "B", "color": "blue"},
        ]
        _setup_sala_rects(lobby)
        cx, cy = lobby._start_rect.center
        ev = pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, pos=(cx, cy), button=1)
        result = lobby.handle_event(ev)
        assert result == "game"


class TestLobbyCallbacks:
    """Tests de callbacks de red."""

    def test_auth_fail_resets(self, lobby):
        lobby.logged_in = True
        lobby.on_message("AUTH_FAIL", {"reason": "Nombre duplicado"})
        assert not lobby.logged_in
        assert "Nombre duplicado" in lobby.error_msg
        assert lobby._input_active

    def test_stats_response(self, lobby):
        lobby.on_message("STATS_RESPONSE", {
            "query_type": "top_winners",
            "results": [{"username": "X", "wins": 5}],
        })
        assert lobby.stats_data is not None
        assert lobby.stats_data["query_type"] == "top_winners"

    def test_unknown_message_ignored(self, lobby):
        lobby.on_message("UNKNOWN_TYPE", {})
        assert not lobby.logged_in
        assert lobby.stats_data is None
