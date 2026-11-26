<!-- Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica. -->
# Arquitectura

```
Navegador ──WebSocket /ws──▶ server/web_gateway.py ──socket TCP (1 por pestaña)──▶ server/main.py
                                (FastAPI)                                         (1 hilo por cliente)
```

| Módulo | Responsabilidad |
|---|---|
| `server/main.py` | Concentrador: accept-loop TCP (un hilo por cliente), sesiones y enrutamiento de cada mensaje a la sala del jugador. |
| `server/accounts.py`, `server/auth.py` | Cuentas: registro e inicio de sesión con contraseña (hash `pbkdf2_hmac`), consulta de nombre libre, tokens de sesión y bloqueo por intentos. |
| `server/rooms.py` | Directorio de salas: 10 públicas fijas (`ROOMS_STATE` en vivo), privadas con código de 4 caracteres y salas individuales de Bots; una sala a la vez por usuario. |
| `server/room.py` | `GameRoom`: el estado de **una** partida (motor, `TurnManager`, Bots, chat, temporizador); una instancia por sala, sin estado compartido. |
| `server/lobby.py` | Pre-sala de la sala (`LOBBY_STATE` con `slots`): entrar, color libre automático y `COLOR_SELECT`, nombres únicos sin distinguir mayúsculas, Bots. |
| `server/bot_vote.py` | Votación de Bots en la pre-sala pública (`BOT_VOTE_START` / `BOT_VOTE_CAST` → `BOT_VOTE`): mayoría de los humanos presentes, un Bot por votación. |
| `server/game_setup.py`, `server/stats_flow.py` | `GAME_START`, Berkeley (NTP `time.aws.com`), fin de partida (la sala vuelve a 0/4) y consultas de estadísticas. |
| `server/initial_roll.py` | Fase interactiva `TIRO_INICIAL`: un jugador a la vez y desempate. |
| `server/game_flow.py` | Acciones de turno (`ROLL_DICE`, `DRAG_MOVE`, `CROWN_SELECT`) bajo el semáforo. |
| `server/turn_manager.py` | `threading.Semaphore(1)` + `Lock` + `Condition` de turnos. |
| `server/board_engine.py`, `board_rules.py` | Reglas: movimientos, capturas, seguros, pasillos, cárcel y coronación. |
| `server/ai/` | Motor estratégico determinista: `dice` (36 tiros, probabilidades exactas), `state` (planes de turno), `evaluate` (vector Maxⁿ), `search` (Expecti-Maxⁿ *anytime*), `policies` (Bot Normal / Difícil), `recommender` + `explain`, `simulate` (torneos). |
| `server/bots/` | Bots como clientes TCP reales (`bot_socket` red, `bot_client` juego), alta/baja con ticket y espera del registro (`bot_manager`), personalidades y chat con frases propias, sin IA generativa (`personalities`, `chat_brain`, `events`). |
| `server/llm/` | IA generativa opcional (Gemini / OpenAI): `config`, `providers`, `service` (asyncio en hilo propio, timeout, caché, cortacircuitos), `guard` (rechaza cifras inventadas, casillas y porcentajes), `prompts`. Solo redacta el «¿Por qué?» de la jugada que eligió el motor. |
| `server/recommend_flow.py`, `chat.py`, `disconnect.py` | Recomendación privada (consejo corto + nivel de riesgo) y su versión con IA; chat por TCP; desconexiones (sin humanos, la partida termina). |
| `server/advisor_ai.py`, `advisor_risk.py` | Fachada compatible sobre `server/ai/`. |
| `server/stats_db.py`, `db_backend.py` | Usuarios, hash de contraseña, sesiones e historial en PostgreSQL (`DATABASE_URL`) o SQLite. |
| `server/win_model.py` | Probabilidad de victoria (Laplace + SPEC §5). |
| `client_web/` | Solo pinta el estado y envía intenciones. `nav.js` (pantallas), `account.js` (registro/sesión), `rooms.js` (salas y pre-sala), `vote.js` (votación de Bots en sala pública), `chat.js` (chat de pre-sala y partida), `content.js` (Acerca, Instrucciones, modales), `app.js` + `ui.js` + `render.js` (partida). |
| `client/` | Cliente de escritorio pygame **heredado**: usa el protocolo anterior (PIN y sala única) y no se conecta al servidor actual. |

Flujo del usuario: `Portada → Registro / Inicio de sesión → Menú → Jugar (pública · privada · Bots) → Pre-sala → Partida → Menú`.

Fases de la partida en cada sala: `LOBBY → SYNC (Berkeley) → TIRO_INICIAL → JUEGO → LOBBY`.

## Diagrama de arquitectura (Nota 3)

```mermaid
flowchart LR
  subgraph Clientes
    B1[Navegador jugador 1]
    B2[Navegador jugador 2..4]
  end
  subgraph Nube["Render (contenedor Docker)"]
    GW["web_gateway.py<br/>FastAPI · WebSocket /ws<br/>1 socket TCP por pestaña"]
    subgraph TCP["server/main.py · ParquesServer (socket TCP + 1 hilo por cliente)"]
      ROOMS[Directorio de salas<br/>10 públicas · privadas · Bots]
      ROOM["GameRoom (una por sala)"]
      TM["TurnManager<br/>Semaphore(1) + Lock"]
      BE["BoardEngine<br/>reglas del tablero"]
      AI["server/ai<br/>Expecti-Maxⁿ · recomendador"]
      LLM["LLMService<br/>asyncio en hilo propio"]
      BOTS["BotClient<br/>(cliente TCP real, 1 hilo)"]
    end
  end
  DB[(PostgreSQL Neon<br/>o SQLite)]
  NTP[[NTP time.aws.com /<br/>pool.ntp.org / worldtimeapi]]
  GEM[[Gemini / OpenAI<br/>opcional]]

  B1 & B2 -- JSON por WebSocket --> GW
  GW -- líneas JSON por TCP --> ROOMS
  BOTS -- mismo protocolo TCP --> ROOMS
  ROOMS --> ROOM
  ROOM --> TM & BE & AI
  ROOM -- consejo --> LLM
  LLM -- HTTPS --> GEM
  ROOM -- Berkeley --> NTP
  ROOM -- cuentas e historial --> DB
```

## Diagrama de clases (Nota 3)

```mermaid
classDiagram
  class ParquesServer {
    +stats: StatsDB
    +llm: LLMService
    +sessions: list
    +serve()
  }
  class GameRoom {
    +room_id, kind, code, host
    +engine: BoardEngine
    +turns: TurnManager
    +phase: LOBBY|SYNC|TIRO_INICIAL|JUEGO
  }
  class BoardEngine {
    +add_player(color)
    +register_dice_roll(color, dice)
    +release_from_jail(color, dice)
    +move_token(color, idx, origin, dest, value)
    +crown_token(color, idx)
    +has_won(color)
  }
  class TurnManager {
    -_semaphore: Semaphore(1)
    -_lock: Lock
    +set_turn_order(dice_results)
    +try_acquire_turn(color)
    +release_turn(color)
    +advance_turn()
  }
  class BotManager {
    +add(color, difficulty)
    +redeem(ticket, user, color)
    +remove(color)
  }
  class BotSocket { <<Thread>> }
  class BotClient
  class NormalPolicy { +choose(state, color, dice) }
  class HardPolicy { +choose(state, color, dice) }
  class LLMService {
    +config: LLMConfig
    +request(system, prompt, on_done)
    +status()
  }
  class GeminiProvider { +generate(system, prompt, max_tokens) }
  class OpenAIProvider { +generate(system, prompt, max_tokens) }
  class StatsDB {
    +register_user(name, hash)
    +save_match(winner, players)
    +top_winners(limit)
    +player_stats(name)
  }
  class LobbyMixin
  class InitialRollMixin
  class GameSetupMixin
  class GameFlowMixin
  class AccountsMixin
  class RoomsMixin
  class StatsMixin

  AccountsMixin <|-- ParquesServer
  RoomsMixin <|-- ParquesServer
  StatsMixin <|-- ParquesServer
  LobbyMixin <|-- GameRoom
  InitialRollMixin <|-- GameRoom
  GameSetupMixin <|-- GameRoom
  GameFlowMixin <|-- GameRoom
  BotSocket <|-- BotClient
  ParquesServer "1" o-- "*" GameRoom : salas
  ParquesServer --> StatsDB
  ParquesServer --> LLMService
  GameRoom *-- BoardEngine
  GameRoom *-- TurnManager
  GameRoom *-- BotManager
  BotManager --> "0..3" BotClient : lanza
  BotClient ..> NormalPolicy
  BotClient ..> HardPolicy
  LLMService --> GeminiProvider
  LLMService --> OpenAIProvider
```

Funciones de módulo (sin clase): `sync_berkeley.get_master_time` / `calculate_offsets` (Berkeley) y `win_model.win_probability` (probabilidad de victoria).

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

## Uso de IA y referencias (Nota 4)
- **Herramientas:** Antigravity y Claude Code (modelos Claude de Anthropic) como asistentes de programación. Cada archivo generado o editado con ellas lleva una cabecera `Archivo generado con asistencia de IA … – Trazabilidad académica`.
- **En qué se usó:** integración del back (servidor TCP, salas, motor) con el front web (gateway WebSocket, HUD, animaciones), motor de los Bots y del recomendador (`server/ai/`), pruebas automáticas (`tests/`) y esta documentación (incluidos los diagramas).
- **Cómo se verificó:** metodología SDD + IDD + TDD (`AGENTS.md`): toda regla está en `docs/SPEC.md`, todo mensaje en `docs/PROTOCOL.md` y cada módulo tiene sus pruebas (`pytest`).
- **IA dentro del juego:** Gemini (`google-genai`, Interactions API) u OpenAI (Responses API) solo **justifican** la jugada: reciben la que eligió el motor y las mejores que descartó (captura, corona, seguro, nivel de riesgo) y explican por qué es mejor; la jugada y las cifras las calcula el motor determinista. Se comprueba con `python tools/check_gemini.py` (llamada real) o en `GET /health` (campo `ai`), y en la partida aparece «¿Por qué? · Gemini» debajo del consejo.
- **Reglas del juego:** [Parqués – Wikipedia](https://es.wikipedia.org/wiki/Parqu%C3%A9s), referencia del enunciado.
