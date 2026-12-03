# Parqués Cósmico — Parqués distribuido

Proyecto final de **Sistemas Distribuidos (2026-2)**. Es el parqués colombiano para 2 a 4 jugadores en red, con temática espacial. El tablero va sobre una nave nodriza que se destruye a medida que avanza la partida. Las fichas ganadoras escapan en una nave que está en la Meta.

- **Servidor autoritativo** en Python con `socket` (TCP) y `threading` (un hilo por cliente).
- **Turnos con semáforo** (`threading.Semaphore(1)` + `Lock`): solo el jugador en turno puede jugar.
- **Sincronización de relojes con el algoritmo de Berkeley** al iniciar cada partida. El reloj maestro se toma de NTP (`time.aws.com`).
- **Bots** (Normal y Difícil) que se conectan como clientes TCP reales, y un **recomendador** de jugadas con Expecti-Maxⁿ. Gemini, que es opcional, solo redacta el «¿Por qué?».
- **Estadísticas**: ranking, historial y probabilidad de ganar en vivo, calculada simulando partidas.

> Juego en línea: `⚠ pegar aquí la URL de Render`

## Equipo

| Integrante | Parte en la exposición |
|---|---|
| Juan Camilo Gómez | Introducción, menús, reglas y arquitectura (sockets, hilos, concurrencia) |
| Juan Felipe | Salas, Bots, Berkeley y estadísticas |
| Santiago García | Partida en vivo, destrucción del mapa, semaforización y tecnologías |

## Arquitectura

```
Navegador (client_web/)  ──WebSocket /ws──►  Gateway FastAPI (server/web_gateway.py)
   HTML + CSS + JS puro                          asyncio · 1 socket TCP por pestaña
                                                        │ TCP, JSON por línea
                                                        ▼
                                        Servidor de juego (server/main.py)
                                        accept() + 1 hilo por cliente
                                        ├─ Salas independientes (room.py, rooms.py)
                                        │   ├─ Motor de reglas (board_engine.py)
                                        │   ├─ Turnos con semáforo (turn_manager.py)
                                        │   ├─ Límite de turno (turn_timer.py)
                                        │   └─ Berkeley (game_setup.py, sync_berkeley.py) ──► NTP time.aws.com
                                        ├─ Bots: clientes TCP reales (server/bots/)
                                        ├─ Motor de IA (server/ai/) y Gemini opcional (server/llm/)
                                        └─ Base de datos: PostgreSQL (Neon) o SQLite
```

- El **servidor es la única autoridad**: lanza los dados, valida cada movimiento, procesa las capturas y controla los turnos. El cliente solo dibuja el estado que recibe y envía lo que el jugador quiere hacer.
- El protocolo completo de mensajes está en [`docs/PROTOCOL.md`](docs/PROTOCOL.md), las reglas en [`docs/SPEC.md`](docs/SPEC.md) y los diagramas en [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Tecnologías

| Parte | Tecnología |
|---|---|
| Servidor de juego | Python 3.11, `socket`, `threading` |
| Puente web | FastAPI + uvicorn (WebSocket, asyncio) |
| Cliente | HTML, CSS y JavaScript sin librerías: Canvas 2D, CSS 3D, Web Audio, WebRTC (voz) |
| Base de datos | PostgreSQL (Neon) con `DATABASE_URL`; si no está definida, SQLite |
| IA | Motor propio Expecti-Maxⁿ; Gemini (`google-genai`) opcional para el «¿Por qué?» |
| Despliegue | Docker en Render (`render.yaml`) |
| Pruebas | pytest |

## Ejecutar en local

Necesitas Python 3.11 o superior.

```bash
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements-dev.txt
python start_cloud.py               # servidor TCP (65432) + web (8000)
```

Abre <http://localhost:8000> en 2 a 4 pestañas o computadores de la misma red (en otro equipo, usa `http://<IP-del-servidor>:8000`).

Con Docker:

```bash
docker build -t parques .
docker run -p 8000:8000 parques
```

### Variables de entorno

Copia `.env.example`. Ninguna es obligatoria.

| Variable | Para qué | Por defecto |
|---|---|---|
| `PORT` / `TCP_PORT` | Puertos web y TCP | `8000` / `65432` |
| `DATABASE_URL` | PostgreSQL (Neon) | SQLite en `data/` |
| `GEMINI_API_KEY` | «¿Por qué?» del recomendador | Sin clave: solo el consejo del motor |
| `AI_PROVIDER` | `auto`, `gemini`, `openai` o `none` | `auto` |
| `TURN_TIMEOUT_S` | Límite de cada turno | `90` |
| `RECONNECT_GRACE_S` | Tiempo para volver a la partida | `120` |
| `AI_SEARCH_MS` / `BOT_DELAY_MS` | Tiempo de búsqueda / pausa de los Bots | `300` / `900` |

Las claves de API se leen solo en el servidor y nunca se envían al navegador ni se suben al repositorio.

## Pruebas

```bash
pytest
```

Las pruebas no usan la red: la IA generativa se reemplaza por un proveedor simulado (`AI_PROVIDER=none`).

## Estructura

```
server/        servidor de juego, reglas, salas, turnos, Berkeley, Bots, IA, base de datos
client_web/    cliente web (tablero, HUD, menús, animaciones, audio)
tests/         pruebas con pytest
docs/          especificación, protocolo y arquitectura
client/        cliente de escritorio pygame anterior (ya no se usa)
```

## Referenciación de IA

Este proyecto se desarrolló con asistentes de IA (Claude y Antigravity). Cada archivo generado lleva en su primera línea un comentario de trazabilidad, según el requisito de referenciación académica.
