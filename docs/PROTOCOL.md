# Protocolo de Comunicación por Sockets TCP (IDD)

Todo mensaje entre Servidor y Cliente se transmite por Socket TCP codificado en UTF-8 como una línea JSON terminada en salto de línea (`\n`).

## 1. Estructura General del Paquete
```json
{
  "type": "NOMBRE_DEL_EVENTO",
  "sender": "username_o_SERVER",
  "timestamp": 1762300000.123,
  "payload": {}
}
```

- El servidor asocia el `username` a la **conexión** tras `AUTH_OK`. El campo `sender` de los mensajes del cliente es informativo: el servidor nunca lo usa para autorizar acciones.
- Los clientes web hablan JSON por WebSocket (`/ws`). El gateway abre **un socket TCP propio por pestaña** hacia el servidor y reenvía las líneas sin modificarlas. El puente es asíncrono (`asyncio`, sin un hilo por pestaña), así que ninguna pestaña abierta retrasa los mensajes de las demás.

## 2. Cliente → Servidor

| type | payload | Notas |
|---|---|---|
| `LOBBY_QUERY` | `{}` | Permitido sin registro. Responde `LOBBY_STATE`. |
| `AUTH_LOGIN` | `{username, color, pin? \| token?}` | `color` ∈ `red, green, blue, yellow`. `pin`: 4 dígitos (primera vez registra la cuenta; después debe coincidir). `token`: sesión recordada en el navegador (reemplaza al PIN). |
| `AUTH_FORGET` | `{token}` | «Cambiar de cuenta»: revoca el token guardado. Permitido sin registro. |
| `GAME_START` | `{}` | Solo jugadores registrados, con 2 a 4 jugadores. |
| `SYNC_RESPONSE` | `{local_time}` | Respuesta a `SYNC_REQUEST` (epoch en segundos). |
| `ROLL_DICE` | `{}` | Solo el jugador en turno (semáforo). En la fase `TIRO_INICIAL` lanza el dado inicial. |
| `DRAG_MOVE` | `{token_index, origin, destination, dice_value}` | `dice_value` ∈ {d1, d2, d1+d2}. Cada dado se puede jugar por separado (incluso sobre la ficha que acaba de capturar). `origin = -1` se rechaza: las fichas salen de la cárcel automáticamente con pares (ver `DICE_RESULT.jail_result`). |
| `CROWN_SELECT` | `{token_index}` | Solo tras el premio de 3 pares (`crown_reward`). |
| `BOT_ADD` / `BOT_REMOVE` | `{color, difficulty}` / `{color}` | Solo en la pre-sala. `difficulty` ∈ `normal, hard`; máximo 3 Bots. El Bot entra como cliente TCP con `AUTH_LOGIN {bot_ticket}`; el servidor espera su registro y responde `LOBBY_STATE` o `ERROR`. |
| `CHAT_SEND` | `{text, client_id}` | Máx. 200 caracteres; 1 mensaje cada 1.2 s; `client_id` evita duplicados. |
| `STATS_QUERY` | `{query_type, username?}` | Permitido **sin registro** (solo lectura). `top_winners`, `player_stats`, `match_history`, `player_probability`, `registered_users`, `live_probabilities` (o `win_probability`). |

## 3. Servidor → Cliente

| type | payload |
|---|---|
| `LOBBY_STATE` | `{players:[{username,color,bot}], count, taken_colors, slots:[{color, username\|null, bot}], started, phase, bots, max_bots, min, max}`. `bot` ∈ `null, "normal", "hard"`. Se difunde a **todas** las conexiones (pre-sala en vivo). `phase` ∈ `LOBBY, SYNC, TIRO_INICIAL, JUEGO`. |
| `AUTH_OK` | `{players, your_color, username, token, new_user, ai}`. `ai`: `{enabled, provider, model}` (nunca incluye claves). El cliente guarda `{username, token}` en `localStorage` (nunca el PIN). |
| `AUTH_FAIL` | `{reason, locked?, field?, token_invalid?}`. `locked: true` indica partida en curso (sala bloqueada). `field: "pin"` señala un PIN inválido/incorrecto (5 fallos seguidos bloquean el nombre 60 s); `token_invalid: true` pide volver a escribir el PIN. Los nombres repetidos se rechazan sin distinguir mayúsculas. |
| `PLAYER_JOINED` / `PLAYER_LEFT` | `{username, color, player_count?}` |
| `GAME_STARTED` | `{players, ai}` |
| `SYNC_REQUEST` | `{server_time}` |
| `SYNC_RESULT` | `{offset, server_offset, master_time, source}`. `source` ejemplos: `"NTP time.aws.com"`, `"NTP pool.ntp.org"`, `"HTTP worldtimeapi.org"`, `"local (fallback)"`. |
| `INITIAL_DICE` | `{username, color, dice:[d1,d2], total, round}` |
| `INITIAL_TIE` | `{colors, round}`. Los empatados relanzan. |
| `TURN_ORDER` | `{order:[color…], dice_results, first}` |
| `BOARD_STATE` | `{positions:{color:[p0..p3]}}` |
| `TURN_START` | `{color, username, phase, jail_attempts_left, turn_seconds}`. `phase: "initial"` (fase `TIRO_INICIAL`, añade `round`, `contenders`, `results`) o `"game"`. `turn_seconds`: límite del turno en ambas fases (90 por defecto, `TURN_TIMEOUT_S`; `0` = sin límite). |
| `DICE_RESULT` | `{color, username, dice, is_pair, extra_roll, crown_reward, crownable, jail_result, jail_consumed, remaining_dice, no_legal_moves, turn_over, recommendation, positions, all_positions}`. `recommendation`: `{reason, category, label, token_index?, origin?, destination?, dice_value?, risk?, alternatives?, summary?}`; `category` ∈ `crown, capture, safe, jail, advance, none`. `jail_result`: `{released, released_count, turn_lost, attempts_left}` o `null`; con pares y fichas en la cárcel salen las 4 en la primera salida de la partida (cualquier par); después, todas con 1-1/6-6 o máximo 2 con 2-2…5-5, `jail_consumed: true`, `remaining_dice: []` y el jugador vuelve a lanzar. Los 3 intentos (`attempts_left`) solo aplican con 0 fichas activas. |
| `MOVE_OK` | `{color, username, token_index, origin, destination, positions, captured, remaining_dice, discarded_die, recommendation, extra_roll, turn_over, auto?}`. `auto: true` ⇒ jugada hecha por el servidor por tiempo agotado (también en `DICE_RESULT`, `CROWN_OK` e `INITIAL_DICE`). |
| `TURN_TIMEOUT` | `{color, username, seconds, phase}`. El jugador superó el límite del turno: a continuación el servidor juega por él **al azar** con los mensajes de siempre marcados con `auto: true` (`DICE_RESULT` si no había lanzado, `MOVE_OK` por cada dado, `CROWN_OK`; `INITIAL_DICE` si `phase: "initial"`) y termina con el `TURN_START` del siguiente jugador. |
| `MOVE_FAIL` | `{reason}` |
| `CROWN_OK` | `{success, color, username, token_index, positions}` |
| `GAME_OVER` | `{winner, color, reason: "meta" \| "abandono", positions, bot_lines:[{username,color,text}]}`. Si no queda ningún humano la partida termina por abandono sin ganador. Luego el lobby se reabre y todos deben volver a registrarse. |
| `STATS_RESPONSE` | `{query_type, …resultados}`. `player_probability` → `{username, matches, wins, win_rate, smoothed_rate, live_progress, probability, method}`; `registered_users` → `{results:[username]}`; usuario inexistente → `{error}`. |
| `RECOMMENDATION` | **Privado**, solo al humano en turno: `{seq, token_index, origin, destination, dice_value, plan:[…], category, label, reason, summary, risk_level, risk_text, metrics:{captured, risk_before, risk_after, risk_hits, capture_chance_next, steps, safe}, options:[{rank, summary, delta, risk_after}], margin, alternatives, engine, ai:{enabled, provider, model, pending}}`. `reason`: consejo corto sin números de casilla (p. ej. «Usa el 3 con la ficha 1 para llevarla al seguro.»); `risk_level` ∈ `ninguno, bajo, medio, alto`. `DICE_RESULT.recommendation` y `MOVE_OK.recommendation` solo llevan avisos públicos (cárcel, coronar, sin jugadas) o `null`. |
| `AI_EXPLANATION` | `{seq, text \| null, source}`. Consejo reescrito por la IA generativa para la recomendación `seq` (sin casillas ni porcentajes); `text: null` ⇒ queda el consejo del motor. |
| `CHAT_MSG` | `{id, username, color, text, kind: "human" \| "bot", ts}` |
| `ERROR` | `{reason}` (por ejemplo, `"Bloqueado por semáforo: no es tu turno"`) |

## 4. Flujo de una partida
1. Las pestañas envían `LOBBY_QUERY` y luego `AUTH_LOGIN`. El servidor difunde `LOBBY_STATE`.
2. `GAME_START` (con 2 a 4 jugadores) produce `GAME_STARTED` y cierra el lobby.
3. Berkeley: `SYNC_REQUEST`, `SYNC_RESPONSE` y `SYNC_RESULT` (reloj maestro externo NTP/HTTP).
4. Fase `TIRO_INICIAL` (interactiva): `TURN_START{phase:"initial"}` habilita con el semáforo a un jugador a la vez (orden de asientos rojo, amarillo, azul, verde); ese jugador envía `ROLL_DICE` y todos reciben `INITIAL_DICE`. Si hay empate en el mayor puntaje, `INITIAL_TIE` y solo los empatados relanzan (`round` + 1). Al haber ganador: `TURN_ORDER`, `BOARD_STATE` y `TURN_START{phase:"game"}` para el ganador (3 intentos para sacar pares).
5. Turno: `ROLL_DICE`, `DICE_RESULT`, después `DRAG_MOVE` y `MOVE_OK` por cada dado, y `TURN_START` del siguiente jugador.
6. Fin: `GAME_OVER` y reapertura del lobby (`LOBBY_STATE` con `started: false`).
