// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/howto.js – Parqués Cósmico: guía «Cómo jugar» dentro de Configuración.
// Redactada a partir de las reglas que aplica el servidor (server/board_rules.py,
// board_engine.py, turn_timer.py) y de docs/SPEC.md: no describe reglas que el motor no tenga.
// Va después de hud_markup.js y antes de que menu_icons.js pinte los iconos.
"use strict";

const HOWTO = [
  ["crown", "Objetivo de la partida",
    `<p>La nave nodriza se está destruyendo. Gana quien lleve primero sus <b>4 fichas</b> desde la
      <b>Cárcel</b> hasta la <b>nave de escape</b> del centro (la Meta). Juegan de 2 a 4 personas o Bots.</p>`],
  ["dice", "Tiro inicial y turnos",
    `<ul><li>Antes de empezar, cada jugador lanza una vez: el puntaje más alto abre la partida.</li>
      <li>Si hay empate en el mayor puntaje, solo los empatados vuelven a lanzar.</li>
      <li>Después el turno rota hacia la derecha. Mientras no es tu turno, el semáforo te bloquea.</li></ul>`],
  ["lock", "Salir de la Cárcel",
    `<ul><li>Con <b>todas</b> tus fichas en la Cárcel tienes <b>3 intentos</b> por turno para sacar pares.</li>
      <li>Con <b>1-1 o 6-6</b> salen todas las fichas que tengas en la Cárcel; con <b>2-2, 3-3, 4-4 o 5-5</b> salen máximo 2.</li>
      <li>Salen solas a tu casilla de <b>SALIDA</b>; ese par se gasta y vuelves a lanzar para mover.</li>
      <li>Si ya tienes una ficha en el recorrido, tu turno es un solo lanzamiento normal.</li></ul>`],
  ["clock", "Dados y tiempo",
    `<ul><li>Lanza con el botón <b>Lanzar dados</b> o con la tecla <b>Espacio</b>.</li>
      <li>Puedes usar los dos dados por separado (con una o dos fichas) o sumados en una sola ficha.</li>
      <li>Sacar par te da <b>otro lanzamiento</b>. Con <b>tres pares seguidos</b> ganas un premio: eliges una de tus fichas y la <b>coronas</b> (va directo a la Meta).</li>
      <li>Cada turno dura máximo <b>1:30</b>. Si se agota, el juego lanza y mueve por ti al azar.</li></ul>`],
  ["shield", "Mover y casillas especiales",
    `<ul><li><b>Arrastra</b> una ficha hasta una de las casillas que se iluminan.</li>
      <li>Hay <b>12 casillas protegidas</b>: las 8 marcadas <b>SEGURO</b> y las 4 de <b>SALIDA</b>. Ahí nadie puede ser capturado.</li></ul>`],
  ["target", "Capturas",
    `<ul><li>Si terminas tu movimiento en una casilla con una ficha rival, esa ficha vuelve a <b>su Cárcel</b>.</li>
      <li>No hay captura en un SEGURO, en una SALIDA ni dentro del pasillo de color.</li>
      <li>Si capturas usando <b>un solo dado</b>, esa ficha se queda en la casilla: el otro dado debes jugarlo con otra ficha (si ninguna puede, se pierde).</li>
      <li>En esta versión no hay barreras ni casillas extra por capturar.</li></ul>`],
  ["flag", "Pasillo de color y Meta",
    `<ul><li>Después de su último seguro, cada ficha entra a su <b>pasillo de color</b> de 7 casillas, donde nadie la captura.</li>
      <li>Para entrar a la nave de escape necesitas la <b>cuenta exacta</b>: si el dado te pasa de largo, esa jugada no vale.</li>
      <li>La ficha sube la escalera de su color y espera en la compuerta de la nave de escape.</li></ul>`],
  ["spark", "Herramientas de la partida",
    `<ul><li><b>Recomendador IA:</b> en tu turno sugiere una jugada, explica por qué y su nivel de riesgo. «Aplicar jugada» la hace por ti; tú decides.</li>
      <li><b>Reloj sincronizado:</b> al empezar, el Algoritmo de <b>Berkeley</b> ajusta los relojes de todos con un reloj maestro (lo ves aquí en Ajustes).</li>
      <li><b>Chat:</b> habla con los demás jugadores y con los Bots.</li>
      <li><b>Fases de destrucción:</b> según el avance del jugador que va adelante, la nave pasa de intacta a agrietada, pierde trozos con una alarma suave en los bordes y, al ganar alguien, colapsa mientras despega la nave de escape.</li></ul>`],
];

document.getElementById("set-panel-howto").innerHTML = `
  <p class="howto-intro">Guía rápida de las reglas que aplica el servidor en cada partida.</p>
  <div class="howto-grid">${HOWTO.map(([icon, title, body], i) => `
    <section class="howto-card"><header><span class="howto-ico" data-icon="${icon}"></span>
      <span class="howto-n">${String(i + 1).padStart(2, "0")}</span><h4>${title}</h4></header>${body}</section>`).join("")}
  </div>`;
