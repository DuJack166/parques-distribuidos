# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# server/web_gateway.py – Puente WebSocket↔TCP para cliente web.
"""
FastAPI gateway que sirve el cliente web estático y abre un endpoint
WebSocket ``/ws``.  Cada pestaña (cada conexión WS) crea su PROPIO
socket TCP hacia el servidor de juego (``server/main.py``), preservando
la arquitectura de sockets nativos exigida por AGENTS.md.  Al cerrarse
la pestaña se cierra su socket TCP y el servidor libera al jugador.

El puente usa sockets ``asyncio`` (sin hilos): antes cada pestaña
ocupaba para siempre un hilo del pool compartido de ``run_in_executor``
y, con varias pestañas abiertas en un servidor con pocos CPU (Render),
los envíos quedaban en cola (tirar dados, añadir Bots) hasta que llegara
otro mensaje.
"""
from __future__ import annotations

import asyncio
import codecs
import mimetypes
import os
import socket

from fastapi import FastAPI, WebSocket
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from server.llm.config import load_config

_TCP_HOST = os.getenv("TCP_HOST", "127.0.0.1")
_TCP_PORT = int(os.getenv("TCP_PORT", "65432"))
_BUF = 4096

app = FastAPI(title="Parques Distribuido - Web Gateway")

# ── Archivos estáticos del cliente web ──────────────────────────────

_STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "..", "client_web")
# Música del cliente (.m4a = AAC en MP4): Python la adivina como «audio/mp4a-latm»,
# que Safari no reproduce; se sirve con el tipo estándar.
mimetypes.add_type("audio/mp4", ".m4a")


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
    """Health check (Docker / balanceador de AWS): ¿hay servidor TCP?

    ``ai`` dice si el contenedor tiene la clave de la IA generativa
    (proveedor y modelo; nunca la clave).
    """
    ok = await _tcp_alive()
    cfg = load_config()
    ai = {"enabled": cfg.enabled, "provider": cfg.provider, "model": cfg.model}
    return JSONResponse({"status": "ok" if ok else "degraded",
                         "tcp": f"{_TCP_HOST}:{_TCP_PORT}", "tcp_up": ok,
                         "ai": ai},
                        status_code=200 if ok else 503)


async def _tcp_alive() -> bool:
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(_TCP_HOST, _TCP_PORT), 1)
    except (OSError, asyncio.TimeoutError):
        return False
    writer.close()
    return True


# ── WebSocket <-> TCP bridge ────────────────────────────────────────

@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(_TCP_HOST, _TCP_PORT), 3)
    except (OSError, asyncio.TimeoutError):
        await ws.close(code=1011, reason="TCP server unreachable")
        return
    sock = writer.get_extra_info("socket")
    if sock is not None:   # líneas cortas: sin retraso de Nagle
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    async def tcp_to_ws():
        buf, dec = "", codecs.getincrementaldecoder("utf-8")("replace")
        while data := await reader.read(_BUF):
            buf += dec.decode(data)
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                if line.strip():
                    await ws.send_text(line)

    async def ws_to_tcp():
        while True:
            text = await ws.receive_text()
            writer.write((text if text.endswith("\n") else text + "\n")
                         .encode("utf-8"))
            await writer.drain()

    tasks = [asyncio.create_task(tcp_to_ws()), asyncio.create_task(ws_to_tcp())]
    try:   # termina cuando se cierra cualquiera de los dos lados
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        writer.close()
        try:
            await ws.close()
        except Exception:
            pass
