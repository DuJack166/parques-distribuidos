# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# client/ui_lobby.py – Pantalla de lobby (login, color, sala, estadísticas).
"""
Pantalla inicial que permite ingresar nombre de usuario, elegir color
disponible, ver jugadores conectados, consultar estadísticas (top
ganadores, probabilidad de victoria) e iniciar la partida.

Los Rects de botones se almacenan como atributos de instancia durante
``draw()`` y se reutilizan en ``handle_event()`` para evitar
desalineación de coordenadas.
"""
from __future__ import annotations

import pygame
from client.ui_constants import (
    WIN_W, WIN_H, WHITE, BLACK, GRAY, DGRAY, BG,
    BTN_CLR, BTN_HOV, BTN_DIS, COLOR_MAP, COLOR_LIGHT, COLOR_NAMES,
)

_COLORS_ORDER = ("red", "green", "yellow", "blue")


class LobbyScreen:
    """Gestiona la pantalla de lobby antes de iniciar partida."""

    def __init__(self, net_client) -> None:
        self.net = net_client
        self.username = ""
        self.pin = ""              # PIN de 4 dígitos de la cuenta
        self._focus = "name"       # campo activo: "name" | "pin" (Tab)
        self.selected_color = ""
        self.logged_in = False
        self.error_msg = ""
        self.stats_data: dict | None = None
        self._input_active = True
        self._blink = 0
        # Rects calculados en draw() y usados en handle_event()
        self._color_rects: list[tuple[pygame.Rect, str]] = []
        self._connect_rect = pygame.Rect(0, 0, 0, 0)
        self._start_rect = pygame.Rect(0, 0, 0, 0)
        self._stats_rect = pygame.Rect(0, 0, 0, 0)

    # ── Dibujado ────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(BG)
        cx = WIN_W // 2
        self._title(surface, cx)
        if not self.logged_in:
            self._draw_login(surface, cx)
        else:
            self._draw_sala(surface, cx)
        self._blink = (self._blink + 1) % 60

    def _title(self, s: pygame.Surface, cx: int) -> None:
        f = pygame.font.SysFont("arial", 32, bold=True)
        t = f.render("PARQUÉS DISTRIBUIDO", True, DGRAY)
        s.blit(t, (cx - t.get_width() // 2, 30))
        f2 = pygame.font.SysFont("arial", 14)
        t2 = f2.render("Juego de mesa colombiano — Sesión en red", True, GRAY)
        s.blit(t2, (cx - t2.get_width() // 2, 68))

    def _draw_login(self, s: pygame.Surface, cx: int) -> None:
        y = 110
        _label(s, "Nombre de usuario:", cx - 180, y)
        self._field(s, cx - 180, y + 26, self.username, self._focus == "name")
        y += 70
        _label(s, "PIN (4 dígitos, Tab para cambiar):", cx - 180, y)
        self._field(s, cx - 180, y + 26, "•" * len(self.pin),
                    self._focus == "pin")
        y += 76
        # Selector de color
        _label(s, "Elige tu color:", cx - 180, y)
        y += 28
        taken = {p.get("color") for p in self.net.players}
        self._color_rects = []
        for i, color in enumerate(_COLORS_ORDER):
            bx_c = cx - 180 + i * 92
            available = color not in taken
            r = pygame.Rect(bx_c, y, 82, 36)
            self._color_rects.append((r, color))
            self._color_btn(s, bx_c, y, color, available)
        y += 60
        # Botón conectar
        can = bool(self.username.strip() and self.selected_color
                   and len(self.pin) == 4)
        self._connect_rect = pygame.Rect(cx - 90, y, 180, 38)
        self._button(s, "Conectar", cx - 90, y, 180, 38, can)
        y += 55
        # Error
        if self.error_msg:
            f2 = pygame.font.SysFont("arial", 13)
            s.blit(f2.render(self.error_msg, True, (200, 30, 30)),
                   (cx - 180, y))

    def _field(self, s, x, y, text, active) -> None:
        rect = pygame.Rect(x, y, 360, 34)
        pygame.draw.rect(s, WHITE, rect, border_radius=4)
        pygame.draw.rect(s, BTN_CLR if active and self._input_active else GRAY,
                         rect, 2, border_radius=4)
        if active and self._input_active and self._blink < 30:
            text += "|"
        f = pygame.font.SysFont("arial", 16)
        s.blit(f.render(text, True, BLACK), (x + 8, y + 7))

    def _draw_sala(self, s: pygame.Surface, cx: int) -> None:
        y = 120
        _label(s, f"Conectado como: {self.username}", cx - 250, y)
        col_name = COLOR_NAMES.get(self.selected_color, "")
        rgb = COLOR_MAP.get(self.selected_color, DGRAY)
        pygame.draw.circle(s, rgb, (cx + 100, y + 8), 10)
        f = pygame.font.SysFont("arial", 14, bold=True)
        s.blit(f.render(col_name, True, rgb), (cx + 116, y))
        y += 50
        # Lista de jugadores
        _label(s, "Jugadores en sala:", cx - 250, y)
        y += 26
        for p in self.net.players:
            pc = p.get("color", "")
            pr = COLOR_MAP.get(pc, DGRAY)
            pygame.draw.circle(s, pr, (cx - 240, y + 7), 7)
            f2 = pygame.font.SysFont("arial", 14)
            s.blit(f2.render(p.get("username", "?"), True, BLACK),
                   (cx - 226, y))
            y += 24
        y += 20
        # Botón iniciar
        n = len(self.net.players)
        can = 2 <= n <= 4
        self._start_rect = pygame.Rect(cx - 110, y, 220, 38)
        self._button(s, f"Iniciar Partida ({n}/4)", cx - 110, y, 220, 38, can)
        y += 55
        # Botón estadísticas
        self._stats_rect = pygame.Rect(cx - 110, y, 220, 34)
        self._button(s, "Ver Estadísticas", cx - 110, y, 220, 34, True)
        y += 50
        # Panel de estadísticas
        if self.stats_data:
            self._draw_stats(s, cx - 250, y)

    def _draw_stats(self, s: pygame.Surface, x: int, y: int) -> None:
        _label(s, "📊 Estadísticas:", x, y)
        y += 24
        qt = self.stats_data.get("query_type", "")
        f = pygame.font.SysFont("arial", 13)
        if qt == "top_winners":
            for i, r in enumerate(self.stats_data.get("results", [])[:5]):
                txt = f"{i+1}. {r['username']} — {r['wins']} victorias"
                s.blit(f.render(txt, True, BLACK), (x + 10, y))
                y += 20
        elif qt == "win_probability":
            p = self.stats_data.get("probability", 0)
            s.blit(f.render(f"Probabilidad de victoria: {p:.1%}", True, BLACK),
                   (x + 10, y))

    # ── Botones ─────────────────────────────────────────────────────

    def _color_btn(self, s, x, y, color, available):
        w, h = 82, 36
        rect = pygame.Rect(x, y, w, h)
        fill = COLOR_LIGHT[color] if available else GRAY
        border = COLOR_MAP[color] if available else DGRAY
        if self.selected_color == color:
            pygame.draw.rect(s, COLOR_MAP[color], rect, border_radius=5)
            fill = WHITE
        pygame.draw.rect(s, fill, rect.inflate(-4, -4), border_radius=4)
        pygame.draw.rect(s, border, rect, 2, border_radius=5)
        f = pygame.font.SysFont("arial", 12, bold=True)
        lbl = f.render(COLOR_NAMES[color], True, border)
        s.blit(lbl, (x + w // 2 - lbl.get_width() // 2, y + 10))

    def _button(self, s, text, x, y, w, h, enabled):
        rect = pygame.Rect(x, y, w, h)
        mx, my = pygame.mouse.get_pos()
        hov = rect.collidepoint(mx, my) and enabled
        fill = BTN_HOV if hov else (BTN_CLR if enabled else BTN_DIS)
        pygame.draw.rect(s, fill, rect, border_radius=6)
        f = pygame.font.SysFont("arial", 14, bold=True)
        lbl = f.render(text, True, WHITE)
        s.blit(lbl, (x + w // 2 - lbl.get_width() // 2,
                      y + h // 2 - lbl.get_height() // 2))

    # ── Eventos ─────────────────────────────────────────────────────

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """Retorna 'game' si se debe cambiar a pantalla de juego."""
        if event.type == pygame.KEYDOWN and self._input_active:
            pin = self._focus == "pin"
            if event.key == pygame.K_TAB:
                self._focus = "name" if pin else "pin"
            elif event.key == pygame.K_BACKSPACE:
                if pin:
                    self.pin = self.pin[:-1]
                else:
                    self.username = self.username[:-1]
            elif event.key == pygame.K_RETURN:
                self._try_login()
            elif pin:
                if event.unicode.isdigit() and len(self.pin) < 4:
                    self.pin += event.unicode
            elif len(self.username) < 20:
                self.username += event.unicode
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return None
        mx, my = event.pos
        if not self.logged_in:
            # Selector de color (usa rects almacenados en draw)
            taken = {p.get("color") for p in self.net.players}
            for rect, color in self._color_rects:
                if rect.collidepoint(mx, my) and color not in taken:
                    self.selected_color = color
            # Botón conectar
            if self._connect_rect.collidepoint(mx, my):
                self._try_login()
        else:
            n = len(self.net.players)
            if self._start_rect.collidepoint(mx, my) and 2 <= n <= 4:
                self.net.request_start()
            if self._stats_rect.collidepoint(mx, my):
                self.net.query_stats("top_winners")
                self.net.query_stats("win_probability")
        if self.net.game_started:
            return "game"
        return None

    def _try_login(self) -> None:
        if not self.username.strip() or not self.selected_color:
            self.error_msg = "Ingresa nombre y elige color."
            return
        if len(self.pin) != 4:
            self.error_msg = "Escribe tu PIN de 4 dígitos (Tab)."
            return
        self.net.login(self.username.strip(), self.selected_color, self.pin)
        self.logged_in = True
        self._input_active = False

    def on_message(self, mtype: str, payload: dict) -> None:
        """Callback invocado por NetworkClient."""
        if mtype == "AUTH_FAIL":
            self.error_msg = payload.get("reason", "Error de autenticación")
            self.logged_in = False
            self._input_active = True
        elif mtype == "STATS_RESPONSE":
            self.stats_data = payload


def _label(s, text, x, y):
    f = pygame.font.SysFont("arial", 15, bold=True)
    s.blit(f.render(text, True, DGRAY), (x, y))
