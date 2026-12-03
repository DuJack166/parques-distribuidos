// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/rules_data.js – Parqués Cósmico: reglas completas en un solo lugar, redactadas a
// partir de lo que aplica el servidor (server/board_rules.py, board_engine.py, turn_timer.py) y
// de docs/SPEC.md; no describe reglas que el motor no tenga.  Lo usan «Instrucciones» (menú,
// por pestañas) y «Cómo jugar» (Configuración de la partida).  Iconos SVG: menu_icons*.js.
"use strict";

const RULES = [
  {id: "basico", tab: "Lo básico", icon: "ringPlanet", cards: [
    ["escape", "Objetivo de la partida",
      `<p>La nave nodriza se está destruyendo. Gana quien lleve primero sus <b>4 fichas</b> desde la
        <b>Cárcel</b> hasta la <b>nave de escape</b> del centro (la Meta). Juegan de 2 a 4 personas o Aliens.</p>`],
    ["orbit", "El tablero",
      `<ul><li><b>96 casillas</b>: 68 casillas comunes alrededor y 4 pasillos de color de 7 casillas, uno por jugador.</li>
        <li>Cada jugador empieza con sus 4 fichas en su <b>Cárcel</b> (las cápsulas de contención de su color).</li>
        <li>El recorrido va desde tu <b>SALIDA</b>, da la vuelta al tablero y entra por tu pasillo hasta la nave de escape.</li></ul>`],
    ["pair", "Tiro inicial",
      `<ul><li>Antes de empezar, cada jugador lanza una vez, por turnos: el puntaje más alto abre la partida.</li>
        <li>Si hay empate en el mayor puntaje, solo los empatados vuelven a lanzar.</li>
        <li>Después el turno rota hacia la derecha. Mientras no es tu turno, el semáforo te bloquea.</li></ul>`],
  ]},
  {id: "turnos", tab: "Turnos y dados", icon: "meteor", cards: [
    ["capsule", "Salir de la Cárcel",
      `<ul><li>Con <b>todas</b> tus fichas en la Cárcel tienes <b>3 intentos</b> por turno para sacar pares (1-1, 2-2 … 6-6).</li>
        <li>Con <b>1-1 o 6-6</b> salen todas las fichas que tengas en la Cárcel; con <b>2-2, 3-3, 4-4 o 5-5</b> salen máximo 2.</li>
        <li>Salen solas a tu casilla de <b>SALIDA</b>; ese par se gasta y vuelves a lanzar para mover.</li>
        <li>Si ya tienes una ficha en el recorrido, tu turno es un solo lanzamiento normal.</li></ul>`],
    ["meteor", "Dados",
      `<ul><li>Lanza con el botón <b>Lanzar dados</b> o con la tecla <b>Espacio</b>.</li>
        <li>Puedes usar los dos dados por separado (con una o dos fichas) o sumados en una sola ficha.</li>
        <li>Si un dado no se puede jugar con ninguna ficha, se pierde.</li></ul>`],
    ["crown", "Pares: turno extra y premio",
      `<ul><li>Sacar par te da <b>otro lanzamiento</b>.</li>
        <li>Con <b>tres pares seguidos</b> en el mismo turno ganas un premio (no es un castigo): eliges una de tus fichas
          y la <b>coronas</b>, va directo a la nave de escape.</li></ul>`],
    ["timer", "Tiempo por turno",
      `<p>Cada turno dura máximo <b>1:30</b>. Si se agota, el juego lanza y mueve por ti al azar, con las
        reglas de siempre, y el turno pasa al siguiente jugador.</p>`],
  ]},
  {id: "casillas", tab: "Casillas y capturas", icon: "shieldStar", cards: [
    ["shieldStar", "SALIDA y SEGURO",
      `<ul><li>Hay <b>12 casillas protegidas</b>: las 8 marcadas <b>SEGURO</b> y las 4 de <b>SALIDA</b>.</li>
        <li>Ahí nadie puede ser capturado y pueden convivir fichas de varios colores.</li></ul>`],
    ["capture", "Capturas",
      `<ul><li>Si terminas tu movimiento en una casilla con una ficha rival, esa ficha vuelve a <b>su Cárcel</b>.</li>
        <li>No hay captura en un SEGURO, en una SALIDA ni dentro del pasillo de color.</li>
        <li>Si capturas usando <b>un solo dado</b>, esa ficha se queda en la casilla: el otro dado debes jugarlo con otra ficha (si ninguna puede, se pierde).</li>
        <li>Si capturas con la suma de los dos dados, no queda dado por jugar.</li></ul>`],
    ["lock", "Bloqueos y bonificaciones",
      `<ul><li>En esta versión <b>no hay barreras</b>: dos fichas juntas no bloquean el paso.</li>
        <li>Capturar no da casillas extra. La única bonificación es la <b>coronación</b> por tres pares seguidos.</li></ul>`],
  ]},
  {id: "meta", tab: "Pasillo y Meta", icon: "escape", cards: [
    ["launch", "Pasillo de color",
      `<p>Después de su último seguro, cada ficha entra a su <b>pasillo de color</b> de 7 casillas, donde nadie la captura.</p>`],
    ["flag", "Llegada exacta",
      `<ul><li>Para entrar a la nave de escape necesitas la <b>cuenta exacta</b>: si el dado te pasa de largo, esa jugada no vale.</li>
        <li>La ficha sube la escalera de su color y espera en la compuerta de la nave de escape.</li>
        <li><b>Último tramo con un solo dado:</b> si ya tienes 3 fichas en la Meta y a la última le faltan
          <b>6 casillas o menos</b>, lanzas <b>un solo dado</b> (sin pares ni tiro extra). Necesitas el número exacto;
          si te pasas, el turno pasa al siguiente.</li></ul>`],
    ["blackhole", "Fases de destrucción",
      `<ul><li>La nave cambia según el avance del jugador que va adelante, y el daño nunca baja.</li>
        <li><b>Intacta</b> (0–25 %), <b>agrietada</b> con humo y cortocircuitos (25–60 %) y
          <b>en pedazos</b> con alarma suave en los bordes (60–99 %).</li>
        <li>Cuando alguien gana, la nodriza colapsa y la nave de escape despega.</li></ul>`],
  ]},
  {id: "herramientas", tab: "Herramientas", icon: "aiCore", cards: [
    ["aiCore", "Recomendador IA",
      `<p>En tu turno sugiere una jugada, explica por qué y su nivel de riesgo (ninguno, bajo, medio o alto).
        Si la IA (Gemini) está activa, debajo aparece «¿Por qué?»: compara esa jugada con las otras que se descartaron.
        Una línea punteada la señala en el tablero y «Aplicar jugada» la hace por ti. Es un consejo: tú decides.</p>`],
    ["tap", "Mover las fichas",
      `<ul><li><b>Clic / Toque</b> (predeterminado): toca tu ficha, se encienden sus casillas destino con el dado que usa
          cada una, y toca la casilla. Toca otra ficha para cambiar o fuera para cancelar.</li>
        <li><b>Arrastrar</b>: desliza la ficha hasta una de las casillas que se iluminan.</li>
        <li>Cámbialo en <b>Opciones</b> (menú) o en <b>Configuración</b> durante la partida.</li></ul>`],
    ["clock", "Reloj sincronizado",
      `<p>Al empezar, el Algoritmo de <b>Berkeley</b> ajusta los relojes de todos con un reloj maestro; lo ves en Configuración.</p>`],
    ["chat", "Chat y Aliens",
      `<p>Usa el <b>Chat</b> para hablar con los demás jugadores y con los Aliens. Los Aliens juegan con las mismas reglas
        y el mismo semáforo que tú.</p>`],
  ]},
];

/** Tarjetas de una lista de reglas (numeradas desde `from`). */
function rulesCards(cards, from = 0) {
  return cards.map(([icon, title, body], i) => `
    <section class="howto-card"><header><span class="howto-ico" data-icon="${icon}"></span>
      <span class="howto-n">${String(from + i + 1).padStart(2, "0")}</span><h4>${title}</h4></header>${body}</section>`).join("");
}
