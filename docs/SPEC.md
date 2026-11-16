# Especificación Técnica del Juego (SDD)

## 1. Geometría del Tablero
- **Casillas comunes:** 68 casillas perimetrales numeradas del `0` al `67`.
- **Pasillos de llegada (color):** 4 pasillos exclusivos de 7 casillas cada uno (total 28 casillas internas). `68 + 28 = 96 casillas totales`.
- **Colores y Posiciones Especiales (4 jugadores):**
  - **Rojo:** Salida en `0`, Seguro tras salida en `7`, Seguro antes de entrada en `63`, Entrada a pasillo propio tras `63`.
  - **Amarillo:** Salida en `17`, Seguro en `24`, Seguro de entrada en `12`.
  - **Azul:** Salida en `34`, Seguro en `41`, Seguro de entrada en `29`.
  - **Verde:** Salida en `51`, Seguro en `58`, Seguro de entrada en `46`.
  - **Total casillas especiales:** 4 Salidas + 12 Seguros = 16 casillas especiales.
  - *Curvas:* entre cada Salida y el Seguro siguiente hay 6 casillas en abanico (1-6, 18-23, 35-40, 52-57). El cliente web redibuja cada abanico con 6 cuñas iguales y coloca la ficha sobre el eje radial de su cuña (ángulo medio entre sus dos líneas), desplazada del radio medio hacia el arco exterior —donde la cuña es más ancha— hasta quedar rodeada de blanco: mínimo 7 px entre el borde de la ficha y cualquier línea negra (5 px si varias fichas comparten la cuña, apiladas sobre ese eje). En las casillas rectas la ficha tampoco llena la casilla (radio 19 en casillas de ≈48 px).
  - *Nota de implementación:* la lista anterior enumera 8 seguros (7, 12, 24, 29, 41, 46, 58, 63); junto con las 4 Salidas son **12 casillas protegidas**, que es lo que implementan `server/board_rules.py` (`_ALL_SAFE`) y la imagen del tablero.
- **Cárcel:** Posición inicial `-1` donde inician las 4 fichas de cada jugador.
- **Meta:** Posición final `100` (cuando una ficha recorre su pasillo de color y sale del tablero).

## 2. Reglas de Lobby e Inicio
- Registro obligatorio con `username` único entre los jugadores de la sala, **sin distinguir mayúsculas** (`Juan` = `JUAN`). El nombre se asocia al historial persistente con su forma canónica.
- **Cuentas con PIN:** la primera vez que se usa un nombre se registra con un PIN numérico de 4 dígitos; después, entrar con ese nombre exige el mismo PIN. El servidor guarda solo un hash PBKDF2 del PIN y, tras validarlo, entrega un token de sesión que el navegador recuerda (`localStorage`) para cargar la cuenta automáticamente; «Cambiar de cuenta» lo revoca.
- **Persistencia:** usuarios e historial se guardan en PostgreSQL si existe `DATABASE_URL`; si no, en SQLite (`data/parques_stats.db`).
- La pre-sala muestra en tiempo real qué jugador ocupa cada color a todas las pestañas, registradas o no.
- La partida requiere mínimo 2 y máximo 4 jugadores con colores distintos.
- Al iniciar la partida, se bloquea la entrada a nuevos jugadores hasta que finalice el juego actual.
- Se ejecuta la sincronización de relojes (Algoritmo de Berkeley) entre el servidor y los clientes activos.
- **Ronda de dado inicial (fase `TIRO_INICIAL`, interactiva):** Cada jugador, cuando el semáforo le da el turno, pulsa «Lanzar dados» una vez; los demás quedan bloqueados. El puntaje mayor obtiene el primer turno; si hay empate, solo los empatados relanzan.

## 3. Mecánica de Turnos, Dados y Movimientos
- El turno rota hacia la derecha y bloquea por semáforo a los demás jugadores.
- **Intentos de tiro:** Solo cuando **todas** sus fichas disponibles están en la cárcel (0 fichas activas en el recorrido; las coronadas en la Meta no cuentan) el jugador tiene hasta 3 intentos para sacar presadas (pares: 1-1, 2-2, ..., 6-6). Si tiene al menos 1 ficha activa y otras en la cárcel (por capturas), su turno es **1 lanzamiento normal**.
- **Salida obligatoria con pares:** Siempre que un jugador saque pares y tenga fichas en la cárcel, salen **obligatoria y automáticamente** a su casilla de Salida:
  - **Primera salida de la partida** (sus 4 fichas siguen en la cárcel desde el inicio): **cualquier par** (1-1 … 6-6) saca las **4** fichas.
  - **Tras ser capturado** (ya tuvo su primera salida): con **1-1 o 6-6** salen **todas** las fichas que tenga en la cárcel (1, 2, 3 o 4); con **2-2, 3-3, 4-4 o 5-5** salen **máximo 2** (si solo tiene 1 en la cárcel, sale 1; con 2, 3 o 4, salen exactamente 2). Esto aplica también si las 4 fichas vuelven a la cárcel por capturas.
  - Ese par se consume en la salida: el jugador conserva el turno y vuelve a lanzar los dados para mover. Las fichas no se arrastran desde la cárcel.
- **Retención de turno por pares:** Durante el juego normal, sacar par otorga un lanzamiento adicional.
- **Premio por 3 pares consecutivos:** Si un jugador saca pares 3 veces seguidas en el mismo turno, gana el derecho de coronar (sacar del juego hacia la Meta) una ficha propia a su elección.
- **Límite de tiempo por turno:** cada turno dura máximo **1:30 min** (desde su `TURN_START`). Si se agota, **el servidor juega el turno por el jugador, todo al azar**: si no había lanzado, lanza los dados por él; mueve una ficha cualquiera con cada dado pendiente sin evaluar si la jugada es buena o mala; si tiene una coronación pendiente elige la ficha al azar. Sigue las reglas normales (3 intentos en la cárcel, salida obligatoria y nuevo lanzamiento con pares) hasta que el turno pasa al siguiente jugador. También aplica a la ronda de dado inicial: el servidor lanza el dado del jugador que no lo hizo.
- **Movimiento por arrastre:** El cliente arrastra la ficha hasta la casilla destino; el servidor valida que `casilla_destino - casilla_origen == valor_dado`.
- **Dados por separado:** Los dos dados pueden jugarse uno a uno (o sumados). Si con el primer dado una ficha captura a un rival, la captura se procesa de inmediato y el dado restante puede aplicarse a esa misma ficha desde la casilla de la captura, o a cualquier otra ficha válida.

## 4. Capturas (Enviar a la Cárcel) y Seguros
- Si una ficha termina su movimiento en una casilla ocupada por una ficha de otro color, la ficha rival regresa a su Cárcel (`-1`).
- **Excepciones de protección:** No hay captura si la casilla es una de las 12 casillas de Seguro, una de las 4 casillas de Salida, o si la ficha ya ingresó a las casillas de su propio color.

## 5. Módulos de Estadísticas y Recomendación
- **Estadísticas:** Consultar top de jugadores con más victorias, historial reciente del usuario y probabilidad de victoria en vivo:
  `P(ganar) = 0.4 * (tasa_victorias_historica) + 0.6 * (progreso_porcentual_4_fichas_en_tablero)`.
  La tasa histórica se suaviza con Laplace: `(victorias + 1) / (partidas + 2)`. Para un jugador que no está en la partida en curso se reporta solo la tasa suavizada (buscador del modal de estadísticas).
- **Bots:** en la pre-sala se añaden de 1 a 3 Bots (el color queda reservado mientras el Bot se conecta y la partida no puede iniciar hasta que entre) (Normal: oportunista, 20 % de segundas mejores jugadas; Difícil: Expecti-Maxⁿ). Las partidas con Bots cuentan para los humanos; los Bots no aparecen en el ranking. Si no queda ningún humano, la partida termina. No hay barreras en estas reglas.
- **Recomendador (motor Difícil):** evalúa planes completos del tiro con probabilidades exactas (36 tiros) y envía en privado al jugador en turno un consejo corto en lenguaje cotidiano (qué ficha, con qué dado y para qué: capturar, seguro, pasillo, Meta o avanzar), **sin números de casilla** (el tablero no los muestra), y el riesgo resumido como nivel (ninguno, bajo, medio, alto). Una IA generativa opcional solo reescribe ese consejo; los Bots no usan IA generativa.
- **Recomendador (prioridades originales):** Función que recibe el estado del tablero y los dos valores de los dados, evalúa las jugadas legales priorizando (1. Coronar ficha, 2. Capturar rival, 3. Llegar a seguro, 4. Salir de cárcel, 5. Avanzar ficha más adelantada) y devuelve la jugada sugerida junto con una justificación en texto natural.