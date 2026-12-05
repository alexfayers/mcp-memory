import assert from "node:assert/strict";
import test from "node:test";

import { createLayoutClient } from "../../frontend/src/layout-client.ts";

const fakeWorker = () => ({ sent: [], onmessage: null, postMessage(msg) { this.sent.push(msg); } });
const setup = () => {
  const worker = fakeWorker(), frames = [], calls = [];
  const client = createLayoutClient(worker, cb => frames.push(cb));
  const nodes = [{ id: "a" }, { id: "b" }];
  const options = {
    radius: () => 7, width: 400, height: 300, hiddenMs: 100,
    onLaidOut: done => calls.push(["laidOut", done]), onFrame: () => calls.push(["frame"]), onSettled: () => calls.push(["settled"]),
  };
  const reply = msg => worker.onmessage({ data: msg });
  return { worker, frames, calls, client, nodes, options, reply };
};

test("start sends nodes with radii and links by index", () => {
  const { worker, client, nodes, options } = setup();
  client.start(nodes, [{ source: nodes[0], target: nodes[1] }], options);
  const [msg] = worker.sent;
  assert.equal(msg.type, "start");
  assert.deepEqual(msg.nodes.map(d => [d.id, d.r]), [["a", 7], ["b", 7]]);
  assert.deepEqual(msg.links, [[0, 1]]);
  assert.equal(client.running(), true);
});

test("replies write positions into the nodes and ack on the next frame", () => {
  const { worker, frames, calls, client, nodes, options, reply } = setup();
  client.start(nodes, [], options);
  reply({ type: "laidOut", gen: 1, positions: Float32Array.of(1, 2, 3, 4), done: false });
  assert.deepEqual(nodes.map(d => [d.x, d.y]), [[1, 2], [3, 4]]);
  assert.deepEqual(calls, [["laidOut", false]]);
  assert.equal(worker.sent.length, 1);
  frames.shift()();
  assert.deepEqual(worker.sent.at(-1), { type: "ack", gen: 1 });
  reply({ type: "settled", gen: 1, positions: Float32Array.of(5, 6, 7, 8) });
  assert.deepEqual(calls.at(-1), ["settled"]);
  assert.equal(client.running(), false);
});

test("replies from an older generation are dropped and not acked", () => {
  const { worker, frames, calls, client, nodes, options, reply } = setup();
  client.start(nodes, [], options);
  client.stop();
  reply({ type: "frame", gen: 1, positions: Float32Array.of(1, 2, 3, 4) });
  assert.deepEqual(calls, []);
  assert.equal(frames.length, 0);
  assert.equal(nodes[0].x, undefined);
  assert.equal(worker.sent.at(-1).type, "stop");
});

test("an ack queued before a restart is not sent", () => {
  const { worker, frames, client, nodes, options, reply } = setup();
  client.start(nodes, [], options);
  reply({ type: "frame", gen: 1, positions: Float32Array.of(1, 2, 3, 4) });
  client.start(nodes, [], options);
  frames.shift()();
  assert.notEqual(worker.sent.at(-1).type, "ack");
});

test("update before the first layout is shown starts again", () => {
  const { worker, client, nodes, options, reply } = setup();
  client.start(nodes, [], options);
  client.update(nodes, []);
  assert.equal(worker.sent.at(-1).type, "start");
  reply({ type: "laidOut", gen: 2, positions: Float32Array.of(1, 2, 3, 4), done: true });
  client.update(nodes, []);
  assert.equal(worker.sent.at(-1).type, "update");
});

test("drag and release refer to the node by index", () => {
  const { worker, client, nodes, options } = setup();
  client.start(nodes, [], options);
  client.drag(nodes[1], 10, 20);
  client.release(nodes[1]);
  assert.deepEqual(worker.sent.slice(1), [{ type: "drag", gen: 1, index: 1, x: 10, y: 20 }, { type: "release", gen: 1, index: 1 }]);
});

test("each dragged node gets its own release, and an undragged one none", () => {
  const { worker, client, nodes, options } = setup();
  client.start(nodes, [], options);
  client.drag(nodes[0], 1, 2);
  client.drag(nodes[1], 3, 4);
  client.release(nodes[0]);
  client.release(nodes[1]);
  client.release(nodes[1]);
  assert.deepEqual(worker.sent.filter(m => m.type === "release").map(m => m.index), [0, 1]);
});

test("ego resolves the latest call and false for a replaced one", async () => {
  const { worker, client, reply } = setup();
  const first = [{ id: "x" }], second = [{ id: "y" }];
  const older = client.ego(first, []), newer = client.ego(second, []);
  reply({ type: "egoLaidOut", egoGen: 1, positions: Float32Array.of(9, 9) });
  reply({ type: "egoLaidOut", egoGen: 2, positions: Float32Array.of(1, 2) });
  assert.equal(await older, false);
  assert.equal(await newer, true);
  assert.deepEqual([second[0].x, second[0].y], [1, 2]);
  assert.equal(first[0].x, undefined);
  assert.equal(worker.sent.at(-1).egoGen, 2);
});
