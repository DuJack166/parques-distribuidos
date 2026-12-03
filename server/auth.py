# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/auth.py – Cuentas con contraseña, tokens de sesión y anti fuerza bruta.
"""
Autenticación de cuentas (independiente de las salas):

* **Registro**: nombre único sin distinguir mayúsculas + contraseña de
  mínimo 6 caracteres.  El cliente la pide dos veces; aquí se valida
  contra la base de datos (PostgreSQL / SQLite).
* **Inicio de sesión**: nombre + contraseña.  Las cuentas creadas con el
  antiguo PIN de 4 dígitos siguen entrando con ese PIN como contraseña
  (el mínimo de 6 solo se exige al registrarse).
* La contraseña nunca se guarda en claro: PBKDF2-HMAC-SHA256 con sal
  aleatoria (``hashlib.pbkdf2_hmac``).
* Tras validar, el servidor entrega un **token de sesión** aleatorio que
  el navegador guarda en ``localStorage`` para cargar la cuenta sola; en
  la base solo se guarda su SHA-256.
* Tras 5 contraseñas incorrectas seguidas el nombre queda bloqueado 60 s
  (``LoginThrottle``).
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import threading
import time

from server.bots.personalities import is_reserved_name

PASSWORD_MIN, PASSWORD_MAX = 6, 128
MAX_NAME = 20
_NAME_RE = re.compile(r"^[\w .\-áéíóúÁÉÍÓÚñÑüÜ]+$")
_ITERATIONS = int(os.getenv("PASSWORD_HASH_ITERATIONS",
                            os.getenv("PIN_HASH_ITERATIONS", "120000")))
MAX_FAILS, LOCK_SECONDS = 5, 60


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)
    return f"pbkdf2_sha256${_ITERATIONS}${salt.hex()}${dk.hex()}"


def check_password(password: str, stored: str) -> bool:
    try:
        _, iters, salt, digest = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(),
                                 bytes.fromhex(salt), int(iters))
    except (ValueError, TypeError, AttributeError):
        return False
    return hmac.compare_digest(dk.hex(), digest)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def clean_username(user) -> str:
    """Nombre sin espacios sobrantes (``"  Ana   María "`` → ``"Ana María"``)."""
    return " ".join(str(user or "").split())


def validate_username(user: str) -> str | None:
    """Mensaje de error o ``None`` si el nombre es aceptable."""
    if not user:
        return "El nombre de usuario no puede estar vacío."
    if len(user) > MAX_NAME:
        return f"El nombre admite máximo {MAX_NAME} caracteres."
    if not _NAME_RE.match(user):
        return "Usa solo letras, números, espacios, punto, guion o guion bajo."
    if is_reserved_name(user):
        return "Los nombres que empiezan por «Alien» están reservados."
    return None


class LoginThrottle:
    """Cuenta contraseñas incorrectas por nombre y bloquea temporalmente."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._fails: dict[str, tuple[int, float]] = {}  # clave → (n, hasta)

    def blocked_for(self, key: str) -> int:
        with self._lock:
            n, until = self._fails.get(key, (0, 0.0))
            return max(0, int(until - time.monotonic() + 0.999)) \
                if n >= MAX_FAILS else 0

    def fail(self, key: str) -> None:
        with self._lock:
            n, until = self._fails.get(key, (0, 0.0))
            if n >= MAX_FAILS and time.monotonic() >= until:
                n = 0  # el bloqueo anterior ya venció
            n += 1
            self._fails[key] = (n, time.monotonic() + LOCK_SECONDS)

    def reset(self, key: str) -> None:
        with self._lock:
            self._fails.pop(key, None)


def _fail(field: str, reason: str, **extra) -> dict:
    return {"ok": False, "field": field, "reason": reason, **extra}


def check_username(stats, user: str) -> dict:
    """¿Se puede registrar *user*?  ``{username, available, reason}``."""
    error = validate_username(user)
    if not error and stats.user_exists(user):
        error = f"El nombre «{stats.canonical_username(user)}» ya está registrado."
    return {"username": user, "available": error is None, "reason": error or ""}


def register(stats, user: str, password: str) -> dict:
    """Crea la cuenta.  ``{"ok": True, "username"}`` o ``{"ok": False,
    "field": "username" | "password", "reason"}``."""
    check = check_username(stats, user)
    if not check["available"]:
        return _fail("username", check["reason"])
    if len(password) < PASSWORD_MIN:
        return _fail("password", "La contraseña debe tener mínimo "
                                 f"{PASSWORD_MIN} caracteres.")
    if len(password) > PASSWORD_MAX:
        return _fail("password", "La contraseña es demasiado larga.")
    if not stats.register_user(user, hash_password(password)):
        return _fail("username", f"El nombre «{user}» ya está registrado.")
    return {"ok": True, "username": user}


def login(stats, throttle: LoginThrottle, user: str, password: str,
          token: str) -> dict:
    """Valida una cuenta existente con contraseña o con el token guardado.

    Devuelve ``{"ok": True, "username", "token"?}`` o ``{"ok": False,
    "field", "reason", "token_invalid"?}``.
    """
    key = user.casefold()
    canonical = stats.canonical_username(user)
    if token:
        owner = stats.token_owner(hash_token(token))
        if owner and owner.casefold() == key:
            return {"ok": True, "username": canonical or owner, "token": token}
        return _fail("password", "Tu sesión guardada ya no es válida: "
                                 "inicia sesión de nuevo.", token_invalid=True)
    wait = throttle.blocked_for(key)
    if wait:
        return _fail("password", "Demasiadas contraseñas incorrectas para "
                                 f"«{user}». Espera {wait} s.")
    if canonical is None:
        return _fail("username", f"No existe una cuenta «{user}». "
                                 "Regístrate primero.")
    if not password:
        return _fail("password", "Escribe tu contraseña.")
    stored = stats.get_pin_hash(canonical)
    if stored is None:  # cuenta muy antigua sin clave: la adopta ahora
        if len(password) < PASSWORD_MIN:
            return _fail("password", "La contraseña debe tener mínimo "
                                     f"{PASSWORD_MIN} caracteres.")
        stats.set_pin_hash(canonical, hash_password(password))
    elif not check_password(password, stored):
        throttle.fail(key)
        return _fail("password", f"Contraseña incorrecta para «{canonical}».")
    throttle.reset(key)
    return {"ok": True, "username": canonical}
