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
        assert gw._tcp_alive() is False

    def test_static_files_are_revalidated(self):
        """Tras un despliegue el navegador no reutiliza JS viejo."""
        from fastapi.testclient import TestClient
        from server.web_gateway import app
        resp = TestClient(app).get("/static/render.js")
        assert resp.status_code == 200
        assert resp.headers["cache-control"] == "no-cache"
