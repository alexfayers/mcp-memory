import { drag } from "d3-drag";
import { easeCubicOut } from "d3-ease";
import { forceCenter, forceLink, forceManyBody, forceSimulation, forceX, forceY } from "d3-force";
import { quadtree } from "d3-quadtree";
import { pointer, select } from "d3-selection";
import "d3-transition";
import { zoom as zoomBehavior, zoomIdentity, zoomTransform } from "d3-zoom";
import { collapsibleCard } from "./card";
import { fallbackColour, KIND_COLOURS, MUTED_COLOUR, statusColours, TYPE_COLOURS } from "./colours";
import { initActivity } from "./activity";
import { fetchDream, initDream } from "./dream";
import { fetchEval } from "./eval";
import { getJson, postJson } from "./http";
import { renderEgo } from "./ego";
import { escapeHtml, facetCounts, filterByProvenance, filterEntities, formatRoute, type Hit, eventMatchesNode, hitProvenances, moveSelection, neighbourhood, openWork, parseRoute, settleLayout, targetProject } from "./lib";
import { fetchUsageTrend } from "./usage-trend";

const CONFIG = JSON.parse(document.getElementById("vis-config").textContent);
const MAX_VOTE_MAGNITUDE = CONFIG.maxVoteMagnitude;

const svg = select<SVGSVGElement, unknown>("#map");
const width = () => svg.node().clientWidth || window.innerWidth;
const height = () => svg.node().clientHeight || window.innerHeight;
const g = svg.append("g");
const linkLayer = g.append("g");
const labelLayer = g.append("g");
const nodeLayer = g.append("g");

let focusIds = null, lastUserInteract = 0, refitView = true;
const FOLLOW_SCALE = 1.5, FOLLOW_COOLDOWN = 2500, FIT_MS = 600, LAYOUT_FRAME_MS = 12, LAYOUT_HIDDEN_MS = 1500, ZOOM_MIN = 0.2, ZOOM_MAX = 4, ZOOM_FIT_MARGIN = 0.9, ZOOM_FLOOR = 0.01;
const LARGE_GRAPH_NODES = 500, LINK_LABEL_MIN_ZOOM = FOLLOW_SCALE, NODE_LABELS_MIN = 12, NODE_LABELS_MAX = 300, NODE_LABELS_HARD_MAX = 1000, PROJECT_LABELS_MAX = 60, LABEL_ALL_ZOOM = 2.5, LABEL_CELL_WIDTHS = 16, LABEL_CELL_HEIGHTS = 1.4, LABEL_CHAR_EM = 0.56;
const SEARCH_DIM = 0.25, LINK_COLOUR = "#6e7681", LINK_HIGHLIGHT = "#58a6ff", LINK_OPACITY = 0.55, LINK_SCREEN_PX = 1.25;
const touchesSelection = l => l.source.id === selectedNode || l.target.id === selectedNode;
const DRAG_TICK_SHARE = 0.6, HIT_SLACK_PX = 4, NODE_RADIUS_MAX = 30;
const canvas = document.getElementById("graph-canvas") as HTMLCanvasElement, ctx = canvas.getContext("2d");
let canvasMode = false, zoomMin = ZOOM_MIN, viewTransform = zoomIdentity;
const linkPx = () => LINK_SCREEN_PX / viewTransform.k;
const updateLinkPx = () => svg.style("--link-px", `${linkPx()}px`);
const largeGraph = () => nodes.length > LARGE_GRAPH_NODES;
const linkLabelsHidden = () => largeGraph() && viewTransform.k < LINK_LABEL_MIN_ZOOM;
let labelOrder = [], labelledIds = new Set(), heldLabels = new Set();
const nodeClass = d => "node" + (orphans.has(d.id) ? " orphan" : "") + (d.id === selectedNode ? " selected" : "") + (d.entity_type === "project" ? " project-node" : "") + (labelledIds.has(d.id) ? " labelled" : "");
const nodeAt = (x, y) => {
  if (!simulation) return null;
  const slack = HIT_SLACK_PX / viewTransform.k, d = simulation.find(x, y, NODE_RADIUS_MAX + slack);
  return d && Math.hypot(d.x - x, d.y - y) <= nodeRadius(d) + slack ? d : null;
};
const nodeUnder = e => nodeAt(...(pointer(e.changedTouches ? e.changedTouches[0] : e, g.node()) as [number, number]));
const onNodeGestureStart = e => (e.type === "mousedown" || e.type === "touchstart") && nodeUnder(e);
const zoom = zoomBehavior<SVGSVGElement, unknown>().scaleExtent([zoomMin, ZOOM_MAX]).filter(e => !e.button && (!e.ctrlKey || e.type === "wheel") && !onNodeGestureStart(e)).on("zoom", e => {
  viewTransform = e.transform;
  g.attr("transform", e.transform);
  updateLinkPx();
  if (canvasMode) drawCanvas(); else updateSvgLabels();
  if (e.sourceEvent) { lastUserInteract = Date.now(); refitView = false; }
});
svg.call(zoom);
updateLinkPx();

function updateZoomExtent() {
  const placed = nodes.filter(d => Number.isFinite(d.x) && Number.isFinite(d.y));
  if (!placed.length) return;
  if (simulation && simulation.alpha() > simulation.alphaMin()) zoomMin = ZOOM_FLOOR;
  else {
    const xs = placed.map(d => d.x), ys = placed.map(d => d.y), pad = 2 * (Math.max(...placed.map(nodeRadius)) + 40);
    const fit = Math.min(width() / (Math.max(...xs) - Math.min(...xs) + pad), height() / (Math.max(...ys) - Math.min(...ys) + pad));
    zoomMin = Math.max(ZOOM_FLOOR, Math.min(ZOOM_MIN, fit * ZOOM_FIT_MARGIN));
  }
  zoom.scaleExtent([zoomMin, ZOOM_MAX]);
  if (zoomTransform(svg.node()).k < zoomMin) svg.call(zoom.scaleTo, zoomMin);
}

const LINK_DISTANCE = 80, LINK_STRENGTH = 1, GRAVITY = 0.005;
const COMPONENT_GAP = 40;
let simulation = null, linkSel: any, nodeSel: any, labelSel: any, currentData = null, selectedNode = null, panelDatum = null, orphans = new Set();
let mergeSource = null;
let nodes = [], links = [], relCount = new Map();
const nodeKey = (project, name) => project + "\u0000" + name;
const connectedIds = relations => new Set(relations.flatMap(r => [nodeKey(r.project, r.source), nodeKey(targetProject(r), r.target)]));

let mapView = false;
const routeTo = (project: string, name = "") => formatRoute({ project, name, map: mapView });
document.getElementById("panel-close").onclick = () => { location.hash = routeTo(shownProject); };

async function castVote(vote) {
  if (!panelDatum) return;
  const { project, name } = panelDatum;
  const up = document.getElementById("vote-up") as HTMLButtonElement, down = document.getElementById("vote-down") as HTMLButtonElement;
  up.disabled = down.disabled = true;
  try {
    const { ok, body: data } = await postJson("/api/vote", { project, name, vote });
    if (!ok) return;
    panelDatum.vote_score = data.vote_score;
    const live = nodes.find(n => n.id === nodeKey(project, name));
    if (live) live.vote_score = data.vote_score;
    renderVotes(data.vote_score);
  } catch { /* transient; leave display unchanged */ }
  finally { up.disabled = down.disabled = false; }
}
const voteSizeSelect = document.getElementById("vote-size") as HTMLSelectElement;
const voteSize = () => Number(voteSizeSelect.value);
for (let size = 1; size <= MAX_VOTE_MAGNITUDE; size++) voteSizeSelect.add(new Option(String(size)));
function labelVoteButtons() {
  document.getElementById("vote-up").textContent = `+${voteSize()}`;
  document.getElementById("vote-down").textContent = `-${voteSize()}`;
}
voteSizeSelect.onchange = () => { labelVoteButtons(); if (panelDatum) renderObservations(panelDatum); };
document.getElementById("vote-up").onclick = () => castVote(voteSize());
document.getElementById("vote-down").onclick = () => castVote(-voteSize());

const touchObservations = d => d.obsVersion = (d.obsVersion || 0) + 1;

async function castObservationVote(hash, vote, btns) {
  if (!panelDatum) return;
  const d = panelDatum, { project, name } = d;
  for (const b of btns) b.disabled = true;
  try {
    const { ok, body: data } = await postJson("/api/vote-observation", { project, name, observationHash: hash, vote });
    if (!ok) return;
    touchObservations(d);
    (d.observations || []).forEach(o => { if (o.content_hash === hash) o.vote_score = data.vote_score; });
    if (panelDatum === d) renderObservations(d);
  } catch { /* transient; leave display unchanged */ }
  finally { for (const b of btns) b.disabled = false; }
}

async function castObservationMerge(targetHash, btns) {
  if (!panelDatum || !mergeSource) return;
  const d = panelDatum, { project, name } = d;
  const sourceHash = mergeSource;
  for (const b of btns) b.disabled = true;
  try {
    const { ok } = await postJson("/api/merge-observation", { project, name, sourceHash, targetHash });
    if (!ok) return;
    touchObservations(d);
    d.observations = (d.observations || []).filter(o => o.content_hash !== sourceHash);
    if (panelDatum === d) { mergeSource = null; renderObservations(d); }
  } catch { /* transient; leave display unchanged */ }
  finally { for (const b of btns) b.disabled = false; }
}

let pathsByProject = {};
async function loadProjectPaths() {
  try { pathsByProject = await getJson("/api/project-paths"); }
  catch { pathsByProject = {}; }
  updateControlsPath();
}

let knownProjects = new Set();
const selectedProject = () => knownProjects.has((document.getElementById("project") as HTMLInputElement).value) ? (document.getElementById("project") as HTMLInputElement).value : "";

function updateControlsPath() {
  const paths = shownProject ? (pathsByProject[shownProject] || []) : [];
  document.getElementById("controls-path").textContent = paths.join("  -  ");
}

async function loadProjects() {
  const projects: string[] = await getJson("/api/projects");
  knownProjects = new Set(projects);
  const list = document.getElementById("project-list");
  list.replaceChildren(...projects.map(p => Object.assign(document.createElement("option"), { value: p })));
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

let graphLoad = null, graphStale = false;
async function fetchGraph() {
  if (graphLoad) { graphStale = true; return graphLoad; }
  graphLoad = loadGraph().finally(() => {
    graphLoad = null;
    if (graphStale) { graphStale = false; fetchGraph(); }
  });
  return graphLoad;
}

async function loadGraph() {
  try {
    const firstLoad = !currentData;
    currentData = await getJson("/api/graph");
    showGraph();
    if (firstLoad) applyRoute(); else { renderList(); renderHome(); }
  } catch (e) { document.getElementById("status").textContent = "error: " + (e as Error).message; }
}

function showGraph() {
  const project = shownProject;
  const data = project
    ? { entities: currentData.entities.filter(e => e.project === project), relations: currentData.relations.filter(r => r.project === project && targetProject(r) === project) }
    : currentData;
  document.getElementById("status").textContent = `${data.entities.length} nodes, ${data.relations.length} edges`;
  const connected = connectedIds(data.relations);
  const orphanCount = data.entities.filter(e => !connected.has(nodeKey(e.project, e.name)) && e.entity_type !== "project").length;
  if (orphanCount) document.getElementById("status").textContent += `, ${orphanCount} orphan${orphanCount > 1 ? "s" : ""}`;
  const demotedCount = data.entities.filter(e => (e.vote_score || 0) < 0).length;
  if (demotedCount) document.getElementById("status").textContent += `, ${demotedCount} demoted`;
  if (mapView) render(data);
}

const nodeRadius = d => 5 + Math.min((relCount.get(d.id) || 0) * 2, NODE_RADIUS_MAX - 5);

// Collision force that also keeps unconnected components COMPONENT_GAP apart (not while dragging): those pairs push the whole component.
function forceCollideApart(componentGap) {
  let nodes: any[], radius: (d: any) => number, radii = new Float64Array(0), push = new Float64Array(0), size = new Float64Array(0);
  const prepare = q => {
    q.r = q.data ? radii[q.data.index] : 0;
    for (let i = 0; i < 4; ++i) if (q[i] && q[i].r > q.r) q.r = q[i].r;
  };
  function force() {
    const gap = simulation.alphaTarget() ? 0 : componentGap;
    radii = Float64Array.from(nodes, radius);
    const tree = quadtree<any>(nodes, d => d.x + d.vx, d => d.y + d.vy).visitAfter(prepare);
    push.fill(0);
    for (const node of nodes) {
      const ri = radii[node.index], xi = node.x + node.vx, yi = node.y + node.vy;
      tree.visit((q: any, x0, y0, x1, y1) => {
        const r = ri + q.r + gap;
        if (!q.data) return x0 > xi + r || x1 < xi - r || y0 > yi + r || y1 < yi - r;
        for (let d = q; d; d = d.next) {
          const other = d.data;
          if (other.index <= node.index) continue;
          const apart = gap > 0 && other.component !== node.component, rj = radii[other.index], reach = ri + rj + (apart ? gap : 0);
          let dx = xi - other.x - other.vx || 1e-6, dy = yi - other.y - other.vy, dist = dx * dx + dy * dy;
          if (dist >= reach * reach) continue;
          dist = Math.sqrt(dist);
          dx *= (reach - dist) / dist; dy *= (reach - dist) / dist;
          if (apart) {
            push[2 * node.component] += dx; push[2 * node.component + 1] += dy;
            push[2 * other.component] -= dx; push[2 * other.component + 1] -= dy;
          } else {
            const weight = rj * rj / (ri * ri + rj * rj);
            node.vx += dx * weight; node.vy += dy * weight; other.vx -= dx * (1 - weight); other.vy -= dy * (1 - weight);
          }
        }
        return true;
      });
    }
    for (const node of nodes) { node.vx += push[2 * node.component] / size[node.component]; node.vy += push[2 * node.component + 1] / size[node.component]; }
  }
  force.initialize = n => { nodes = n; };
  // biome-ignore lint/complexity/noCommaOperator lint/suspicious/noAssignInExpressions: d3 setters assign and return the force
  force.radius = f => (radius = f, force);
  force.components = (ns, ls) => {
    const index = new Map(ns.map((d, i) => [d.id, i])), parent = ns.map((_, i) => i);
    const root = i => { while (parent[i] !== i) i = parent[i] = parent[parent[i]]; return i; };
    ls.forEach(l => { parent[root(index.get(l.source.id ?? l.source))] = root(index.get(l.target.id ?? l.target)); });
    const ids = new Map();
    ns.forEach((d, i) => { const r = root(i); if (!ids.has(r)) ids.set(r, ids.size); d.component = ids.get(r); });
    size = new Float64Array(ids.size); for (const d of ns) size[d.component]++;
    push = new Float64Array(2 * ids.size);
    return force;
  };
  return force;
}

function render(data) {
  const incoming = data.entities.map(e => ({ ...e, id: nodeKey(e.project, e.name) }));
  const nodeSet = new Set(incoming.map(n => n.id));
  const newLinks = data.relations.map(r => ({ source: nodeKey(r.project, r.source), target: nodeKey(targetProject(r), r.target), type: r.relation_type }))
    .filter(l => nodeSet.has(l.source) && nodeSet.has(l.target));

  const connected = connectedIds(data.relations);
  orphans = new Set(incoming.filter(n => !connected.has(n.id) && n.entity_type !== "project").map(n => n.id));

  relCount = new Map(incoming.map(n => [n.id, 0]));
  data.relations.forEach(r => {
    const source = nodeKey(r.project, r.source), target = nodeKey(targetProject(r), r.target);
    if (relCount.has(source)) relCount.set(source, relCount.get(source) + 1);
    if (relCount.has(target)) relCount.set(target, relCount.get(target) + 1);
  });

  const oldNodeIds = new Set(nodes.map(n => n.id));
  const oldLinkKeys = new Set<string>(links.map(d => (d.source.id || d.source) + "-" + (d.target.id || d.target) + "-" + d.type));
  const newLinkKeys = new Set<string>(newLinks.map(d => d.source + "-" + d.target + "-" + d.type));
  const topologyChanged = incoming.length !== oldNodeIds.size
    || incoming.some(n => !oldNodeIds.has(n.id))
    || newLinkKeys.size !== oldLinkKeys.size
    || [...newLinkKeys].some(k => !oldLinkKeys.has(k));

  const oldMap = new Map(nodes.map(n => [n.id, n]));
  nodes = incoming.map(n => {
    const old = oldMap.get(n.id);
    if (old) { Object.assign(old, { name: n.name, entity_type: n.entity_type, status: n.status, vote_score: n.vote_score }); return old; }
    return n;
  });
  // Only swap in the freshly-built (unresolved source/target string) link array when topology
  // changed or the simulation restarted - it only gets resolved into real node object refs once
  // handed to the force simulation below. Reusing it on a no-topology-change render (e.g. a vote/observation update)
  // would rebind linkSel/labelSel to unresolved links, making d.source.x/d.target.x undefined -
  // NaN link-label positions and vanished lines.
  if (topologyChanged || !simulation) links = newLinks;

  linkSel = linkLayer.selectAll(".link").data<any>(links, d => d.source.id || d.source + "-" + (d.target.id || d.target) + "-" + d.type)
    .join("line").attr("class", "link").attr("stroke", LINK_COLOUR).attr("stroke-opacity", LINK_OPACITY);

  labelSel = labelLayer.selectAll(".link-label").data<any>(links, d => d.source.id || d.source + "-" + (d.target.id || d.target) + "-" + d.type)
    .join("text").attr("class", "link-label").text(d => d.type);

  nodeSel = nodeLayer.selectAll(".node").data<any>(nodes, d => d.id).join(
    enter => {
      const grp = enter.append("g");
      grp.append("circle");
      grp.append("text");
      return grp;
    },
    update => update,
    exit => exit.remove()
  );

  nodeSel
    .attr("class", nodeClass)
    .on("click", (_e, d) => selectNode(d));

  nodeSel.select("circle")
    .attr("r", nodeRadius)
    .attr("fill", d => TYPE_COLOURS[d.entity_type] || fallbackColour)
    .attr("stroke", d => d.status ? statusColours[d.status] || "#30363d" : "#30363d");

  nodeSel.select("text").attr("dx", d => 3 + nodeRadius(d)).attr("dy", 4)
    .text(d => d.name.length > 40 ? d.name.slice(0, 37) + "..." : d.name);

  if (!simulation) {
    simulation = forceSimulation<any>(nodes)
      .force("link", forceLink<any, any>(links).id(d => d.id).distance(LINK_DISTANCE).strength(LINK_STRENGTH))
      .force("charge", forceManyBody().strength(-120))
      .force("center", forceCenter(width() / 2, height() / 2))
      .force("x", forceX(width() / 2).strength(GRAVITY))
      .force("y", forceY(height() / 2).strength(GRAVITY))
      .force("collision", forceCollideApart(COMPONENT_GAP).radius(d => 5 + nodeRadius(d)))
      .on("tick", ticked)
      .on("end", settled)
      .stop();
    simulation.force("collision").components(nodes, links);
    setLayoutState("laying-out");
    layoutStart = performance.now(); layoutFrameId = requestAnimationFrame(layoutOffscreen);
  } else if (topologyChanged) {
    simulation.nodes(nodes);
    simulation.force("link").links(links);
    simulation.force("collision").radius(d => 5 + nodeRadius(d)).components(nodes, links);
    simulation.alpha(0.05);
    if (!tickLoop && svg.attr("data-layout") !== "laying-out") simulation.restart();
  }

  updateZoomExtent();
  labelOrder = nodes.slice().sort((a, b) => (relCount.get(b.id) || 0) - (relCount.get(a.id) || 0));
  updateSvgLabels();
  applySearchRings();  // nodeSel was just rebuilt; reapply persistent search rings
  applyDemotedRings();  // flag nodes the dream (or a manual vote) demoted
}

function selectNode(d) { location.hash = routeTo(d.project, d.name); }
function openEntity(d) {
  selectedNode = nodeKey(d.project, d.name); showPanel(d); updateSelection();
  const near = new Set([selectedNode, ...links.filter(touchesSelection).flatMap(l => [l.source.id, l.target.id])]);
  refitView = false;
  if (simulation && simulation.alpha() > simulation.alphaMin()) focusIds = near;
  else fitView(nodes.filter(n => near.has(n.id)), FIT_MS);
}
function setView(map: boolean) {
  if (map === mapView) return;
  mapView = map;
  document.body.classList.toggle("view-map", map);
  document.body.classList.toggle("view-browse", !map);
  document.getElementById("map-view").hidden = !map;
  for (const [id, on] of [["nav-map", map], ["nav-browse", !map]] as const) {
    if (on) document.getElementById(id).setAttribute("aria-current", "page"); else document.getElementById(id).removeAttribute("aria-current");
  }
  refitView = true; stopTickLoop(); canvasPulses = []; if (simulation) { simulation.stop(); simulation = null; } setCanvasMode(false);
  if (map && currentData) showGraph();
}

let egoHops = 1;
function drawEgo(d) {
  if (!currentData) return;
  renderEgo({
    svg: document.getElementById("ego") as unknown as SVGSVGElement, caption: document.getElementById("ego-caption"),
    entity: d, relations: currentData.relations, entities: currentData.entities, hops: egoHops,
    onSelect: name => { location.hash = routeTo(d.project, name); },
  });
}
document.getElementById("ego-hops").onclick = e => {
  const chip = (e.target as Element).closest<HTMLElement>(".chip");
  if (!chip) return;
  egoHops = Number(chip.dataset.hops);
  for (const c of document.querySelectorAll("#ego-hops .chip")) c.setAttribute("aria-pressed", String(c === chip));
  if (panelDatum) drawEgo(panelDatum);
};

function closePanel() {
  document.body.classList.remove("detail-open");
  panelDatum = null; selectedNode = null; updateSelection();
  document.getElementById("detail").hidden = true;
  document.getElementById("home").hidden = false;
  renderHome();
}

function renderHome() {
  if (!currentData || panelDatum) return;
  const groups = openWork(currentData.entities, shownProject);
  document.getElementById("home").innerHTML = `<h2>Open work</h2>` + (groups.length ? groups.map(g =>
    `<h4>${escapeHtml(g.project)}</h4>` + g.entities.map(e =>
      `<div class="work"><a href="${escapeHtml(routeTo(e.project, e.name))}">${escapeHtml(e.name)}</a>`
      + `<span class="sub">${escapeHtml(e.status)} \u00b7 updated ${escapeHtml((e.updated_at || "").slice(0, 10))}</span></div>`).join("")).join("")
    : `<p class="work">Nothing in progress or blocked.</p>`);
}

const SLOW_DRAW_MS = 20, SLOW_DRAW_SKIP = 2;
let lastDrawAt = 0, drawGap = 0, drewLastTick = false;
function ticked() {
  const now = performance.now(), useCanvas = nodes.length > LARGE_GRAPH_NODES;
  if (drewLastTick) drawGap = now - lastDrawAt > SLOW_DRAW_MS ? SLOW_DRAW_SKIP * (now - lastDrawAt) : 0;
  drewLastTick = false;
  setCanvasMode(useCanvas);
  if (!useCanvas) syncSvg();
  else if (now - lastDrawAt >= drawGap) { drawCanvas(); lastDrawAt = now; drewLastTick = true; }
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
  const u = 10 / Math.min(k, 1), placed = new Map(), bucket = (x, y) => Math.floor(x / cellW) * 65536 + Math.floor(y / cellH);
  const labelWidth = d => nodeRadius(d) + 3 + Math.min(d.name.length, 40) * LABEL_CHAR_EM * u;
  const fits = d => {
    for (let dx = -2; dx <= 2; dx++) for (let dy = -1; dy <= 1; dy++) {
      if ((placed.get(bucket(d.x + dx * cellW, d.y + dy * cellH)) || []).some(e => Math.abs(e.y - d.y) < cellH && e.x < d.x + labelWidth(d) && d.x < e.x + labelWidth(e))) return false;
    }
    return true;
  };
  const pick = (candidates, max) => {
    const out = [];
    for (const wasHeld of [true, false]) candidates.forEach(d => {
      if (heldLabels.has(d.id) !== wasHeld || out.length >= max || !fits(d)) return;
      const key = bucket(d.x, d.y);
      placed.set(key, (placed.get(key) || []).concat(d)); out.push(d);
    });
    return out;
  };
  const inView = labelOrder.filter(d => !outcode(d.x, d.y)), isProject = d => d.entity_type === "project";
  const projects = pick(inView.filter(isProject), PROJECT_LABELS_MAX), others = inView.filter(d => !isProject(d));
  const extra = k > 1 ? Math.ceil(Math.min(1, (k - 1) / (LABEL_ALL_ZOOM - 1)) * Math.max(0, others.length - limit)) : 0;
  const all = pick(others, Math.min(limit + extra, NODE_LABELS_HARD_MAX)).concat(projects);
  heldLabels = new Set(all.map(d => d.id));
  return all;
}

function updateSvgLabels() {
  svg.classed("labels-off", linkLabelsHidden()).classed("gradual-labels", largeGraph())
    .style("--label-px", largeGraph() ? `${10 / Math.min(viewTransform.k, 1)}px` : null);
  if (!nodeSel || canvasMode) return;
  const outcode = viewOutcode();
  const next = new Set(largeGraph() ? labelledNodes(outcode).map(d => d.id) : []);
  const changed = new Set([...labelledIds].filter(id => !next.has(id)).concat([...next].filter(id => !labelledIds.has(id))));
  labelledIds = next;
  if (changed.size) nodeSel.filter(d => changed.has(d.id)).classed("labelled", d => next.has(d.id));
}

function setCanvasMode(on) {
  if (on === canvasMode) return;
  canvasMode = on;
  canvas.hidden = !on;
  svg.classed("canvas-mode", on);
}

svg.on("click.canvas", e => {
  const d = canvasMode && nodeUnder(e);
  if (d) selectNode(d);
});

const CANVAS_FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif";
function drawNodeRing(d, r, colour, lineWidth, dash) {
  ctx.beginPath(); ctx.arc(d.x, d.y, r, 0, 2 * Math.PI);
  ctx.strokeStyle = colour; ctx.lineWidth = lineWidth; ctx.setLineDash(dash); ctx.stroke();
}

function drawCanvas() {
  const w = width(), h = height(), dpr = window.devicePixelRatio || 1, t = viewTransform;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  ctx.translate(t.x, t.y); ctx.scale(t.k, t.k);
  const outcode = viewOutcode();
  ctx.globalAlpha = LINK_OPACITY; ctx.strokeStyle = LINK_COLOUR; ctx.lineWidth = linkPx(); ctx.setLineDash([]);
  ctx.beginPath();
  links.forEach(l => {
    if (outcode(l.source.x, l.source.y) & outcode(l.target.x, l.target.y)) return;
    ctx.moveTo(l.source.x, l.source.y); ctx.lineTo(l.target.x, l.target.y);
  });
  ctx.stroke();
  ctx.globalAlpha = 1;
  if (selectedNode) {
    ctx.strokeStyle = LINK_HIGHLIGHT; ctx.lineWidth = 2 * linkPx();
    ctx.beginPath();
    links.filter(touchesSelection).forEach(l => { ctx.moveTo(l.source.x, l.source.y); ctx.lineTo(l.target.x, l.target.y); });
    ctx.stroke();
  }
  ctx.textBaseline = "alphabetic";
  if (!linkLabelsHidden()) {
    ctx.font = `9px ${CANVAS_FONT}`; ctx.fillStyle = MUTED_COLOUR;
    links.forEach(l => {
      if (outcode(l.source.x, l.source.y) & outcode(l.target.x, l.target.y)) return;
      ctx.fillText(l.type, (l.source.x + l.target.x) / 2, (l.source.y + l.target.y) / 2);
    });
  }
  const visible = nodes.filter(d => !outcode(d.x, d.y));
  visible.forEach(d => {
    const r = nodeRadius(d);
    ctx.globalAlpha = searchRankByName.size && !searchRankByName.has(d.id) ? SEARCH_DIM : 1;
    ctx.beginPath(); ctx.arc(d.x, d.y, r, 0, 2 * Math.PI);
    ctx.fillStyle = TYPE_COLOURS[d.entity_type] || fallbackColour; ctx.fill();
    const demoted = (d.vote_score || 0) < 0;
    if (d.id === selectedNode) drawNodeRing(d, r, "#f0f6fc", 3, []);
    else if (demoted) drawNodeRing(d, r, "#d29922", 1.5, [2, 2]);
    else if (orphans.has(d.id)) drawNodeRing(d, r, "#f85149", 1.5, [4, 2]);
    else drawNodeRing(d, r, d.status ? statusColours[d.status] || "#30363d" : "#30363d", 1.5, []);
    if (demoted) drawNodeRing(d, r + 3, "#d29922", 1.5, [2, 2]);
    if (searchRankByName.has(d.id)) drawNodeRing(d, r + 6, "#58a6ff", 3, []);
  });
  ctx.globalAlpha = 1;
  labelledNodes(outcode).forEach(d => {
    const project = d.entity_type === "project";
    ctx.font = `${project ? "600 " : ""}${10 / Math.min(t.k, 1)}px ${CANVAS_FONT}`; ctx.fillStyle = project ? "#c9d1d9" : "#8b949e";
    ctx.fillText(d.name.length > 40 ? d.name.slice(0, 37) + "..." : d.name, d.x + 3 + nodeRadius(d), d.y + 4);
  });
  drawCanvasPulses();
  ctx.font = `bold 9px ${CANVAS_FONT}`; ctx.fillStyle = "#58a6ff";
  visible.forEach(d => {
    if (searchRankByName.has(d.id)) ctx.fillText(searchRankByName.get(d.id), d.x - (nodeRadius(d) + 14), d.y - (nodeRadius(d) + 6));
  });
}

function syncSvg() {
  linkSel.attr("x1", d => d.source.x).attr("y1", d => d.source.y)
    .attr("x2", d => d.target.x).attr("y2", d => d.target.y);
  labelSel.attr("x", d => (d.source.x + d.target.x) / 2).attr("y", d => (d.source.y + d.target.y) / 2);
  nodeSel.attr("transform", d => `translate(${d.x},${d.y})`);
}

function settled() {
  updateZoomExtent();
  let fit = null; const gen = layoutGen;
  if (refitView) { refitView = false; fit = fitView(nodes, FIT_MS); }
  else if (focusIds) { fit = fitView(nodes.filter(n => focusIds.has(n.id)), FIT_MS); focusIds = null; }
  if (fit) fit.on("end.layout interrupt.layout cancel.layout", () => { if (gen === layoutGen) setLayoutState("settled"); }); else setLayoutState("settled");
  if (largeGraph()) drawCanvas();
  else { syncSvg(); updateSvgLabels(); }
}

// Lays out a new graph unseen, then shows it fitted once. A graph still cooling after LAYOUT_HIDDEN_MS settles in view, refitted once more at the end.
let layoutFrameId = 0, layoutStart = 0, layoutGen = 0;
// Sets data-layout: laying-out (hidden), revealed (shown, fitting or cooling), then settled. layoutGen stops a stale fit marking a newer layout settled.
function setLayoutState(state: "laying-out" | "revealed" | "settled" | null) {
  if (state === "laying-out" || state === null) layoutGen++;
  svg.attr("data-layout", state).attr("aria-busy", state === "laying-out" ? "true" : null);
}
function layoutOffscreen() {
  if (!simulation) return;
  const done = settleLayout(simulation, LAYOUT_FRAME_MS);
  if (!done && performance.now() - layoutStart < LAYOUT_HIDDEN_MS) { layoutFrameId = requestAnimationFrame(layoutOffscreen); return; }
  setLayoutState("revealed");
  setCanvasMode(largeGraph());
  fitView(nodes, 0);
  if (done) { refitView = false; settled(); return; }
  if (!largeGraph()) syncSvg();
  simulation.restart();
}

let tickLoop = false, tickFrameId = 0, tickCost = 0, tickAt = 0;
function stopTickLoop() { cancelAnimationFrame(tickFrameId); cancelAnimationFrame(layoutFrameId); setLayoutState(null); tickLoop = false; }
function tickFrame() {
  if (!simulation) return;
  const start = performance.now();
  if (start - tickAt >= tickCost / DRAG_TICK_SHARE) {
    simulation.tick();
    tickAt = start; tickCost = performance.now() - start;
  }
  if (simulation.alpha() < simulation.alphaMin()) { tickLoop = false; settled(); return; }
  drawCanvas();
  tickFrameId = requestAnimationFrame(tickFrame);
}
let dragHeated = false;
function heatDrag() {
  dragHeated = true;
  simulation.alphaTarget(0.3);
  if (!largeGraph()) simulation.restart();
  else if (!tickLoop) { simulation.stop(); tickLoop = true; tickFrameId = requestAnimationFrame(tickFrame); }
}
function dragStart(e) {
  refitView = false; svg.interrupt();
  dragHeated = false;
  e.subject.fx = e.subject.x; e.subject.fy = e.subject.y;
}
function dragged(e) {
  if (!dragHeated) heatDrag();
  e.subject.fx = e.subject.x = e.x; e.subject.fy = e.subject.y = e.y;
}
function dragEnd(e) {
  if (!e.active && simulation && dragHeated) {
    simulation.alphaTarget(0);
    if (!tickLoop) simulation.restart();
  }
  e.subject.fx = null; e.subject.fy = null;
}
svg.call(drag<SVGSVGElement, unknown>().container(g.node()).subject(e => nodeAt(e.x, e.y)).on("start", dragStart).on("drag", dragged).on("end", dragEnd));

function renderVotes(score) {
  const v = score || 0;
  const colour = v > 0 ? '#3fb950' : v < 0 ? '#f85149' : '#8b949e';
  document.getElementById("p-votes").innerHTML = `Votes: <span style="color:${colour}">${v > 0 ? "+" : ""}${v}</span>`;
}

function showPanel(d) {
  panelDatum = d;
  mergeSource = null;
  document.getElementById("p-name").textContent = d.name;
  document.getElementById("p-type").textContent = d.entity_type;
  const sb = document.getElementById("p-status");
  sb.innerHTML = d.status ? `<span class="status-badge" style="border:1px solid ${statusColours[d.status] || '#30363d'}">${escapeHtml(d.status)}</span>` : "";
  document.getElementById("p-created").textContent = d.created_at ? `Created: ${new Date(d.created_at + "Z").toLocaleString()}` + (d.updated_at && d.updated_at !== d.created_at ? ` | Updated: ${new Date(d.updated_at + "Z").toLocaleString()}` : "") : "";
  renderVotes(d.vote_score);
  const entityLink = (project, name) => `<a href="${escapeHtml(routeTo(project, name))}">${escapeHtml(name || project)}</a>`;
  document.getElementById("p-project").innerHTML = `in ${entityLink(d.project, "")}`;
  const relations = currentData ? neighbourhood(currentData.relations, d.project, d.name) : [];
  document.getElementById("p-relations").innerHTML = relations.map(g =>
    `<h4>${escapeHtml(g.type)} (${g.direction === "out" ? "to" : "from"})</h4>` + g.names.map(n => entityLink(n.project, n.name)).join("")).join("");
  const paths = pathsByProject[d.project] || [], pathBox = document.getElementById("p-paths");
  pathBox.hidden = !paths.length;
  pathBox.innerHTML = `<summary>On disk (${paths.length})</summary>` + paths.map(p => `<div class="path">${escapeHtml(p)}</div>`).join("");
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
  } catch { /* transient; keep what is shown */ }
}

function renderObservations(d) {
  const container = document.getElementById("p-obs");
  container.innerHTML = "";
  const obs = d.observations || [];
  obs.forEach(o => {
    const score = o.vote_score || 0;
    const colour = score > 0 ? '#3fb950' : score < 0 ? '#f85149' : '#8b949e';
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
    date.textContent = o.created_at ? new Date(o.created_at + "Z").toLocaleString() : "";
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
      merge.onclick = () => { mergeSource = null; renderObservations(panelDatum); };
    } else if (mergeSource) {
      merge.textContent = "merge into";
      merge.onclick = () => castObservationMerge(o.content_hash, [up, down, merge]);
    } else {
      merge.textContent = "merge";
      merge.onclick = () => { mergeSource = o.content_hash; renderObservations(panelDatum); };
    }
    controls.append(scoreEl, up, down, merge);
    const meta = document.createElement("span");
    meta.className = "obs-meta";
    meta.append(hash, ...(o.provenance ? [from] : []), date, controls);
    row.append(meta, text);
    container.append(row);
  });
}

function updateSelection() {
  if (nodeSel) nodeSel.attr("class", nodeClass);
  if (linkSel) linkSel.classed("hl", touchesSelection);
  if (canvasMode) drawCanvas();
}

let shownProject = "";
function setProject(project) {
  (document.getElementById("project") as HTMLInputElement).value = project;
  if (project === shownProject) return;
  shownProject = project;
  refitView = true; stopTickLoop(); canvasPulses = []; if (simulation) { simulation.stop(); simulation = null; } setCanvasMode(false); updateControlsPath();
  if (currentData) showGraph();
  renderHome();
  runSearch();
}
document.getElementById("project").onchange = () => {
  const project = selectedProject();
  (document.getElementById("project") as HTMLInputElement).value = project;
  location.hash = routeTo(project);
};
document.getElementById("refresh").onclick = fetchGraph;


const PULSE_MS = 1500, RIPPLE_GROW_PX = 55;
let canvasPulses = [], pulseFrameId = 0;
function pulseFrame() {
  const now = performance.now();
  canvasPulses = canvasPulses.filter(p => now - p.start < PULSE_MS);
  drawCanvas();
  pulseFrameId = canvasPulses.length && canvasMode ? requestAnimationFrame(pulseFrame) : 0;
}

function drawCanvasPulses() {
  const now = performance.now();
  canvasPulses.forEach(p => {
    const fade = easeCubicOut(Math.min(1, (now - p.start) / PULSE_MS));
    ctx.globalAlpha = 0.7 * (1 - fade); ctx.lineWidth = 2 - 1.5 * fade;
    drawNodeRing(p.d, nodeRadius(p.d) + RIPPLE_GROW_PX * fade, p.colour, ctx.lineWidth, []);
  });
  ctx.globalAlpha = 1;
}

function pulseNode(name, ev) {
  const colour = KIND_COLOURS[ev.kind] || fallbackColour;
  if (!nodeSel) return;
  if (canvasMode) {
    for (const d of nodes.filter(d => eventMatchesNode(d, ev, name))) canvasPulses.push({ d, colour, start: performance.now() });
    if (!pulseFrameId) pulseFrameId = requestAnimationFrame(pulseFrame);
    return;
  }
  nodeSel.filter(d => eventMatchesNode(d, ev, name)).each(function(this: SVGGElement, d) {
    const grp = select(this);
    grp.style("--glow", colour).classed("activity", false);
    this.getBoundingClientRect();
    grp.classed("activity", true);
    setTimeout(() => grp.classed("activity", false), 1500);
    grp.append("circle").attr("class", "ripple")
      .attr("r", nodeRadius(d)).attr("stroke", colour).attr("stroke-width", 2).attr("stroke-opacity", 0.7)
      .transition().duration(1500).ease(easeCubicOut)
      .attr("r", nodeRadius(d) + 55).attr("stroke-opacity", 0).attr("stroke-width", 0.5)
      .remove();
  });
}

function focusOn(events) {
  if (!(document.getElementById("follow") as HTMLInputElement).checked) return;
  if (Date.now() - lastUserInteract < FOLLOW_COOLDOWN) return;
  const hits = nodes.filter(d => Number.isFinite(d.x) && Number.isFinite(d.y)
    && events.some(ev => ev.entities.some(name => eventMatchesNode(d, ev, name))));
  if (hits.length) fitView(hits, FIT_MS);
}

function fitView(ds, duration) {
  if (!ds.length) return null;
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  ds.forEach(d => {
    const r = nodeRadius(d) + 30;
    minX = Math.min(minX, d.x - r); maxX = Math.max(maxX, d.x + r);
    minY = Math.min(minY, d.y - r); maxY = Math.max(maxY, d.y + r);
  });
  const cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;
  const fit = Math.min(width() / Math.max(maxX - minX, 1), height() / Math.max(maxY - minY, 1));
  const k = Math.max(zoomMin, Math.min(FOLLOW_SCALE, fit));
  const t = zoomIdentity.translate(width() / 2, height() / 2).scale(k).translate(-cx, -cy);
  if (duration) return svg.transition().duration(duration).ease(easeCubicOut).call(zoom.transform, t);
  svg.call(zoom.transform, t); return null;
}

initActivity({ onWrite: fetchGraph, onEntity: pulseNode, onEvents: focusOn });

let searchHits = [];
let searchRankByName = new Map();

function clearSearchRings() {
  if (nodeSel) nodeSel.classed("search-hit", false);
  nodeLayer.selectAll(".search-ring, .search-badge").remove();
  if (canvasMode) drawCanvas();
}

function applySearchRings() {
  clearSearchRings();
  svg.classed("searching", searchRankByName.size > 0);
  if (!nodeSel || !searchRankByName.size) return;
  nodeSel.filter(d => searchRankByName.has(d.id)).each(function(this: SVGGElement, d) {
    const grp = select(this), r = nodeRadius(d);
    grp.classed("search-hit", true);
    grp.append("circle").attr("class", "search-ring").attr("r", r + 6).attr("stroke-width", 3);
    grp.append("text").attr("class", "search-badge").attr("dx", -(r + 14)).attr("dy", -(r + 6))
      .text(searchRankByName.get(d.id));
  });
}

function applyDemotedRings() {
  if (!nodeSel) return;
  nodeSel.classed("demoted", false);
  nodeLayer.selectAll(".demoted-ring").remove();
  nodeSel.filter(d => (d.vote_score || 0) < 0).each(function(this: SVGGElement, d) {
    const grp = select(this), r = nodeRadius(d);
    grp.classed("demoted", true);
    grp.append("circle").attr("class", "demoted-ring").attr("r", r + 3).attr("stroke-width", 1.5);
  });
}

const STATUSES = CONFIG.statuses;
const LIST_PAGE = 100, SEARCH_DEBOUNCE_MS = 200;
let listLimit = LIST_PAGE, listRows = [], searchSeq = 0, searchTimer = 0;
const searchText = () => (document.getElementById("search") as HTMLInputElement).value.trim();
const chipValues = (id: string) => new Set([...document.querySelectorAll<HTMLElement>(`#${id} .chip[aria-pressed="true"]`)].map(c => c.dataset.value));

function buildChips(id: string, entries: [string, number][], isPressed: (value: string) => boolean = (pressed => (v: string) => pressed.has(v))(chipValues(id))) {
  document.getElementById(id).replaceChildren(...entries.map(([value, count]) => {
    const chip = Object.assign(document.createElement("button"), { className: "chip", innerHTML: `${escapeHtml(value)} <span class="n">${count}</span>` });
    chip.dataset.value = value;
    chip.setAttribute("aria-pressed", String(isPressed(value)));
    return chip;
  }));
}
function renderFacets(source: Hit[], searching: boolean) {
  const inProject = shownProject ? source.filter(e => e.project === shownProject) : source;
  buildChips("project-chips", facetCounts(source, e => [e.project]), value => value === shownProject);
  buildChips("type-chips", facetCounts(inProject, e => [e.entity_type]));
  const statusCounts = new Map(facetCounts(inProject, e => [e.status]));
  buildChips("status-chips", STATUSES.map(status => [status, statusCounts.get(status) || 0]));
  document.getElementById("provenance-facet").hidden = !searching;
  if (searching) buildChips("provenance-chips", facetCounts(inProject, hitProvenances));
  document.getElementById("clear-facets").hidden = !shownProject && !document.querySelector('#facets .chip[aria-pressed="true"]');
}
for (const id of ["type-chips", "status-chips", "provenance-chips"]) document.getElementById(id).onclick = e => {
  const chip = (e.target as Element).closest(".chip");
  if (!chip) return;
  chip.setAttribute("aria-pressed", String(chip.getAttribute("aria-pressed") !== "true"));
  listLimit = LIST_PAGE;
  renderList();
  document.getElementById(id).querySelector<HTMLElement>(`.chip[data-value="${CSS.escape((chip as HTMLElement).dataset.value)}"]`)?.focus();
};
document.querySelector<HTMLElement>(".skip").onclick = e => { e.preventDefault(); document.getElementById("search").focus(); };
document.getElementById("project-chips").onclick = e => {
  const chip = (e.target as Element).closest<HTMLElement>(".chip");
  if (chip) location.hash = routeTo(chip.dataset.value === shownProject ? "" : chip.dataset.value);
};
document.getElementById("clear-facets").onclick = () => {
  for (const c of document.querySelectorAll('#facets .chip[aria-pressed="true"]')) c.setAttribute("aria-pressed", "false");
  listLimit = LIST_PAGE;
  if (shownProject) location.hash = routeTo(""); else renderList();
};

function renderList() {
  const searching = !!searchText();
  const source = searching ? searchHits
    : currentData ? currentData.entities.slice().sort((a, b) => (b.updated_at || "").localeCompare(a.updated_at || "")) : [];
  renderFacets(source, searching);
  listRows = filterByProvenance(filterEntities(source, { project: shownProject, types: chipValues("type-chips"), statuses: chipValues("status-chips") }),
    searching ? chipValues("provenance-chips") : new Set());
  const empty = document.getElementById("list-empty");
  empty.hidden = listRows.length > 0;
  empty.textContent = !currentData && !searching ? "Loading memory..."
    : searching ? `Nothing matches \u201c${searchText()}\u201d${source.length ? " with these filters" : ""}. Try fewer words, or turn off match all terms.`
    : "No entities match these filters.";
  document.getElementById("list-summary").textContent = searching
    ? `${listRows.length} shown, filtered from top ${searchHits.length} matches`
    : `${listRows.length} entities, newest first`;
  const route = parseRoute(location.hash);
  const shown = listRows.slice(0, listLimit), selected = shown.findIndex(h => h.project === route.project && h.name === route.name);
  document.getElementById("entity-list").innerHTML = shown.map((h, i) => {
    const snip = searching && h.observations?.[0] ? `<span class="snip">${escapeHtml(h.observations[0].content)}</span>` : "";
    const sub = [h.entity_type, h.project, h.status].filter(Boolean).join(" \u00b7 ");
    return `<li role="option" tabindex="${i === Math.max(selected, 0) ? 0 : -1}" aria-selected="${i === selected}" data-project="${escapeHtml(h.project)}" data-name="${escapeHtml(h.name)}">`
      + (h.rank ? `<span class="rank">${h.rank}</span>` : "")
      + `<span class="nm">${escapeHtml(h.name)}</span><span class="sub">${escapeHtml(sub)}</span>${snip}</li>`;
  }).join("");
  const more = document.getElementById("show-more");
  more.hidden = listRows.length <= listLimit;
  more.textContent = `Show more (${listRows.length - listLimit} left)`;
}
document.getElementById("show-more").onclick = () => { listLimit += LIST_PAGE; renderList(); };

function renderResults(hits) {
  searchHits = hits;
  searchRankByName = new Map(hits.map(h => [nodeKey(h.project, h.name), h.rank]));
  applySearchRings();
  if (canvasMode) drawCanvas();
  listLimit = LIST_PAGE;
  renderList();
}

async function runSearch() {
  const q = searchText(), seq = ++searchSeq;
  if (!q) { renderResults([]); return; }
  const params = new URLSearchParams({ q });
  if (shownProject) params.set("project", shownProject);
  if ((document.getElementById("search-all") as HTMLInputElement).checked) params.set("match_all", "true");
  try {
    const { entities } = await getJson("/api/search?" + params);
    if (seq === searchSeq) renderResults(entities);
  } catch { /* transient; keep previous results */ }
}

document.getElementById("search").oninput = () => { clearTimeout(searchTimer); searchTimer = setTimeout(runSearch, SEARCH_DEBOUNCE_MS); };
document.getElementById("search-all").onchange = runSearch;
document.getElementById("entity-list").onclick = (e) => {
  const row = (e.target as Element).closest("li");
  if (row) location.hash = routeTo(row.dataset.project, row.dataset.name);
};

const findEntity = (project, name) => (mapView && nodes.find(n => n.id === nodeKey(project, name)))
  || (currentData?.entities.find(e => e.project === project && e.name === name));
function applyRoute() {
  const { project, name, map } = parseRoute(location.hash);
  setView(!!map);
  if (!name) { setProject(knownProjects.has(project) ? project : ""); closePanel(); }
  else {
    if (shownProject && shownProject !== project) setProject(project);
    const entity = findEntity(project, name);
    if (entity) openEntity(entity);
  }
  renderList();
}
window.addEventListener("hashchange", applyRoute);

const drawer = document.getElementById("drawer"), drawerToggle = document.getElementById("drawer-toggle");
const drawerOpen = () => drawerToggle.getAttribute("aria-expanded") === "true";
function setDrawer(open: boolean) {
  drawer.hidden = !open;
  drawerToggle.setAttribute("aria-expanded", String(open));
  (open ? document.getElementById("drawer-close") : drawerToggle).focus();
}
drawerToggle.onclick = () => setDrawer(!drawerOpen());
document.getElementById("drawer-close").onclick = () => setDrawer(false);

const listItems = () => [...document.querySelectorAll<HTMLElement>("#entity-list li")];
document.addEventListener("keydown", e => {
  const target = e.target as HTMLElement;
  const typing = target.matches("input, textarea, select");
  if (e.key === "/" && !typing) { e.preventDefault(); if (mapView) { location.hash = formatRoute({ project: shownProject, name: "", map: false }); applyRoute(); } document.getElementById("search").focus(); return; }
  if (!typing && !e.ctrlKey && !e.metaKey && !e.altKey) {
    if (e.key === "a") { e.preventDefault(); setDrawer(!drawerOpen()); return; }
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
    if (next >= 0) { for (const [i, item] of items.entries()) item.tabIndex = i === next ? 0 : -1; items[next].focus(); }
  } else if (e.key === "Enter" && target.matches("#entity-list li")) {
    location.hash = routeTo(target.dataset.project, target.dataset.name);
  }
});

initDream({
  onPassChanged: fetchGraph,
  onSelect: (project, name) => { location.hash = routeTo(project, name); },
});
collapsibleCard("usage-trend", fetchUsageTrend);
collapsibleCard("eval", fetchEval);
collapsibleCard("dream", fetchDream);

loadProjects().catch(e => { document.getElementById("status").textContent = "error: " + (e as Error).message; });
