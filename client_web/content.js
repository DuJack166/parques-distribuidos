// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/content.js – Textos largos y modales que se insertan en index.html al cargar:
// «Acerca del Juego» (portada), «Instrucciones» (reglas del proyecto) y los modales.
"use strict";

const Content = {
  about: `
    <div class="about-head"><span class="about-kicker">Telemetría del sistema</span>
      <h2>Acerca del Juego</h2>
      <p>Este es un <b>Parqués colombiano en red</b> para 2 a 4 jugadores, construido como proyecto de
        Sistemas Distribuidos: el tablero que ves solo pinta lo que decide un servidor central.</p></div>
    <div class="about-grid">
      <div class="mod" data-mod="01"><span class="mod-ico" data-icon="socket"></span><h4>Sockets TCP y concurrencia</h4><p>Cada jugador (y cada Bot) es un cliente con su propio
        socket TCP y su propio hilo en el servidor. Un semáforo garantiza que solo juega quien tiene el turno.</p></div>
      <div class="mod" data-mod="02"><span class="mod-ico" data-icon="clock"></span><h4>Relojes sincronizados</h4><p>Al iniciar cada partida se ejecuta el Algoritmo de Berkeley:
        el servidor consulta el reloj de todos y les envía el ajuste para que marquen la misma hora.</p></div>
      <div class="mod" data-mod="03"><span class="mod-ico" data-icon="brain"></span><h4>Recomendador con IA</h4><p>Un motor calcula con probabilidades exactas (los 36 tiros posibles)
        la mejor jugada y te la explica en una frase; una IA generativa opcional solo redacta ese consejo.</p></div>
      <div class="mod" data-mod="04"><span class="mod-ico" data-icon="bot"></span><h4>Bots</h4><p>Puedes jugar contra 1 a 3 Bots de dificultad Normal o Difícil. Usan el mismo
        protocolo y las mismas reglas que un humano, y conversan en el chat.</p></div>
      <div class="mod" data-mod="05"><span class="mod-ico" data-icon="rooms"></span><h4>Salas</h4><p>10 salas públicas, salas privadas con código para tus amigos y partidas
        individuales contra Bots, todas al mismo tiempo.</p></div>
      <div class="mod" data-mod="06"><span class="mod-ico" data-icon="stats"></span><h4>Estadísticas</h4><p>Tu cuenta guarda victorias e historial en una base de datos, con
        ranking global y probabilidad de victoria en vivo.</p></div>
    </div>`,

  instructions: `
    <section><h3>🎯 Objetivo</h3>
      <p>Gana quien lleve primero sus <b>4 fichas</b> desde la Cárcel hasta la <b>Meta</b>, recorriendo el tablero
        y su pasillo de color.</p></section>
    <section><h3>🗺️ El tablero</h3><ul>
      <li><b>96 casillas</b>: 68 casillas comunes alrededor del tablero y 4 pasillos de llegada de 7 casillas, uno por color.</li>
      <li><b>12 casillas seguras</b>: las 8 marcadas «SEGURO» y las 4 «SALIDA» (una por color). En ellas nadie puede ser capturado.</li>
      <li>Cada jugador empieza con sus 4 fichas en la <b>Cárcel</b> de su color.</li></ul></section>
    <section><h3>🎲 Tiro inicial</h3>
      <p>Antes de empezar, cada jugador lanza los dados una vez, por turnos. El puntaje más alto abre la partida;
        si hay empate, solo los empatados vuelven a lanzar. Después el turno rota hacia la derecha.</p></section>
    <section><h3>🔓 Salir de la Cárcel</h3><ul>
      <li>Con <b>todas</b> tus fichas disponibles en la Cárcel tienes <b>3 oportunidades</b> por turno para sacar pares (1-1, 2-2 … 6-6).</li>
      <li>Durante toda la partida (también la primera salida): con <b>1-1 o 6-6</b> salen todas las fichas que tengas en la Cárcel; con <b>2-2, 3-3, 4-4 o 5-5</b> salen máximo 2.</li>
      <li>La salida es automática y consume ese par: conservas el turno y lanzas de nuevo para mover.</li>
      <li>Si tienes al menos una ficha en el recorrido, tu turno es un solo lanzamiento normal.</li></ul></section>
    <section><h3>♟️ Mover</h3><ul>
      <li>Pulsa «Lanzar dados» (o la tecla Espacio) y <b>arrastra</b> una ficha hasta una casilla resaltada.</li>
      <li>Puedes jugar los dos dados por separado (con una o dos fichas) o sumados en una sola ficha.</li>
      <li>Para entrar a la Meta necesitas la cuenta exacta.</li>
      <li>Cada turno dura máximo <b>1:30</b>: si se agota, el juego lanza y mueve por ti al azar.</li></ul></section>
    <section><h3>✨ Pares</h3><ul>
      <li>Sacar par te da <b>un lanzamiento adicional</b>.</li>
      <li><b>Tres pares seguidos</b> en el mismo turno te dan un premio: eliges una de tus fichas y la <b>coronas</b> (va directo a la Meta).</li></ul></section>
    <section><h3>💥 Capturas y protección</h3><ul>
      <li>Si tu ficha termina su movimiento en una casilla ocupada por una ficha rival, la envías a su <b>Cárcel</b>.</li>
      <li>No hay captura en los <b>Seguros</b>, en las <b>Salidas</b> ni dentro del <b>pasillo de color</b> de cada jugador.</li>
      <li>Si capturas usando un solo dado, esa ficha <b>se queda</b> en la casilla de la captura: el otro dado debes usarlo con otra ficha (si ninguna puede, se pierde).</li></ul></section>
    <section><h3>🧠 Recomendador IA</h3>
      <p>En tu turno aparece la tarjeta «Recomendación» con la jugada sugerida, por qué conviene y su nivel de riesgo.
        Una línea punteada la señala en el tablero y el botón «Aplicar jugada» la ejecuta por ti. Es solo un consejo: tú decides.</p></section>
    <section><h3>💬 Además</h3>
      <p>Usa el chat para hablar con los demás jugadores y con los Bots, y revisa el ranking, tu historial y tu
        probabilidad de victoria en «Estadísticas».</p></section>`,

  modals: `
  <div id="stats-modal" class="modal" hidden>
    <div class="modal-card holo">
      <header><h3><span data-icon="stats"></span>Estadísticas</h3><button class="ghost x" data-close="stats-modal" aria-label="Cerrar"><span data-icon="close"></span></button></header>
      <nav class="tabs">
        <button class="tab" data-q="top_winners">Ranking global</button>
        <button class="tab" data-q="match_history">Mi historial</button>
        <button class="tab" data-q="player_stats">Mis estadísticas</button>
        <button class="tab" data-q="player_probability">Probabilidad</button>
        <button class="tab" data-q="live_probabilities">P(ganar) en vivo</button>
      </nav>
      <form id="prob-search" class="prob-search" hidden>
        <input id="prob-user" list="users-dl" maxlength="20" placeholder="Busca un jugador registrado…" autocomplete="off">
        <datalist id="users-dl"></datalist>
        <button class="accent-btn" type="submit">Consultar</button>
      </form>
      <div id="stats-body"></div>
    </div>
  </div>

  <div id="over-modal" class="modal" hidden>
    <div class="modal-card center holo">
      <div class="lobby-icon" data-icon="crown"></div>
      <h3 id="over-title"></h3>
      <p id="over-text" class="muted"></p>
      <ul id="over-lines" class="over-lines"></ul>
      <button class="primary" data-close="over-modal">Volver al menú</button>
    </div>
  </div>

  <div id="notice-modal" class="modal" hidden>
    <div class="modal-card center holo">
      <div class="lobby-icon" data-icon="lock"></div>
      <h3 id="notice-title">Partida en curso</h3>
      <p id="notice-text" class="muted"></p>
      <button class="primary" data-close="notice-modal">Entendido</button>
    </div>
  </div>`,
};

document.getElementById("about").innerHTML = Content.about;
document.getElementById("instructions").innerHTML = Content.instructions;
document.getElementById("modals").innerHTML = Content.modals;
