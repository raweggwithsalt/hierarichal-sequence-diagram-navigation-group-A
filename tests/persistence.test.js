import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { computeInitialLayout } from "../web/layout/layoutEngine.js";
import {
  addFragmentInteraction,
  createUserFragment,
  moveLifeline,
  moveMessage,
  resizeFragment,
} from "../web/editor/editorState.js";
import {
  deleteSavedLayout,
  listSavedDiagramIds,
  loadLayout,
  loadOrComputeLayout,
  parseImportedJson,
  saveLayout,
  serializeLayout,
} from "../web/persistence/storage.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const sampleRawPath = path.resolve(__dirname, "../web/shared/sample-raw.json");

function createMemoryStorage() {
  const map = new Map();
  return {
    get length() {
      return map.size;
    },
    key(index) {
      return [...map.keys()][index] ?? null;
    },
    getItem(k) {
      return map.has(k) ? map.get(k) : null;
    },
    setItem(k, v) {
      map.set(k, String(v));
    },
    removeItem(k) {
      map.delete(k);
    },
  };
}

test("saveLayout and loadLayout preserve coordinates and ignore/consider lists", () => {
  const storage = createMemoryStorage();
  const sampleRaw = JSON.parse(fs.readFileSync(sampleRawPath, "utf-8"));
  const layout = computeInitialLayout(sampleRaw);

  saveLayout(layout, storage);
  assert.deepEqual(listSavedDiagramIds(storage), ["demo-sequence-1"]);

  const loaded = loadLayout("demo-sequence-1", storage);
  assert.equal(loaded.diagramId, layout.diagramId);
  assert.deepEqual(loaded.lifelines, layout.lifelines);
  assert.deepEqual(loaded.messages, layout.messages);
  assert.deepEqual(loaded.fragments, layout.fragments);
  assert.ok(typeof loaded.savedAt === "string");
});

test("loadOrComputeLayout restores saved layout WITHOUT re-running computeFn", () => {
  const storage = createMemoryStorage();
  const sampleRaw = JSON.parse(fs.readFileSync(sampleRawPath, "utf-8"));

  let computeCalls = 0;
  const trackedCompute = (raw) => {
    computeCalls += 1;
    return computeInitialLayout(raw);
  };

  // First open: nothing saved -> computes initial layout
  const first = loadOrComputeLayout(sampleRaw, trackedCompute, storage);
  assert.equal(first.source, "computed");
  assert.equal(computeCalls, 1);

  // User edits and saves
  const edited = moveMessage(first.model, "occ1", 345);
  saveLayout(edited, storage);

  // Reopen: must NOT call computeFn
  const reopened = loadOrComputeLayout(sampleRaw, trackedCompute, storage);
  assert.equal(reopened.source, "saved");
  assert.equal(computeCalls, 1);
  assert.equal(reopened.model.messages.find((m) => m.id === "occ1").y, 345);

  // After deleteSavedLayout: computes again
  deleteSavedLayout(sampleRaw.diagramId, storage);
  const reset = loadOrComputeLayout(sampleRaw, trackedCompute, storage);
  assert.equal(reset.source, "computed");
  assert.equal(computeCalls, 2);
});

test("parseImportedJson handles both LayoutModel and RawDiagram and rejects invalid inputs", () => {
  const sampleRaw = JSON.parse(fs.readFileSync(sampleRawPath, "utf-8"));
  const layout = computeInitialLayout(sampleRaw);

  const importedLayout = parseImportedJson(serializeLayout(layout), () => {
    throw new Error("Should not compute layout when importing LayoutModel");
  });
  assert.equal(importedLayout.source, "imported-layout");
  assert.deepEqual(importedLayout.model.lifelines, layout.lifelines);

  const importedRaw = parseImportedJson(JSON.stringify(sampleRaw), computeInitialLayout);
  assert.equal(importedRaw.source, "imported-raw");
  assert.equal(importedRaw.model.lifelines.length, 6);

  assert.throws(() => parseImportedJson("{not valid json", computeInitialLayout), /Invalid JSON/);
  assert.throws(() => parseImportedJson(JSON.stringify({ hello: "world" }), computeInitialLayout), /schema/);
});

test("end-to-end workflow: auto layout -> interactive edits -> save -> reopen restores exact state", () => {
  const storage = createMemoryStorage();
  const sampleRaw = JSON.parse(fs.readFileSync(sampleRawPath, "utf-8"));

  // 1. Initial auto layout (Part 1)
  let state = computeInitialLayout(sampleRaw);

  // 2. Interactive edits (Part 2)
  state = moveLifeline(state, "A", 980);
  state = moveMessage(state, "occ2", 310);
  state = resizeFragment(state, "frag_alt_1", { width: 420, height: 260 });

  const created = createUserFragment(state, {
    type: "ignore",
    x1: 120,
    y1: 140,
    x2: 460,
    y2: 320,
  });
  state = created.model;
  state = addFragmentInteraction(state, created.fragment.id, "i1");
  state = addFragmentInteraction(state, "frag_consider_1", "i7");

  // 3. Save & reopen (Part 3)
  saveLayout(state, storage);
  const { model: restored, source } = loadOrComputeLayout(
    sampleRaw,
    () => {
      throw new Error("Must not re-run auto layout on reopen");
    },
    storage
  );

  assert.equal(source, "saved");
  assert.equal(restored.lifelines.find((l) => l.id === "A").x, 980);
  assert.equal(restored.messages.find((m) => m.id === "occ2").y, 310);

  const altFrag = restored.fragments.find((f) => f.id === "frag_alt_1");
  assert.equal(altFrag.width, 420);
  assert.equal(altFrag.height, 260);

  const userIgnore = restored.fragments.find((f) => f.id === created.fragment.id);
  assert.equal(userIgnore.origin, "user");
  assert.equal(userIgnore.type, "ignore");
  assert.deepEqual(userIgnore.interactions, ["i1"]);

  const genConsider = restored.fragments.find((f) => f.id === "frag_consider_1");
  assert.deepEqual(genConsider.interactions, ["i1", "i2", "i7"]);
});
