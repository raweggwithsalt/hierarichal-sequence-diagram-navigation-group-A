import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { computeInitialLayout } from "../web/layout/layoutEngine.js";
import {
  addLifeline,
  addMessage,
  addReference,
  createCombinedFragment,
  moveFragment,
  moveFragmentDivider,
  moveLifeline,
  moveMessage,
  updateFragment,
  updateLifeline,
  updateMessage,
} from "../web/editor/editorState.js";
import {
  DEFAULT_HEADER_HEIGHT,
  renderModelToSvgString,
  renderSequenceModel,
} from "../web/renderer/sequenceSvgRenderer.js";
import { createSvgRoot } from "../web/renderer/umlPrimitives.js";
import {
  loadOrComputeLayout,
  parseImportedJson,
  saveLayout,
  serializeLayout,
} from "../web/persistence/storage.js";
import { BUILTIN_DEMOS } from "../web/shared/demos.js";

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

test("renders original sample-raw.json with professional UML 2.5.1 SVG primitives", () => {
  const sampleRaw = JSON.parse(fs.readFileSync(sampleRawPath, "utf-8"));
  const layout = computeInitialLayout(sampleRaw);
  const svgString = renderModelToSvgString(layout);

  // Outer sd diagram frame
  assert.ok(svgString.includes('class="sd-frame"'));
  assert.ok(svgString.includes("sd demo-sequence-1"));

  // Professional UML lifelines & pentagon combined fragments
  assert.ok(svgString.includes('data-lifeline-id="A"'));
  assert.ok(svgString.includes('data-operator="alt"'));
  assert.ok(svgString.includes('data-operator="par"'));
  assert.ok(svgString.includes('data-operator="ignore"'));
  assert.ok(svgString.includes('data-operator="consider"'));

  // Ignore / consider formatted with UML curly braces
  assert.ok(svgString.includes("{i3, i7}"));
  assert.ok(svgString.includes("{i1, i2}"));

  // Messages rendered as UML messages with filled arrowheads
  assert.ok(svgString.includes('data-message-type="synchronous"'));
  assert.ok(svgString.includes("<polygon"));
});

test("renders all 8 UML 2.5.1 message types, actor/stereotype lifelines, activations, operand dividers, and ref frames", () => {
  const showcaseDemo = BUILTIN_DEMOS.find((d) => d.id === "uml-25-showcase");
  assert.ok(showcaseDemo);

  const layout = computeInitialLayout(showcaseDemo.raw);
  const svgString = renderModelToSvgString(layout);

  // All 8 UML message types present in the rendered SVG
  for (const msgType of [
    "found",
    "synchronous",
    "self",
    "create",
    "asynchronous",
    "reply",
    "destroy",
    "lost",
  ]) {
    assert.ok(
      svgString.includes(`data-message-type="${msgType}"`),
      `Expected SVG to include message type "${msgType}"`
    );
  }

  // Actor & stereotypes
  assert.ok(svgString.includes('data-role="actor"'));
  assert.ok(svgString.includes("«control»"));
  assert.ok(svgString.includes("«boundary»"));
  assert.ok(svgString.includes("«entity»"));

  // Activation bars, operand dividers, guard labels, destroy cross, and ref box
  assert.ok(svgString.includes('class="uml-activation activation-bar"'));
  assert.ok(svgString.includes('class="uml-operand-divider"'));
  assert.ok(svgString.includes("[valid]"));
  assert.ok(svgString.includes("[else]"));
  assert.ok(svgString.includes('class="uml-destroy-cross"'));
  assert.ok(svgString.includes('class="dsd-reference interaction-reference"'));
  assert.ok(svgString.includes("FlushAuditMetrics"));
});

test("moving lifelines and messages dynamically updates professionally rendered UML coordinates", () => {
  const showcaseDemo = BUILTIN_DEMOS.find((d) => d.id === "uml-25-showcase");
  let model = computeInitialLayout(showcaseDemo.raw);

  // 1. Move a lifeline horizontally -> generated fragments & anchored refs follow
  const origWorkerX = model.lifelines.find((l) => l.id === "Worker").x;
  model = moveLifeline(model, "Worker", origWorkerX + 180);
  assert.equal(model.lifelines.find((l) => l.id === "Worker").x, origWorkerX + 180);

  // 2. Move a create message vertically -> created lifeline header lowers to follow it
  const createMsg = model.messages.find((m) => m.type === "create");
  model = moveMessage(model, createMsg.id, createMsg.y + 40);
  const movedCreateY = model.messages.find((m) => m.id === createMsg.id).y;

  const svg = createSvgRoot(960, 540, "test", null);
  const rendered = renderSequenceModel(svg, model, { interactive: true });
  const workerEntry = rendered.lifelines.get("Worker");
  const workerHeaderRect = workerEntry.headerGroup.children.find((c) => c.localName === "rect");
  const expectedHeaderY = Math.round(movedCreateY - DEFAULT_HEADER_HEIGHT / 2);
  assert.equal(Number(workerHeaderRect.getAttribute("y")), expectedHeaderY);

  // 3. Move a message inside a generated fragment vertically -> fragment expands to enclose it
  const altFragBefore = model.fragments.find((f) => f.id === "frag_alt_result");
  const errMsg = model.messages.find((m) => m.id === "m_reply_err");
  const targetY = altFragBefore.y + altFragBefore.height + 60;
  model = moveMessage(model, errMsg.id, targetY);
  const altFragAfter = model.fragments.find((f) => f.id === "frag_alt_result");
  assert.ok(altFragAfter.y + altFragAfter.height >= targetY + 24);

  // 4. Move fragment & drag operand divider
  const origDivY = altFragAfter.dividers[0];
  model = moveFragment(model, "frag_alt_result", 10, 20);
  assert.equal(model.fragments.find((f) => f.id === "frag_alt_result").dividers[0], origDivY + 20);

  model = moveFragmentDivider(model, "frag_alt_result", 0, origDivY + 35);
  assert.equal(model.fragments.find((f) => f.id === "frag_alt_result").dividers[0], origDivY + 35);
});

test("interactive creation/editing of lifelines, messages, fragments, and refs persists cleanly", () => {
  const storage = createMemoryStorage();
  const loginDemo = BUILTIN_DEMOS.find((d) => d.id === "login-retry-flow");
  let model = computeInitialLayout(loginDemo.raw);

  // Add a new lifeline, message, combined fragment, and interaction reference
  ({ model } = addLifeline(model, { id: "Cache", label: "Redis Cache", role: "database" }));
  ({ model } = addMessage(model, {
    interaction: "cacheSet",
    label: "set(token, ttl)",
    sender: "AuthService",
    receiver: "Cache",
    type: "asynchronous",
    guard: "ok",
  }));
  ({ model } = createCombinedFragment(model, {
    type: "opt",
    x1: 200,
    y1: 250,
    x2: 520,
    y2: 360,
    guard: "cacheEnabled",
  }));
  ({ model } = addReference(model, {
    label: "AuditLog",
    x1: 80,
    y1: 420,
    x2: 400,
    y2: 480,
    lifelineIds: ["Client", "AuthService"],
  }));

  // Update elements
  model = updateLifeline(model, "Cache", { role: "entity" });
  const newMsg = model.messages.find((m) => m.interaction === "cacheSet");
  model = updateMessage(model, newMsg.id, { type: "reply" });
  const optFrag = model.fragments.find((f) => f.type === "opt" && f.origin === "user");
  model = updateFragment(model, optFrag.id, {
    type: "alt",
    operands: [{ guard: "hit" }, { guard: "miss" }],
  });

  // Save and restore without re-running auto-layout
  saveLayout(model, storage);
  const { model: restored, source } = loadOrComputeLayout(
    loginDemo.raw,
    () => {
      throw new Error("Should restore saved layout without recomputing");
    },
    storage
  );
  assert.equal(source, "saved");
  assert.equal(restored.lifelines.find((l) => l.id === "Cache").role, "entity");
  assert.equal(restored.messages.find((m) => m.interaction === "cacheSet").type, "reply");
  assert.equal(restored.fragments.find((f) => f.id === optFrag.id).dividers.length, 1);
  assert.ok(restored.references.some((r) => r.label === "AuditLog"));

  // JSON export/import round-trip
  const imported = parseImportedJson(serializeLayout(restored), computeInitialLayout);
  assert.equal(imported.source, "imported-layout");
  const svgOut = renderModelToSvgString(imported.model);
  assert.ok(svgOut.includes("Redis Cache"));
  assert.ok(svgOut.includes("AuditLog"));
  assert.ok(svgOut.includes("[hit]"));
  assert.ok(svgOut.includes("[miss]"));
});
