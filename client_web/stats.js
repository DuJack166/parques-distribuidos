// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/stats.js – Modal de estadísticas: ranking, historial, probabilidad (Laplace).
// Solo pinta lo que responde el servidor (STATS_RESPONSE); no calcula nada.
"use strict";

const pct = v => `${(100 * (v || 0)).toFixed(1)}%`;

const Stats = {
  me() { return S.myUser || ""; },

  open() { $("stats-modal").hidden = false; Stats.tab(S.statsTab || "top_winners"); },

  tab(q) {
    S.statsTab = q;
    document.querySelectorAll(".tab").forEach(t => t.classList.toggle("on", t.dataset.q === q));
    $("prob-search").hidden = q !== "player_probability";
    if (q === "player_probability") {
      App.send("STATS_QUERY", {query_type: "registered_users"});
      if (!$("prob-user").value) $("prob-user").value = Stats.me();
      if (!$("prob-user").value) {
        $("stats-body").innerHTML = '<p class="muted">Escribe el nombre de un jugador registrado y pulsa Consultar.</p>';
        return;
      }
      return Stats.searchProbability();
    }
    $("stats-body").innerHTML = '<p class="muted">Consultando…</p>';
    const needsUser = q === "match_history" || q === "player_stats";
    App.send("STATS_QUERY", needsUser ? {query_type: q, username: Stats.me()} : {query_type: q});
  },

  searchProbability(e) {
    if (e) e.preventDefault();
    const user = $("prob-user").value.trim();
    if (!user) return;
    $("stats-body").innerHTML = '<p class="muted">Calculando…</p>';
    App.send("STATS_QUERY", {query_type: "player_probability", username: user});
  },

  render(p) {
    if (p.query_type === "registered_users") {
      $("users-dl").innerHTML = (p.results || []).map(u => `<option value="${esc(u)}">`).join("");
      return;
    }
    if (p.query_type !== S.statsTab) return;
    const R = Stats.renderers[p.query_type];
    const html = p.error ? `<p class="err">${esc(p.error)}</p>` : (R ? R(p) : "");
    $("stats-body").innerHTML = html || '<p class="muted">Aún no hay datos registrados.</p>';
  },

  renderers: {
    top_winners(p) {
      const rows = (p.results || []).map((r, i) => `<tr><td>${i + 1}</td><td>${esc(r.username)}</td>
        <td>${r.wins}</td><td>${r.matches ?? "—"}</td></tr>`).join("");
      return rows && `<table><tr><th>#</th><th>Jugador</th><th>Victorias</th><th>Partidas</th></tr>${rows}</table>`;
    },
    match_history(p) {
      const rows = (p.history || []).map(h => `<tr><td>#${h.match_id}</td><td>${dot(h.color)}</td>
        <td class="${h.won ? "won" : "lost"}">${h.won ? "Ganaste" : "Perdiste"}</td>
        <td>${esc(h.winner)}</td><td class="small">${esc(h.participants)}</td>
        <td class="small">${esc(h.played_at)}</td></tr>`).join("");
      return rows && `<p class="muted small">Últimas partidas de <b>${esc(p.username)}</b></p>
        <table><tr><th>Partida</th><th>Color</th><th>Resultado</th><th>Ganador</th>
        <th>Jugadores</th><th>Fecha (UTC)</th></tr>${rows}</table>`;
    },
    player_stats(p) {
      return `<div class="kpis"><div><b>${p.total_matches ?? 0}</b><span>Partidas</span></div>
        <div><b>${p.wins ?? 0}</b><span>Victorias</span></div><div><b>${pct(p.win_rate)}</b><span>Tasa real</span></div></div>`;
    },
    player_probability(p) {
      const live = p.live_progress !== null && p.live_progress !== undefined;
      return `<h3>${esc(p.username)}</h3>
        <div class="prob-big">${pct(p.probability)}</div>
        <div class="bar big"><i style="width:${pct(p.probability)};background:var(--accent)"></i></div>
        <div class="kpis"><div><b>${p.matches}</b><span>Partidas</span></div>
          <div><b>${p.wins}</b><span>Victorias</span></div>
          <div><b>${pct(p.smoothed_rate)}</b><span>Tasa suavizada</span></div></div>
        <p class="small mt"><b>Cálculo:</b> ${esc(p.method)}</p>
        <p class="muted small mt">Suavizado de Laplace: (victorias + 1) / (partidas + 2). Un jugador nuevo
          parte de 50 % y la estimación se ajusta con cada partida.${live
          ? " Está jugando ahora: P(ganar) = 0.4 · su parte del historial de la sala + 0.6 · la fracción de partidas simuladas desde la posición actual que gana (motor real del juego). Entre todos suman 100 %." : ""}</p>`;
    },
    live_probabilities(p) {
      const res = p.results || [], games = res.length ? res[0].simulations : 0;
      const rows = res.map(r => `<div class="prob" title="${esc(r.method || "")}">${dot(r.color)}<b>${esc(r.username)}</b>
        <div class="bar"><i style="width:${pct(r.probability)};background:${COLORS[r.color]}"></i></div>
        <span>${pct(r.probability)}</span></div>
        <p class="muted small prob-why">Historial ${pct(r.history_share)} · tablero ${pct(r.board_share)}${r.bot ? " · Bot (su historial real)" : ""}</p>`).join("");
      return rows && rows + `<p class="muted small">P(ganar) = 0.4 · historial + 0.6 · tablero. <b>Historial</b>: su tasa de victorias
        suavizada con Laplace, (victorias + 1) / (partidas + 2), repartida entre los de la sala. <b>Tablero</b>: el resto de esta
        partida se juega ${games} veces con las reglas reales (dados, cárcel, capturas, seguros, llegada exacta) y cuenta
        qué fracción gana cada uno. Entre todos suman 100 %.</p>`;
    },
  },
};
