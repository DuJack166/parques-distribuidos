# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/protocol.py – Helpers de empaquetado/envío del protocolo TCP.
"""
Funciones de envío, broadcast y construcción de mensajes JSON
para el protocolo de comunicación definido en ``docs/PROTOCOL.md``.
"""

from __future__ import annotations

import json
import socket
import time


def make_msg(mtype: str, payload: dict) -> dict:
    """Construye un mensaje con estructura estándar del protocolo."""
    return {
        "type": mtype,
        "sender": "SERVER",
        "timestamp": time.time(),
        "payload": payload,
    }


def send(sock: socket.socket, msg: dict) -> None:
    """Envía un mensaje JSON + '\\n' por el socket."""
    try:
        data = json.dumps(msg, ensure_ascii=False) + "\n"
        sock.sendall(data.encode("utf-8"))
    except OSError:
        pass


def broadcast(clients: dict[str, dict], msg: dict) -> None:
    """Envía un mensaje a todos los clientes conectados.

    Parameters
    ----------
    clients : dict[str, dict]
        Mapa ``username → {"sock": socket, …}``.
    """
    for info in clients.values():
        send(info["sock"], msg)

