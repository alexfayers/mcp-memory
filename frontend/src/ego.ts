// Ego graph: one entity and its nearest neighbours, laid out once with a short force run.
import { select } from "d3-selection";
import { fallbackColour, statusColours, TYPE_COLOURS } from "./colours";
import { egoGraph, type Entity, type Relation } from "./lib";

const CENTRE_RADIUS = 10, NODE_RADIUS = 6, LABEL_MAX_CHARS = 28;

export interface EgoOptions {
  svg: SVGSVGElement;
  caption: HTMLElement;
  entity: Entity;
  relations: Relation[];
  entities: Entity[];
  hops: number;
  onSelect: (name: string) => void;
  // Writes x and y into the nodes. Resolves false when a newer ego layout replaced this one.
  layout: (nodes: EgoNode[], links: { source: EgoNode; target: EgoNode }[]) => Promise<boolean>;
}
interface EgoNode { name: string; entity?: Entity; centre: boolean; x?: number; y?: number; fx?: number; fy?: number }

export async function renderEgo({ svg, caption, entity, relations, entities, hops, onSelect, layout }: EgoOptions): Promise<void> {
  const { nodes: names, links, truncated } = egoGraph(relations, entity.project, entity.name, hops);
  const byName = new Map(entities.filter(e => e.project === entity.project).map(e => [e.name, e]));
  const width = svg.clientWidth || 420, height = svg.clientHeight || 260;
  const nodes: EgoNode[] = names.map((name, i) => ({ name, entity: byName.get(name), centre: i === 0, ...(i === 0 ? { fx: 0, fy: 0 } : {}) }));
  const byNode = new Map(nodes.map(d => [d.name, d]));
  const edges = links.map(l => ({ source: byNode.get(l.source), target: byNode.get(l.target), type: l.relation_type }));
  if (!(await layout(nodes, edges))) return;
  const xs = nodes.map(d => d.x), ys = nodes.map(d => d.y), pad = 40;
  const minX = Math.min(...xs) - pad, minY = Math.min(...ys) - pad;
  const viewW = Math.max(Math.max(...xs) + pad - minX, width / 2), viewH = Math.max(Math.max(...ys) + pad - minY, height / 2);
  const root = select(svg).attr("viewBox", `${minX} ${minY} ${viewW} ${viewH}`);
  root.selectAll("*").remove();
  root.append("g").selectAll("line").data(edges).join("line").attr("class", "link")
    .attr("x1", d => d.source.x).attr("y1", d => d.source.y).attr("x2", d => d.target.x).attr("y2", d => d.target.y)
    .append("title").text(d => `${d.source.name} ${d.type} ${d.target.name}`);
  const node = root.append("g").selectAll("g").data(nodes).join("g")
    .attr("class", d => "node" + (d.centre ? " centre" : ""))
    .attr("transform", d => `translate(${d.x},${d.y})`)
    .attr("tabindex", d => d.centre ? null : 0)
    .attr("role", d => d.centre ? null : "link")
    .attr("aria-label", d => d.name)
    .style("cursor", d => d.centre ? "default" : "pointer")
    .on("click", (_e, d) => { if (!d.centre) onSelect(d.name); })
    .on("keydown", (e, d) => { if (!d.centre && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); onSelect(d.name); } });
  node.append("circle")
    .attr("r", d => d.centre ? CENTRE_RADIUS : NODE_RADIUS)
    .attr("fill", d => TYPE_COLOURS[d.entity?.entity_type] || fallbackColour)
    .style("stroke", d => d.centre ? null : statusColours[d.entity?.status] || null);
  node.append("text").attr("dy", d => (d.centre ? CENTRE_RADIUS : NODE_RADIUS) + 12).attr("text-anchor", "middle")
    .text(d => d.name.length > LABEL_MAX_CHARS ? d.name.slice(0, LABEL_MAX_CHARS - 1) + "\u2026" : d.name);
  node.append("title").text(d => [d.name, d.entity?.entity_type, d.entity?.status].filter(Boolean).join(" \u00b7 "));
  const others = names.length - 1;
  caption.textContent = others
    ? `${others} neighbour${others === 1 ? "" : "s"} within ${hops} hop${hops === 1 ? "" : "s"}` + (truncated ? " (nearest shown)" : "")
    : "No relations yet";
}
