# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_auth_pin.py – Cuentas con PIN de 4 dígitos, tokens de sesión y bloqueo.
from __future__ import annotations

import pytest

from server import auth
from server.main import ParquesServer
from server.stats_db import StatsDB
from tests.test_server_flow import mk, msgs, send


@pytest.fixture()
def srv():
    return ParquesServer()


def auth_login(srv, name, color="red", **cred) -> dict:
    s = mk(srv)
    send(srv, s, "AUTH_LOGIN", {"username": name, "color": color, **cred})
    return s


def last(s, mtype) -> dict:
    return msgs(s, mtype)[-1]["payload"]


def leave(srv, s) -> None:
    srv._on_disconnect(s)


class TestRegisterAndVerify:
    def test_first_login_registers_with_hashed_pin(self, srv):
        s = auth_login(srv, "Juan", pin="4321")
        ok = last(s, "AUTH_OK")
        assert ok["new_user"] is True and len(ok["token"]) > 20
        stored = srv.stats.get_pin_hash("juan")
        assert stored and "4321" not in stored
        assert auth.check_pin("4321", stored)

    def test_existing_user_needs_correct_pin(self, srv):
        leave(srv, auth_login(srv, "Juan", pin="4321"))
        bad = auth_login(srv, "JUAN", pin="1111")
        fail = last(bad, "AUTH_FAIL")
        assert "PIN incorrecto" in fail["reason"] and fail["field"] == "pin"
        good = auth_login(srv, "juan", pin="4321")
        ok = last(good, "AUTH_OK")
        assert ok["username"] == "Juan" and ok["new_user"] is False

    @pytest.mark.parametrize("pin", ["", "123", "12345", "abcd", "12a4"])
    def test_pin_must_be_4_digits(self, srv, pin):
        s = auth_login(srv, "Ana", pin=pin)
        assert "4 dígitos" in last(s, "AUTH_FAIL")["reason"]
        assert not srv.stats.user_exists("Ana")

    def test_failed_room_join_does_not_create_account(self, srv):
        auth_login(srv, "Ana", "red", pin="1234")
        s = auth_login(srv, "Beto", "red", pin="5678")   # color ocupado
        assert msgs(s, "AUTH_FAIL") and not srv.stats.user_exists("Beto")

    def test_legacy_account_without_pin_adopts_it(self, srv):
        srv.stats.register_user("Viejo")
        s = auth_login(srv, "viejo", pin="2468")
        assert last(s, "AUTH_OK")["username"] == "Viejo"
        assert auth.check_pin("2468", srv.stats.get_pin_hash("Viejo"))


class TestSessionToken:
    def test_token_logs_in_without_pin(self, srv):
        first = auth_login(srv, "Juan", pin="4321")
        token = last(first, "AUTH_OK")["token"]
        leave(srv, first)
        s = auth_login(srv, "juan", "green", token=token)
        ok = last(s, "AUTH_OK")
        assert ok["username"] == "Juan" and ok["token"] == token

    def test_token_of_other_user_rejected(self, srv):
        token = last(auth_login(srv, "Juan", pin="4321"), "AUTH_OK")["token"]
        s = auth_login(srv, "Ana", "green", token=token)
        fail = last(s, "AUTH_FAIL")
        assert fail["token_invalid"] is True

    def test_forget_revokes_token(self, srv):
        first = auth_login(srv, "Juan", pin="4321")
        token = last(first, "AUTH_OK")["token"]
        leave(srv, first)
        send(srv, mk(srv), "AUTH_FORGET", {"token": token})
        s = auth_login(srv, "Juan", token=token)
        assert last(s, "AUTH_FAIL")["token_invalid"] is True


class TestBruteForce:
    def test_lock_after_5_wrong_pins(self, srv):
        leave(srv, auth_login(srv, "Juan", pin="4321"))
        for i in range(auth.MAX_FAILS):
            auth_login(srv, "Juan", pin=f"000{i}")
        s = auth_login(srv, "Juan", pin="4321")      # incluso el correcto
        assert "Espera" in last(s, "AUTH_FAIL")["reason"]

    def test_throttle_expires(self, monkeypatch):
        t = auth.LoginThrottle()
        now = [1000.0]
        monkeypatch.setattr(auth.time, "monotonic", lambda: now[0])
        for _ in range(auth.MAX_FAILS):
            t.fail("juan")
        assert t.blocked_for("juan") == auth.LOCK_SECONDS
        now[0] += auth.LOCK_SECONDS + 1
        assert t.blocked_for("juan") == 0


class TestPersistence:
    def test_pin_and_token_survive_restart(self, tmp_path):
        path = str(tmp_path / "stats.db")
        db = StatsDB(path)
        db.register_user("Juan", auth.hash_pin("4321"))
        db.add_token("Juan", auth.hash_token("tok"))
        db.close()
        db2 = StatsDB(path)
        assert auth.check_pin("4321", db2.get_pin_hash("JUAN"))
        assert db2.token_owner(auth.hash_token("tok")) == "Juan"
        db2.close()

    def test_old_sqlite_file_is_migrated(self, tmp_path):
        import sqlite3
        path = str(tmp_path / "old.db")
        con = sqlite3.connect(path)
        con.execute("CREATE TABLE users (username TEXT PRIMARY KEY, "
                    "created TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        con.execute("INSERT INTO users (username) VALUES ('Viejo')")
        con.commit()
        con.close()
        db = StatsDB(path)
        assert db.get_pin_hash("viejo") is None and db.user_exists("VIEJO")
        db.set_pin_hash("Viejo", "x")
        assert db.get_pin_hash("Viejo") == "x"
        db.close()
