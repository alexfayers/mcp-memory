// Main-thread side of the layout worker: sends graphs, writes returned positions into the caller's nodes,
// and acks each frame on the next animation frame, so the worker never runs ahead of drawing.
import type { FromWorker, ToWorker, WireNode } from "./layout-worker.ts";

export interface PlacedNode { id?: string; x?: number; y?: number; fx?: number | null; fy?: number | null }
export interface PlacedLink<N> { source: N; target: N }
export interface WorkerLike { postMessage(msg: ToWorker): void; onmessage: ((e: MessageEvent<FromWorker>) => void) | null }
export interface MapCallbacks { onLaidOut(done: boolean): void; onFrame(): void; onSettled(): void }
export interface MapOptions<N> extends MapCallbacks { radius(d: N): number; width: number; height: number; hiddenMs: number }

const toWire = <N extends PlacedNode>(nodes: N[], radius: (d: N) => number): WireNode[] =>
  nodes.map(d => ({ id: d.id, r: radius(d), x: d.x, y: d.y, fx: d.fx ?? undefined, fy: d.fy ?? undefined }));
const indexLinks = <N>(nodes: N[], links: PlacedLink<N>[]) => {
  const index = new Map(nodes.map((d, i) => [d, i]));
  return { index, wire: links.map(l => [index.get(l.source), index.get(l.target)] as [number, number]) };
};
const apply = (nodes: PlacedNode[], positions: Float32Array) => nodes.forEach((d, i) => { d.x = positions[2 * i]; d.y = positions[2 * i + 1]; });

export function createLayoutClient<N extends PlacedNode>(worker: WorkerLike, nextFrame: (cb: () => void) => void = cb => requestAnimationFrame(cb)) {
  let gen = 0, egoGen = 0, laidOut = false, running = false, nodes: N[] = [], index = new Map<N, number>(), opts: MapOptions<N> = null;
  const dragged = new Set<N>();
  let egoNodes: PlacedNode[] = [], egoDone: (placed: boolean) => void = null;
  const ackNextFrame = () => { const at = gen; nextFrame(() => { if (at === gen) worker.postMessage({ type: "ack", gen }); }); };
  worker.onmessage = ({ data: msg }) => {
    if (msg.type === "egoLaidOut") {
      if (msg.egoGen !== egoGen || !egoDone) return;
      apply(egoNodes, msg.positions); egoDone(true); egoDone = null;
      return;
    }
    if (msg.gen !== gen) return;
    apply(nodes, msg.positions);
    if (msg.type === "laidOut") {
      laidOut = true; running = !msg.done;
      opts.onLaidOut(msg.done);
      if (!msg.done) ackNextFrame();
    } else if (msg.type === "frame") {
      running = true;
      opts.onFrame();
      ackNextFrame();
    } else {
      running = false;
      opts.onSettled();
    }
  };
  const send = (ns: N[], links: PlacedLink<N>[]) => {
    nodes = ns;
    const { index: next, wire } = indexLinks(ns, links);
    index = next; gen++; running = true;
    return { gen, nodes: toWire(ns, opts.radius), links: wire };
  };
  const client = {
    // A new graph: laid out unseen for up to hiddenMs, then onLaidOut, then frames until onSettled.
    start(ns: N[], links: PlacedLink<N>[], options: MapOptions<N>) {
      opts = options; laidOut = false;
      const { width, height, hiddenMs } = options;
      worker.postMessage({ type: "start", ...send(ns, links), width, height, hiddenMs });
    },
    // A topology change keeps current positions and runs frames with no new onLaidOut, unless the first layout is still hidden.
    update(ns: N[], links: PlacedLink<N>[]) {
      if (!laidOut) return client.start(ns, links, opts);
      worker.postMessage({ type: "update", ...send(ns, links) });
    },
    drag(d: N, x: number, y: number) { if (index.has(d)) { dragged.add(d); worker.postMessage({ type: "drag", gen, index: index.get(d), x, y }); } },
    // Unpins a node this client dragged. A node that was never dragged sends nothing.
    release(d: N) { if (dragged.delete(d) && index.has(d)) worker.postMessage({ type: "release", gen, index: index.get(d) }); },
    stop() { gen++; running = false; laidOut = false; worker.postMessage({ type: "stop" }); },
    // True from start until the layout settles, and again while a drag or update moves nodes.
    running: () => running,
    // Lays out an ego graph and writes its positions. Resolves false when a newer ego call replaced it.
    ego<E extends PlacedNode>(ns: E[], links: PlacedLink<E>[]): Promise<boolean> {
      if (egoDone) egoDone(false);
      egoNodes = ns; egoGen++;
      worker.postMessage({ type: "ego", egoGen, nodes: toWire(ns, () => 0), links: indexLinks(ns, links).wire });
      return new Promise(resolve => { egoDone = resolve; });
    },
  };
  return client;
}
