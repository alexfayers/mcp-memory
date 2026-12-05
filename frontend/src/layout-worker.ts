// Runs the map and ego force layouts off the main thread. Replies carry positions packed as x0, y0, x1, y1, ... by node index.
import type { Simulation } from "d3-force";
import { createSimulation, EGO_FORCES, EGO_TICKS, type LayoutNode, mapForces } from "./layout.ts";
import { settleLayout } from "./lib.ts";

export interface WireNode { id: string; r: number; x?: number; y?: number; fx?: number; fy?: number }
export type WireLink = [number, number];
export type ToWorker =
  | { type: "start"; gen: number; nodes: WireNode[]; links: WireLink[]; width: number; height: number; hiddenMs: number }
  | { type: "update"; gen: number; nodes: WireNode[]; links: WireLink[] }
  | { type: "ack"; gen: number }
  | { type: "drag"; gen: number; index: number; x: number; y: number }
  | { type: "release"; gen: number; index: number }
  | { type: "stop" }
  | { type: "ego"; egoGen: number; nodes: WireNode[]; links: WireLink[] };
export type FromWorker =
  | { type: "laidOut"; gen: number; positions: Float32Array; done: boolean }
  | { type: "frame" | "settled"; gen: number; positions: Float32Array }
  | { type: "egoLaidOut"; egoGen: number; positions: Float32Array };
export type Post = (msg: FromWorker, transfer: Transferable[]) => void;

const DRAG_ALPHA_TARGET = 0.3;

const pack = (nodes: LayoutNode[]) => {
  const out = new Float32Array(2 * nodes.length);
  nodes.forEach((d, i) => { out[2 * i] = d.x; out[2 * i + 1] = d.y; });
  return out;
};
const toNode = ({ r, x, y, fx, fy }: WireNode): LayoutNode => ({ r, x, y, fx, fy });
const toLinks = (links: WireLink[]) => links.map(([source, target]) => ({ source, target }));

export function createLayoutWorker(post: Post) {
  let sim: Simulation<LayoutNode, any> = null, gen = 0, nodeById = new Map<string, LayoutNode>(), awaitingAck = false;
  let dragging = new Set<LayoutNode>();
  const heat = () => sim.alphaTarget(dragging.size ? DRAG_ALPHA_TARGET : 0);
  const send = (type: "frame" | "settled") => {
    const positions = pack(sim.nodes());
    awaitingAck = type === "frame";
    post({ type, gen, positions }, [positions.buffer]);
  };
  const step = () => {
    sim.tick();
    send(sim.alpha() < sim.alphaMin() ? "settled" : "frame");
  };
  const setNodes = (wire: WireNode[]) => {
    const next = new Map<string, LayoutNode>();
    for (const w of wire) next.set(w.id, Object.assign(nodeById.get(w.id) ?? toNode(w), { r: w.r }));
    nodeById = next;
    return [...next.values()];
  };
  return function handleMessage(msg: ToWorker) {
    if (msg.type === "ego") {
      const nodes = msg.nodes.map(toNode);
      createSimulation(nodes, toLinks(msg.links), EGO_FORCES).tick(EGO_TICKS);
      const positions = pack(nodes);
      post({ type: "egoLaidOut", egoGen: msg.egoGen, positions }, [positions.buffer]);
      return;
    }
    if (msg.type === "stop") { sim = null; nodeById = new Map(); dragging = new Set(); awaitingAck = false; return; }
    if (msg.type === "start") {
      gen = msg.gen; nodeById = new Map(); dragging = new Set();
      sim = createSimulation(setNodes(msg.nodes), toLinks(msg.links), mapForces(msg.width, msg.height));
      const done = settleLayout(sim, msg.hiddenMs), positions = pack(sim.nodes());
      awaitingAck = !done;
      post({ type: "laidOut", gen, positions, done }, [positions.buffer]);
      return;
    }
    if (!sim) return;
    if (msg.type === "update") {
      gen = msg.gen;
      const nodes = setNodes(msg.nodes), links = toLinks(msg.links);
      sim.nodes(nodes);
      dragging = new Set(nodes.filter(d => dragging.has(d)));
      heat();
      sim.force<any>("link").links(links);
      sim.force<any>("collision").components(nodes, sim.force<any>("link").links());
      sim.alpha(0.05);
      step();
    } else if (msg.gen !== gen) {
      return;
    } else if (msg.type === "ack") {
      if (awaitingAck) step();
    } else {
      const d = sim.nodes()[msg.index];
      if (!d) return;
      if (msg.type === "drag") { d.fx = d.x = msg.x; d.fy = d.y = msg.y; dragging.add(d); }
      else { d.fx = d.fy = null; dragging.delete(d); }
      heat();
      if (!awaitingAck) step();
    }
  };
}
