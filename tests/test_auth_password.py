# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_auth_password.py – Cuentas con contraseña, tokens de sesión y bloqueo.
"""Registro (nombre único sin distinguir mayúsculas, contraseña ≥ 6 con
hash PBKDF2), inicio de sesión con contraseña o token, cierre de sesión
y validación contra la base de datos, por los mensajes ``AUTH_*``."""
from __future__ import annotations

import pytest

from server import auth
from server.main import ParquesServer
from server.stats_db import StatsDB
from tests.test_server_flow import mk, msgs, send


@pytest.fixture()
def hub():
    return ParquesServer()


def conn(hub) -> dict:
    s = mk()
    hub.sessions.append(s)
    return s


def register(hub, name, password="secreta1") -> dict:
    s = conn(hub)
    send(hub, s, "AUTH_REGISTER", {"username": name, "password": password})
    return s


def sign_in(hub, name, **cred) -> dict:
    s = conn(hub)
    send(hub, s, "AUTH_LOGIN", {"username": name, **cred})
    return s


def last(s, mtype) -> dict:
    return msgs(s, mtype)[-1]["payload"]


class TestRegister:
    def test_register_stores_a_salted_pbkdf2_hash(self, hub):
        s = register(hub, "Juan", "clave-larga")
        ok = last(s, "AUTH_OK")
        assert ok["username"] == "Juan" and ok["new_user"] is True
        assert len(ok["token"]) > 20 and s["username"] == "Juan"
        stored = hub.stats.get_pin_hash("juan")
        assert stored.startswith("pbkdf2_sha256$") and "clave-larga" not in stored
        assert auth.check_password("clave-larga", stored)
        assert not auth.check_password("otra-clave", stored)
        assert auth.hash_password("clave-larga") != stored      # sal aleatoria

    def test_auth_ok_is_followed_by_the_public_rooms(self, hub):
        s = register(hub, "Juan")
        assert len(last(s, "ROOMS_STATE")["rooms"]) == 10

    @pytest.mark.parametrize("password", ["", "12345", "abc"])
    def test_password_needs_six_characters(self, hub, password):
        s = register(hub, "Juan", password)
        fail = last(s, "AUTH_FAIL")
        assert fail["field"] == "password" and "mínimo 6" in fail["reason"]
        assert not hub.stats.user_exists("Juan") and s["username"] is None

    def test_username_is_unique_case_insensitive(self, hub):
        register(hub, "Juan")
        s = register(hub, "  JUAN ", "otra-clave")
        fail = last(s, "AUTH_FAIL")
        assert fail["field"] == "username" and "ya está registrado" in fail["reason"]
        assert hub.stats.all_usernames() == ["Juan"]

    @pytest.mark.parametrize("name", ["", "<script>", "x" * 21, "Bot Pacho"])
    def test_invalid_or_reserved_names_rejected(self, hub, name):
        s = register(hub, name)
        assert last(s, "AUTH_FAIL")["field"] == "username"
        assert hub.stats.all_usernames() == []

    def test_spaces_are_normalized(self, hub):
        s = register(hub, "  Ana   María ")
        assert last(s, "AUTH_OK")["username"] == "Ana María"

    def test_connection_cannot_authenticate_twice(self, hub):
        s = register(hub, "Juan")
        send(hub, s, "AUTH_REGISTER", {"username": "Otro", "password": "secreta1"})
        assert "ya inició sesión" in last(s, "AUTH_FAIL")["reason"]
        assert not hub.stats.user_exists("Otro")


class TestLiveUsernameCheck:
    def test_auth_check_reports_availability_from_the_database(self, hub):
        register(hub, "Juan")
        s = conn(hub)
        send(hub, s, "AUTH_CHECK", {"username": "juan"})
        taken = last(s, "AUTH_CHECK_RESULT")
        assert taken["available"] is False and "ya está registrado" in taken["reason"]
        send(hub, s, "AUTH_CHECK", {"username": "Juana"})
        assert last(s, "AUTH_CHECK_RESULT") == {
            "username": "Juana", "available": True, "reason": ""}
        send(hub, s, "AUTH_CHECK", {"username": "Bot Lucho"})
        assert last(s, "AUTH_CHECK_RESULT")["available"] is False


class TestLogin:
    def test_login_with_password(self, hub):
        register(hub, "Juan", "clave-larga")
        s = sign_in(hub, "JUAN", password="clave-larga")
        ok = last(s, "AUTH_OK")
        assert ok["username"] == "Juan" and ok["new_user"] is False
        bad = sign_in(hub, "Juan", password="clave-mala")
        fail = last(bad, "AUTH_FAIL")
        assert fail["field"] == "password" and "incorrecta" in fail["reason"]
        assert bad["username"] is None

    def test_unknown_user_must_register_first(self, hub):
        s = sign_in(hub, "Nadie", password="clave-larga")
        fail = last(s, "AUTH_FAIL")
        assert fail["field"] == "username" and "Regístrate" in fail["reason"]
        assert not hub.stats.user_exists("Nadie")      # iniciar sesión no crea cuentas

    def test_old_pin_accounts_keep_working_with_their_pin(self, hub):
        hub.stats.register_user("Viejo", auth.hash_password("4321"))
        assert last(sign_in(hub, "viejo", password="4321"), "AUTH_OK")["username"] == "Viejo"
        assert msgs(sign_in(hub, "viejo", password="1234"), "AUTH_FAIL")

    def test_legacy_account_without_password_adopts_it(self, hub):
        hub.stats.register_user("Viejo")                # creada antes de las claves
        assert msgs(sign_in(hub, "viejo", password="abc"), "AUTH_FAIL")
        assert msgs(sign_in(hub, "viejo", password="nueva-clave"), "AUTH_OK")
        assert msgs(sign_in(hub, "viejo", password="otra-clave"), "AUTH_FAIL")

    def test_token_logs_in_without_password(self, hub):
        token = last(register(hub, "Juan"), "AUTH_OK")["token"]
        s = sign_in(hub, "juan", token=token)
        ok = last(s, "AUTH_OK")
        assert ok["username"] == "Juan" and ok["token"] == token

    def test_token_of_other_user_rejected(self, hub):
        token = last(register(hub, "Juan"), "AUTH_OK")["token"]
        register(hub, "Ana")
        fail = last(sign_in(hub, "Ana", token=token), "AUTH_FAIL")
        assert fail["token_invalid"] is True

    def test_logout_revokes_token_and_closes_the_session(self, hub):
        s = register(hub, "Juan")
        token = last(s, "AUTH_OK")["token"]
        send(hub, s, "ROOM_JOIN", {"room_id": "public-1"})
        room = s["room"]
        send(hub, s, "AUTH_LOGOUT", {"token": token})
        assert s["username"] is None and s["room"] is None
        assert room.summary()["count"] == 0
        assert last(sign_in(hub, "Juan", token=token), "AUTH_FAIL")["token_invalid"]
        send(hub, s, "ROOMS_QUERY")
        assert "iniciar sesión" in last(s, "ERROR")["reason"]

    def test_lock_after_5_wrong_passwords(self, hub):
        register(hub, "Juan", "clave-larga")
        for i in range(auth.MAX_FAILS):
            sign_in(hub, "Juan", password=f"mala-{i}")
        s = sign_in(hub, "Juan", password="clave-larga")     # incluso la correcta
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
    def test_password_and_token_survive_restart(self, tmp_path):
        path = str(tmp_path / "stats.db")
        db = StatsDB(path)
        assert auth.register(db, "Juan", "clave-larga")["ok"]
        db.add_token("Juan", auth.hash_token("tok"))
        db.close()
        db2 = StatsDB(path)
        assert auth.check_password("clave-larga", db2.get_pin_hash("JUAN"))
        assert db2.token_owner(auth.hash_token("tok")) == "Juan"
        assert not auth.register(db2, "juan", "otra-clave")["ok"]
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
