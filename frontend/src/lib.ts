// Pure UI logic for the visualiser.
export interface ActivityEvent { kind: string; tool: string; entities: string[]; project?: string; ts?: number }
export interface Entity { project: string; name: string; entity_type?: string; status?: string; updated_at?: string }
export interface Relation { project: string; source: string; target: string; relation_type: string }
export interface Route { project: string; name: string }

export const shouldRefetchGraph = (events: ActivityEvent[], previousPassTs?: number | null, currentPassTs?: number | null): boolean =>
  events.some(ev => ev.kind !== "read") || (previousPassTs !== undefined && previousPassTs !== currentPassTs);

export const filterEntities = <T extends Entity>(entities: T[], { project = "", types = new Set<string>(), statuses = new Set<string>() }: { project?: string; types?: Set<string>; statuses?: Set<string> }): T[] =>
  entities.filter(e =>
    (!project || e.project === project)
    && (!types.size || types.has(e.entity_type!))
    && (statuses.size ? statuses.has(e.status!) : e.status !== "archived"));

export const formatRoute = ({ project, name }: Partial<Route>): string =>
  "#" + encodeURIComponent(project!) + (name ? "/" + encodeURIComponent(name).replace(/%2F/g, "/") : "");

export const parseRoute = (hash: string): Route => {
  const body = hash.replace(/^#/, ""), slash = body.indexOf("/");
  try {
    return slash < 0
      ? { project: decodeURIComponent(body), name: "" }
      : { project: decodeURIComponent(body.slice(0, slash)), name: decodeURIComponent(body.slice(slash + 1)) };
  } catch (e) { return { project: "", name: "" }; }
};

export interface RelationGroup { type: string; direction: "in" | "out"; names: string[] }
export const neighbourhood = (relations: Relation[], project: string, name: string): RelationGroup[] => {
  const groups = new Map<string, RelationGroup>();
  for (const r of relations) {
    if (r.project !== project || (r.source !== name && r.target !== name)) continue;
    const direction = r.source === name ? "out" : "in", key = r.relation_type + "\u0000" + direction;
    if (!groups.has(key)) groups.set(key, { type: r.relation_type, direction, names: [] });
    groups.get(key)!.names.push(direction === "out" ? r.target : r.source);
  }
  return [...groups.values()]
    .map(g => ({ ...g, names: g.names.sort() }))
    .sort((a, b) => a.type.localeCompare(b.type) || a.direction.localeCompare(b.direction));
};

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
