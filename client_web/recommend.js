// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/recommend.js – Tarjeta del recomendador (motor Expecti-Maxⁿ + IA generativa).
// La jugada y todas las cifras vienen del motor del servidor (RECOMMENDATION, privado).
// La IA generativa solo redacta la explicación (AI_EXPLANATION); si no llega, queda la técnica.
"use strict";

const Rec = {
  current: null,   // última recomendación con jugada

  render(rec) {
    const card = $("card-ia"), mine = S.isMyTurn();
    const can = !!rec && rec.destination !== undefined && rec.destination !== null;
    App.lastRec = can && mine ? rec : null;
    Rec.current = App.lastRec;
    card.hidden = !rec || !mine;
    if (!rec || !mine) return;
    $("rec-label").textContent = rec.label || "";
    $("rec-text").textContent = rec.reason || "";
    for (const id of ["rec-plan", "rec-chips", "rec-benefits", "rec-alt", "rec-source"]) $(id).hidden = !can;
    $("btn-ia").hidden = !can;
    $("rec-move").textContent = "";
    if (!can) return;   // aviso (cárcel, coronar, sin jugadas)
    const ai = rec.ai || {}, e = rec.engine || {};
    $("rec-source").textContent = ai.pending
      ? "⚙ Explicación del motor · ✨ redactando con IA…" : "⚙ Explicación técnica del motor";
    $("rec-plan").innerHTML = (rec.plan || []).map(m =>
      `<li>Ficha <b>${m.token_index + 1}</b>: ${Rec.sq(m.origin)} → <b>${Rec.sq(m.destination)}</b> con el ${m.dice_value}` +
      (m.captured.length ? ` · <span class="hit">captura a ${m.captured.map(c => COLOR_ES[c]).join(", ")}</span>` : "") + "</li>").join("");
    const k = rec.metrics || {};
    const chips = [];
    if (k.captured && k.captured.length) chips.push(["hit", `🎯 Captura: ${k.captured.map(c => COLOR_ES[c]).join(", ")}`]);
    chips.push(k.risk_after > 0
      ? ["risky", `⚠ Riesgo ${k.risk_after} %` + (k.risk_before ? ` (antes ${k.risk_before} %)` : "")]
      : ["safe", "🛡 Sin riesgo de captura"]);
    if (k.capture_chance_next > 0) chips.push(["", `🔮 ${k.capture_chance_next} % de capturar luego`]);
    chips.push(["", `➡ Avanza ${k.steps}`]);
    $("rec-chips").innerHTML = chips.map(([cls, t]) => `<span class="chip ${cls}">${esc(t)}</span>`).join("");
    $("rec-benefits").innerHTML = (rec.benefits || []).map(b => `<li>${esc(b)}</li>`).join("");
    const opts = rec.options || [];
    $("rec-alt").hidden = !opts.length;
    $("rec-options").innerHTML = opts.map(o =>
      `<div class="opt"><b>#${o.rank}</b> ${esc(o.summary)}<span class="muted">` +
      (o.delta !== null ? ` · ${o.delta} pts menos` : "") + ` · riesgo ${o.risk_after} %</span></div>`).join("");
    $("rec-move").textContent = `${e.name || "Motor"} · ${e.plans || 1} plan(es) · ${rec.alternatives} jugadas`;
    $("rec-move").title = e.depth_label ? `Profundidad: ${e.depth_label} · ${e.ms} ms` : "";
  },

  sq(pos) { return pos === GOAL ? "Meta" : pos >= 200 ? `pasillo ${pos % 100}` : `casilla ${pos}`; },

  // Texto redactado por la IA generativa para la recomendación vigente
  explain(p) {
    if (!Rec.current || p.seq !== Rec.current.seq) return;
    if (!p.text) { $("rec-source").textContent = "⚙ Explicación técnica del motor"; return; }
    $("rec-text").textContent = p.text;
    const who = {gemini: "Gemini", openai: "OpenAI"}[p.source] || "IA";
    $("rec-source").textContent = `✨ Redactado por ${who} · la jugada y las cifras son del motor`;
  },

  apply() {
    const r = App.lastRec;
    if (r) App.move(r.token_index, r.origin, r.destination, r.dice_value);
  },
};

App.handlers.RECOMMENDATION = p => Rec.render(p);
App.handlers.AI_EXPLANATION = p => Rec.explain(p);
document.addEventListener("DOMContentLoaded", () => $("btn-ia").addEventListener("click", Rec.apply));
