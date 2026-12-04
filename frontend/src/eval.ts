import { getJson } from "./http";

const EVAL_METRICS = [
  ["query_count", "queries"],
  ["mean_precision_at_k", "precision@k"],
  ["mrr", "MRR"],
  ["mean_recall_at_k", "recall@k"],
  ["mean_ndcg_at_k", "nDCG@k"],
  ["mean_success_at_k", "success@k"],
];
function renderEval(d) {
  document.getElementById("eval-qc").textContent = `@${d.k}`;
  const body = document.getElementById("eval-body");
  body.innerHTML = "";
  for (const [key, label] of EVAL_METRICS) {
    const row = document.createElement("div");
    row.className = "em";
    const lbl = document.createElement("span");
    lbl.className = "lbl";
    lbl.textContent = label;
    const val = document.createElement("span");
    val.className = "val";
    val.textContent = (d[key] || 0).toFixed(2);
    row.append(lbl, val);
    body.append(row);
  }
}

export async function fetchEval() {
  try { renderEval(await getJson("/api/eval")); }
  catch (e) { /* transient poll failure; retry next tick */ }
}
