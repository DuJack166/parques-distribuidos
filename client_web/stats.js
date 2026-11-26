// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/stats.js – Modal de estadísticas: ranking, historial, probabilidad (Laplace).
// «Probabilidad» es privada: solo la propia (historial + partida en vivo si está jugando).
// «P(ganar) en vivo»: solo el tablero (partidas simuladas desde la posición actual).
// Solo pinta lo que responde el servidor (STATS_RESPONSE); no calcula nada.
"use strict";

const pct = v => `${(100 * (v || 0)).toFixed(1)}%`;

const Stats = {
  me() { return S.myUser || ""; },

  open() { $("stats-modal").hidden = false; Stats.tab(S.statsTab || "top_winners"); },

  tab(q) {
    S.statsTab = q;
    document.querySelectorAll(".tab").forEach(t => t.classList.toggle("on", t.dataset.q === q));
    $("stats-body").innerHTML = '<p class="muted">Consultando…</p>';
    const needsUser = q === "match_history" || q === "player_stats";
    App.send("STATS_QUERY", needsUser ? {query_type: q, username: Stats.me()} : {query_type: q});
  },

  render(p) {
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
        ${live ? `<div class="kpis"><div><b>${pct(p.history_share)}</b><span>Historial (en la sala)</span></div>
          <div><b>${pct(p.board_share)}</b><span>Partida en vivo</span></div></div>` : ""}
        <p class="small mt"><b>Cálculo:</b> ${esc(p.method)}</p>
        <p class="muted small mt">${live
          ? "Estás jugando: P(ganar) = 0.4 · tu historial (tu tasa repartida entre los de la sala) + 0.6 · la partida en vivo (fracción de partidas simuladas desde la posición actual que ganas)."
          : "No estás en una partida: solo cuenta tu historial."} Suavizado de Laplace: (victorias + 1) / (partidas + 2);
          un jugador nuevo parte de 50 % y se ajusta con cada partida. Solo tú ves tu probabilidad.</p>`;
    },
    live_probabilities(p) {
      const res = p.results || [], games = res.length ? res[0].simulations : 0;
      const rows = res.map(r => `<div class="prob" title="${esc(r.method || "")}">${dot(r.color)}<b>${esc(r.username)}</b>
        <div class="bar"><i style="width:${pct(r.probability)};background:${COLORS[r.color]}"></i></div>
        <span>${pct(r.probability)}</span></div>`).join("");
      return rows && rows + `<p class="muted small">Solo cuenta el tablero: el resto de esta partida se juega ${games} veces
        desde la posición actual con las reglas reales (dados, cárcel, capturas, seguros, llegada exacta y último tramo con
        un solo dado) y se cuenta qué fracción gana cada uno. Entre todos suman 100 %. Tu historial se suma en «Probabilidad».</p>`;
    },
  },
};
