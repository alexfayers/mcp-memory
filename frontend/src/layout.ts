// Force simulation setup shared by the map and ego layouts. Links refer to nodes by index.
import { forceCenter, forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY, type Simulation } from "d3-force";
import { quadtree } from "d3-quadtree";

export interface LayoutNode { x?: number; y?: number; vx?: number; vy?: number; fx?: number | null; fy?: number | null; r: number; index?: number; component?: number }
export interface LayoutLink { source: number | LayoutNode; target: number | LayoutNode }
export interface Forces {
  linkDistance: number;
  linkStrength?: number;
  charge: number;
  // Extra radius around each node's own r that collisions keep clear.
  collidePad: number;
  // Gap kept between unconnected components, or 0 for a plain collision force.
  componentGap?: number;
  centre?: { x: number; y: number; gravity: number };
}

export const EGO_TICKS = 200;
export const EGO_FORCES: Forces = { linkDistance: 90, charge: -220, collidePad: 30 };
export const mapForces = (width: number, height: number): Forces => ({
  linkDistance: 80, linkStrength: 1, charge: -120, collidePad: 5, componentGap: 40, centre: { x: width / 2, y: height / 2, gravity: 0.005 },
});

export function createSimulation(nodes: LayoutNode[], links: LayoutLink[], forces: Forces): Simulation<LayoutNode, any> {
  const sim = forceSimulation(nodes).stop();
  const link = forceLink<LayoutNode, any>(links).distance(forces.linkDistance);
  if (forces.linkStrength !== undefined) link.strength(forces.linkStrength);
  sim.force("link", link).force("charge", forceManyBody().strength(forces.charge));
  if (forces.centre) {
    const { x, y, gravity } = forces.centre;
    sim.force("center", forceCenter(x, y)).force("x", forceX(x).strength(gravity)).force("y", forceY(y).strength(gravity));
  }
  const radius = (d: LayoutNode) => d.r + forces.collidePad;
  sim.force("collision", forces.componentGap
    ? forceCollideApart(forces.componentGap, () => sim.alphaTarget() > 0).radius(radius).components(nodes, links)
    : forceCollide(radius));
  return sim;
}

// Collision force that also keeps unconnected components componentGap apart (not while dragging): those pairs push the whole component.
export function forceCollideApart(componentGap: number, dragging: () => boolean) {
  let nodes: LayoutNode[], radius: (d: LayoutNode) => number, radii = new Float64Array(0), push = new Float64Array(0), size = new Float64Array(0);
  const prepare = q => {
    q.r = q.data ? radii[q.data.index] : 0;
    for (let i = 0; i < 4; ++i) if (q[i] && q[i].r > q.r) q.r = q[i].r;
  };
  function force() {
    const gap = dragging() ? 0 : componentGap;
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
  // Labels each node with its connected component. Links may refer to nodes by index or by object.
  force.components = (ns: LayoutNode[], ls: LayoutLink[]) => {
    const index = new Map(ns.map((d, i) => [d, i])), parent = ns.map((_, i) => i);
    const at = (end: number | LayoutNode) => typeof end === "number" ? end : index.get(end);
    const root = i => { while (parent[i] !== i) i = parent[i] = parent[parent[i]]; return i; };
    ls.forEach(l => { parent[root(at(l.source))] = root(at(l.target)); });
    const ids = new Map();
    ns.forEach((d, i) => { const r = root(i); if (!ids.has(r)) ids.set(r, ids.size); d.component = ids.get(r); });
    size = new Float64Array(ids.size); for (const d of ns) size[d.component]++;
    push = new Float64Array(2 * ids.size);
    return force;
  };
  return force;
}
