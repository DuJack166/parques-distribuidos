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
| `server/advisor_ai.py`, `advisor_risk.py` | Recomendador heurístico con justificación y riesgo de captura. |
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
