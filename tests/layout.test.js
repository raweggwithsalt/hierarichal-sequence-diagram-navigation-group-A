import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  computeInitialLayout,
  evaluateOrderingCost,
  optimizeLifelineOrder,
} from "../web/layout/layoutEngine.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const sampleRawPath = path.resolve(__dirname, "../web/shared/sample-raw.json");

test("evaluateOrderingCost computes fragmentWidth, messageLength, and unwantedLifelines", () => {
  const order = ["A", "B", "C", "D", "E", "F"];
  const messages = [
    { id: "m1", interaction: "i1", sender: "A", receiver: "B" },
    { id: "m2", interaction: "i2", sender: "B", receiver: "F" },
  ];
  const fragments = [
    { id: "f1", type: "alt", messageIds: ["m1", "m2"] },
  ];

  // m1 length = 1, m2 length = 4 => messageLength = 5
  // f1 spans A(0)..F(5): width = 5, unwanted = (5+1) - 3 = 3
  // total = 2*5 + 1*5 + 5*3 = 30
  const cost = evaluateOrderingCost(order, messages, fragments);
  assert.deepEqual(cost, {
    fragmentWidth: 5,
    messageLength: 5,
    unwantedLifelines: 3,
    total: 30,
  });
});

test("computeInitialLayout groups A, B, F contiguously as in the assignment example", () => {
  const raw = {
    diagramId: "abf-example",
    lifelines: ["A", "B", "C", "D", "E", "F"],
    messages: [
      { id: "m1", interaction: "i1", sender: "A", receiver: "B" },
      { id: "m2", interaction: "i2", sender: "B", receiver: "F" },
    ],
    fragments: [
      { id: "f1", type: "alt", origin: "generated", messageIds: ["m1", "m2"], interactions: [] },
    ],
  };

  const originalCost = evaluateOrderingCost(raw.lifelines, raw.messages, raw.fragments);
  const layout = computeInitialLayout(raw);

  assert.equal(layout.layoutMeta.orderingMethod, "exhaustive");
  assert.equal(layout.layoutMeta.cost.unwantedLifelines, 0);
  assert.ok(layout.layoutMeta.cost.total < originalCost.total);

  const orderedIds = layout.lifelines.map((l) => l.id);
  const idxA = orderedIds.indexOf("A");
  const idxB = orderedIds.indexOf("B");
  const idxF = orderedIds.indexOf("F");
  const minIdx = Math.min(idxA, idxB, idxF);
  const maxIdx = Math.max(idxA, idxB, idxF);
  assert.equal(maxIdx - minIdx, 2, "A, B, F should occupy 3 consecutive slots");
});

test("optimizeLifelineOrder uses local-search for > 7 lifelines and reduces cost", () => {
  const lifelines = ["L0", "L1", "L2", "L3", "L4", "L5", "L6", "L7", "L8", "L9"];
  const messages = [
    { id: "m1", interaction: "i1", sender: "L0", receiver: "L9" },
    { id: "m2", interaction: "i2", sender: "L9", receiver: "L4" },
    { id: "m3", interaction: "i3", sender: "L1", receiver: "L7" },
  ];
  const fragments = [
    { id: "f1", type: "par", messageIds: ["m1", "m2"] },
    { id: "f2", type: "alt", messageIds: ["m3"] },
  ];

  const initialCost = evaluateOrderingCost(lifelines, messages, fragments);
  const result = optimizeLifelineOrder(lifelines, messages, fragments);

  assert.equal(result.method, "local-search");
  assert.equal(result.order.length, 10);
  assert.ok(result.cost.total < initialCost.total);
  assert.equal(result.cost.unwantedLifelines, 0);
});

test("distinguishes repeated interaction occurrences and preserves ignore/consider metadata", () => {
  const raw = {
    diagramId: "repeated-and-ignore",
    lifelines: ["A", "B"],
    messages: [
      { id: "occ1", interaction: "i1", sender: "A", receiver: "B" },
      { id: "occ2", interaction: "i1", sender: "B", receiver: "A" },
    ],
    fragments: [
      {
        id: "f_ignore",
        type: "ignore",
        origin: "generated",
        messageIds: ["occ1", "occ2"],
        interactions: ["i3", "i7"],
      },
      {
        id: "f_consider",
        type: "consider",
        origin: "user",
        messageIds: ["occ2"],
        interactions: ["i1"],
      },
    ],
  };

  const layout = computeInitialLayout(raw);
  assert.equal(layout.messages.length, 2);
  assert.equal(layout.messages[0].id, "occ1");
  assert.equal(layout.messages[1].id, "occ2");
  assert.ok(layout.messages[1].y > layout.messages[0].y);

  const ignoreFrag = layout.fragments.find((f) => f.id === "f_ignore");
  const considerFrag = layout.fragments.find((f) => f.id === "f_consider");
  assert.equal(ignoreFrag.origin, "generated");
  assert.deepEqual(ignoreFrag.interactions, ["i3", "i7"]);
  assert.equal(considerFrag.origin, "user");
  assert.deepEqual(considerFrag.interactions, ["i1"]);
});

test("outer nested fragment strictly encloses inner fragment", () => {
  const raw = {
    diagramId: "nested",
    lifelines: ["A", "B", "C"],
    messages: [
      { id: "m1", interaction: "i1", sender: "A", receiver: "B" },
      { id: "m2", interaction: "i2", sender: "B", receiver: "C" },
    ],
    fragments: [
      { id: "outer", type: "loop", origin: "generated", messageIds: ["m1", "m2"], interactions: [] },
      { id: "inner", type: "opt", origin: "generated", messageIds: ["m1"], interactions: [] },
    ],
  };

  const layout = computeInitialLayout(raw);
  const outer = layout.fragments.find((f) => f.id === "outer");
  const inner = layout.fragments.find((f) => f.id === "inner");

  assert.ok(outer.x < inner.x);
  assert.ok(outer.y < inner.y);
  assert.ok(outer.x + outer.width > inner.x + inner.width);
  assert.ok(outer.y + outer.height > inner.y + inner.height);
});

test("handles edge cases and does not mutate input rawDiagram", () => {
  const raw = {
    diagramId: "edge",
    lifelines: [{ id: "A", label: "Actor A" }],
    messages: [{ id: "m1", interaction: "i1", sender: "A", receiver: "A" }],
    fragments: [{ id: "emptyFrag", type: "ignore", origin: "user", messageIds: [], interactions: ["i9"] }],
  };
  const snapshot = JSON.stringify(raw);

  const layout = computeInitialLayout(raw);
  assert.equal(JSON.stringify(raw), snapshot);
  assert.equal(layout.lifelines[0].label, "Actor A");
  assert.equal(layout.fragments[0].width > 0, true);
  assert.equal(layout.fragments[0].height > 0, true);

  const emptyLayout = computeInitialLayout({ diagramId: "empty", lifelines: [], messages: [], fragments: [] });
  assert.deepEqual(emptyLayout.lifelines, []);
  assert.deepEqual(emptyLayout.messages, []);
  assert.deepEqual(emptyLayout.fragments, []);
});

test("lays out web/shared/sample-raw.json cleanly", () => {
  const sampleRaw = JSON.parse(fs.readFileSync(sampleRawPath, "utf-8"));
  const layout = computeInitialLayout(sampleRaw);

  assert.equal(layout.diagramId, "demo-sequence-1");
  assert.equal(layout.lifelines.length, 6);
  assert.equal(layout.messages.length, 6);
  assert.equal(layout.fragments.length, 4);
  assert.equal(layout.layoutMeta.cost.unwantedLifelines, 0);
});
