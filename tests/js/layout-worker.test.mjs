import assert from "node:assert/strict";
import test from "node:test";

import { createLayoutWorker } from "../../frontend/src/layout-worker.ts";

const nodes = [{ id: "a", r: 5 }, { id: "b", r: 5 }, { id: "c", r: 5 }];
const links = [[0, 1], [1, 2]];
const start = (gen = 1, hiddenMs = 1000) => ({ type: "start", gen, nodes, links, width: 400, height: 300, hiddenMs });
const worker = () => {
  const sent = [];
  return { sent, handle: createLayoutWorker(msg => sent.push(msg)) };
};

test("start lays the graph out and replies laidOut with packed positions", () => {
  const { sent, handle } = worker();
  handle(start());
  assert.equal(sent.length, 1);
  const [msg] = sent;
  assert.equal(msg.type, "laidOut");
  assert.equal(msg.gen, 1);
  assert.equal(msg.done, true);
  assert.equal(msg.positions.length, 2 * nodes.length);
  assert.ok(msg.positions.every(Number.isFinite));
});

test("an unsettled start sends frames only after each ack, then settled", () => {
  const { sent, handle } = worker();
  handle(start(1, 0));
  assert.equal(sent[0].done, false);
  handle({ type: "ack", gen: 1 });
  assert.equal(sent.length, 2);
  assert.equal(sent[1].type, "frame");
  for (let i = 0; i < 1000 && sent.at(-1).type === "frame"; i++) handle({ type: "ack", gen: 1 });
  assert.equal(sent.at(-1).type, "settled");
  handle({ type: "ack", gen: 1 });
  assert.equal(sent.at(-1).type, "settled");
});

test("an ack from a stale generation is dropped", () => {
  const { sent, handle } = worker();
  handle(start(1, 0));
  handle(start(2, 0));
  const before = sent.length;
  handle({ type: "ack", gen: 1 });
  assert.equal(sent.length, before);
});

test("update keeps known positions and sends a frame, not laidOut", () => {
  const { sent, handle } = worker();
  handle(start());
  const offset = p => [p[2] - p[0], p[3] - p[1]];
  const before = offset(sent[0].positions);
  const [x, y] = sent[0].positions.slice(4, 6);
  handle({ type: "update", gen: 2, nodes: [...nodes, { id: "d", r: 5, x: x + 30, y }], links: [...links, [2, 3]] });
  const msg = sent.at(-1);
  assert.notEqual(msg.type, "laidOut");
  assert.equal(msg.gen, 2);
  assert.equal(msg.positions.length, 8);
  const after = offset(msg.positions);
  assert.ok(Math.hypot(after[0] - before[0], after[1] - before[1]) < 5);
});

test("drag pins the node where the pointer is", () => {
  const { sent, handle } = worker();
  handle(start());
  handle({ type: "drag", gen: 1, index: 1, x: 123, y: 45 });
  assert.equal(sent.at(-1).type, "frame");
  assert.deepEqual([...sent.at(-1).positions.slice(2, 4)], [123, 45]);
});

const settles = (sent, handle, gen) => {
  for (let i = 0; i < 1000 && sent.at(-1).type === "frame"; i++) handle({ type: "ack", gen });
  return sent.at(-1).type === "settled";
};

test("an update that removes the dragged node lets the layout settle", () => {
  const { sent, handle } = worker();
  handle(start());
  handle({ type: "drag", gen: 1, index: 2, x: 10, y: 10 });
  handle({ type: "update", gen: 2, nodes: nodes.slice(0, 2), links: [[0, 1]] });
  assert.ok(settles(sent, handle, 2));
});

test("the layout keeps running until every dragged node is released", () => {
  const { sent, handle } = worker();
  handle(start());
  handle({ type: "drag", gen: 1, index: 0, x: 10, y: 10 });
  handle({ type: "drag", gen: 1, index: 1, x: 90, y: 90 });
  handle({ type: "release", gen: 1, index: 0 });
  assert.ok(!settles(sent, handle, 1));
  handle({ type: "release", gen: 1, index: 1 });
  assert.ok(settles(sent, handle, 1));
});

test("ego replies between map frames without touching the map generation", () => {
  const { sent, handle } = worker();
  handle(start(1, 0));
  handle({ type: "ego", egoGen: 7, nodes: [{ id: "x", r: 0, fx: 0, fy: 0 }, { id: "y", r: 0 }], links: [[0, 1]] });
  const ego = sent.at(-1);
  assert.equal(ego.type, "egoLaidOut");
  assert.equal(ego.egoGen, 7);
  assert.deepEqual([...ego.positions.slice(0, 2)], [0, 0]);
  handle({ type: "ack", gen: 1 });
  assert.equal(sent.at(-1).type, "frame");
  assert.equal(sent.at(-1).gen, 1);
});

test("ego runs on an idle worker", () => {
  const { sent, handle } = worker();
  handle({ type: "ego", egoGen: 1, nodes: [{ id: "x", r: 0 }], links: [] });
  assert.equal(sent.at(-1).type, "egoLaidOut");
});
