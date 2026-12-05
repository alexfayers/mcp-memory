"use strict";
(() => {
  // frontend/src/card.ts
  function collapsibleCard(cardId, onExpand) {
    const card = document.getElementById(cardId), head = card.querySelector(".card-head");
    const toggle = () => {
      const collapsed = card.classList.toggle("collapsed");
      head.setAttribute("aria-expanded", String(!collapsed));
      if (!collapsed) onExpand();
    };
    Object.assign(head, { tabIndex: 0 });
    head.setAttribute("role", "button");
    head.setAttribute("aria-expanded", "false");
    head.addEventListener("click", toggle);
    head.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        toggle();
      }
    });
  }

  // frontend/src/colours.ts
  var TYPE_COLOURS = {
    project: "#58a6ff",
    feature: "#3fb950",
    task: "#d29922",
    "user-preferences": "#bc8cff",
    pattern: "#f778ba",
    knowledge: "#56d364"
  };
  var fallbackColour = "#8b949e";
  var MUTED_COLOUR = "#8b949e";
  var statusColours = {
    planned: "#484f58",
    "in-progress": "#d29922",
    blocked: "#f85149",
    resolved: "#3fb950",
    archived: "#484f58"
  };
  var KIND_COLOURS = { read: "#58a6ff", create: "#3fb950", update: "#d29922", delete: "#f85149" };

  // frontend/src/http.ts
  var pending = /* @__PURE__ */ new Map();
  function getJson(url) {
    const existing = pending.get(url);
    if (existing) return existing;
    const promise = fetch(url).then((res) => {
      if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
      return res.json();
    }).finally(() => pending.delete(url));
    pending.set(url, promise);
    return promise;
  }
  async function postJson(url, payload) {
    const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    return { ok: res.ok, status: res.status, body: await res.json().catch(() => ({})) };
  }
  function poll(load, intervalMs) {
    load();
    setInterval(load, intervalMs);
  }

  // frontend/src/lib.ts
  var targetProject = (r) => r.target_project ?? r.project;
  var shouldRefetchGraph = (events, previousPassTs, currentPassTs) => events.some((ev) => ev.kind !== "read") || previousPassTs !== void 0 && previousPassTs !== currentPassTs;
  var filterEntities = (entities, { project = "", types = /* @__PURE__ */ new Set(), statuses = /* @__PURE__ */ new Set() }) => entities.filter((e) => (!project || e.project === project) && (!types.size || types.has(e.entity_type)) && (statuses.size ? statuses.has(e.status) : e.status !== "archived"));
  var MAP_PREFIX = "~map";
  var formatRoute = ({ project, name, map }) => {
    const path = (project ? encodeURIComponent(project) : "") + (name ? "/" + encodeURIComponent(name).replace(/%2F/g, "/") : "");
    return "#" + (map ? MAP_PREFIX + (path ? "/" + path : "") : path);
  };
  var parseRoute = (hash) => {
    let body = hash.replace(/^#/, "");
    const map = body === MAP_PREFIX || body.startsWith(MAP_PREFIX + "/");
    if (map) body = body.slice(MAP_PREFIX.length + 1);
    const slash = body.indexOf("/");
    try {
      const route = slash < 0 ? { project: decodeURIComponent(body), name: "" } : { project: decodeURIComponent(body.slice(0, slash)), name: decodeURIComponent(body.slice(slash + 1)) };
      return map ? { ...route, map } : route;
    } catch (e) {
      return { project: "", name: "" };
    }
  };
  var neighbourhood = (relations, project, name) => {
    const groups = /* @__PURE__ */ new Map();
    for (const r of relations) {
      const out = r.project === project && r.source === name;
      if (!out && !(targetProject(r) === project && r.target === name)) continue;
      const direction = out ? "out" : "in", key = r.relation_type + "\0" + direction;
      if (!groups.has(key)) groups.set(key, { type: r.relation_type, direction, names: [] });
      groups.get(key).names.push(out ? { project: targetProject(r), name: r.target } : { project: r.project, name: r.source });
    }
    return [...groups.values()].map((g2) => ({ ...g2, names: g2.names.sort((a, b) => a.name.localeCompare(b.name) || a.project.localeCompare(b.project)) })).sort((a, b) => a.type.localeCompare(b.type) || a.direction.localeCompare(b.direction));
  };
  var EGO_MAX_NODES = 60;
  var egoGraph = (relations, project, name, hops = 1, max = EGO_MAX_NODES) => {
    const own = relations.filter((r) => r.project === project), kept = /* @__PURE__ */ new Set([name]);
    let frontier = [name], truncated = false;
    for (let hop = 0; hop < hops && frontier.length && !truncated; hop++) {
      const next = [];
      for (const node of frontier) for (const r of own) {
        const other = r.source === node ? r.target : r.target === node ? r.source : null;
        if (other === null || kept.has(other)) continue;
        if (kept.size >= max) {
          truncated = true;
          break;
        }
        kept.add(other);
        next.push(other);
      }
      frontier = next;
    }
    return { nodes: [...kept], links: own.filter((r) => kept.has(r.source) && kept.has(r.target)), truncated };
  };
  var hitProvenances = (hit) => [...new Set((hit.observations || []).map((o) => o.provenance || "unknown"))];
  var facetCounts = (items, values) => {
    const counts = /* @__PURE__ */ new Map();
    for (const item of items) for (const v of new Set(values(item))) if (v) counts.set(v, (counts.get(v) || 0) + 1);
    return [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  };
  var filterByProvenance = (hits, provenances) => provenances.size ? hits.filter((h) => hitProvenances(h).some((p) => provenances.has(p))) : hits;
  var OPEN_STATUSES = /* @__PURE__ */ new Set(["in-progress", "blocked"]);
  var openWork = (entities, project = "") => {
    const groups = /* @__PURE__ */ new Map();
    entities.filter((e) => OPEN_STATUSES.has(e.status) && (!project || e.project === project)).sort((a, b) => (a.updated_at || "").localeCompare(b.updated_at || "")).forEach((e) => {
      if (!groups.has(e.project)) groups.set(e.project, []);
      groups.get(e.project).push(e);
    });
    return [...groups].map(([name, list]) => ({ project: name, entities: list })).sort((a, b) => a.project.localeCompare(b.project));
  };
  var moveSelection = (index, delta, length) => {
    if (!length) return -1;
    if (index < 0) return delta > 0 ? 0 : length - 1;
    return Math.min(length - 1, Math.max(0, index + delta));
  };
  var escapeHtml = (text) => String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");
  function formatDuration(seconds) {
    const s = Math.max(0, Math.round(seconds));
    if (s < 60) return `${s}s`;
    const m = Math.round(s / 60);
    if (m < 60) return `${m}m`;
    const h = Math.floor(m / 60);
    return `${h}h ${m % 60}m`;
  }
  function settleLayout(sim, budgetMs, now = () => performance.now()) {
    const end = now() + budgetMs;
    while (sim.alpha() >= sim.alphaMin()) {
      if (now() >= end) return false;
      sim.tick();
    }
    return true;
  }

  // frontend/src/activity.ts
  var tally = { read: 0, create: 0, update: 0, delete: 0 };
  function renderTally() {
    document.getElementById("activity-tally").innerHTML = Object.entries(tally).map(([k, n]) => `<span><i style="background:${KIND_COLOURS[k]}"></i>${n}</span>`).join("");
  }
  var feed = document.getElementById("feed");
  function addToFeed(ev) {
    const colour = KIND_COLOURS[ev.kind] || fallbackColour;
    const time = new Date(ev.ts * 1e3).toLocaleTimeString();
    const label = ev.entities.length ? ev.entities.join(", ") : ev.project || "-";
    const row = document.createElement("div");
    row.className = "ev";
    row.style.setProperty("--c", colour);
    row.innerHTML = `<span class="t">${time}</span><span class="k">${ev.kind}</span><span class="n">${label.replace(/</g, "&lt;")} <span class="tool">${ev.tool}</span></span>`;
    feed.prepend(row);
    while (feed.childElementCount > 40) feed.lastElementChild.remove();
  }
  var lastSeq = 0;
  async function fetchActivity() {
    try {
      const data = await getJson(`/api/activity?since=${lastSeq}`);
      if (data.seq === lastSeq) return;
      lastSeq = data.seq;
      if (shouldRefetchGraph(data.events)) hooks.onWrite();
      for (const ev of data.events) {
        tally[ev.kind] = (tally[ev.kind] || 0) + 1;
        ev.entities.forEach((name) => hooks.onEntity(name, ev));
        addToFeed(ev);
      }
      hooks.onEvents(data.events);
      renderTally();
    } catch (e) {
    }
  }
  async function primeActivity() {
    try {
      const data = await getJson("/api/activity?since=0");
      lastSeq = data.seq;
      for (const ev of data.events.slice(-40)) {
        tally[ev.kind] = (tally[ev.kind] || 0) + 1;
        addToFeed(ev);
      }
      renderTally();
    } catch (e) {
    }
    setInterval(fetchActivity, 800);
  }
  var hooks;
  function initActivity(activityHooks) {
    hooks = activityHooks;
    renderTally();
    primeActivity();
  }

  // frontend/src/dream.ts
  function tierLine(name, cfg, idleSeconds) {
    if (!cfg || !cfg.enabled) return "";
    const label = name.charAt(0).toUpperCase() + name.slice(1);
    const remaining = cfg.idle_threshold_seconds - idleSeconds;
    const idleState = remaining <= 0 ? "idle window open" : `~${formatDuration(remaining)} to idle`;
    return `<div class="line">${label}: <span class="em">${idleState}</span></div>`;
  }
  var DREAM_ACTIONS = {
    "merge": { label: "merged", mark: "⇒" },
    "obs-merge": { label: "merged", mark: "⇒" },
    "rename": { label: "renamed", mark: "ren" },
    "relink": { label: "linked", mark: "link" },
    "unlink": { label: "unlinked", mark: "unlink" },
    "archive": { label: "archived", mark: "arc" },
    "delete": { label: "deleted", mark: "del" },
    "obs-delete": { label: "deleted", mark: "del" },
    "trim": { label: "trimmed", mark: "trim" },
    "create": { label: "created", mark: "new" },
    "restore": { label: "restored", mark: "undo" }
  };
  var dreamAction = (op) => DREAM_ACTIONS[op.action] || { label: "demoted", mark: "-1" };
  function renderDream(d) {
    const tiers = d.tiers || {};
    const anyEnabled = d.available && Object.values(tiers).some((c) => c && c.enabled);
    const head = document.getElementById("dream-head");
    head.classList.toggle("on", !!anyEnabled);
    head.classList.toggle("running", !!d.running);
    document.getElementById("dream-state").textContent = anyEnabled ? "dream · on" : "dream · off";
    document.getElementById("dream-idle").textContent = d.running ? `${d.running} running` : `idle ${formatDuration(d.idle_seconds)}`;
    const body = document.getElementById("dream-body");
    const lines = [];
    const lightEnabled = !!(tiers.light && tiers.light.enabled);
    const heavyEnabled = !!(tiers.heavy && tiers.heavy.enabled);
    const lightButton = document.getElementById("dream-run-light");
    const heavyButton = document.getElementById("dream-run-heavy");
    lightButton.disabled = !lightEnabled;
    heavyButton.disabled = !heavyEnabled;
    lightButton.title = d.available ? lightEnabled ? "Run a light dream pass now" : "Enable with dream_enabled = true in the mcp-memory config file and restart mcp-memory" : "Dream status unavailable. Set dream_enabled = true in the mcp-memory config file, then restart mcp-memory";
    heavyButton.title = d.available ? heavyEnabled ? "Run a heavy dream pass now" : "Enable with dream_heavy_enabled = true in the mcp-memory config file and restart mcp-memory" : "Dream status unavailable. Set dream_heavy_enabled = true in the mcp-memory config file, then restart mcp-memory";
    const tierLines = ["light", "heavy"].map((n) => tierLine(n, tiers[n], d.idle_seconds)).join("");
    if (tierLines) {
      lines.push(tierLines);
    } else if (!d.available) {
      lines.push(`<div class="line">No dream pass has run yet.</div>`);
    } else {
      lines.push(`<div class="line">Curation is off (opt-in).</div>`);
    }
    const lp = d.last_pass;
    if (lp) {
      const when = new Date(lp.ts * 1e3).toLocaleString();
      const tier = lp.tier === "heavy" ? "heavy" : "light";
      const status = lp.ok ? "" : ' <span style="color:#f85149">(failed)</span>';
      lines.push(`<div class="line">Last ran <span class="pill">${tier}</span>: <span class="em">${when}</span>${status}</div>`);
      const ops = lp.operations || [];
      if (lp.ok && ops.length) {
        const counts = {};
        ops.forEach((op) => {
          const label = dreamAction(op).label;
          counts[label] = (counts[label] || 0) + 1;
        });
        const parts = Object.entries(counts).map(([label, n]) => `${n} ${label}`);
        lines.push(`<div class="line">${parts.join(", ")} last pass:</div>`);
        lines.push('<div id="dream-operations">' + ops.map((op) => {
          const { mark } = dreamAction(op);
          const isMerge = mark === "⇒";
          const isObs = ["obs-merge", "obs-demote", "obs-delete"].includes(op.action);
          const hashAttr = op.hash ? ` data-hash="${op.hash.replace(/"/g, "&quot;")}"` : "";
          return `<div class="dm" data-project="${(op.project || "").replace(/"/g, "&quot;")}" data-name="${(op.name || "").replace(/"/g, "&quot;")}"${hashAttr}><span class="v${isMerge ? " merge" : mark !== "-1" ? " edit" : ""}">${mark}</span>` + (isObs ? `<span class="obs-tag">obs</span>` : "") + `<span class="meta"><span class="nm">${(op.name || "").replace(/</g, "&lt;")}</span>` + (op.reason ? `<span class="why">${op.reason.replace(/</g, "&lt;")}</span>` : "") + `</span></div>`;
        }).join("") + "</div>");
      } else if (lp.ok) {
        lines.push(`<div class="line">Nothing changed last pass.</div>`);
      } else {
        lines.push(`<div class="line" style="color: var(--muted)">${(lp.audit_text || "").replace(/</g, "&lt;")}</div>`);
      }
    }
    body.innerHTML = lines.join("");
  }
  var lastPassTs;
  async function fetchDream() {
    try {
      const d = await getJson("/api/dream");
      const passTs = d.last_pass ? d.last_pass.ts : null;
      if (shouldRefetchGraph([], lastPassTs, passTs)) hooks2.onPassChanged();
      lastPassTs = passTs;
      renderDream(d);
    } catch (e) {
    }
  }
  document.getElementById("dream-body").onclick = (e) => {
    const row = e.target.closest(".dm");
    if (row) hooks2.onSelect(row.dataset.project, row.dataset.name);
  };
  var dreamButtons = [...document.querySelectorAll("#dream-actions button")];
  async function triggerDream(tier) {
    const msg = document.getElementById("dream-action-msg");
    msg.textContent = "";
    dreamButtons.forEach((b) => b.disabled = true);
    try {
      const { body: data } = await postJson("/api/dream/trigger", { tier });
      if (!data.started) msg.textContent = data.reason || "could not start";
      await fetchDream();
    } catch (e) {
      msg.textContent = "could not start";
    } finally {
      dreamButtons.forEach((b) => b.disabled = false);
    }
  }
  dreamButtons.forEach((b) => b.onclick = () => triggerDream(b.dataset.tier));
  var hooks2;
  function initDream(dreamHooks) {
    hooks2 = dreamHooks;
    poll(fetchDream, 5e3);
  }

  // frontend/src/eval.ts
  var EVAL_METRICS = [
    ["query_count", "queries"],
    ["mean_precision_at_k", "precision@k"],
    ["mrr", "MRR"],
    ["mean_recall_at_k", "recall@k"],
    ["mean_ndcg_at_k", "nDCG@k"],
    ["mean_success_at_k", "success@k"]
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
  async function fetchEval() {
    try {
      renderEval(await getJson("/api/eval"));
    } catch (e) {
    }
  }

  // frontend/src/ego.ts
  var LAYOUT_TICKS = 200;
  var CENTRE_RADIUS = 10;
  var NODE_RADIUS = 6;
  var LABEL_MAX_CHARS = 28;
  function renderEgo({ svg: svg2, caption, entity, relations, entities, hops, onSelect }) {
    const { nodes: names, links: links2, truncated } = egoGraph(relations, entity.project, entity.name, hops);
    const byName = new Map(entities.filter((e) => e.project === entity.project).map((e) => [e.name, e]));
    const width2 = svg2.clientWidth || 420, height2 = svg2.clientHeight || 260;
    const nodes2 = names.map((name, i) => ({ name, entity: byName.get(name), centre: i === 0, ...i === 0 ? { fx: 0, fy: 0 } : {} }));
    const edges = links2.map((l) => ({ source: l.source, target: l.target, type: l.relation_type }));
    d3.forceSimulation(nodes2).force("link", d3.forceLink(edges).id((d) => d.name).distance(90)).force("charge", d3.forceManyBody().strength(-220)).force("collide", d3.forceCollide(30)).stop().tick(LAYOUT_TICKS);
    const xs = nodes2.map((d) => d.x), ys = nodes2.map((d) => d.y), pad = 40;
    const minX = Math.min(...xs) - pad, minY = Math.min(...ys) - pad;
    const viewW = Math.max(Math.max(...xs) + pad - minX, width2 / 2), viewH = Math.max(Math.max(...ys) + pad - minY, height2 / 2);
    const root = d3.select(svg2).attr("viewBox", `${minX} ${minY} ${viewW} ${viewH}`);
    root.selectAll("*").remove();
    root.append("g").selectAll("line").data(edges).join("line").attr("class", "link").attr("x1", (d) => d.source.x).attr("y1", (d) => d.source.y).attr("x2", (d) => d.target.x).attr("y2", (d) => d.target.y).append("title").text((d) => `${d.source.name} ${d.type} ${d.target.name}`);
    const node = root.append("g").selectAll("g").data(nodes2).join("g").attr("class", (d) => "node" + (d.centre ? " centre" : "")).attr("transform", (d) => `translate(${d.x},${d.y})`).attr("tabindex", (d) => d.centre ? null : 0).attr("role", (d) => d.centre ? null : "link").attr("aria-label", (d) => d.name).style("cursor", (d) => d.centre ? "default" : "pointer").on("click", (_e, d) => {
      if (!d.centre) onSelect(d.name);
    }).on("keydown", (e, d) => {
      if (!d.centre && (e.key === "Enter" || e.key === " ")) {
        e.preventDefault();
        onSelect(d.name);
      }
    });
    node.append("circle").attr("r", (d) => d.centre ? CENTRE_RADIUS : NODE_RADIUS).attr("fill", (d) => TYPE_COLOURS[d.entity?.entity_type] || fallbackColour).style("stroke", (d) => d.centre ? null : statusColours[d.entity?.status] || null);
    node.append("text").attr("dy", (d) => (d.centre ? CENTRE_RADIUS : NODE_RADIUS) + 12).attr("text-anchor", "middle").text((d) => d.name.length > LABEL_MAX_CHARS ? d.name.slice(0, LABEL_MAX_CHARS - 1) + "…" : d.name);
    node.append("title").text((d) => [d.name, d.entity?.entity_type, d.entity?.status].filter(Boolean).join(" · "));
    const others = names.length - 1;
    caption.textContent = others ? `${others} neighbour${others === 1 ? "" : "s"} within ${hops} hop${hops === 1 ? "" : "s"}` + (truncated ? " (nearest shown)" : "") : "No relations yet";
  }

  // frontend/src/usage-trend.ts
  var SPARK_W = 120;
  var SPARK_H = 24;
  function renderUsageTrend(d) {
    const series = d.series || [];
    const byTool = /* @__PURE__ */ new Map();
    let totalCalls = 0;
    for (const row of series) {
      if (!byTool.has(row.tool)) byTool.set(row.tool, []);
      byTool.get(row.tool).push(row);
      totalCalls += row.call_count;
    }
    document.getElementById("usage-trend-total").textContent = totalCalls ? `${totalCalls} call${totalCalls === 1 ? "" : "s"}` : "";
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
      const values = buckets.map((b) => b.call_count);
      const x = d3.scaleLinear().domain([0, Math.max(values.length - 1, 1)]).range([1, SPARK_W - 1]);
      const y = d3.scaleLinear().domain([0, Math.max(...values, 1)]).range([SPARK_H - 2, 2]);
      const line = d3.line().x((_, i) => x(i)).y((v) => y(v));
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
  async function fetchUsageTrend() {
    try {
      renderUsageTrend(await getJson("/api/usage-trend"));
    } catch (e) {
    }
  }

  // frontend/src/main.ts
  var CONFIG = JSON.parse(document.getElementById("vis-config").textContent);
  var MAX_VOTE_MAGNITUDE = CONFIG.maxVoteMagnitude;
  var svg = d3.select("#map");
  var width = () => svg.node().clientWidth || window.innerWidth;
  var height = () => svg.node().clientHeight || window.innerHeight;
  var g = svg.append("g");
  var linkLayer = g.append("g");
  var labelLayer = g.append("g");
  var nodeLayer = g.append("g");
  var focusIds = null;
  var lastUserInteract = 0;
  var refitView = true;
  var FOLLOW_SCALE = 1.5;
  var FOLLOW_COOLDOWN = 2500;
  var FIT_MS = 600;
  var LAYOUT_FRAME_MS = 12;
  var LAYOUT_HIDDEN_MS = 1500;
  var ZOOM_MIN = 0.2;
  var ZOOM_MAX = 4;
  var ZOOM_FIT_MARGIN = 0.9;
  var ZOOM_FLOOR = 0.01;
  var LARGE_GRAPH_NODES = 500;
  var LINK_LABEL_MIN_ZOOM = FOLLOW_SCALE;
  var NODE_LABELS_MIN = 12;
  var NODE_LABELS_MAX = 300;
  var NODE_LABELS_HARD_MAX = 1e3;
  var PROJECT_LABELS_MAX = 60;
  var LABEL_ALL_ZOOM = 2.5;
  var LABEL_CELL_WIDTHS = 16;
  var LABEL_CELL_HEIGHTS = 1.4;
  var LABEL_CHAR_EM = 0.56;
  var SEARCH_DIM = 0.25;
  var LINK_COLOUR = "#6e7681";
  var LINK_HIGHLIGHT = "#58a6ff";
  var LINK_OPACITY = 0.55;
  var LINK_SCREEN_PX = 1.25;
  var touchesSelection = (l) => l.source.id === selectedNode || l.target.id === selectedNode;
  var DRAG_TICK_SHARE = 0.6;
  var HIT_SLACK_PX = 4;
  var NODE_RADIUS_MAX = 30;
  var canvas = document.getElementById("graph-canvas");
  var ctx = canvas.getContext("2d");
  var canvasMode = false;
  var zoomMin = ZOOM_MIN;
  var viewTransform = d3.zoomIdentity;
  var linkPx = () => LINK_SCREEN_PX / viewTransform.k;
  var updateLinkPx = () => svg.style("--link-px", `${linkPx()}px`);
  var largeGraph = () => nodes.length > LARGE_GRAPH_NODES;
  var linkLabelsHidden = () => largeGraph() && viewTransform.k < LINK_LABEL_MIN_ZOOM;
  var labelOrder = [];
  var labelledIds = /* @__PURE__ */ new Set();
  var heldLabels = /* @__PURE__ */ new Set();
  var nodeClass = (d) => "node" + (orphans.has(d.id) ? " orphan" : "") + (d.id === selectedNode ? " selected" : "") + (d.entity_type === "project" ? " project-node" : "") + (labelledIds.has(d.id) ? " labelled" : "");
  var nodeAt = (x, y) => {
    if (!simulation) return null;
    const slack = HIT_SLACK_PX / viewTransform.k, d = simulation.find(x, y, NODE_RADIUS_MAX + slack);
    return d && Math.hypot(d.x - x, d.y - y) <= nodeRadius(d) + slack ? d : null;
  };
  var nodeUnder = (e) => nodeAt(...d3.pointer(e.changedTouches ? e.changedTouches[0] : e, g.node()));
  var onNodeGestureStart = (e) => (e.type === "mousedown" || e.type === "touchstart") && nodeUnder(e);
  var zoom = d3.zoom().scaleExtent([zoomMin, ZOOM_MAX]).filter((e) => !e.button && (!e.ctrlKey || e.type === "wheel") && !onNodeGestureStart(e)).on("zoom", (e) => {
    viewTransform = e.transform;
    g.attr("transform", e.transform);
    updateLinkPx();
    if (canvasMode) drawCanvas();
    else updateSvgLabels();
    if (e.sourceEvent) {
      lastUserInteract = Date.now();
      refitView = false;
    }
  });
  svg.call(zoom);
  updateLinkPx();
  function updateZoomExtent() {
    const placed = nodes.filter((d) => Number.isFinite(d.x) && Number.isFinite(d.y));
    if (!placed.length) return;
    if (simulation && simulation.alpha() > simulation.alphaMin()) zoomMin = ZOOM_FLOOR;
    else {
      const xs = placed.map((d) => d.x), ys = placed.map((d) => d.y), pad = 2 * (Math.max(...placed.map(nodeRadius)) + 40);
      const fit = Math.min(width() / (Math.max(...xs) - Math.min(...xs) + pad), height() / (Math.max(...ys) - Math.min(...ys) + pad));
      zoomMin = Math.max(ZOOM_FLOOR, Math.min(ZOOM_MIN, fit * ZOOM_FIT_MARGIN));
    }
    zoom.scaleExtent([zoomMin, ZOOM_MAX]);
    if (d3.zoomTransform(svg.node()).k < zoomMin) svg.call(zoom.scaleTo, zoomMin);
  }
  var LINK_DISTANCE = 80;
  var LINK_STRENGTH = 1;
  var GRAVITY = 5e-3;
  var COMPONENT_GAP = 40;
  var simulation = null;
  var linkSel;
  var nodeSel;
  var labelSel;
  var currentData = null;
  var selectedNode = null;
  var panelDatum = null;
  var orphans = /* @__PURE__ */ new Set();
  var mergeSource = null;
  var nodes = [];
  var links = [];
  var relCount = /* @__PURE__ */ new Map();
  var nodeKey = (project, name) => project + "\0" + name;
  var connectedIds = (relations) => new Set(relations.flatMap((r) => [nodeKey(r.project, r.source), nodeKey(targetProject(r), r.target)]));
  var mapView = false;
  var routeTo = (project, name = "") => formatRoute({ project, name, map: mapView });
  document.getElementById("panel-close").onclick = () => {
    location.hash = routeTo(shownProject);
  };
  async function castVote(vote) {
    if (!panelDatum) return;
    const { project, name } = panelDatum;
    const up = document.getElementById("vote-up"), down = document.getElementById("vote-down");
    up.disabled = down.disabled = true;
    try {
      const { ok, body: data } = await postJson("/api/vote", { project, name, vote });
      if (!ok) return;
      panelDatum.vote_score = data.vote_score;
      const live = nodes.find((n) => n.id === nodeKey(project, name));
      if (live) live.vote_score = data.vote_score;
      renderVotes(data.vote_score);
    } catch (e) {
    } finally {
      up.disabled = down.disabled = false;
    }
  }
  var voteSizeSelect = document.getElementById("vote-size");
  var voteSize = () => Number(voteSizeSelect.value);
  for (let size = 1; size <= MAX_VOTE_MAGNITUDE; size++) voteSizeSelect.add(new Option(String(size)));
  function labelVoteButtons() {
    document.getElementById("vote-up").textContent = `+${voteSize()}`;
    document.getElementById("vote-down").textContent = `-${voteSize()}`;
  }
  voteSizeSelect.onchange = () => {
    labelVoteButtons();
    if (panelDatum) renderObservations(panelDatum);
  };
  document.getElementById("vote-up").onclick = () => castVote(voteSize());
  document.getElementById("vote-down").onclick = () => castVote(-voteSize());
  var touchObservations = (d) => d.obsVersion = (d.obsVersion || 0) + 1;
  async function castObservationVote(hash, vote, btns) {
    if (!panelDatum) return;
    const d = panelDatum, { project, name } = d;
    btns.forEach((b) => b.disabled = true);
    try {
      const { ok, body: data } = await postJson("/api/vote-observation", { project, name, observationHash: hash, vote });
      if (!ok) return;
      touchObservations(d);
      (d.observations || []).forEach((o) => {
        if (o.content_hash === hash) o.vote_score = data.vote_score;
      });
      if (panelDatum === d) renderObservations(d);
    } catch (e) {
    } finally {
      btns.forEach((b) => b.disabled = false);
    }
  }
  async function castObservationMerge(targetHash, btns) {
    if (!panelDatum || !mergeSource) return;
    const d = panelDatum, { project, name } = d;
    const sourceHash = mergeSource;
    btns.forEach((b) => b.disabled = true);
    try {
      const { ok } = await postJson("/api/merge-observation", { project, name, sourceHash, targetHash });
      if (!ok) return;
      touchObservations(d);
      d.observations = (d.observations || []).filter((o) => o.content_hash !== sourceHash);
      if (panelDatum === d) {
        mergeSource = null;
        renderObservations(d);
      }
    } catch (e) {
    } finally {
      btns.forEach((b) => b.disabled = false);
    }
  }
  var pathsByProject = {};
  async function loadProjectPaths() {
    try {
      pathsByProject = await getJson("/api/project-paths");
    } catch (e) {
      pathsByProject = {};
    }
    updateControlsPath();
  }
  var knownProjects = /* @__PURE__ */ new Set();
  var selectedProject = () => knownProjects.has(document.getElementById("project").value) ? document.getElementById("project").value : "";
  function updateControlsPath() {
    const paths = shownProject ? pathsByProject[shownProject] || [] : [];
    document.getElementById("controls-path").textContent = paths.join("  -  ");
  }
  async function loadProjects() {
    const projects = await getJson("/api/projects");
    knownProjects = new Set(projects);
    const list = document.getElementById("project-list");
    list.replaceChildren(...projects.map((p) => Object.assign(document.createElement("option"), { value: p })));
    loadProjectPaths();
    applyRoute();
    fetchGraph();
  }
  function buildLegend() {
    const types = document.getElementById("legend-types");
    for (const [name, colour] of Object.entries(TYPE_COLOURS)) {
      types.innerHTML += `<div class="row"><span class="dot" style="background:${colour}"></span>${name}</div>`;
    }
    types.innerHTML += `<div class="row"><span class="dot" style="background:${fallbackColour}"></span>other</div>`;
    const statuses = document.getElementById("legend-statuses");
    for (const [name, colour] of Object.entries(statusColours)) {
      statuses.innerHTML += `<div class="row"><span class="dot" style="border:2px solid ${colour};background:transparent"></span>${name}</div>`;
    }
    statuses.innerHTML += `<div class="row"><span class="dot" style="border:2px dashed #f85149;background:transparent"></span>orphan (no relations)</div>`;
    statuses.innerHTML += `<div class="row"><span class="dot" style="border:2px dashed #d29922;background:transparent"></span>demoted (downvoted)</div>`;
    const acts = document.getElementById("legend-activity");
    for (const [name, colour] of Object.entries(KIND_COLOURS)) {
      acts.innerHTML += `<div class="row"><span class="dot" style="background:${colour};box-shadow:0 0 5px ${colour}"></span>${name}</div>`;
    }
  }
  buildLegend();
  var graphLoad = null;
  var graphStale = false;
  async function fetchGraph() {
    if (graphLoad) {
      graphStale = true;
      return graphLoad;
    }
    graphLoad = loadGraph().finally(() => {
      graphLoad = null;
      if (graphStale) {
        graphStale = false;
        fetchGraph();
      }
    });
    return graphLoad;
  }
  async function loadGraph() {
    try {
      const firstLoad = !currentData;
      currentData = await getJson("/api/graph");
      showGraph();
      if (firstLoad) applyRoute();
      else {
        renderList();
        renderHome();
      }
    } catch (e) {
      document.getElementById("status").textContent = "error: " + e.message;
    }
  }
  function showGraph() {
    const project = shownProject;
    const data = project ? { entities: currentData.entities.filter((e) => e.project === project), relations: currentData.relations.filter((r) => r.project === project && targetProject(r) === project) } : currentData;
    document.getElementById("status").textContent = `${data.entities.length} nodes, ${data.relations.length} edges`;
    const connected = connectedIds(data.relations);
    const orphanCount = data.entities.filter((e) => !connected.has(nodeKey(e.project, e.name)) && e.entity_type !== "project").length;
    if (orphanCount) document.getElementById("status").textContent += `, ${orphanCount} orphan${orphanCount > 1 ? "s" : ""}`;
    const demotedCount = data.entities.filter((e) => (e.vote_score || 0) < 0).length;
    if (demotedCount) document.getElementById("status").textContent += `, ${demotedCount} demoted`;
    if (mapView) render(data);
  }
  var nodeRadius = (d) => 5 + Math.min((relCount.get(d.id) || 0) * 2, NODE_RADIUS_MAX - 5);
  function forceCollideApart(componentGap) {
    let nodes2, radius, radii = new Float64Array(0), push = new Float64Array(0), size = new Float64Array(0);
    const prepare = (q) => {
      if (q.data) return q.r = radii[q.data.index];
      q.r = 0;
      for (let i = 0; i < 4; ++i) if (q[i] && q[i].r > q.r) q.r = q[i].r;
    };
    function force() {
      const gap = simulation.alphaTarget() ? 0 : componentGap;
      radii = Float64Array.from(nodes2, radius);
      const tree = d3.quadtree(nodes2, (d) => d.x + d.vx, (d) => d.y + d.vy).visitAfter(prepare);
      push.fill(0);
      for (const node of nodes2) {
        const ri = radii[node.index], xi = node.x + node.vx, yi = node.y + node.vy;
        tree.visit((q, x0, y0, x1, y1) => {
          const r = ri + q.r + gap;
          if (!q.data) return x0 > xi + r || x1 < xi - r || y0 > yi + r || y1 < yi - r;
          for (let d = q; d; d = d.next) {
            const other = d.data;
            if (other.index <= node.index) continue;
            const apart = gap > 0 && other.component !== node.component, rj = radii[other.index], reach = ri + rj + (apart ? gap : 0);
            let dx = xi - other.x - other.vx || 1e-6, dy = yi - other.y - other.vy, dist = dx * dx + dy * dy;
            if (dist >= reach * reach) continue;
            dist = Math.sqrt(dist);
            dx *= (reach - dist) / dist;
            dy *= (reach - dist) / dist;
            if (apart) {
              push[2 * node.component] += dx;
              push[2 * node.component + 1] += dy;
              push[2 * other.component] -= dx;
              push[2 * other.component + 1] -= dy;
            } else {
              const weight = rj * rj / (ri * ri + rj * rj);
              node.vx += dx * weight;
              node.vy += dy * weight;
              other.vx -= dx * (1 - weight);
              other.vy -= dy * (1 - weight);
            }
          }
          return true;
        });
      }
      for (const node of nodes2) {
        node.vx += push[2 * node.component] / size[node.component];
        node.vy += push[2 * node.component + 1] / size[node.component];
      }
    }
    force.initialize = (n) => {
      nodes2 = n;
    };
    force.radius = (f) => (radius = f, force);
    force.components = (ns, ls) => {
      const index = new Map(ns.map((d, i) => [d.id, i])), parent = ns.map((_, i) => i);
      const root = (i) => {
        while (parent[i] !== i) i = parent[i] = parent[parent[i]];
        return i;
      };
      ls.forEach((l) => {
        parent[root(index.get(l.source.id ?? l.source))] = root(index.get(l.target.id ?? l.target));
      });
      const ids = /* @__PURE__ */ new Map();
      ns.forEach((d, i) => {
        const r = root(i);
        if (!ids.has(r)) ids.set(r, ids.size);
        d.component = ids.get(r);
      });
      size = new Float64Array(ids.size);
      ns.forEach((d) => size[d.component]++);
      push = new Float64Array(2 * ids.size);
      return force;
    };
    return force;
  }
  function render(data) {
    const incoming = data.entities.map((e) => ({ ...e, id: nodeKey(e.project, e.name) }));
    const nodeSet = new Set(incoming.map((n) => n.id));
    const newLinks = data.relations.map((r) => ({ source: nodeKey(r.project, r.source), target: nodeKey(targetProject(r), r.target), type: r.relation_type })).filter((l) => nodeSet.has(l.source) && nodeSet.has(l.target));
    const connected = connectedIds(data.relations);
    orphans = new Set(incoming.filter((n) => !connected.has(n.id) && n.entity_type !== "project").map((n) => n.id));
    relCount = new Map(incoming.map((n) => [n.id, 0]));
    data.relations.forEach((r) => {
      const source = nodeKey(r.project, r.source), target = nodeKey(targetProject(r), r.target);
      if (relCount.has(source)) relCount.set(source, relCount.get(source) + 1);
      if (relCount.has(target)) relCount.set(target, relCount.get(target) + 1);
    });
    const oldNodeIds = new Set(nodes.map((n) => n.id));
    const oldLinkKeys = new Set(links.map((d) => (d.source.id || d.source) + "-" + (d.target.id || d.target) + "-" + d.type));
    const newLinkKeys = new Set(newLinks.map((d) => d.source + "-" + d.target + "-" + d.type));
    const topologyChanged = incoming.length !== oldNodeIds.size || incoming.some((n) => !oldNodeIds.has(n.id)) || newLinkKeys.size !== oldLinkKeys.size || [...newLinkKeys].some((k) => !oldLinkKeys.has(k));
    const oldMap = new Map(nodes.map((n) => [n.id, n]));
    nodes = incoming.map((n) => {
      const old = oldMap.get(n.id);
      if (old) {
        Object.assign(old, { name: n.name, entity_type: n.entity_type, status: n.status, vote_score: n.vote_score });
        return old;
      }
      return n;
    });
    if (topologyChanged || !simulation) links = newLinks;
    linkSel = linkLayer.selectAll(".link").data(links, (d) => d.source.id || d.source + "-" + (d.target.id || d.target) + "-" + d.type).join("line").attr("class", "link").attr("stroke", LINK_COLOUR).attr("stroke-opacity", LINK_OPACITY);
    labelSel = labelLayer.selectAll(".link-label").data(links, (d) => d.source.id || d.source + "-" + (d.target.id || d.target) + "-" + d.type).join("text").attr("class", "link-label").text((d) => d.type);
    nodeSel = nodeLayer.selectAll(".node").data(nodes, (d) => d.id).join(
      (enter) => {
        const grp = enter.append("g");
        grp.append("circle");
        grp.append("text");
        return grp;
      },
      (update) => update,
      (exit) => exit.remove()
    );
    nodeSel.attr("class", nodeClass).on("click", (_e, d) => selectNode(d));
    nodeSel.select("circle").attr("r", nodeRadius).attr("fill", (d) => TYPE_COLOURS[d.entity_type] || fallbackColour).attr("stroke", (d) => d.status ? statusColours[d.status] || "#30363d" : "#30363d");
    nodeSel.select("text").attr("dx", (d) => 3 + nodeRadius(d)).attr("dy", 4).text((d) => d.name.length > 40 ? d.name.slice(0, 37) + "..." : d.name);
    if (!simulation) {
      simulation = d3.forceSimulation(nodes).force("link", d3.forceLink(links).id((d) => d.id).distance(LINK_DISTANCE).strength(LINK_STRENGTH)).force("charge", d3.forceManyBody().strength(-120)).force("center", d3.forceCenter(width() / 2, height() / 2)).force("x", d3.forceX(width() / 2).strength(GRAVITY)).force("y", d3.forceY(height() / 2).strength(GRAVITY)).force("collision", forceCollideApart(COMPONENT_GAP).radius((d) => 5 + nodeRadius(d))).on("tick", ticked).on("end", settled).stop();
      simulation.force("collision").components(nodes, links);
      svg.classed("laying-out", true).attr("aria-busy", "true");
      layoutStart = performance.now();
      layoutFrameId = requestAnimationFrame(layoutOffscreen);
    } else if (topologyChanged) {
      simulation.nodes(nodes);
      simulation.force("link").links(links);
      simulation.force("collision").radius((d) => 5 + nodeRadius(d)).components(nodes, links);
      simulation.alpha(0.05);
      if (!tickLoop && !svg.classed("laying-out")) simulation.restart();
    }
    updateZoomExtent();
    labelOrder = nodes.slice().sort((a, b) => (relCount.get(b.id) || 0) - (relCount.get(a.id) || 0));
    updateSvgLabels();
    applySearchRings();
    applyDemotedRings();
  }
  function selectNode(d) {
    location.hash = routeTo(d.project, d.name);
  }
  function openEntity(d) {
    selectedNode = nodeKey(d.project, d.name);
    showPanel(d);
    updateSelection();
    const near = /* @__PURE__ */ new Set([selectedNode, ...links.filter(touchesSelection).flatMap((l) => [l.source.id, l.target.id])]);
    refitView = false;
    if (simulation && simulation.alpha() > simulation.alphaMin()) focusIds = near;
    else fitView(nodes.filter((n) => near.has(n.id)), FIT_MS);
  }
  function setView(map) {
    if (map === mapView) return;
    mapView = map;
    document.body.classList.toggle("view-map", map);
    document.body.classList.toggle("view-browse", !map);
    document.getElementById("map-view").hidden = !map;
    for (const [id, on] of [["nav-map", map], ["nav-browse", !map]]) {
      if (on) document.getElementById(id).setAttribute("aria-current", "page");
      else document.getElementById(id).removeAttribute("aria-current");
    }
    refitView = true;
    stopTickLoop();
    canvasPulses = [];
    if (simulation) {
      simulation.stop();
      simulation = null;
    }
    setCanvasMode(false);
    if (map && currentData) showGraph();
  }
  var egoHops = 1;
  function drawEgo(d) {
    if (!currentData) return;
    renderEgo({
      svg: document.getElementById("ego"),
      caption: document.getElementById("ego-caption"),
      entity: d,
      relations: currentData.relations,
      entities: currentData.entities,
      hops: egoHops,
      onSelect: (name) => {
        location.hash = routeTo(d.project, name);
      }
    });
  }
  document.getElementById("ego-hops").onclick = (e) => {
    const chip = e.target.closest(".chip");
    if (!chip) return;
    egoHops = Number(chip.dataset.hops);
    document.querySelectorAll("#ego-hops .chip").forEach((c) => c.setAttribute("aria-pressed", String(c === chip)));
    if (panelDatum) drawEgo(panelDatum);
  };
  function closePanel() {
    document.body.classList.remove("detail-open");
    panelDatum = null;
    selectedNode = null;
    updateSelection();
    document.getElementById("detail").hidden = true;
    document.getElementById("home").hidden = false;
    renderHome();
  }
  function renderHome() {
    if (!currentData || panelDatum) return;
    const groups = openWork(currentData.entities, shownProject);
    document.getElementById("home").innerHTML = `<h2>Open work</h2>` + (groups.length ? groups.map((g2) => `<h4>${escapeHtml(g2.project)}</h4>` + g2.entities.map((e) => `<div class="work"><a href="${escapeHtml(routeTo(e.project, e.name))}">${escapeHtml(e.name)}</a><span class="sub">${escapeHtml(e.status)} · updated ${escapeHtml((e.updated_at || "").slice(0, 10))}</span></div>`).join("")).join("") : `<p class="work">Nothing in progress or blocked.</p>`);
  }
  var SLOW_DRAW_MS = 20;
  var SLOW_DRAW_SKIP = 2;
  var lastDrawAt = 0;
  var drawGap = 0;
  var drewLastTick = false;
  function ticked() {
    const now = performance.now(), useCanvas = nodes.length > LARGE_GRAPH_NODES;
    if (drewLastTick) drawGap = now - lastDrawAt > SLOW_DRAW_MS ? SLOW_DRAW_SKIP * (now - lastDrawAt) : 0;
    drewLastTick = false;
    setCanvasMode(useCanvas);
    if (!useCanvas) syncSvg();
    else if (now - lastDrawAt >= drawGap) {
      drawCanvas();
      lastDrawAt = now;
      drewLastTick = true;
    }
  }
  function viewOutcode() {
    const w = width(), h = height(), t = viewTransform, pad = 40 + 2 * 25;
    const x0 = -t.x / t.k - pad, y0 = -t.y / t.k - pad, x1 = (w - t.x) / t.k + pad, y1 = (h - t.y) / t.k + pad;
    return (x, y) => (x < x0 ? 1 : x > x1 ? 2 : 0) | (y < y0 ? 4 : y > y1 ? 8 : 0);
  }
  function labelledNodes(outcode) {
    const t = Math.max(0, Math.log(viewTransform.k / ZOOM_MIN)) / Math.log(ZOOM_MAX / ZOOM_MIN);
    const limit = Math.round(NODE_LABELS_MIN * Math.pow(NODE_LABELS_MAX / NODE_LABELS_MIN, t));
    const k = viewTransform.k, scale = Math.max(k, 1), cellW = LABEL_CELL_WIDTHS * 10 * scale / k, cellH = LABEL_CELL_HEIGHTS * 10 * scale / k;
    const u = 10 / Math.min(k, 1), placed = /* @__PURE__ */ new Map(), bucket = (x, y) => Math.floor(x / cellW) * 65536 + Math.floor(y / cellH);
    const labelWidth = (d) => nodeRadius(d) + 3 + Math.min(d.name.length, 40) * LABEL_CHAR_EM * u;
    const fits = (d) => {
      for (let dx = -2; dx <= 2; dx++) for (let dy = -1; dy <= 1; dy++) {
        if ((placed.get(bucket(d.x + dx * cellW, d.y + dy * cellH)) || []).some((e) => Math.abs(e.y - d.y) < cellH && e.x < d.x + labelWidth(d) && d.x < e.x + labelWidth(e))) return false;
      }
      return true;
    };
    const pick = (candidates, max) => {
      const out = [];
      [true, false].forEach((wasHeld) => candidates.forEach((d) => {
        if (heldLabels.has(d.id) !== wasHeld || out.length >= max || !fits(d)) return;
        const key = bucket(d.x, d.y);
        placed.set(key, (placed.get(key) || []).concat(d));
        out.push(d);
      }));
      return out;
    };
    const inView = labelOrder.filter((d) => !outcode(d.x, d.y)), isProject = (d) => d.entity_type === "project";
    const projects = pick(inView.filter(isProject), PROJECT_LABELS_MAX), others = inView.filter((d) => !isProject(d));
    const extra = k > 1 ? Math.ceil(Math.min(1, (k - 1) / (LABEL_ALL_ZOOM - 1)) * Math.max(0, others.length - limit)) : 0;
    const all = pick(others, Math.min(limit + extra, NODE_LABELS_HARD_MAX)).concat(projects);
    heldLabels = new Set(all.map((d) => d.id));
    return all;
  }
  function updateSvgLabels() {
    svg.classed("labels-off", linkLabelsHidden()).classed("gradual-labels", largeGraph()).style("--label-px", largeGraph() ? `${10 / Math.min(viewTransform.k, 1)}px` : null);
    if (!nodeSel || canvasMode) return;
    const outcode = viewOutcode();
    const next = new Set(largeGraph() ? labelledNodes(outcode).map((d) => d.id) : []);
    const changed = new Set([...labelledIds].filter((id) => !next.has(id)).concat([...next].filter((id) => !labelledIds.has(id))));
    labelledIds = next;
    if (changed.size) nodeSel.filter((d) => changed.has(d.id)).classed("labelled", (d) => next.has(d.id));
  }
  function setCanvasMode(on) {
    if (on === canvasMode) return;
    canvasMode = on;
    canvas.hidden = !on;
    svg.classed("canvas-mode", on);
  }
  svg.on("click.canvas", (e) => {
    const d = canvasMode && nodeUnder(e);
    if (d) selectNode(d);
  });
  var CANVAS_FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif";
  function drawNodeRing(d, r, colour, lineWidth, dash) {
    ctx.beginPath();
    ctx.arc(d.x, d.y, r, 0, 2 * Math.PI);
    ctx.strokeStyle = colour;
    ctx.lineWidth = lineWidth;
    ctx.setLineDash(dash);
    ctx.stroke();
  }
  function drawCanvas() {
    const w = width(), h = height(), dpr = window.devicePixelRatio || 1, t = viewTransform;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    ctx.translate(t.x, t.y);
    ctx.scale(t.k, t.k);
    const outcode = viewOutcode();
    ctx.globalAlpha = LINK_OPACITY;
    ctx.strokeStyle = LINK_COLOUR;
    ctx.lineWidth = linkPx();
    ctx.setLineDash([]);
    ctx.beginPath();
    links.forEach((l) => {
      if (outcode(l.source.x, l.source.y) & outcode(l.target.x, l.target.y)) return;
      ctx.moveTo(l.source.x, l.source.y);
      ctx.lineTo(l.target.x, l.target.y);
    });
    ctx.stroke();
    ctx.globalAlpha = 1;
    if (selectedNode) {
      ctx.strokeStyle = LINK_HIGHLIGHT;
      ctx.lineWidth = 2 * linkPx();
      ctx.beginPath();
      links.filter(touchesSelection).forEach((l) => {
        ctx.moveTo(l.source.x, l.source.y);
        ctx.lineTo(l.target.x, l.target.y);
      });
      ctx.stroke();
    }
    ctx.textBaseline = "alphabetic";
    if (!linkLabelsHidden()) {
      ctx.font = `9px ${CANVAS_FONT}`;
      ctx.fillStyle = MUTED_COLOUR;
      links.forEach((l) => {
        if (outcode(l.source.x, l.source.y) & outcode(l.target.x, l.target.y)) return;
        ctx.fillText(l.type, (l.source.x + l.target.x) / 2, (l.source.y + l.target.y) / 2);
      });
    }
    const visible = nodes.filter((d) => !outcode(d.x, d.y));
    visible.forEach((d) => {
      const r = nodeRadius(d);
      ctx.globalAlpha = searchRankByName.size && !searchRankByName.has(d.id) ? SEARCH_DIM : 1;
      ctx.beginPath();
      ctx.arc(d.x, d.y, r, 0, 2 * Math.PI);
      ctx.fillStyle = TYPE_COLOURS[d.entity_type] || fallbackColour;
      ctx.fill();
      const demoted = (d.vote_score || 0) < 0;
      if (d.id === selectedNode) drawNodeRing(d, r, "#f0f6fc", 3, []);
      else if (demoted) drawNodeRing(d, r, "#d29922", 1.5, [2, 2]);
      else if (orphans.has(d.id)) drawNodeRing(d, r, "#f85149", 1.5, [4, 2]);
      else drawNodeRing(d, r, d.status ? statusColours[d.status] || "#30363d" : "#30363d", 1.5, []);
      if (demoted) drawNodeRing(d, r + 3, "#d29922", 1.5, [2, 2]);
      if (searchRankByName.has(d.id)) drawNodeRing(d, r + 6, "#58a6ff", 3, []);
    });
    ctx.globalAlpha = 1;
    labelledNodes(outcode).forEach((d) => {
      const project = d.entity_type === "project";
      ctx.font = `${project ? "600 " : ""}${10 / Math.min(t.k, 1)}px ${CANVAS_FONT}`;
      ctx.fillStyle = project ? "#c9d1d9" : "#8b949e";
      ctx.fillText(d.name.length > 40 ? d.name.slice(0, 37) + "..." : d.name, d.x + 3 + nodeRadius(d), d.y + 4);
    });
    drawCanvasPulses();
    ctx.font = `bold 9px ${CANVAS_FONT}`;
    ctx.fillStyle = "#58a6ff";
    visible.forEach((d) => {
      if (searchRankByName.has(d.id)) ctx.fillText(searchRankByName.get(d.id), d.x - (nodeRadius(d) + 14), d.y - (nodeRadius(d) + 6));
    });
  }
  function syncSvg() {
    linkSel.attr("x1", (d) => d.source.x).attr("y1", (d) => d.source.y).attr("x2", (d) => d.target.x).attr("y2", (d) => d.target.y);
    labelSel.attr("x", (d) => (d.source.x + d.target.x) / 2).attr("y", (d) => (d.source.y + d.target.y) / 2);
    nodeSel.attr("transform", (d) => `translate(${d.x},${d.y})`);
  }
  function settled() {
    updateZoomExtent();
    if (refitView) {
      refitView = false;
      fitView(nodes, FIT_MS);
    } else if (focusIds) {
      fitView(nodes.filter((n) => focusIds.has(n.id)), FIT_MS);
      focusIds = null;
    }
    if (largeGraph()) drawCanvas();
    else {
      syncSvg();
      updateSvgLabels();
    }
  }
  var layoutFrameId = 0;
  var layoutStart = 0;
  function endLayout() {
    svg.classed("laying-out", false).attr("aria-busy", null);
  }
  function layoutOffscreen() {
    if (!simulation) return;
    const done = settleLayout(simulation, LAYOUT_FRAME_MS);
    if (!done && performance.now() - layoutStart < LAYOUT_HIDDEN_MS) {
      layoutFrameId = requestAnimationFrame(layoutOffscreen);
      return;
    }
    endLayout();
    setCanvasMode(largeGraph());
    fitView(nodes, 0);
    if (done) {
      refitView = false;
      settled();
      return;
    }
    if (!largeGraph()) syncSvg();
    simulation.restart();
  }
  var tickLoop = false;
  var tickFrameId = 0;
  var tickCost = 0;
  var tickAt = 0;
  function stopTickLoop() {
    cancelAnimationFrame(tickFrameId);
    cancelAnimationFrame(layoutFrameId);
    endLayout();
    tickLoop = false;
  }
  function tickFrame() {
    if (!simulation) return;
    const start = performance.now();
    if (start - tickAt >= tickCost / DRAG_TICK_SHARE) {
      simulation.tick();
      tickAt = start;
      tickCost = performance.now() - start;
    }
    if (simulation.alpha() < simulation.alphaMin()) {
      tickLoop = false;
      settled();
      return;
    }
    drawCanvas();
    tickFrameId = requestAnimationFrame(tickFrame);
  }
  var dragHeated = false;
  function heatDrag() {
    dragHeated = true;
    simulation.alphaTarget(0.3);
    if (!largeGraph()) simulation.restart();
    else if (!tickLoop) {
      simulation.stop();
      tickLoop = true;
      tickFrameId = requestAnimationFrame(tickFrame);
    }
  }
  function dragStart(e) {
    refitView = false;
    svg.interrupt();
    dragHeated = false;
    e.subject.fx = e.subject.x;
    e.subject.fy = e.subject.y;
  }
  function dragged(e) {
    if (!dragHeated) heatDrag();
    e.subject.fx = e.subject.x = e.x;
    e.subject.fy = e.subject.y = e.y;
  }
  function dragEnd(e) {
    if (!e.active && simulation && dragHeated) {
      simulation.alphaTarget(0);
      if (!tickLoop) simulation.restart();
    }
    e.subject.fx = null;
    e.subject.fy = null;
  }
  svg.call(d3.drag().container(g.node()).subject((e) => nodeAt(e.x, e.y)).on("start", dragStart).on("drag", dragged).on("end", dragEnd));
  function renderVotes(score) {
    const v = score || 0;
    const colour = v > 0 ? "#3fb950" : v < 0 ? "#f85149" : "#8b949e";
    document.getElementById("p-votes").innerHTML = `Votes: <span style="color:${colour}">${v > 0 ? "+" : ""}${v}</span>`;
  }
  function showPanel(d) {
    panelDatum = d;
    mergeSource = null;
    document.getElementById("p-name").textContent = d.name;
    document.getElementById("p-type").textContent = d.entity_type;
    const sb = document.getElementById("p-status");
    sb.innerHTML = d.status ? `<span class="status-badge" style="border:1px solid ${statusColours[d.status] || "#30363d"}">${escapeHtml(d.status)}</span>` : "";
    document.getElementById("p-created").textContent = d.created_at ? `Created: ${(/* @__PURE__ */ new Date(d.created_at + "Z")).toLocaleString()}` + (d.updated_at && d.updated_at !== d.created_at ? ` | Updated: ${(/* @__PURE__ */ new Date(d.updated_at + "Z")).toLocaleString()}` : "") : "";
    renderVotes(d.vote_score);
    const entityLink = (project, name) => `<a href="${escapeHtml(routeTo(project, name))}">${escapeHtml(name || project)}</a>`;
    document.getElementById("p-project").innerHTML = `in ${entityLink(d.project, "")}`;
    const relations = currentData ? neighbourhood(currentData.relations, d.project, d.name) : [];
    document.getElementById("p-relations").innerHTML = relations.map((g2) => `<h4>${escapeHtml(g2.type)} (${g2.direction === "out" ? "to" : "from"})</h4>` + g2.names.map((n) => entityLink(n.project, n.name)).join("")).join("");
    const paths = pathsByProject[d.project] || [], pathBox = document.getElementById("p-paths");
    pathBox.hidden = !paths.length;
    pathBox.innerHTML = `<summary>On disk (${paths.length})</summary>` + paths.map((p) => `<div class="path">${escapeHtml(p)}</div>`).join("");
    renderObservations(d);
    loadObservations(d);
    document.getElementById("home").hidden = true;
    document.getElementById("detail").hidden = false;
    document.body.classList.add("detail-open");
    drawEgo(d);
  }
  async function loadObservations(d) {
    const version = touchObservations(d);
    try {
      const { observations } = await getJson(`/api/entity?project=${encodeURIComponent(d.project)}&name=${encodeURIComponent(d.name)}`);
      if (d.obsVersion !== version) return;
      d.observations = observations;
      if (panelDatum === d) renderObservations(d);
    } catch (e) {
    }
  }
  function renderObservations(d) {
    const container = document.getElementById("p-obs");
    container.innerHTML = "";
    const obs = d.observations || [];
    obs.forEach((o) => {
      const score = o.vote_score || 0;
      const colour = score > 0 ? "#3fb950" : score < 0 ? "#f85149" : "#8b949e";
      const row = document.createElement("div");
      row.className = "obs" + (o.content_hash === mergeSource ? " armed" : "");
      const text = document.createElement("span");
      text.className = "obs-text";
      text.textContent = o.content;
      const hash = document.createElement("span");
      hash.className = "obs-hash";
      hash.textContent = o.content_hash;
      const from = document.createElement("span");
      from.className = "obs-from " + o.provenance;
      from.textContent = o.provenance;
      const date = document.createElement("span");
      date.className = "obs-date";
      date.textContent = o.created_at ? (/* @__PURE__ */ new Date(o.created_at + "Z")).toLocaleString() : "";
      const controls = document.createElement("span");
      controls.className = "obs-vote";
      const scoreEl = document.createElement("span");
      scoreEl.className = "obs-score";
      scoreEl.style.color = colour;
      scoreEl.textContent = score > 0 ? `+${score}` : `${score}`;
      const up = document.createElement("button");
      up.className = "obs-btn";
      up.textContent = `+${voteSize()}`;
      const down = document.createElement("button");
      down.className = "obs-btn";
      down.textContent = `-${voteSize()}`;
      up.onclick = () => castObservationVote(o.content_hash, voteSize(), [up, down]);
      down.onclick = () => castObservationVote(o.content_hash, -voteSize(), [up, down]);
      const merge = document.createElement("button");
      merge.className = "obs-btn obs-merge-btn";
      if (o.content_hash === mergeSource) {
        merge.classList.add("armed");
        merge.textContent = "cancel";
        merge.onclick = () => {
          mergeSource = null;
          renderObservations(panelDatum);
        };
      } else if (mergeSource) {
        merge.textContent = "merge into";
        merge.onclick = () => castObservationMerge(o.content_hash, [up, down, merge]);
      } else {
        merge.textContent = "merge";
        merge.onclick = () => {
          mergeSource = o.content_hash;
          renderObservations(panelDatum);
        };
      }
      controls.append(scoreEl, up, down, merge);
      const meta = document.createElement("span");
      meta.className = "obs-meta";
      meta.append(hash, ...o.provenance ? [from] : [], date, controls);
      row.append(meta, text);
      container.append(row);
    });
  }
  function updateSelection() {
    if (nodeSel) nodeSel.attr("class", nodeClass);
    if (linkSel) linkSel.classed("hl", touchesSelection);
    if (canvasMode) drawCanvas();
  }
  var shownProject = "";
  function setProject(project) {
    document.getElementById("project").value = project;
    if (project === shownProject) return;
    shownProject = project;
    refitView = true;
    stopTickLoop();
    canvasPulses = [];
    if (simulation) {
      simulation.stop();
      simulation = null;
    }
    setCanvasMode(false);
    updateControlsPath();
    if (currentData) showGraph();
    renderHome();
    runSearch();
  }
  document.getElementById("project").onchange = () => {
    const project = selectedProject();
    document.getElementById("project").value = project;
    location.hash = routeTo(project);
  };
  document.getElementById("refresh").onclick = fetchGraph;
  function eventMatchesNode(d, ev, name) {
    if (d.name !== name) return false;
    if (ev.project && d.project) return d.project === ev.project;
    return true;
  }
  var PULSE_MS = 1500;
  var RIPPLE_GROW_PX = 55;
  var canvasPulses = [];
  var pulseFrameId = 0;
  function pulseFrame() {
    const now = performance.now();
    canvasPulses = canvasPulses.filter((p) => now - p.start < PULSE_MS);
    drawCanvas();
    pulseFrameId = canvasPulses.length && canvasMode ? requestAnimationFrame(pulseFrame) : 0;
  }
  function drawCanvasPulses() {
    const now = performance.now();
    canvasPulses.forEach((p) => {
      const fade = d3.easeCubicOut(Math.min(1, (now - p.start) / PULSE_MS));
      ctx.globalAlpha = 0.7 * (1 - fade);
      ctx.lineWidth = 2 - 1.5 * fade;
      drawNodeRing(p.d, nodeRadius(p.d) + RIPPLE_GROW_PX * fade, p.colour, ctx.lineWidth, []);
    });
    ctx.globalAlpha = 1;
  }
  function pulseNode(name, ev) {
    const colour = KIND_COLOURS[ev.kind] || fallbackColour;
    if (!nodeSel) return;
    if (canvasMode) {
      nodes.filter((d) => eventMatchesNode(d, ev, name)).forEach((d) => canvasPulses.push({ d, colour, start: performance.now() }));
      if (!pulseFrameId) pulseFrameId = requestAnimationFrame(pulseFrame);
      return;
    }
    nodeSel.filter((d) => eventMatchesNode(d, ev, name)).each(function(d) {
      const grp = d3.select(this);
      grp.style("--glow", colour).classed("activity", false);
      this.getBoundingClientRect();
      grp.classed("activity", true);
      setTimeout(() => grp.classed("activity", false), 1500);
      grp.append("circle").attr("class", "ripple").attr("r", nodeRadius(d)).attr("stroke", colour).attr("stroke-width", 2).attr("stroke-opacity", 0.7).transition().duration(1500).ease(d3.easeCubicOut).attr("r", nodeRadius(d) + 55).attr("stroke-opacity", 0).attr("stroke-width", 0.5).remove();
    });
  }
  function focusOn(events) {
    if (!document.getElementById("follow").checked) return;
    if (Date.now() - lastUserInteract < FOLLOW_COOLDOWN) return;
    const hits = nodes.filter((d) => Number.isFinite(d.x) && Number.isFinite(d.y) && events.some((ev) => ev.entities.some((name) => eventMatchesNode(d, ev, name))));
    if (hits.length) fitView(hits, FIT_MS);
  }
  function fitView(ds, duration) {
    if (!ds.length) return;
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    ds.forEach((d) => {
      const r = nodeRadius(d) + 30;
      minX = Math.min(minX, d.x - r);
      maxX = Math.max(maxX, d.x + r);
      minY = Math.min(minY, d.y - r);
      maxY = Math.max(maxY, d.y + r);
    });
    const cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;
    const fit = Math.min(width() / Math.max(maxX - minX, 1), height() / Math.max(maxY - minY, 1));
    const k = Math.max(zoomMin, Math.min(FOLLOW_SCALE, fit));
    const t = d3.zoomIdentity.translate(width() / 2, height() / 2).scale(k).translate(-cx, -cy);
    if (duration) svg.transition().duration(duration).ease(d3.easeCubicOut).call(zoom.transform, t);
    else svg.call(zoom.transform, t);
  }
  initActivity({ onWrite: fetchGraph, onEntity: pulseNode, onEvents: focusOn });
  var searchHits = [];
  var searchRankByName = /* @__PURE__ */ new Map();
  function clearSearchRings() {
    if (nodeSel) nodeSel.classed("search-hit", false);
    nodeLayer.selectAll(".search-ring, .search-badge").remove();
    if (canvasMode) drawCanvas();
  }
  function applySearchRings() {
    clearSearchRings();
    svg.classed("searching", searchRankByName.size > 0);
    if (!nodeSel || !searchRankByName.size) return;
    nodeSel.filter((d) => searchRankByName.has(d.id)).each(function(d) {
      const grp = d3.select(this), r = nodeRadius(d);
      grp.classed("search-hit", true);
      grp.append("circle").attr("class", "search-ring").attr("r", r + 6).attr("stroke-width", 3);
      grp.append("text").attr("class", "search-badge").attr("dx", -(r + 14)).attr("dy", -(r + 6)).text(searchRankByName.get(d.id));
    });
  }
  function applyDemotedRings() {
    if (!nodeSel) return;
    nodeSel.classed("demoted", false);
    nodeLayer.selectAll(".demoted-ring").remove();
    nodeSel.filter((d) => (d.vote_score || 0) < 0).each(function(d) {
      const grp = d3.select(this), r = nodeRadius(d);
      grp.classed("demoted", true);
      grp.append("circle").attr("class", "demoted-ring").attr("r", r + 3).attr("stroke-width", 1.5);
    });
  }
  var STATUSES = CONFIG.statuses;
  var LIST_PAGE = 100;
  var SEARCH_DEBOUNCE_MS = 200;
  var listLimit = LIST_PAGE;
  var listRows = [];
  var searchSeq = 0;
  var searchTimer = 0;
  var searchText = () => document.getElementById("search").value.trim();
  var chipValues = (id) => new Set([...document.querySelectorAll(`#${id} .chip[aria-pressed="true"]`)].map((c) => c.dataset.value));
  function buildChips(id, entries, isPressed = /* @__PURE__ */ ((pressed) => (v) => pressed.has(v))(chipValues(id))) {
    document.getElementById(id).replaceChildren(...entries.map(([value, count]) => {
      const chip = Object.assign(document.createElement("button"), { className: "chip", innerHTML: `${escapeHtml(value)} <span class="n">${count}</span>` });
      chip.dataset.value = value;
      chip.setAttribute("aria-pressed", String(isPressed(value)));
      return chip;
    }));
  }
  function renderFacets(source, searching) {
    const inProject = shownProject ? source.filter((e) => e.project === shownProject) : source;
    buildChips("project-chips", facetCounts(source, (e) => [e.project]), (value) => value === shownProject);
    buildChips("type-chips", facetCounts(inProject, (e) => [e.entity_type]));
    const statusCounts = new Map(facetCounts(inProject, (e) => [e.status]));
    buildChips("status-chips", STATUSES.map((status) => [status, statusCounts.get(status) || 0]));
    document.getElementById("provenance-facet").hidden = !searching;
    if (searching) buildChips("provenance-chips", facetCounts(inProject, hitProvenances));
    document.getElementById("clear-facets").hidden = !shownProject && !document.querySelector('#facets .chip[aria-pressed="true"]');
  }
  for (const id of ["type-chips", "status-chips", "provenance-chips"]) document.getElementById(id).onclick = (e) => {
    const chip = e.target.closest(".chip");
    if (!chip) return;
    chip.setAttribute("aria-pressed", String(chip.getAttribute("aria-pressed") !== "true"));
    listLimit = LIST_PAGE;
    renderList();
    document.getElementById(id).querySelector(`.chip[data-value="${CSS.escape(chip.dataset.value)}"]`)?.focus();
  };
  document.querySelector(".skip").onclick = (e) => {
    e.preventDefault();
    document.getElementById("search").focus();
  };
  document.getElementById("project-chips").onclick = (e) => {
    const chip = e.target.closest(".chip");
    if (chip) location.hash = routeTo(chip.dataset.value === shownProject ? "" : chip.dataset.value);
  };
  document.getElementById("clear-facets").onclick = () => {
    document.querySelectorAll('#facets .chip[aria-pressed="true"]').forEach((c) => c.setAttribute("aria-pressed", "false"));
    listLimit = LIST_PAGE;
    if (shownProject) location.hash = routeTo("");
    else renderList();
  };
  function renderList() {
    const searching = !!searchText();
    const source = searching ? searchHits : currentData ? currentData.entities.slice().sort((a, b) => (b.updated_at || "").localeCompare(a.updated_at || "")) : [];
    renderFacets(source, searching);
    listRows = filterByProvenance(
      filterEntities(source, { project: shownProject, types: chipValues("type-chips"), statuses: chipValues("status-chips") }),
      searching ? chipValues("provenance-chips") : /* @__PURE__ */ new Set()
    );
    const empty = document.getElementById("list-empty");
    empty.hidden = listRows.length > 0;
    empty.textContent = !currentData && !searching ? "Loading memory..." : searching ? `Nothing matches “${searchText()}”${source.length ? " with these filters" : ""}. Try fewer words, or turn off match all terms.` : "No entities match these filters.";
    document.getElementById("list-summary").textContent = searching ? `${listRows.length} shown, filtered from top ${searchHits.length} matches` : `${listRows.length} entities, newest first`;
    const route = parseRoute(location.hash);
    const shown = listRows.slice(0, listLimit), selected = shown.findIndex((h) => h.project === route.project && h.name === route.name);
    document.getElementById("entity-list").innerHTML = shown.map((h, i) => {
      const snip = searching && h.observations && h.observations[0] ? `<span class="snip">${escapeHtml(h.observations[0].content)}</span>` : "";
      const sub = [h.entity_type, h.project, h.status].filter(Boolean).join(" · ");
      return `<li role="option" tabindex="${i === Math.max(selected, 0) ? 0 : -1}" aria-selected="${i === selected}" data-project="${escapeHtml(h.project)}" data-name="${escapeHtml(h.name)}">` + (h.rank ? `<span class="rank">${h.rank}</span>` : "") + `<span class="nm">${escapeHtml(h.name)}</span><span class="sub">${escapeHtml(sub)}</span>${snip}</li>`;
    }).join("");
    const more = document.getElementById("show-more");
    more.hidden = listRows.length <= listLimit;
    more.textContent = `Show more (${listRows.length - listLimit} left)`;
  }
  document.getElementById("show-more").onclick = () => {
    listLimit += LIST_PAGE;
    renderList();
  };
  function renderResults(hits) {
    searchHits = hits;
    searchRankByName = new Map(hits.map((h) => [nodeKey(h.project, h.name), h.rank]));
    applySearchRings();
    if (canvasMode) drawCanvas();
    listLimit = LIST_PAGE;
    renderList();
  }
  async function runSearch() {
    const q = searchText(), seq = ++searchSeq;
    if (!q) {
      renderResults([]);
      return;
    }
    const params = new URLSearchParams({ q });
    if (shownProject) params.set("project", shownProject);
    if (document.getElementById("search-all").checked) params.set("match_all", "true");
    try {
      const { entities } = await getJson("/api/search?" + params);
      if (seq === searchSeq) renderResults(entities);
    } catch (e) {
    }
  }
  document.getElementById("search").oninput = () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(runSearch, SEARCH_DEBOUNCE_MS);
  };
  document.getElementById("search-all").onchange = runSearch;
  document.getElementById("entity-list").onclick = (e) => {
    const row = e.target.closest("li");
    if (row) location.hash = routeTo(row.dataset.project, row.dataset.name);
  };
  var findEntity = (project, name) => mapView && nodes.find((n) => n.id === nodeKey(project, name)) || currentData && currentData.entities.find((e) => e.project === project && e.name === name);
  function applyRoute() {
    const { project, name, map } = parseRoute(location.hash);
    setView(!!map);
    if (!name) {
      setProject(knownProjects.has(project) ? project : "");
      closePanel();
    } else {
      if (shownProject && shownProject !== project) setProject(project);
      const entity = findEntity(project, name);
      if (entity) openEntity(entity);
    }
    renderList();
  }
  window.addEventListener("hashchange", applyRoute);
  var drawer = document.getElementById("drawer");
  var drawerToggle = document.getElementById("drawer-toggle");
  var drawerOpen = () => drawerToggle.getAttribute("aria-expanded") === "true";
  function setDrawer(open) {
    drawer.hidden = !open;
    drawerToggle.setAttribute("aria-expanded", String(open));
    (open ? document.getElementById("drawer-close") : drawerToggle).focus();
  }
  drawerToggle.onclick = () => setDrawer(!drawerOpen());
  document.getElementById("drawer-close").onclick = () => setDrawer(false);
  var listItems = () => [...document.querySelectorAll("#entity-list li")];
  document.addEventListener("keydown", (e) => {
    const target = e.target;
    const typing = target.matches("input, textarea, select");
    if (e.key === "/" && !typing) {
      e.preventDefault();
      if (mapView) {
        location.hash = formatRoute({ project: shownProject, name: "", map: false });
        applyRoute();
      }
      document.getElementById("search").focus();
      return;
    }
    if (!typing && !e.ctrlKey && !e.metaKey && !e.altKey) {
      if (e.key === "a") {
        e.preventDefault();
        setDrawer(!drawerOpen());
        return;
      }
      if (e.key === "m") {
        e.preventDefault();
        location.hash = formatRoute({ project: panelDatum ? panelDatum.project : shownProject, name: panelDatum ? panelDatum.name : "", map: !mapView });
        return;
      }
    }
    if (e.key === "Escape") {
      if (drawerOpen()) setDrawer(false);
      else if (panelDatum) location.hash = routeTo(shownProject);
      else if (typing) target.blur();
      return;
    }
    const inList = target.closest("#entity-list") || target.id === "search";
    if (!inList) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const items = listItems(), next = moveSelection(items.indexOf(target), e.key === "ArrowDown" ? 1 : -1, items.length);
      if (next >= 0) {
        items.forEach((item, i) => item.tabIndex = i === next ? 0 : -1);
        items[next].focus();
      }
    } else if (e.key === "Enter" && target.matches("#entity-list li")) {
      location.hash = routeTo(target.dataset.project, target.dataset.name);
    }
  });
  initDream({
    onPassChanged: fetchGraph,
    onSelect: (project, name) => {
      location.hash = routeTo(project, name);
    }
  });
  collapsibleCard("usage-trend", fetchUsageTrend);
  collapsibleCard("eval", fetchEval);
  collapsibleCard("dream", fetchDream);
  loadProjects().catch((e) => {
    document.getElementById("status").textContent = "error: " + e.message;
  });
})();
