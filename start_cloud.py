# Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
# start_cloud.py – Lanzador unificado: TCP server + FastAPI gateway.
"""
Inicia el servidor TCP de Parqués en un hilo de fondo y luego
arranca uvicorn en el hilo principal para servir el gateway web.
Variables de entorno (Render / Railway / Heroku / AWS):
  * ``HOST``          interfaz de escucha (por defecto ``0.0.0.0``).
  * ``PORT``          puerto HTTP/WebSocket público (por defecto 8000).
  * ``TCP_PORT``      puerto del servidor de juego TCP (por defecto 65432).
  * ``STATS_DB_PATH`` archivo SQLite (por defecto ``data/parques_stats.db``).
La sincronización de Berkeley sigue consultando NTP ``time.aws.com``.

Antes de arrancar verifica que ambos puertos estén libres; si otra
instancia los ocupa, lo informa con claridad en vez de fallar a medias.
"""
from __future__ import annotations

import os
import socket
import sys
import threading

# Asegurar que el directorio raíz esté en sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _port_busy(port: int) -> bool:
    """¿Hay otro proceso escuchando en *port*?"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((os.environ.get("HOST", "0.0.0.0"), port))
        except OSError:
            return True
    return False


def _check_ports(*ports: int) -> None:
    """Termina con un mensaje claro si algún puerto está ocupado."""
    busy = [p for p in ports if _port_busy(p)]
    if not busy:
        return
    lista = " y ".join(str(p) for p in busy)
    que = f"Los puertos {lista} ya están" if len(busy) > 1 else f"El puerto {lista} ya está"
    print(f"\n[ERROR] {que} en uso: probablemente ya hay "
          f"un servidor de Parqués corriendo.\n"
          f"  · Para ver qué proceso lo ocupa:  lsof -nP -iTCP:{busy[0]} -sTCP:LISTEN\n"
          f"  · Para detenerlo:                 kill $(lsof -ti tcp:{busy[0]} -sTCP:LISTEN)\n"
          f"  · O usa otros puertos:            PORT=8001 TCP_PORT=65433 python start_cloud.py\n",
          file=sys.stderr)
    sys.exit(1)


def _start_tcp_server() -> None:
    """Levanta el servidor TCP en un hilo daemon."""
    from server.main import ParquesServer
    srv = ParquesServer()
    srv.serve()


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    tcp_port = int(os.environ.get("TCP_PORT", "65432"))
    _check_ports(port, tcp_port)

    tcp_thread = threading.Thread(target=_start_tcp_server, daemon=True)
    tcp_thread.start()

    import uvicorn
    uvicorn.run("server.web_gateway:app", host=host, port=port,
                log_level="info", proxy_headers=True,
                forwarded_allow_ips="*")


if __name__ == "__main__":
    main()
