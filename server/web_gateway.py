# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/web_gateway.py – Puente WebSocket↔TCP para cliente web.
"""
FastAPI gateway que sirve el cliente web estático y abre un endpoint
WebSocket ``/ws``.  Cada pestaña (cada conexión WS) crea su PROPIO
``socket.socket`` TCP hacia el servidor de juego (``server/main.py``),
preservando la arquitectura de sockets nativos exigida por AGENTS.md.
Al cerrarse la pestaña se cierra su socket TCP y el servidor libera al
jugador (sin jugadores fantasma).
"""
from __future__ import annotations

import asyncio
import codecs
import os
import select
import socket
import threading

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

_TCP_HOST = os.getenv("TCP_HOST", "127.0.0.1")
_TCP_PORT = int(os.getenv("TCP_PORT", "65432"))
_BUF = 4096

app = FastAPI(title="Parques Distribuido - Web Gateway")

# ── Archivos estáticos del cliente web ──────────────────────────────

_STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "..", "client_web")


class _RevalidatedStatic(StaticFiles):
    """JS/CSS con ``Cache-Control: no-cache``: el navegador revalida con
    ETag (respuesta 304 barata) y nunca usa código viejo tras un despliegue."""

    def file_response(self, *args, **kwargs):
        resp = super().file_response(*args, **kwargs)
        resp.headers["Cache-Control"] = "no-cache"
        return resp


app.mount("/static", _RevalidatedStatic(directory=_STATIC_DIR), name="static")


@app.get("/")
async def index():
    return FileResponse(os.path.join(_STATIC_DIR, "index.html"),
                        headers={"Cache-Control": "no-cache"})


@app.get("/health")
async def health():
    """Health check (Docker / balanceador de AWS): ¿hay servidor TCP?"""
    ok = await asyncio.get_running_loop().run_in_executor(None, _tcp_alive)
    return JSONResponse({"status": "ok" if ok else "degraded",
                         "tcp": f"{_TCP_HOST}:{_TCP_PORT}", "tcp_up": ok},
                        status_code=200 if ok else 503)


def _tcp_alive() -> bool:
    try:
        with socket.create_connection((_TCP_HOST, _TCP_PORT), timeout=1):
            return True
    except OSError:
        return False


# ── WebSocket <-> TCP bridge ────────────────────────────────────────

@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    loop = asyncio.get_running_loop()
    try:
        tcp = await loop.run_in_executor(
            None, lambda: socket.create_connection((_TCP_HOST, _TCP_PORT), 3))
    except OSError:
        await ws.close(code=1011, reason="TCP server unreachable")
        return

    stop = threading.Event()

    async def tcp_to_ws():
        buf, dec = "", codecs.getincrementaldecoder("utf-8")("replace")
        try:
            while not stop.is_set():
                data = await loop.run_in_executor(None, _tcp_recv, tcp, stop)
                if not data:
                    break
                buf += dec.decode(data)
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    if line.strip():
                        await ws.send_text(line)
        except Exception:
            pass
        finally:
            stop.set()
            try:
                await ws.close()
            except Exception:
                pass

    async def ws_to_tcp():
        try:
            while not stop.is_set():
                text = await ws.receive_text()
                if not text.endswith("\n"):
                    text += "\n"
                await loop.run_in_executor(None, tcp.sendall,
                                           text.encode("utf-8"))
        except (WebSocketDisconnect, OSError, RuntimeError):
            pass
        finally:
            stop.set()

    try:
        await asyncio.gather(tcp_to_ws(), ws_to_tcp())
    finally:
        stop.set()
        try:
            tcp.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        tcp.close()


def _tcp_recv(sock: socket.socket, stop: threading.Event) -> bytes:
    """Lectura bloqueante con ``select`` para poder cancelar."""
    while not stop.is_set():
        try:
            ready, _, _ = select.select([sock], [], [], 0.5)
            if ready:
                data = sock.recv(_BUF)
                return data
        except (OSError, ValueError):
            return b""
    return b""
