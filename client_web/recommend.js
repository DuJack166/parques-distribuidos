// Archivo generado con asistencia de IA (Antigravity / Claude) – Trazabilidad académica.
// client_web/recommend.js – Tarjeta del recomendador (motor Expecti-Maxⁿ + IA generativa).
// Consejo corto y nivel de riesgo; la jugada viene del motor (RECOMMENDATION, privado) y se
// muestra al instante.  Si hay IA generativa, su justificación (AI_EXPLANATION: por qué esta
// jugada y no las otras que el motor descartó) aparece debajo como «¿Por qué?» cuando llega;
// no hay espera visible: si no llega, solo queda el consejo del motor.
"use strict";

const Rec = {
  current: null,   // última recomendación con jugada
  RISK_CLASS: {ninguno: "safe", bajo: "safe", medio: "risky", alto: "hit"},

  render(rec) {
    const card = $("card-ia"), mine = S.isMyTurn();
    const can = !!rec && rec.destination !== undefined && rec.destination !== null;
    App.lastRec = can && mine ? rec : null;
    Rec.current = App.lastRec;
    card.hidden = !rec || !mine;
    if (!rec || !mine) return;
    card.classList.remove("scan"); void card.offsetWidth; card.classList.add("scan");   // barrido al llegar
    $("rec-label").textContent = rec.label || "";
    $("rec-text").textContent = rec.reason || "";
    $("btn-ia").hidden = !can;
    const risk = $("rec-risk");
    risk.innerHTML = can ? Icons.svg(rec.risk_level === "ninguno" ? "shield" : "warn") + esc(rec.risk_text || "") : "";
    risk.className = "chip " + (Rec.RISK_CLASS[rec.risk_level] || "");
    $("rec-source").textContent = "";
    $("rec-why").hidden = true;                 // la justificación es de esta jugada: llega después
  },

  // «¿Por qué?»: justificación de la IA generativa para la recomendación vigente
  explain(p) {
    if (!Rec.current || p.seq !== Rec.current.seq || !p.text) return;
    const who = {gemini: "Gemini", openai: "OpenAI"}[p.source] || "IA";
    $("rec-why-text").textContent = p.text;
    $("rec-why-tag").textContent = `¿Por qué? · ${who}`;
    const why = $("rec-why");
    why.title = `Razones redactadas por ${who} con los datos del motor; la jugada la eligió el motor del juego`;
    why.hidden = false;
    why.classList.remove("arrive"); void why.offsetWidth; why.classList.add("arrive");
  },

  apply() {
    const r = App.lastRec;
    if (r) App.move(r.token_index, r.origin, r.destination, r.dice_value);
  },
};

App.handlers.RECOMMENDATION = p => Rec.render(p);
App.handlers.AI_EXPLANATION = p => Rec.explain(p);
document.addEventListener("DOMContentLoaded", () => $("btn-ia").addEventListener("click", Rec.apply));
