import { scaleLinear } from "d3-scale";
import { line as lineShape } from "d3-shape";
import { getJson } from "./http";

const SPARK_W = 120, SPARK_H = 24;
function renderUsageTrend(d) {
  const series = d.series || [];
  const byTool = new Map();
  let totalCalls = 0;
  for (const row of series) {
    if (!byTool.has(row.tool)) byTool.set(row.tool, []);
    byTool.get(row.tool).push(row);
    totalCalls += row.call_count;
  }
  document.getElementById("usage-trend-total").textContent =
    totalCalls ? `${totalCalls} call${totalCalls === 1 ? "" : "s"}` : "";
  const body = document.getElementById("usage-trend-body");
  body.innerHTML = "";
  const tools = [...byTool.keys()].sort();
  for (const tool of tools) {
    const buckets = byTool.get(tool);
    const calls = buckets.reduce((sum, b) => sum + b.call_count, 0);
    const row = document.createElement("div");
    row.className = "ut";
    const name = document.createElement("span");
    name.className = "nm";
    name.textContent = tool;
    const spark = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    spark.setAttribute("class", "spark");
    spark.setAttribute("width", String(SPARK_W));
    spark.setAttribute("height", String(SPARK_H));
    const values = buckets.map(b => b.call_count);
    const x = scaleLinear().domain([0, Math.max(values.length - 1, 1)]).range([1, SPARK_W - 1]);
    const y = scaleLinear().domain([0, Math.max(...values, 1)]).range([SPARK_H - 2, 2]);
    const line = lineShape<number>().x((_, i) => x(i)).y(v => y(v));
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", line(values) || "");
    spark.append(path);
    const cnt = document.createElement("span");
    cnt.className = "cnt";
    cnt.textContent = calls;
    row.append(name, spark, cnt);
    body.append(row);
  }
}

export async function fetchUsageTrend() {
  try {
    renderUsageTrend(await getJson("/api/usage-trend"));
  } catch (e) { /* transient poll failure; retry next tick */ }
}
