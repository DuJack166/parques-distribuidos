<!-- Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica. -->
# Arquitectura

```
Navegador ──WebSocket /ws──▶ server/web_gateway.py ──socket TCP (1 por pestaña)──▶ server/main.py
                                (FastAPI)                                         (1 hilo por cliente)
```

| Módulo | Responsabilidad |
|---|---|
| `server/main.py` | Accept-loop TCP, sesiones, despacho de mensajes y desconexiones. |
| `server/lobby.py` | Pre-sala en vivo (`LOBBY_STATE` con `slots`), registro y nombres únicos sin distinguir mayúsculas. |
| `server/game_setup.py` | `GAME_START`, Berkeley (NTP `time.aws.com`), fin de partida y consultas de estadísticas. |
| `server/initial_roll.py` | Fase interactiva `TIRO_INICIAL`: un jugador a la vez y desempate. |
| `server/game_flow.py` | Acciones de turno (`ROLL_DICE`, `DRAG_MOVE`, `CROWN_SELECT`) bajo el semáforo. |
| `server/turn_manager.py` | `threading.Semaphore(1)` + `Lock` + `Condition` de turnos. |
| `server/board_engine.py`, `board_rules.py` | Reglas: movimientos, capturas, seguros, pasillos, cárcel y coronación. |
| `server/ai/` | Motor estratégico determinista: `dice` (36 tiros, probabilidades exactas), `state` (planes de turno), `evaluate` (vector Maxⁿ), `search` (Expecti-Maxⁿ *anytime*), `policies` (Bot Normal / Difícil), `recommender` + `explain`, `simulate` (torneos). |
| `server/bots/` | Bots como clientes TCP reales (`bot_socket` red, `bot_client` juego), alta/baja con ticket y espera del registro (`bot_manager`), personalidades y chat con frases propias, sin IA generativa (`personalities`, `chat_brain`, `events`). |
| `server/llm/` | IA generativa opcional (Gemini / OpenAI): `config`, `providers`, `service` (asyncio en hilo propio, timeout, caché, cortacircuitos), `guard` (rechaza cifras inventadas, casillas y porcentajes), `prompts`. Solo reescribe el consejo del recomendador. |
| `server/recommend_flow.py`, `chat.py`, `disconnect.py` | Recomendación privada (consejo corto + nivel de riesgo) y su versión con IA; chat por TCP; desconexiones (sin humanos, la partida termina). |
| `server/advisor_ai.py`, `advisor_risk.py` | Fachada compatible sobre `server/ai/`. |
| `server/stats_db.py`, `db_backend.py` | Usuarios, PIN, sesiones e historial en PostgreSQL (`DATABASE_URL`) o SQLite. |
| `server/auth.py` | PIN de 4 dígitos (hash PBKDF2), tokens de sesión y bloqueo por intentos. |
| `server/win_model.py` | Probabilidad de victoria (Laplace + SPEC §5). |
| `client_web/` | Solo pinta el estado y envía intenciones (arrastre, dados, consultas). |

Fases de la partida: `LOBBY → SYNC (Berkeley) → TIRO_INICIAL → JUEGO → LOBBY`.

## Despliegue

Variables de entorno (ver `.env.example`):
- `DATABASE_URL`: PostgreSQL (Neon, Supabase…). Si existe, se usa en lugar de SQLite y las estadísticas nunca se borran.
- `HOST` (`0.0.0.0`)
- `PORT` (lo asigna la plataforma)
- `TCP_PORT` (65432, interno)
- `TCP_HOST`
- `STATS_DB_PATH` (`data/parques_stats.db`)

- **Render (gratis) + Neon (gratis):** *New → Blueprint* con `render.yaml` (Dockerfile, health check `/health`); al crear el Blueprint, Render pide `DATABASE_URL`, que se pega desde Neon. Así los datos sobreviven a los reinicios del plan gratuito.
- **Railway / Heroku:** usan el `Procfile` (`web: python start_cloud.py`), `requirements.txt` (solo dependencias del servidor) y `runtime.txt` (Python 3.11). Para persistir estadísticas, monta un volumen y apunta `STATS_DB_PATH` a él.
- **AWS EC2:** `./deploy_aws.sh`, que usa `docker-compose.yml` con un volumen `stats-data`.
- **Local:**
  - `pip install -r requirements-dev.txt`
  - `python start_cloud.py`
  - abre `http://localhost:8000`

Berkeley consulta NTP `time.aws.com` por UDP/123. Si la plataforma bloquea UDP, usa `pool.ntp.org` y luego HTTP `worldtimeapi.org` como respaldo automático.

## Bots e IA (Nota 2)
- **Algoritmo:** Expecti-Maxⁿ de una ronda con evaluación exacta. Raíz: todos los planes del tiro (suma o dados por separado). Por cada rival: nodo de azar sobre los 21 resultados (pesos 1/36 y 2/36) y su mejor respuesta Maxⁿ. Profundización *anytime* (top 3 → top 8 → mi siguiente tiro) con presupuesto `AI_SEARCH_MS`.
- **Por qué no otros:** Expectiminimax y Paranoid asumen 2 bandos; MCTS necesita miles de simulaciones (inviable en 0.1 CPU de Render sin pausas).
- **Medición (`tools/bot_tournament.py`):** Difícil gana ~75 % a Normal en 2 jugadores y ~50 % contra 3 Normales (azar: 25 %). La búsqueda profunda aporta poco sobre la evaluación exacta inmediata (63–57 en 120 partidas): la fuerza viene de las probabilidades exactas.
- **Limitaciones:** sin barreras (el motor no las tiene); horizonte de una ronda; el efecto de cada rival se suma de forma independiente; el re-tiro por pares se aproxima.
- **IA generativa:** `AI_PROVIDER` (`auto`), `GEMINI_API_KEY` / `OPENAI_API_KEY`, `AI_MODEL`. Sin clave o ante error se usa el consejo del motor.
