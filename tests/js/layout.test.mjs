import assert from "node:assert/strict";
import test from "node:test";

import { createSimulation, mapForces } from "../../frontend/src/layout.ts";

const graph = () => ({
  nodes: [0, 1, 2, 3].map(() => ({ r: 5 })),
  links: [{ source: 0, target: 1 }, { source: 2, target: 3 }],
});

test("createSimulation lays a map graph out at finite, separate positions", () => {
  const { nodes, links } = graph();
  createSimulation(nodes, links, mapForces(400, 300)).tick(300);
  for (const d of nodes) assert.ok(Number.isFinite(d.x) && Number.isFinite(d.y));
  for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {
    assert.ok(Math.hypot(nodes[i].x - nodes[j].x, nodes[i].y - nodes[j].y) > nodes[i].r + nodes[j].r);
  }
});

const twoComponents = () => ({
  nodes: [{ r: 5, x: 0, y: 0 }, { r: 5, x: 25, y: 0 }, { r: 5, x: 50, y: 0 }, { r: 5, x: 75, y: 0 }].map(d => ({ ...d, vx: 0, vy: 0 })),
  links: [{ source: 0, target: 1 }, { source: 2, target: 3 }],
});

test("map layout labels components from index links and keeps them componentGap apart after settling", () => {
  const { nodes, links } = graph();
  const forces = mapForces(400, 300);
  createSimulation(nodes, links, forces).tick(300);
  assert.deepEqual(nodes.map(d => d.component), [0, 0, 1, 1]);
  const reach = 2 * (nodes[0].r + forces.collidePad) + forces.componentGap;
  const apart = Math.min(...[0, 1].flatMap(i => [2, 3].map(j => Math.hypot(nodes[i].x - nodes[j].x, nodes[i].y - nodes[j].y))));
  assert.ok(apart > reach * 0.9, `${apart} should be about ${reach}`);
});

test("the collision force pushes unconnected components apart, but not while dragging", () => {
  const push = dragging => {
    const { nodes, links } = twoComponents();
    const sim = createSimulation(nodes, links, { ...mapForces(400, 300), linkStrength: 0 });
    if (dragging) sim.alphaTarget(0.3);
    sim.force("collision")(1);
    return Math.abs(nodes[1].vx);
  };
  assert.ok(push(false) > 0);
  assert.equal(push(true), 0);
});
