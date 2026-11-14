# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# client/ui_board.py – Loop principal Pygame con lobby, tablero y drag-and-drop.
"""
Punto de entrada de la interfaz gráfica.  Conecta al servidor vía
``NetworkClient``, alterna entre la pantalla de lobby y la de juego,
gestiona el drag-and-drop de fichas y los botones de acción.

El cliente **solo pinta** lo que dicta el servidor en cada mensaje;
toda validación de jugadas ocurre en ``server/board_engine.py``.
"""
from __future__ import annotations

import math
import sys
import pygame

from client.network_client import NetworkClient
from server.board_engine import compute_destination
from client.ui_constants import (
    WIN_W, WIN_H, FPS, TOKEN_R, PANEL_X,
    WHITE, BLACK, BTN_CLR, BTN_HOV, BTN_DIS, DGRAY,
    COLOR_MAP, PERIMETER, JAIL, GOAL, HALLWAY_BASE,
    pos_to_px, _CX, _CY, hallway_coords,
    stacking_offset,
)
from client.ui_renderer import draw_board, draw_tokens, draw_panel
from client.ui_helpers import (
    compute_valid_dests, compute_token_dests,
    draw_highlights, draw_cell_numbers, draw_exit_arrows,
    draw_ia_button, IA_BTN_RECT,
)
from client.ui_lobby import LobbyScreen

_SNAP_DIST = 38  # px para snap de drag-and-drop (ampliado Item 4)

# Rect del boton de estadisticas (constante para click-test)
_STATS_BTN = (PANEL_X + 20, WIN_H - 135, 170, 32)


class ParquesUI:
    """Controlador principal de la interfaz grafica Pygame."""

    def __init__(self, host: str = "127.0.0.1", port: int = 65432) -> None:
        self.host, self.port = host, port
        self.net = NetworkClient(on_message=self._on_message)
        self.lobby = LobbyScreen(self.net)
        self.screen_mode = "lobby"  # "lobby" | "game"
        # Estado de juego
        self.dice_rolled = False
        self.drag: dict | None = None
        self.message = ""
        # Control de reintentos de carcel en el cliente
        self.jail_retry = False
        # Panel de estadisticas
        self.show_stats = False
        # Permitir re-lanzar tras salida de carcel o par con dados vacios
        self.can_reroll = False

    # ── Loop principal ──────────────────────────────────────────────

    def run(self) -> None:
        pygame.init()
        screen = pygame.display.set_mode((WIN_W, WIN_H))
        pygame.display.set_caption("Parques Distribuido")
        clock = pygame.time.Clock()

        try:
            self.net.connect(self.host, self.port)
        except OSError as e:
            print(f"No se pudo conectar: {e}")
            sys.exit(1)

        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif self.screen_mode == "lobby":
                    result = self.lobby.handle_event(event)
                    if result == "game":
                        self.screen_mode = "game"
                else:
                    self._handle_game_event(event)
            # Verificar transicion lobby->game
            if self.screen_mode == "lobby" and self.net.game_started:
                self.screen_mode = "game"
            # Dibujar
            if self.screen_mode == "lobby":
                self.lobby.draw(screen)
            else:
                self._draw_game(screen)
            pygame.display.flip()
            clock.tick(FPS)

        self.net.disconnect()
        pygame.quit()

    # ── Dibujo del tablero de juego ─────────────────────────────────

    def _draw_game(self, screen: pygame.Surface) -> None:
        draw_board(screen)
        draw_cell_numbers(screen)
        draw_exit_arrows(screen)
        # Item 4: resaltar destinos validos
        is_my = self._is_my_turn()
        if is_my and self.net.remaining_dice:
            positions = self.net.positions.get(self.net.color, [])
            if self.drag:
                dests = compute_token_dests(
                    self.net.color, self.drag["origin"],
                    self.net.remaining_dice)
            else:
                dests = compute_valid_dests(
                    self.net.color, positions,
                    self.net.remaining_dice)
            draw_highlights(screen, dests)
        draw_tokens(screen, self.net.positions, self.drag)
        draw_panel(
            screen,
            my_color=self.net.color,
            current_turn=self.net.current_turn,
            is_my_turn=is_my,
            dice=self.net.dice_result,
            recommendation=self.net.recommendation,
            players=self.net.players,
            message=self.message,
            stats_response=self.net.stats_response if self.show_stats else None,
        )
        # Item 4: boton IA
        has_rec = bool(
            self.net.recommendation
            and self.net.remaining_dice
            and is_my
            and self.net.recommendation.get("destination") is not None)
        draw_ia_button(screen, has_rec)
        self._draw_stats_button(screen)
        self._draw_dice_button(screen, is_my)
        if not is_my:
            self._draw_blocked(screen)

    def _draw_dice_button(self, s: pygame.Surface, is_my: bool) -> None:
        bx, by, bw, bh = PANEL_X + 20, WIN_H - 80, 170, 40
        # Permitir lanzar si: no ha tirado, o reintento carcel,
        # o re-lanzar por par/salida de carcel con dados vacios
        can = is_my and (
            not self.dice_rolled
            or self.jail_retry
            or self.can_reroll
        )
        mx, my = pygame.mouse.get_pos()
        rect = pygame.Rect(bx, by, bw, bh)
        hov = rect.collidepoint(mx, my) and can
        fill = BTN_HOV if hov else (BTN_CLR if can else BTN_DIS)
        pygame.draw.rect(s, fill, rect, border_radius=6)
        f = pygame.font.SysFont("arial", 15, bold=True)
        lbl = f.render("[D] Lanzar Dados", True, WHITE)
        s.blit(lbl, (bx + bw // 2 - lbl.get_width() // 2,
                      by + bh // 2 - lbl.get_height() // 2))

    def _draw_stats_button(self, s: pygame.Surface) -> None:
        """Boton para consultar estadisticas."""
        bx, by, bw, bh = _STATS_BTN
        mx, my = pygame.mouse.get_pos()
        rect = pygame.Rect(bx, by, bw, bh)
        hov = rect.collidepoint(mx, my)
        fill = BTN_HOV if hov else BTN_CLR
        pygame.draw.rect(s, fill, rect, border_radius=6)
        f = pygame.font.SysFont("arial", 13, bold=True)
        label = "Ocultar Stats" if self.show_stats else "Ver Stats"
        lbl = f.render(label, True, WHITE)
        s.blit(lbl, (bx + bw // 2 - lbl.get_width() // 2,
                      by + bh // 2 - lbl.get_height() // 2))

    def _draw_blocked(self, s: pygame.Surface) -> None:
        """Indicador semitransparente de turno bloqueado."""
        f = pygame.font.SysFont("arial", 13)
        txt = f.render("~ Turno bloqueado - espera tu turno", True, DGRAY)
        s.blit(txt, (20, WIN_H - 30))

    # ── Eventos de juego ────────────────────────────────────────────

    def _handle_game_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._on_click(event.pos)
        elif event.type == pygame.MOUSEMOTION and self.drag:
            self.drag["mx"], self.drag["my"] = event.pos
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.drag:
                self._on_drop(event.pos)

    def _on_click(self, pos: tuple[int, int]) -> None:
        mx, my = pos
        # Boton estadisticas
        sbx, sby, sbw, sbh = _STATS_BTN
        if pygame.Rect(sbx, sby, sbw, sbh).collidepoint(mx, my):
            self.show_stats = not self.show_stats
            if self.show_stats:
                self.net.query_stats("player_stats")
            return
        # Item 4: boton IA – ejecutar jugada recomendada
        ia = IA_BTN_RECT
        if pygame.Rect(*ia).collidepoint(mx, my):
            rec = self.net.recommendation
            if (rec and self._is_my_turn()
                    and self.net.remaining_dice
                    and rec.get("destination") is not None):
                self.net.drag_move(
                    rec["token_index"], rec["origin"],
                    rec["destination"], rec["dice_value"])
            return
        # Boton dados
        bx, by, bw, bh = PANEL_X + 20, WIN_H - 80, 170, 40
        if pygame.Rect(bx, by, bw, bh).collidepoint(mx, my):
            can_roll = self._is_my_turn() and (
                not self.dice_rolled
                or self.jail_retry
                or self.can_reroll)
            if can_roll:
                self.net.roll_dice()
                self.dice_rolled = True
                self.jail_retry = False
                self.can_reroll = False
                self.message = ""
                return
        # Iniciar drag si es mi turno y ya tire dados
        if not self._is_my_turn() or not self.dice_rolled:
            return
        if not self.net.remaining_dice:
            return
        color = self.net.color
        positions = self.net.positions.get(color, [])
        # Item 1: mapa de apilamiento para hit-test con offsets
        stack_map: dict[int, list[int]] = {}
        for idx, p in enumerate(positions):
            stack_map.setdefault(p, []).append(idx)
        for idx, p in enumerate(positions):
            if p == GOAL:
                continue
            stack = stack_map.get(p, [idx])
            si = stack.index(idx) if idx in stack else 0
            dx, dy = stacking_offset(len(stack), si)
            tx, ty = pos_to_px(color, p, idx)
            if math.dist((mx, my), (tx + dx, ty + dy)) <= TOKEN_R + 6:
                self.drag = {
                    "color": color, "idx": idx,
                    "origin": p, "mx": mx, "my": my,
                }
                return
        # Fallback: clic cerca del centro de fichas apiladas -> menor ID
        for p, indices in stack_map.items():
            if p == GOAL or len(indices) < 2:
                continue
            tx, ty = pos_to_px(color, p, 0)
            if math.dist((mx, my), (tx, ty)) <= TOKEN_R + 12:
                idx = min(indices)
                self.drag = {
                    "color": color, "idx": idx,
                    "origin": p, "mx": mx, "my": my,
                }
                return

    def _on_drop(self, pos: tuple[int, int]) -> None:
        """Busca la casilla destino mas cercana y envia DRAG_MOVE."""
        mx, my = pos
        drag = self.drag
        self.drag = None
        if not drag:
            return
        dest = self._find_snap(mx, my)
        if dest is None:
            return
        remaining = self.net.remaining_dice
        origin = drag["origin"]
        color = self.net.color
        # Construir valores de dado validos segun remaining_dice
        valid_dv = list(set(remaining))
        if len(remaining) == 2:
            valid_dv.append(remaining[0] + remaining[1])
        # Solo enviar si el dado produce el destino correcto
        for dv in sorted(set(valid_dv), reverse=True):
            if dv == 0:
                continue
            expected = compute_destination(color, origin, dv)
            if expected == dest:
                self.net.drag_move(drag["idx"], origin, dest, dv)
                return

    def _find_snap(self, mx: int, my: int) -> int | None:
        """Encuentra la casilla mas cercana (perimetral o pasillo)."""
        best, best_d = None, _SNAP_DIST
        # Casillas perimetrales (0-67)
        for i, (px, py) in enumerate(PERIMETER):
            d = math.dist((mx, my), (px, py))
            if d < best_d:
                best, best_d = i, d
        # Casillas de pasillo del color propio (200+offset .. 500+offset)
        color = self.net.color
        if color:
            hw = hallway_coords(color)
            base = HALLWAY_BASE.get(color, 200)
            for j, (px, py) in enumerate(hw):
                d = math.dist((mx, my), (px, py))
                if d < best_d:
                    best, best_d = base + j + 1, d
        return best

    # ── Utilidades ──────────────────────────────────────────────────

    def _is_my_turn(self) -> bool:
        return self.net.current_turn == self.net.color

    # ── Callback de red ─────────────────────────────────────────────

    def _on_message(self, mtype: str, payload: dict) -> None:
        if self.screen_mode == "lobby":
            self.lobby.on_message(mtype, payload)
        if mtype == "TURN_START":
            self.dice_rolled = False
            self.jail_retry = False
            self.can_reroll = False
            self.message = ""
        elif mtype == "DICE_RESULT":
            if payload.get("color") == self.net.color:
                jail_r = payload.get("jail_result")
                no_moves = payload.get("no_legal_moves", False)
                jail_consumed = payload.get("jail_consumed", False)
                extra_roll = payload.get("extra_roll", False)
                remaining = payload.get("remaining_dice", [])

                if jail_r and not jail_r.get("released") \
                        and not jail_r.get("turn_lost"):
                    # Carcel sin par, aun quedan intentos
                    att = jail_r.get("attempts_left", 0)
                    self.jail_retry = att > 0
                    self.can_reroll = False
                    self.dice_rolled = True
                    self.message = (
                        f"No sacaste par. Te quedan {att} intentos."
                    )
                elif jail_consumed:
                    # Pares consumidos sacando fichas de la carcel
                    # Habilitar re-lanzar inmediatamente
                    self.dice_rolled = True
                    self.jail_retry = False
                    self.can_reroll = extra_roll
                    d = payload.get("dice", [0, 0])
                    rc = jail_r.get("released_count", 0) if jail_r else 0
                    self.message = (
                        f"Pares {d[0]}-{d[1]}! "
                        f"{rc} ficha(s) a Salida. Lanza de nuevo."
                    )
                elif no_moves:
                    # Turno normal sin jugadas legales
                    self.dice_rolled = True
                    self.jail_retry = False
                    self.can_reroll = False
                    self.message = "Sin jugadas legales. Turno pasado."
                else:
                    # Turno normal con jugadas disponibles
                    self.dice_rolled = True
                    self.jail_retry = False
                    self.can_reroll = False
                    if remaining:
                        d = payload.get("dice", [0, 0])
                        self.message = (
                            f"Dados: {d[0]} y {d[1]}. "
                            f"Mueve con {remaining}."
                        )
        elif mtype == "MOVE_OK":
            remaining = payload.get("remaining_dice", [])
            if payload.get("captured"):
                self.message = "** Captura! **"
            if remaining:
                # Aun queda un dado por usar
                self.message = (
                    f"Dado usado. Te falta mover: {remaining}"
                )
                self.dice_rolled = True
                self.can_reroll = False
            else:
                # Todos los dados consumidos
                dice = self._pending_dice_tuple()
                if dice and dice[0] == dice[1]:
                    # Par -> habilitar re-lanzar
                    self.can_reroll = True
                    self.dice_rolled = True
                    self.message = "Pares! Lanza de nuevo."
                else:
                    self.dice_rolled = False
                    self.can_reroll = False
        elif mtype == "MOVE_FAIL":
            self.message = (
                f"[X] {payload.get('reason', 'Movimiento invalido')}"
            )
            self.dice_rolled = True  # puede reintentar
        elif mtype == "CROWN_OK":
            self.message = "[*] Ficha coronada!"
        elif mtype == "INITIAL_DICE":
            c = payload.get("color", "?")
            v = payload.get("total", payload.get("value", "?"))
            self.message = f"Dado inicial {c}: {v}"
        elif mtype == "TURN_ORDER":
            order = payload.get("order", [])
            self.message = f"Orden: {' > '.join(order)}"

    def _pending_dice_tuple(self) -> tuple[int, int] | None:
        """Devuelve los dados originales del ultimo DICE_RESULT."""
        dr = self.net.dice_result
        if not dr:
            return None
        d = dr.get("dice", [0, 0])
        if len(d) >= 2:
            return (d[0], d[1])
        return None


# ── Punto de entrada ────────────────────────────────────────────────

def main() -> None:
    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 65432
    ParquesUI(host, port).run()


if __name__ == "__main__":
    main()
