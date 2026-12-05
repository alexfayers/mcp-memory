// Pure UI logic for the visualiser.
export interface ActivityEvent { kind: string; tool: string; entities: string[]; project?: string; ts?: number }
export interface Entity { project: string; name: string; entity_type?: string; status?: string; updated_at?: string }
export interface Relation { project: string; source: string; target: string; relation_type: string; target_project?: string }
export const targetProject = (r: Relation): string => r.target_project ?? r.project;
export interface Route { project: string; name: string; map?: boolean }
export const eventMatchesNode = (d: Entity, ev: ActivityEvent, name: string): boolean =>
  d.name === name && (!ev.project || !d.project || d.project === ev.project);

export const shouldRefetchGraph = (events: ActivityEvent[], previousPassTs?: number | null, currentPassTs?: number | null): boolean =>
  events.some(ev => ev.kind !== "read") || (previousPassTs !== undefined && previousPassTs !== currentPassTs);

export const filterEntities = <T extends Entity>(entities: T[], { project = "", types = new Set<string>(), statuses = new Set<string>() }: { project?: string; types?: Set<string>; statuses?: Set<string> }): T[] =>
  entities.filter(e =>
    (!project || e.project === project)
    && (!types.size || types.has(e.entity_type!))
    && (statuses.size ? statuses.has(e.status!) : e.status !== "archived"));

const MAP_PREFIX = "~map";

export const formatRoute = ({ project, name, map }: Partial<Route>): string => {
  const path = (project ? encodeURIComponent(project) : "") + (name ? "/" + encodeURIComponent(name).replace(/%2F/g, "/") : "");
  return "#" + (map ? MAP_PREFIX + (path ? "/" + path : "") : path);
};

export const parseRoute = (hash: string): Route => {
  let body = hash.replace(/^#/, "");
  const map = body === MAP_PREFIX || body.startsWith(MAP_PREFIX + "/");
  if (map) body = body.slice(MAP_PREFIX.length + 1);
  const slash = body.indexOf("/");
  try {
    const route = slash < 0
      ? { project: decodeURIComponent(body), name: "" }
      : { project: decodeURIComponent(body.slice(0, slash)), name: decodeURIComponent(body.slice(slash + 1)) };
    return map ? { ...route, map } : route;
  } catch { return { project: "", name: "" }; }
};

export interface EntityRef { project: string; name: string }
export interface RelationGroup { type: string; direction: "in" | "out"; names: EntityRef[] }
export const neighbourhood = (relations: Relation[], project: string, name: string): RelationGroup[] => {
  const groups = new Map<string, RelationGroup>();
  for (const r of relations) {
    const out = r.project === project && r.source === name;
    if (!out && !(targetProject(r) === project && r.target === name)) continue;
    const direction = out ? "out" : "in", key = r.relation_type + "\u0000" + direction;
    if (!groups.has(key)) groups.set(key, { type: r.relation_type, direction, names: [] });
    groups.get(key)!.names.push(out ? { project: targetProject(r), name: r.target } : { project: r.project, name: r.source });
  }
  return [...groups.values()]
    .map(g => ({ ...g, names: g.names.sort((a, b) => a.name.localeCompare(b.name) || a.project.localeCompare(b.project)) }))
    .sort((a, b) => a.type.localeCompare(b.type) || a.direction.localeCompare(b.direction));
};

export interface EgoGraph { nodes: string[]; links: Relation[]; truncated: boolean }
export const EGO_MAX_NODES = 60;
// Breadth-first from the entity, so nearer neighbours win the size cap.
export const egoGraph = (relations: Relation[], project: string, name: string, hops = 1, max = EGO_MAX_NODES): EgoGraph => {
  const own = relations.filter(r => r.project === project), kept = new Set([name]);
  let frontier = [name], truncated = false;
  for (let hop = 0; hop < hops && frontier.length && !truncated; hop++) {
    const next: string[] = [];
    for (const node of frontier) for (const r of own) {
      const other = r.source === node ? r.target : r.target === node ? r.source : null;
      if (other === null || kept.has(other)) continue;
      if (kept.size >= max) { truncated = true; break; }
      kept.add(other); next.push(other);
    }
    frontier = next;
  }
  return { nodes: [...kept], links: own.filter(r => kept.has(r.source) && kept.has(r.target)), truncated };
};

export interface Hit extends Entity { observations?: { provenance?: string }[] }
export const hitProvenances = (hit: Hit): string[] => [...new Set((hit.observations || []).map(o => o.provenance || "unknown"))];

export const facetCounts = <T>(items: T[], values: (item: T) => (string | undefined)[]): [string, number][] => {
  const counts = new Map<string, number>();
  for (const item of items) for (const v of new Set(values(item))) if (v) counts.set(v, (counts.get(v) || 0) + 1);
  return [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
};

export const filterByProvenance = <T extends Hit>(hits: T[], provenances: Set<string>): T[] =>
  provenances.size ? hits.filter(h => hitProvenances(h).some(p => provenances.has(p))) : hits;

const OPEN_STATUSES = new Set(["in-progress", "blocked"]);
export const openWork = <T extends Entity>(entities: T[], project = ""): { project: string; entities: T[] }[] => {
  const groups = new Map<string, T[]>();
  entities
    .filter(e => OPEN_STATUSES.has(e.status!) && (!project || e.project === project))
    .sort((a, b) => (a.updated_at || "").localeCompare(b.updated_at || ""))
    .forEach(e => { if (!groups.has(e.project)) groups.set(e.project, []); groups.get(e.project)!.push(e); });
  return [...groups].map(([name, list]) => ({ project: name, entities: list })).sort((a, b) => a.project.localeCompare(b.project));
};

export const moveSelection = (index: number, delta: number, length: number): number => {
  if (!length) return -1;
  if (index < 0) return delta > 0 ? 0 : length - 1;
  return Math.min(length - 1, Math.max(0, index + delta));
};

export const escapeHtml = (text: unknown): string => String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");

export function formatDuration(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  if (s < 60) return `${s}s`;
  const m = Math.round(s / 60);
  if (m < 60) return `${m}m`;
  const h = Math.floor(m / 60);
  return `${h}h ${m % 60}m`;
}

export interface Cooling { tick(): void; alpha(): number; alphaMin(): number }
// Ticks a stopped force simulation until it cools below alphaMin or budgetMs runs out; true once it has settled.
export function settleLayout(sim: Cooling, budgetMs: number, now: () => number = () => performance.now()): boolean {
  const end = now() + budgetMs;
  while (sim.alpha() >= sim.alphaMin()) {
    if (now() >= end) return false;
    sim.tick();
  }
  return true;
}
