# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_chat_bots.py – Chat de la partida, personalidades y reacciones de los Bots.
from __future__ import annotations

import random


from server.board_rules import GOAL, JAIL
from server.bots import events
from server.bots.chat_brain import ChatBrain, ChatCoordinator
from server.bots.personalities import (HARD, NORMAL, PERSONALITIES, bot_name,
                                       is_reserved_name)
from tests.test_server_flow import duo, login, mk, msgs, send, srv  # noqa: F401

NAMES = {"red": "Juan", "green": "Bot Estratega", "blue": "Bot Pacho"}


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def brain(name="Bot Estratega", pers=HARD, coord=None, seed=1, clock=None):
    return ChatBrain(name, pers, coord, random.Random(seed), clock or Clock())


# ── Chat del servidor (CHAT_SEND → CHAT_MSG) ────────────────────────

class TestServerChat:
    def test_message_reaches_every_registered_player(self, duo):  # noqa: F811
        srv, a, b = duo
        send(srv, a, "CHAT_SEND", {"text": "  hola   a todos ", "client_id": "c1"})
        for s in (a, b):
            m = msgs(s, "CHAT_MSG")[-1]["payload"]
            assert (m["username"], m["color"], m["text"], m["kind"]) == \
                ("Alice", "red", "hola a todos", "human")
        assert msgs(a, "CHAT_MSG")[-1]["payload"]["id"] == 1

    def test_rate_limit_and_duplicates(self, duo):  # noqa: F811
        srv, a, b = duo
        send(srv, a, "CHAT_SEND", {"text": "uno", "client_id": "c1"})
        send(srv, a, "CHAT_SEND", {"text": "dos", "client_id": "c2"})   # muy pronto
        assert "Espera" in msgs(a, "ERROR")[-1]["payload"]["reason"]
        a["chat_at"] = -1e9
        send(srv, a, "CHAT_SEND", {"text": "uno", "client_id": "c1"})   # reenvío
        assert [m["payload"]["text"] for m in msgs(b, "CHAT_MSG")] == ["uno"]

    def test_text_is_sanitized_and_truncated(self, duo):  # noqa: F811
        srv, a, b = duo
        send(srv, a, "CHAT_SEND", {"text": "x" * 500 + "\n<script>"})
        text = msgs(b, "CHAT_MSG")[-1]["payload"]["text"]
        assert len(text) <= 201 and "\n" not in text
        a["chat_at"] = -1e9
        send(srv, a, "CHAT_SEND", {"text": "   "})
        assert len(msgs(b, "CHAT_MSG")) == 1

    def test_unregistered_tab_cannot_chat(self, srv):  # noqa: F811
        tab = mk(srv)
        send(srv, tab, "CHAT_SEND", {"text": "hola"})
        assert msgs(tab, "ERROR") and not msgs(tab, "CHAT_MSG")

    def test_bot_sessions_are_marked(self, duo):  # noqa: F811
        srv, a, b = duo
        b["bot"] = "hard"
        send(srv, b, "CHAT_SEND", {"text": "Calculado."})
        assert msgs(a, "CHAT_MSG")[-1]["payload"]["kind"] == "bot"


# ── Personalidades ──────────────────────────────────────────────────

class TestPersonalities:
    def test_names_are_unique_and_reserved(self):
        first = bot_name("hard", [])
        second = bot_name("hard", [first])
        assert first == "Alien Javier" and second not in (first, "")
        assert bot_name("normal", [], lambda n: n == "Alien Juan") == "Alien Carlos"   # no choca con cuentas
        assert is_reserved_name("bot pacho") and not is_reserved_name("Bob")

    def test_humans_cannot_register_bot_names(self, srv):  # noqa: F811
        from server import auth
        assert "reservados" in auth.validate_username("Bot Pacho")
        assert not auth.register(srv.stats, "bot lucho", "secreta1")["ok"]

    def test_every_event_has_lines_for_both_personalities(self):
        assert set(NORMAL.lines) == set(HARD.lines)
        assert NORMAL.style != HARD.style and PERSONALITIES["hard"] is HARD


# ── Reacciones a eventos ────────────────────────────────────────────

class TestReactions:
    def test_line_matches_personality_and_context(self):
        line = brain().react("my_capture", key=1, rival="Juan")
        assert line in [t.format(rival="Juan") for t in HARD.lines["my_capture"]]
        assert "Juan" in line

    def test_cooldown_blocks_until_time_passes(self, monkeypatch):
        monkeypatch.setattr("server.bots.chat_brain.COOLDOWN_S", 8.0)
        clock = Clock()
        b = brain(clock=clock)
        assert b.react("my_capture", key=1, rival="Juan")
        assert b.react("my_capture", key=2, rival="Juan") is None
        assert b.react("win")                      # victoria ignora el enfriamiento
        clock.t += 9
        assert b.react("my_capture", key=3, rival="Juan")

    def test_only_one_bot_comments_the_same_event(self):
        coord = ChatCoordinator()
        a = brain("Bot Estratega", HARD, coord=coord)
        b = brain("Bot Pacho", NORMAL, coord=coord)
        said = [x.react("saw_capture", key=7.5, rival="Juan") for x in (a, b)]
        assert sum(s is not None for s in said) <= 1

    def test_unknown_event_is_ignored(self):
        assert brain().react("barrera") is None


class TestEventDetection:
    def test_capture_roles(self):
        before = {"red": [10, -1, -1, -1], "green": [13, 100, 100, 100], "blue": [40] * 4}
        after = {"red": [13, -1, -1, -1], "green": [JAIL, 100, 100, 100], "blue": [40] * 4}
        p = {"color": "red", "captured": True, "destination": 13, "origin": 10}
        assert events.describe_move(p, before, after, "red", NAMES)[0] == "my_capture"
        kind, ctx, text = events.describe_move(p, before, after, "green", NAMES)
        assert kind == "captured_me" and ctx == {"rival": "Juan"}
        assert events.describe_move(p, before, after, "blue", NAMES)[0] == "saw_capture"
        assert text == "Juan capturó una ficha de Bot Estratega"

    def test_goal_safe_and_risky_moves(self):
        pos = {"red": [GOAL, 15, -1, -1], "green": [10, 100, 100, 100]}
        goal = {"color": "red", "destination": GOAL, "origin": 206}
        assert events.describe_move(goal, pos, pos, "red", NAMES)[0] == "my_goal"
        assert events.describe_move(goal, pos, pos, "green", NAMES)[0] == "rival_goal"
        safe = {"color": "green", "destination": 12, "origin": 10}
        assert events.describe_move(safe, pos, pos, "green", NAMES)[0] == "my_safe"
        risky = {"color": "red", "destination": 15, "origin": 11}   # verde a 5 casillas
        kind, ctx, _ = events.describe_move(risky, pos, pos, "green", NAMES)
        assert kind == "rival_risky" and ctx["pct"] == round(100 * 15 / 36)

    def test_dice_events(self):
        rel = {"color": "green", "jail_consumed": True, "is_pair": True,
               "dice": [3, 3], "jail_result": {"released_count": 4}}
        assert events.describe_dice(rel, "green", NAMES)[0] == "my_exit"
        assert events.describe_dice(rel, "red", NAMES)[0] == "rival_exit"
        fail = {"color": "green", "jail_result": {"turn_lost": True}, "dice": [1, 2]}
        assert events.describe_dice(fail, "green", NAMES)[0] == "my_jail_fail"
        assert events.describe_dice({"color": "red", "dice": [1, 2]}, "green", NAMES) is None


# ── Respuestas a mensajes humanos ───────────────────────────────────

MSG = {"id": 5, "username": "Juan", "text": "¿quién va ganando?", "kind": "human"}


def collect(b, msg=MSG):
    out = []
    return b.reply(msg, out.append), out


class TestReplies:
    def test_reply_is_a_personality_line_without_any_api(self):
        answered, out = collect(brain())
        assert answered and out[0] in HARD.replies
        assert not hasattr(brain(), "llm")       # los Bots no usan IA generativa

    def test_only_one_bot_answers_and_named_bot_has_priority(self):
        coord = ChatCoordinator()
        a = brain("Bot Estratega", HARD, coord=coord)
        b = brain("Bot Pacho", NORMAL, coord=coord)
        assert [collect(x)[0] for x in (a, b)] == [True, False]
        named = {"id": 6, "username": "Juan", "text": "pacho, saluda", "kind": "human"}
        assert [collect(x, named)[0] for x in (a, b)] == [False, True]

    def test_reply_cooldown(self):
        clock = Clock()
        b = brain(clock=clock)
        assert collect(b)[0]
        assert not collect(b, {**MSG, "id": 9})[0]
        clock.t += 5
        assert collect(b, {**MSG, "id": 10})[0]
