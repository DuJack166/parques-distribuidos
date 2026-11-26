// Archivo generado con asistencia de IA (Claude) – Trazabilidad académica.
// client_web/hud_markup.js – Parqués Cósmico: marcado del HUD flotante de la partida
// (barra superior, zona izquierda de turno/jugadores/eventos/chat, zona derecha de
// dados/lanzar/recomendador) y sus modales (Configuración con el reloj de Berkeley,
// historial y salir).  Se inserta ANTES que los demás scripts: ui.js, app.js, chat.js
// y recommend.js enlazan estos mismos ids, que no cambian.
"use strict";

document.getElementById("game").insertAdjacentHTML("beforeend", `
  <aside id="panel" class="hud">
    <header class="hud-top">
      <button id="btn-stats" class="hud-pill" type="button"><span data-icon="stats"></span><span class="pill-txt">Estadísticas</span></button>
      <div class="hud-top-r">
        <button id="btn-settings" class="hud-pill round" type="button" aria-label="Configuración"><span data-icon="gear"></span></button>
      </div>
    </header>

    <section class="hud-left" aria-label="Turno, jugadores y eventos">
      <div id="card-turn" class="hud-turn">
        <div class="ring"><svg viewBox="0 0 72 72" aria-hidden="true"><circle class="ring-bg" cx="36" cy="36" r="31"/>
          <circle id="turn-ring" class="ring-fg" cx="36" cy="36" r="31" pathLength="100"/></svg>
          <div id="turn-timer" class="turn-timer">&nbsp;</div></div>
        <div class="turn-info"><span class="hud-kicker"><span data-icon="crown"></span>Turno actual</span>
          <div id="turn-name">Preparando…</div></div>
      </div>
      <ul id="game-players" class="caps" aria-label="Jugadores"></ul>
      <div class="chat-dock">
        <div id="card-chat" class="hud-glass chat-panel" hidden>
          <div class="hud-kicker"><span data-icon="chat"></span>Chat de la partida</div>
          <ul id="chat-log" aria-live="polite"></ul>
          <form id="chat-form" class="chat-form" autocomplete="off">
            <input id="chat-input" maxlength="200" placeholder="Escríbele a los jugadores o a un Bot…" aria-label="Mensaje de chat">
            <button class="accent-btn" type="submit">Enviar</button>
          </form>
        </div>
        <button id="btn-chat" class="hud-pill chat-btn" type="button" aria-expanded="false"><span data-icon="chat"></span>Chat
          <b id="chat-unread" class="unread" hidden>0</b></button>
      </div>
    </section>

    <section class="hud-right" aria-label="Dados y recomendador">
      <div id="turn-lock" class="lock closed"></div>
      <div id="card-dice" class="hud-dice">
        <div class="hud-kicker dice-head"><span><span data-icon="dice"></span>Dados</span><span id="dice-owner" class="owner"></span></div>
        <div class="dice-row"><div class="die3d" id="die1"></div><div class="die3d" id="die2"></div></div>
        <div class="dice-status small"><span id="dice-remaining"></span><span id="jail-attempts"></span></div>
        <div id="crown-banner" class="crown" hidden><span data-icon="crown"></span> ¡Tres pares seguidos! Haz clic en una ficha resaltada para coronarla.</div>
        <button id="btn-roll" class="roll-btn off" aria-disabled="true"><span data-icon="dice"></span><span>Lanzar dados</span><kbd>Espacio</kbd></button>
      </div>
      <div class="card ia hud-glass" id="card-ia" hidden>
        <div class="ia-head"><span class="ia-ico" data-icon="brain"></span>
          <span class="ia-title">Recomendador IA <span id="rec-label" class="rec-label"></span></span>
          <button id="btn-ia-min" class="hud-link" type="button" aria-expanded="true" aria-label="Minimizar o expandir el recomendador"><span data-icon="chevron"></span></button></div>
        <div class="ia-body">
          <p id="rec-text"></p>
          <p id="rec-why" class="rec-why" hidden><b id="rec-why-tag">¿Por qué?</b> <span id="rec-why-text"></span></p>
          <div class="ia-row"><span id="rec-risk" class="chip"></span><span id="rec-source" class="small muted"></span>
            <button id="btn-ia" class="accent-btn">Aplicar jugada</button></div>
        </div>
      </div>
      <div class="feed">
        <div class="feed-head"><span class="hud-kicker"><span data-icon="spark"></span>Eventos en vivo</span>
          <button id="btn-history" class="hud-link" type="button">Historial</button></div>
        <ul id="event-log" aria-live="polite"></ul>
      </div>
    </section>
  </aside>`);

document.body.insertAdjacentHTML("beforeend", `
  <div id="settings-modal" class="modal hud-modal" hidden>
    <div class="modal-card holo" role="dialog" aria-labelledby="settings-title">
      <header><h3 id="settings-title"><span data-icon="gear"></span>Configuración</h3>
        <button class="ghost x" data-close="settings-modal" aria-label="Cerrar"><span data-icon="close"></span></button></header>
      <nav class="set-tabs" role="tablist">
        <button class="set-tab on" role="tab" aria-selected="true" aria-controls="set-panel-main" data-tab="main" type="button"><span data-icon="gear"></span>Ajustes</button>
        <button class="set-tab" role="tab" aria-selected="false" aria-controls="set-panel-howto" data-tab="howto" type="button"><span data-icon="book"></span>Cómo jugar</button>
      </nav>
      <div id="set-panel-main" class="set-panel" role="tabpanel">
      <section class="set-group audio-mod"><h4><span data-icon="speaker"></span>Audio</h4>
        <label class="slider"><span>Música</span><input id="vol-music" data-audio="music" type="range" min="0" max="100" step="1" value="60"><output id="vol-music-out">60%</output></label>
        <label class="slider"><span>Efectos</span><input id="vol-sfx" data-audio="sfx" type="range" min="0" max="100" step="1" value="80"><output id="vol-sfx-out">80%</output></label>
        <label class="toggle"><input id="set-mute" data-audio="mute" type="checkbox"><span class="sw"></span>Silenciar todo</label>
      </section>
      <section class="set-group"><h4><span data-icon="tap"></span>Movimiento de fichas</h4>
        <div data-move-slot="move-seg-game"></div>
      </section>
      <section class="set-group"><h4>Juego y efectos</h4>
        <label class="toggle"><input id="set-bg" type="checkbox" checked><span class="sw"></span>Animaciones del fondo espacial</label>
        <label class="toggle"><input id="set-ia" type="checkbox" checked><span class="sw"></span>Mostrar el Recomendador IA en mi turno</label>
      </section>
      <section id="card-clock" class="set-group clock-mod"><h4><span data-icon="clock"></span>Reloj Sincronizado (Algoritmo de Berkeley)</h4>
        <div class="clock-row"><span id="clock-time">--:--:--</span><span class="clock-state"><i id="clock-led" class="led-dot"></i><span id="clock-status">Sin sincronizar</span></span></div>
        <div class="clock-meta"><span>Ajuste <b id="clock-offset">—</b></span><span>Fuente maestra: <b id="clock-source">—</b></span></div>
      </section>
      <section class="set-group set-exit"><h4><span data-icon="logout"></span>Partida</h4>
        <p class="muted small">Abandona la partida en curso y vuelve al menú principal para jugar otro modo o entrar a otra sala.</p>
        <button id="btn-settings-leave" class="hud-pill exit" type="button"><span data-icon="logout"></span>Salir de la partida</button>
      </section>
      </div>
      <div id="set-panel-howto" class="set-panel howto" role="tabpanel" hidden></div>
    </div>
  </div>
  <div id="history-modal" class="modal hud-modal" hidden>
    <div class="modal-card holo"><header><h3><span data-icon="spark"></span>Historial de eventos</h3>
      <button class="ghost x" data-close="history-modal" aria-label="Cerrar"><span data-icon="close"></span></button></header>
      <ul id="history-list" class="history-list"></ul></div>
  </div>
  <div id="leave-modal" class="modal hud-modal" hidden>
    <div class="modal-card holo center"><h3>¿Salir de la partida?</h3>
      <p class="muted">Contará como abandono y volverás al menú principal.</p>
      <div class="leave-row"><button class="ghost" data-close="leave-modal">Seguir jugando</button>
        <button id="btn-leave-confirm" class="hud-pill exit" type="button">Salir</button></div></div>
  </div>`);
