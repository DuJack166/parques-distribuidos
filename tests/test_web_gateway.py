# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# tests/test_web_gateway.py – Tests para el gateway WebSocket-TCP.
"""
Cubre:
  - Importación correcta de la app FastAPI.
  - Endpoint de archivos estáticos.
  - Endpoint WebSocket existe en las rutas.
"""
from __future__ import annotations

import pytest


class TestWebGatewayImport:
    """Verifica que web_gateway se importa correctamente."""

    def test_import_app(self):
        """La app FastAPI se importa sin error."""
        from server.web_gateway import app
        assert app is not None

    def test_app_has_routes(self):
        """La app tiene rutas registradas."""
        from server.web_gateway import app
        assert len(app.routes) > 0

    def test_websocket_route_exists(self):
        """Existe la ruta /ws para WebSocket."""
        from server.web_gateway import app
        ws_routes = [r for r in app.routes if hasattr(r, "path")
                     and r.path == "/ws"]
        assert len(ws_routes) >= 1, "No se encontró la ruta /ws"


class TestStartCloudImport:
    """Verifica que start_cloud.py se importa sin error."""

    def test_import_main_function(self):
        """La función main() existe en start_cloud."""
        import importlib
        import sys
        import os
        # Agregar raíz al path
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if root not in sys.path:
            sys.path.insert(0, root)
        mod = importlib.import_module("start_cloud")
        assert hasattr(mod, "main")
        assert callable(mod.main)



class TestGatewayConfig:
    """Configuración para Docker/AWS: host TCP por entorno y /health."""

    def test_health_route_exists(self):
        from server.web_gateway import app
        assert any(getattr(r, "path", None) == "/health" for r in app.routes)

    def test_health_reports_ai_without_key(self, monkeypatch):
        """/health dice si hay IA generativa, sin exponer nunca la clave."""
        from fastapi.testclient import TestClient
        from server.web_gateway import app
        monkeypatch.setenv("AI_PROVIDER", "auto")
        monkeypatch.setenv("GEMINI_API_KEY", "clave-secreta-de-prueba")
        monkeypatch.delenv("AI_MODEL", raising=False)
        resp = TestClient(app).get("/health")
        assert resp.json()["ai"] == {"enabled": True, "provider": "gemini",
                                     "model": "gemini-3.5-flash-lite"}
        assert "clave-secreta-de-prueba" not in resp.text
        monkeypatch.delenv("GEMINI_API_KEY")
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        assert TestClient(app).get("/health").json()["ai"]["enabled"] is False

    def test_tcp_host_from_env(self, monkeypatch):
        import importlib
        import server.web_gateway as gw
        monkeypatch.setenv("TCP_HOST", "tcp-server")
        monkeypatch.setenv("TCP_PORT", "7000")
        mod = importlib.reload(gw)
        assert (mod._TCP_HOST, mod._TCP_PORT) == ("tcp-server", 7000)
        monkeypatch.delenv("TCP_HOST")
        monkeypatch.delenv("TCP_PORT")
        importlib.reload(gw)

    def test_tcp_alive_false_when_nothing_listens(self, monkeypatch):
        import server.web_gateway as gw
        monkeypatch.setattr(gw, "_TCP_PORT", 1)
        import asyncio
        assert asyncio.run(gw._tcp_alive()) is False

    def test_static_files_are_revalidated(self):
        """Tras un despliegue el navegador no reutiliza JS viejo."""
        from fastapi.testclient import TestClient
        from server.web_gateway import app
        resp = TestClient(app).get("/static/render.js")
        assert resp.status_code == 200
        assert resp.headers["cache-control"] == "no-cache"



class TestBridgeWithoutThreads:
    """Muchas pestañas abiertas no bloquean los envíos (antes cada una
    ocupaba un hilo del pool de ``run_in_executor``) y al cerrarlas se
    cierra su socket TCP (sin jugadores fantasma)."""

    def test_many_tabs_with_a_one_thread_pool(self, monkeypatch):
        import asyncio
        import socket
        import threading
        import time
        from concurrent.futures import ThreadPoolExecutor
        from contextlib import ExitStack

        import uvicorn
        from websockets.sync.client import connect

        import server.web_gateway as gw

        srv, live = socket.socket(), []
        srv.bind(("127.0.0.1", 0))
        srv.listen()

        def echo(conn):                       # servidor TCP de eco por líneas
            live.append(conn)
            with conn, conn.makefile("rb") as f:
                for line in f:
                    conn.sendall(b"eco:" + line)
            live.remove(conn)

        def accept():
            while True:
                try:
                    conn, _ = srv.accept()
                except OSError:
                    return
                threading.Thread(target=echo, args=(conn,), daemon=True).start()

        threading.Thread(target=accept, daemon=True).start()
        monkeypatch.setattr(gw, "_TCP_PORT", srv.getsockname()[1])
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(gw.app, port=port, log_level="error"))

        def run():   # pool de 1 hilo: con el puente anterior se bloqueaba
            loop = asyncio.new_event_loop()
            loop.set_default_executor(ThreadPoolExecutor(1))
            loop.run_until_complete(server.serve())

        threading.Thread(target=run, daemon=True).start()
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        with ExitStack() as stack:
            tabs = [stack.enter_context(connect(f"ws://127.0.0.1:{port}/ws",
                                                open_timeout=5))
                    for _ in range(12)]
            for k, ws in enumerate(tabs):
                ws.send(f'{{"n": {k}}}')
            for k, ws in enumerate(tabs):
                assert ws.recv(timeout=5) == f'eco:{{"n": {k}}}'
        for _ in range(100):
            if not live:
                break
            time.sleep(0.05)
        assert not live                        # cada pestaña cerró su TCP
        server.should_exit = True
        srv.close()
