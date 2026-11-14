# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/auth.py – Registro con PIN de 4 dígitos, tokens de sesión y anti fuerza bruta.
"""
Autenticación ligera del lobby:

* Primera vez que se usa un nombre → se registra con su PIN de 4 dígitos.
* Nombre existente → el PIN debe coincidir (cuentas antiguas sin PIN
  lo adoptan en su primer ingreso).
* El PIN nunca se guarda en claro: PBKDF2-HMAC-SHA256 con sal aleatoria.
* Tras validar, el servidor entrega un **token de sesión** aleatorio que
  el navegador guarda en ``localStorage`` para no volver a pedir el PIN;
  en la base solo se guarda su SHA-256.
* Un PIN de 4 dígitos tiene 10 000 combinaciones: tras 5 fallos seguidos
  el nombre queda bloqueado 60 s (``LoginThrottle``).
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import threading
import time

PIN_RE = re.compile(r"^\d{4}$")
_ITERATIONS = int(os.getenv("PIN_HASH_ITERATIONS", "120000"))
MAX_FAILS, LOCK_SECONDS = 5, 60


def hash_pin(pin: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, _ITERATIONS)
    return f"pbkdf2_sha256${_ITERATIONS}${salt.hex()}${dk.hex()}"


def check_pin(pin: str, stored: str) -> bool:
    try:
        _, iters, salt, digest = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt),
                                 int(iters))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(dk.hex(), digest)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class LoginThrottle:
    """Cuenta fallos de PIN por nombre y bloquea temporalmente."""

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


def authenticate(stats, throttle: LoginThrottle, user: str, pin: str,
                 token: str) -> dict:
    """Valida credenciales SIN registrar todavía (el lobby registra solo
    si además el color/nombre se aceptan en la sala).

    Devuelve ``{"ok": True, "username", "new_user", "pin_hash"?,
    "token"?}`` o ``{"ok": False, "reason", "field", "token_invalid"?}``.
    """
    key = user.casefold()
    wait = throttle.blocked_for(key)
    if wait:
        return {"ok": False, "field": "pin", "reason":
                f"Demasiados PIN incorrectos para «{user}». Espera {wait} s."}
    canonical = stats.canonical_username(user)
    if token:
        owner = stats.token_owner(hash_token(token))
        if owner and owner.casefold() == key:
            return {"ok": True, "username": canonical or owner,
                    "new_user": False, "token": token}
        return {"ok": False, "field": "pin", "token_invalid": True,
                "reason": "Tu sesión guardada ya no es válida: ingresa tu PIN."}
    if not PIN_RE.match(pin):
        return {"ok": False, "field": "pin",
                "reason": "El PIN debe tener exactamente 4 dígitos."}
    if canonical is None:
        return {"ok": True, "username": user, "new_user": True,
                "pin_hash": hash_pin(pin)}
    stored = stats.get_pin_hash(canonical)
    if stored is None:  # cuenta creada antes de existir el PIN: lo adopta
        return {"ok": True, "username": canonical, "new_user": False,
                "pin_hash": hash_pin(pin)}
    if not check_pin(pin, stored):
        throttle.fail(key)
        return {"ok": False, "field": "pin",
                "reason": f"PIN incorrecto para «{canonical}»."}
    throttle.reset(key)
    return {"ok": True, "username": canonical, "new_user": False}
