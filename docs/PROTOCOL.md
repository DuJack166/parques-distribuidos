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

- El servidor asocia el `username` a la **conexión** tras `AUTH_OK` y, desde entonces, enruta sus mensajes a la sala en la que esté (`ROOM_JOINED`). El campo `sender` de los mensajes del cliente es informativo: el servidor nunca lo usa para autorizar acciones.
- Los clientes web hablan JSON por WebSocket (`/ws`). El gateway abre **un socket TCP propio por pestaña** hacia el servidor y reenvía las líneas sin modificarlas. El puente es asíncrono (`asyncio`, sin un hilo por pestaña), así que ninguna pestaña abierta retrasa los mensajes de las demás.

## 2. Cliente → Servidor

| type | payload | Notas |
|---|---|---|
| `AUTH_CHECK` | `{username}` | Sin sesión. Responde `AUTH_CHECK_RESULT` (¿el nombre está libre en la base de datos?). |
| `AUTH_REGISTER` | `{username, password}` | Sin sesión. Nombre único sin distinguir mayúsculas; contraseña ≥ 6 caracteres. Responde `AUTH_OK` o `AUTH_FAIL`. |
| `AUTH_LOGIN` | `{username, password \| token}` | Sin sesión. `token`: sesión recordada en el navegador (reemplaza a la contraseña). Los Bots envían `{username, color, bot_ticket}` y entran directo a su sala. |
| `AUTH_LOGOUT` | `{token}` | «Cerrar sesión»: revoca el token, sale de la sala y deja la conexión sin usuario. |
| `PING` | `{}` | Latido del cliente (cada 15 s). Responde `PONG`; sin respuesta en 40 s el cliente da la conexión por muerta y abre otra. |
| `ROOMS_QUERY` | `{}` | Responde `ROOMS_STATE` (las 10 salas públicas). |
| `ROOM_JOIN` | `{room_id}` o `{code}` | Entra a una sala pública (`public-1` … `public-10`) o a una privada por su código de 4 caracteres. Responde `ROOM_JOINED` o `ROOM_FAIL`. |
| `ROOM_CREATE` | `{kind}` | `kind` ∈ `private` (con código), `bots` (individual). Crea la sala y entra en ella. |
| `ROOM_LEAVE` | `{}` | Sale de la sala (en partida es abandono y no se puede volver; cortarse la conexión **no** lo es: ver `GAME_RESUME`). Responde `ROOM_LEFT` y `ROOMS_STATE`. |
| `LOBBY_QUERY` | `{}` | Dentro de una sala: responde su `LOBBY_STATE`. |
| `COLOR_SELECT` | `{color}` | Pre-sala: cambia a otro color libre. `color` ∈ `red, green, blue, yellow`. |
| `GAME_START` | `{}` | Jugadores de la sala, con 2 a 4 jugadores. En salas **públicas** se rechaza (`ERROR`): se usa `READY_SET`. |
| `READY_SET` | `{ready}` | Solo salas públicas, en la pre-sala: marca o quita «Listo para jugar». Con todos los humanos listos (y 2+ jugadores) empieza una cuenta regresiva de 5 s y llega `GAME_STARTED`. |
| `SYNC_RESPONSE` | `{local_time}` | Respuesta a `SYNC_REQUEST` (epoch en segundos). |
| `ROLL_DICE` | `{}` | Solo el jugador en turno (semáforo). En la fase `TIRO_INICIAL` lanza el dado inicial. |
| `DRAG_MOVE` | `{token_index, origin, destination, dice_value}` | `dice_value` ∈ {d1, d2, d1+d2}. Cada dado se puede jugar por separado, salvo con la ficha que acaba de capturar usando un dado (`MOVE_OK.locked_token`). `origin = -1` se rechaza: las fichas salen de la cárcel automáticamente con pares (ver `DICE_RESULT.jail_result`). |
| `CROWN_SELECT` | `{token_index}` | Solo tras el premio de 3 pares (`crown_reward`). |
| `BOT_ADD` / `BOT_REMOVE` | `{color, difficulty}` / `{color}` | Solo en la pre-sala de una sala `bots` o de una sala `private` (aquí solo su creador, `room.host`; otro jugador recibe `ERROR`). En las públicas: `BOT_VOTE_START`. `difficulty` ∈ `normal, hard`; máximo 3 Bots. El Bot entra como cliente TCP con `AUTH_LOGIN {bot_ticket}`; el servidor espera su registro y responde `LOBBY_STATE` o `ERROR`. |
| `BOT_VOTE_START` | `{difficulty}` | Pre-sala de una sala **pública**: propone añadir un Bot (cuenta como voto «sí»). Una votación a la vez. |
| `BOT_VOTE_CAST` | `{id, yes}` | Voto Sí/No de un humano de la sala en la votación `id`. |
| `VOICE_JOIN` / `VOICE_LEAVE` | `{}` | Chat de voz de la sala (solo humanos). Responde `VOICE_PEERS` al que entra y difunde `VOICE_STATE`. Salir de la sala también deja la voz. |
| `VOICE_SIGNAL` | `{to, data}` | Señalización WebRTC (`data` = `{sdp}` o `{candidate}`) hacia otro miembro de la voz de la misma sala; máx. 16 KB y 120 cada 10 s. El audio no pasa por el servidor. |
| `CHAT_SEND` | `{text, client_id}` | Máx. 200 caracteres; 1 mensaje cada 1.2 s; `client_id` evita duplicados. |
| `STATS_QUERY` | `{query_type, username?}` | Solo lectura. `player_probability` es privada: siempre responde la del usuario de la sesión (ignora `username`). `top_winners`, `player_stats`, `match_history`, `player_probability`, `registered_users`, `live_probabilities` (o `win_probability`; fuera de una sala no hay progreso en vivo). |

## 3. Servidor → Cliente

| type | payload |
|---|---|
| `AUTH_CHECK_RESULT` | `{username, available, reason}` |
| `AUTH_OK` | `{username, token, new_user, ai, resume}`. `resume: true` ⇒ el usuario tenía asiento en una partida en curso (se le cayó la conexión): enseguida llega `GAME_RESUME` y no se va al menú. `ai`: `{enabled, provider, model}` (nunca incluye claves). El cliente guarda `{username, token}` (nunca la contraseña) en `localStorage` si el jugador marcó «Mantener la sesión iniciada en este PC», o en `sessionStorage` (solo esa pestaña) si no. Le sigue un `ROOMS_STATE`. Para un Bot: `{room, your_color, username, players, ai}`. |
| `AUTH_FAIL` | `{reason, field?, token_invalid?}`. `field` ∈ `username, password` señala el campo con error (nombre repetido o inválido, contraseña corta o incorrecta; 5 fallos seguidos bloquean el nombre 60 s); `token_invalid: true` pide iniciar sesión de nuevo. |
| `ROOMS_STATE` | `{rooms:[{id, name, kind, count, max, players:[username], started, phase}]}`. Las 10 salas públicas; se difunde a los usuarios que están en el menú cada vez que una cambia. |
| `ROOM_JOINED` | `{room:{id, kind, name, code, bots_allowed, bot_vote, host}, your_color, username, players, ai}`. `bot_vote: true` en salas públicas (Bots por votación). `host`: creador de la sala (primer humano; si sale pasa al siguiente) — en las privadas es quien maneja los Bots. `kind` ∈ `public, private, bots`; `code` solo en salas privadas. |
| `ROOM_FAIL` | `{reason, locked?}`. `locked: true` indica partida en curso (sala bloqueada). También: sala llena, código inexistente, usuario ya sentado en otra sala. |
| `ROOM_LEFT` | `{kicked?, reason?}`. `kicked: true` ⇒ el servidor lo sacó de la sala pública por no dar «Listo para jugar» en 1 minuto. |
| `LOBBY_STATE` | `{room, players:[{username,color,bot}], count, taken_colors, slots:[{color, username\|null, bot}], started, phase, bots, max_bots, min, max, vote}`. `vote`: la votación de Bots abierta (como `BOT_VOTE`) o `null`. `ready` (solo salas públicas, si no `null`): `{players:[username listo], deadlines:{username: segundos que le quedan}, countdown: segundos para iniciar \| null, grace: 60, seconds: 5}`. `bot` ∈ `null, "normal", "hard"`. Se difunde a los jugadores de la sala (pre-sala en vivo). `phase` ∈ `LOBBY, SYNC, TIRO_INICIAL, JUEGO`. |
| `PLAYER_JOINED` / `PLAYER_LEFT` | `{username, color, player_count?}` |
| `PLAYER_AWAY` / `PLAYER_BACK` | `{username, color, seconds?}`. En partida, un humano perdió la conexión: conserva asiento y fichas (si le toca, el límite de tiempo juega por él) y tiene `seconds` (`RECONNECT_GRACE_S`, 120 por defecto: 2 min) para volver; si no vuelve, `PLAYER_LEFT` (abandono). `PLAYER_BACK`: volvió. |
| `GAME_RESUME` | `{room, your_color, username, players, phase, playing, order, positions, turn:{color, username, phase, jail_attempts_left, seconds_left, …}, last_dice, remaining_dice, locked_token, pending_crown, crownable, away, sync, ai}`. Estado completo para seguir jugando tras reconectarse; si es su turno y tiene dados, llega otra vez su `RECOMMENDATION`. |
| `SESSION_REPLACED` | `{reason}`. La cuenta volvió a la partida desde otra pestaña o dispositivo: esta conexión deja de reconectarse sola. |
| `GAME_STARTED` | `{players, ai}` |
| `SYNC_REQUEST` | `{server_time}` |
| `SYNC_RESULT` | `{offset, server_offset, master_time, source}`. `source` ejemplos: `"NTP time.aws.com"`, `"NTP pool.ntp.org"`, `"HTTP worldtimeapi.org"`, `"local (fallback)"`. |
| `INITIAL_DICE` | `{username, color, dice:[d1,d2], total, round}` |
| `INITIAL_TIE` | `{colors, round}`. Los empatados relanzan. |
| `TURN_ORDER` | `{order:[color…], dice_results, first}` |
| `BOARD_STATE` | `{positions:{color:[p0..p3]}}` |
| `TURN_START` | `{color, username, phase, jail_attempts_left, turn_seconds, single_die?}`. `single_die: true` ⇒ último tramo (3 fichas en la Meta y la última a ≤ 6 casillas): lanzará un solo dado. `phase: "initial"` (fase `TIRO_INICIAL`, añade `round`, `contenders`, `results`) o `"game"`. `turn_seconds`: límite del turno en ambas fases (90 por defecto, `TURN_TIMEOUT_S`; `0` = sin límite). |
| `DICE_RESULT` | `{color, username, dice, is_pair, single_die, extra_roll, crown_reward, crownable, jail_result, jail_consumed, remaining_dice, no_legal_moves, turn_over, recommendation, positions, all_positions}`. `recommendation`: `{reason, category, label, token_index?, origin?, destination?, dice_value?, risk?, alternatives?, summary?}`; `category` ∈ `crown, capture, safe, jail, advance, none`. `jail_result`: `{released, released_count, turn_lost, attempts_left}` o `null`; con pares y fichas en la cárcel salen todas con 1-1/6-6 o máximo 2 con 2-2…5-5 (en toda la partida), `jail_consumed: true`, `remaining_dice: []` y el jugador vuelve a lanzar. Los 3 intentos (`attempts_left`) solo aplican con 0 fichas activas. |
| `MOVE_OK` | `{color, username, token_index, origin, destination, positions, captured, remaining_dice, discarded_die, locked_token, recommendation, extra_roll, turn_over, auto?}`. `locked_token`: ficha que capturó con un solo dado y no puede usar el dado restante (`null` si no hay). `auto: true` ⇒ jugada hecha por el servidor por tiempo agotado (también en `DICE_RESULT`, `CROWN_OK` e `INITIAL_DICE`). |
| `TURN_TIMEOUT` | `{color, username, seconds, phase}`. El jugador superó el límite del turno: a continuación el servidor juega por él **al azar** con los mensajes de siempre marcados con `auto: true` (`DICE_RESULT` si no había lanzado, `MOVE_OK` por cada dado, `CROWN_OK`; `INITIAL_DICE` si `phase: "initial"`) y termina con el `TURN_START` del siguiente jugador. |
| `MOVE_FAIL` | `{reason}` |
| `CROWN_OK` | `{success, color, username, token_index, positions}` |
| `GAME_OVER` | `{winner, color, reason: "meta" \| "abandono", positions, bot_lines:[{username,color,text}]}`. Si no queda ningún humano la partida termina por abandono sin ganador (en el historial se guarda el Bot más adelantado como ganador: el abandono cuenta como derrota). Luego la sala queda vacía (0/4) y los jugadores vuelven al menú con su sesión iniciada. |
| `STATS_RESPONSE` | `{query_type, …resultados}`. `player_probability` → `{username, matches, wins, win_rate, smoothed_rate, live_progress, score, probability, method}`; `live_probabilities` → `{results:[…, color, bot, history_share, board_share, simulations], probability}` con `probability = board_share` (solo el tablero: fracción de partidas simuladas que gana; suman 100 %). `player_probability` (la propia) en partida: `probability = 0.4·history_share + 0.6·board_share` (historial repartido en la sala + tablero); `score = 0.4·tasa + 0.6·progreso` queda como referencia del enunciado; los Bots usan su historial real; `registered_users` → `{results:[username]}`; usuario inexistente → `{error}`. |
| `RECOMMENDATION` | **Privado**, solo al humano en turno: `{seq, token_index, origin, destination, dice_value, plan:[…], category, label, reason, summary, risk_level, risk_text, metrics:{captured, risk_before, risk_after, risk_hits, capture_chance_next, steps, safe}, options:[{rank, summary, delta, risk_after}], margin, alternatives, engine, ai:{enabled, provider, model, pending}}`. `reason`: consejo corto sin números de casilla (p. ej. «Usa el 3 con la ficha 1 para llevarla al seguro.»); `risk_level` ∈ `ninguno, bajo, medio, alto`. `DICE_RESULT.recommendation` y `MOVE_OK.recommendation` solo llevan avisos públicos (cárcel, coronar, sin jugadas) o `null`. |
| `AI_EXPLANATION` | `{seq, text \| null, source}`. Justificación («¿Por qué?») redactada por la IA generativa para la recomendación `seq`: compara la jugada elegida con las opciones descartadas (`RECOMMENDATION.options`), sin casillas, porcentajes ni cifras ajenas. El cliente la muestra debajo del consejo; `text: null` ⇒ solo queda el consejo del motor. |
| `BOT_VOTE` | `{id, status, proposer, difficulty, yes:[username], no:[username], needed, voters, seconds_left, reason}`. `status` ∈ `open, approved, rejected, expired, cancelled`. `needed` = mayoría de los humanos presentes (`voters // 2 + 1`). Con `approved` entra un Bot en el primer color libre (luego llega `LOBBY_STATE`). |
| `VOICE_PEERS` | `{peers:[username], ice_servers}`. Solo al que entra: él envía la oferta a cada `peer` (nunca hay ofertas cruzadas). `ice_servers`: STUN públicos y, si existen `TURN_URL`/`TURN_USERNAME`/`TURN_CREDENTIAL`, un TURN. |
| `VOICE_STATE` | `{members:[username]}`. Quién está en la voz de la sala. |
| `VOICE_SIGNAL` | `{from, data}`. Señalización WebRTC reenviada sin modificar. |
| `CHAT_MSG` | `{id, username, color, text, kind: "human" \| "bot", ts}` |
| `ERROR` | `{reason}` (por ejemplo, `"Bloqueado por semáforo: no es tu turno"`) |

## 4. Flujo de una partida
1. La pestaña abre el socket y envía `AUTH_REGISTER` o `AUTH_LOGIN` (con el token guardado entra sola). El servidor responde `AUTH_OK` y `ROOMS_STATE`.
2. Desde el menú: `ROOM_JOIN` (pública o privada con código) o `ROOM_CREATE` (privada o con Bots). El servidor responde `ROOM_JOINED` y difunde `LOBBY_STATE` en la sala y `ROOMS_STATE` a quienes están en el menú. En la pre-sala: `COLOR_SELECT`, `BOT_ADD`.
3. `GAME_START` (con 2 a 4 jugadores; en las salas públicas, `READY_SET` de todos y 5 s de cuenta regresiva) produce `GAME_STARTED` y bloquea la sala.
4. Berkeley: `SYNC_REQUEST`, `SYNC_RESPONSE` y `SYNC_RESULT` (reloj maestro externo NTP/HTTP).
5. Fase `TIRO_INICIAL` (interactiva): `TURN_START{phase:"initial"}` habilita con el semáforo a un jugador a la vez (orden de asientos rojo, amarillo, azul, verde); ese jugador envía `ROLL_DICE` y todos reciben `INITIAL_DICE`. Si hay empate en el mayor puntaje, `INITIAL_TIE` y solo los empatados relanzan (`round` + 1). Al haber ganador: `TURN_ORDER`, `BOARD_STATE` y `TURN_START{phase:"game"}` para el ganador (3 intentos para sacar pares).
6. Turno: `ROLL_DICE`, `DICE_RESULT`, después `DRAG_MOVE` y `MOVE_OK` por cada dado, y `TURN_START` del siguiente jugador.
7. Fin: `GAME_OVER`; la sala vuelve a 0/4 (`ROOMS_STATE` con `started: false`) y los jugadores regresan al menú.
