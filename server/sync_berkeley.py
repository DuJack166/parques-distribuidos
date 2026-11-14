# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/sync_berkeley.py – Algoritmo de Berkeley + reloj maestro externo.
"""
Algoritmo de Berkeley para sincronización de relojes distribuidos.

Antes de calcular los offsets, el servidor obtiene un reloj maestro de
una fuente externa de hora oficial, en este orden:

1. NTP (UDP/123) ``time.aws.com``   – Amazon Time Sync.
2. NTP (UDP/123) ``pool.ntp.org``.
3. HTTP ``worldtimeapi.org`` (JSON, campo ``unixtime``).
4. Reloj local ``time.time()`` como último recurso.
"""
from __future__ import annotations

import json
import socket
import struct
import time
import urllib.request

NTP_SERVERS: tuple[str, ...] = ("time.aws.com", "pool.ntp.org")
HTTP_TIME_URL: str = "https://worldtimeapi.org/api/timezone/Etc/UTC"
FALLBACK_SOURCE: str = "local (fallback)"

_NTP_EPOCH_DELTA: int = 2_208_988_800  # segundos entre 1900 y 1970
_NTP_PORT: int = 123


def _query_ntp(host: str, timeout: float = 1.0) -> float:
    """Consulta SNTP v3 (RFC 4330) a *host* y devuelve epoch UNIX.

    Compensa la latencia de red con el retardo de ida y vuelta / 2.
    Lanza ``OSError``/``ValueError`` si no hay respuesta válida.
    """
    packet = b"\x1b" + 47 * b"\0"  # LI=0, VN=3, Mode=3 (cliente)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(timeout)
        t0 = time.time()
        sock.sendto(packet, (host, _NTP_PORT))
        data, _ = sock.recvfrom(512)
        t3 = time.time()
    if len(data) < 48:
        raise ValueError("Respuesta NTP incompleta")
    secs, frac = struct.unpack("!II", data[40:48])  # Transmit Timestamp
    if secs == 0:
        raise ValueError("Respuesta NTP vacía")
    server_tx = secs - _NTP_EPOCH_DELTA + frac / 2**32
    return server_tx + (t3 - t0) / 2


def _query_http(timeout: float = 2.0) -> float:
    """Consulta worldtimeapi.org y devuelve epoch UNIX (float)."""
    req = urllib.request.Request(HTTP_TIME_URL,
                                 headers={"User-Agent": "parques-berkeley"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    unix = float(data["unixtime"])
    # Fracción de segundo a partir de "utc_datetime" (…T12:34:56.123456+00:00)
    stamp = str(data.get("utc_datetime", ""))
    if "." in stamp:
        digits = "".join(ch for ch in stamp.split(".", 1)[1][:6] if ch.isdigit())
        if digits:
            unix += int(digits) / 10 ** len(digits)
    if unix <= 0:
        raise ValueError("unixtime inválido")
    return unix


def get_master_time() -> tuple[float, str]:
    """Devuelve ``(epoch, fuente)`` del reloj maestro externo.

    Nunca lanza excepciones: si todo falla, usa el reloj local.
    """
    for host in NTP_SERVERS:
        try:
            return float(_query_ntp(host)), f"NTP {host}"
        except Exception:
            continue
    try:
        return float(_query_http()), "HTTP worldtimeapi.org"
    except Exception:
        return time.time(), FALLBACK_SOURCE


def fetch_external_atomic_time() -> float:
    """Compatibilidad: solo el epoch del reloj maestro externo."""
    return get_master_time()[0]


def calculate_offsets(
    server_time: float,
    client_times: dict[str, float],
) -> dict[str, float]:
    """Calcula los offsets de ajuste según el Algoritmo de Berkeley.

    Parameters
    ----------
    server_time : float
        Tiempo del reloj maestro (servidor / fuente externa).
    client_times : dict[str, float]
        Mapa ``{client_id: tiempo_reportado}`` de cada cliente.

    Returns
    -------
    dict[str, float]
        Offset que cada nodo (``"server"`` y cada cliente) debe sumar
        a su reloj local para alinearse con el promedio global.
    """
    all_times: list[float] = [server_time] + list(client_times.values())
    average: float = sum(all_times) / len(all_times)

    offsets: dict[str, float] = {"server": average - server_time}
    for client_id, ctime in client_times.items():
        offsets[client_id] = average - ctime
    return offsets
