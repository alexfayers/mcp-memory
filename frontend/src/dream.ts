import { formatDuration, shouldRefetchGraph } from "./lib";
import { getJson, poll, postJson } from "./http";

function tierLine(name, cfg, idleSeconds) {
  // A tier's live status line: each tier fires once per idle session when genuine
  // idle reaches its threshold, so the line shows only the idle-window state.
  if (!cfg?.enabled) return "";
  const label = name.charAt(0).toUpperCase() + name.slice(1);
  const remaining = cfg.idle_threshold_seconds - idleSeconds;
  const idleState = remaining <= 0 ? "idle window open" : `~${formatDuration(remaining)} to idle`;
  return `<div class="line">${label}: <span class="em">${idleState}</span></div>`;
}

const DREAM_ACTIONS = {
  "merge": { label: "merged", mark: "\u21d2" }, "obs-merge": { label: "merged", mark: "\u21d2" },
  "rename": { label: "renamed", mark: "ren" }, "relink": { label: "linked", mark: "link" },
  "unlink": { label: "unlinked", mark: "unlink" }, "archive": { label: "archived", mark: "arc" },
  "delete": { label: "deleted", mark: "del" }, "obs-delete": { label: "deleted", mark: "del" },
  "trim": { label: "trimmed", mark: "trim" }, "create": { label: "created", mark: "new" },
  "restore": { label: "restored", mark: "undo" },
};
const dreamAction = op => DREAM_ACTIONS[op.action] || { label: "demoted", mark: "-1" };

function renderDream(d) {
  const tiers = d.tiers || {};
  const anyEnabled = d.available && Object.values(tiers).some((c: any) => c?.enabled);
  const head = document.getElementById("dream-head");
  head.classList.toggle("on", !!anyEnabled);
  head.classList.toggle("running", !!d.running);
  document.getElementById("dream-state").textContent =
    anyEnabled ? "dream \u00b7 on" : "dream \u00b7 off";
  document.getElementById("dream-idle").textContent =
    d.running ? `${d.running} running` : `idle ${formatDuration(d.idle_seconds)}`;

  const body = document.getElementById("dream-body");
  const lines = [];
  const lightEnabled = !!(tiers.light?.enabled);
  const heavyEnabled = !!(tiers.heavy?.enabled);
  const lightButton = document.getElementById("dream-run-light") as HTMLButtonElement;
  const heavyButton = document.getElementById("dream-run-heavy") as HTMLButtonElement;
  lightButton.disabled = !lightEnabled;
  heavyButton.disabled = !heavyEnabled;
  lightButton.title = d.available
    ? lightEnabled
      ? "Run a light dream pass now"
      : "Enable with dream_enabled = true in the mcp-memory config file and restart mcp-memory"
    : "Dream status unavailable. Set dream_enabled = true in the mcp-memory config file, then restart mcp-memory";
  heavyButton.title = d.available
    ? heavyEnabled
      ? "Run a heavy dream pass now"
      : "Enable with dream_heavy_enabled = true in the mcp-memory config file and restart mcp-memory"
    : "Dream status unavailable. Set dream_heavy_enabled = true in the mcp-memory config file, then restart mcp-memory";
  const tierLines = ["light", "heavy"].map(n => tierLine(n, tiers[n], d.idle_seconds)).join("");
  if (tierLines) {
    lines.push(tierLines);
  } else if (!d.available) {
    lines.push(`<div class="line">No dream pass has run yet.</div>`);
  } else {
    lines.push(`<div class="line">Curation is off (opt-in).</div>`);
  }

  const lp = d.last_pass;
  if (lp) {
    const when = new Date(lp.ts * 1000).toLocaleString();
    const tier = lp.tier === "heavy" ? "heavy" : "light";
    const status = lp.ok ? "" : ' <span style="color:#f85149">(failed)</span>';
    lines.push(`<div class="line">Last ran <span class="pill">${tier}</span>: <span class="em">${when}</span>${status}</div>`);
    const ops = lp.operations || [];
    if (lp.ok && ops.length) {
      const counts = {};
      ops.forEach(op => { const label = dreamAction(op).label; counts[label] = (counts[label] || 0) + 1; });
      const parts = Object.entries(counts).map(([label, n]) => `${n} ${label}`);
      lines.push(`<div class="line">${parts.join(", ")} last pass:</div>`);
      lines.push('<div id="dream-operations">' + ops.map(op => {
        const { mark } = dreamAction(op);
        const isMerge = mark === "\u21d2";
        const isObs = ["obs-merge", "obs-demote", "obs-delete"].includes(op.action);
        const hashAttr = op.hash ? ` data-hash="${op.hash.replace(/"/g, "&quot;")}"` : "";
        return `<div class="dm" data-project="${(op.project || "").replace(/"/g, "&quot;")}" data-name="${(op.name || "").replace(/"/g, "&quot;")}"${hashAttr}>`
          + `<span class="v${isMerge ? " merge" : mark !== "-1" ? " edit" : ""}">${mark}</span>`
          + (isObs ? `<span class="obs-tag">obs</span>` : "")
          + `<span class="meta"><span class="nm">${(op.name || "").replace(/</g, "&lt;")}</span>`
          + (op.reason ? `<span class="why">${op.reason.replace(/</g, "&lt;")}</span>` : "")
          + `</span></div>`;
      }).join("") + '</div>');
    } else if (lp.ok) {
      lines.push(`<div class="line">Nothing changed last pass.</div>`);
    } else {
      lines.push(`<div class="line" style="color: var(--muted)">${(lp.audit_text || "").replace(/</g, "&lt;")}</div>`);
    }
  }
  body.innerHTML = lines.join("");
}

let lastPassTs: number | null | undefined;
export async function fetchDream() {
  try {
    const d = await getJson("/api/dream");
    const passTs = d.last_pass ? d.last_pass.ts : null;
    if (shouldRefetchGraph([], lastPassTs, passTs)) hooks.onPassChanged();
    lastPassTs = passTs;
    renderDream(d);
  }
  catch { /* transient poll failure; retry next tick */ }
}
const dreamButtons = () => [...document.querySelectorAll<HTMLButtonElement>("#dream-actions button")];
async function triggerDream(tier) {
  const msg = document.getElementById("dream-action-msg");
  msg.textContent = "";
  for (const b of dreamButtons()) b.disabled = true;
  try {
    const { body: data } = await postJson("/api/dream/trigger", { tier });
    if (!data.started) msg.textContent = data.reason || "could not start";
    await fetchDream();  // reflect the running state immediately
  } catch { msg.textContent = "could not start"; }
  finally { for (const b of dreamButtons()) b.disabled = false; }
}

export interface DreamHooks { onPassChanged(): void; onSelect(project: string, name: string): void }
let hooks: DreamHooks;
export function initDream(dreamHooks: DreamHooks): void {
  hooks = dreamHooks;
  document.getElementById("dream-body").onclick = (e) => {
    const row = (e.target as Element).closest<HTMLElement>(".dm");
    if (row) hooks.onSelect(row.dataset.project, row.dataset.name);
  };
  for (const b of dreamButtons()) b.onclick = () => triggerDream(b.dataset.tier);
  poll(fetchDream, 5000);
}
