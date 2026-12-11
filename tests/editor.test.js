import test from "node:test";
import assert from "node:assert/strict";

import {
  addFragmentInteraction,
  createUserFragment,
  deleteUserFragment,
  moveFragment,
  moveLifeline,
  moveMessage,
  removeFragmentInteraction,
  resizeFragment,
} from "../web/editor/editorState.js";

function makeSampleLayout() {
  return {
    diagramId: "editor-test",
    lifelines: [
      { id: "A", x: 100 },
      { id: "B", x: 260 },
      { id: "C", x: 420 },
    ],
    messages: [
      { id: "occ1", interaction: "i1", sender: "A", receiver: "B", y: 120 },
      { id: "occ2", interaction: "i2", sender: "B", receiver: "C", y: 180 },
    ],
    fragments: [
      {
        id: "frag_gen_1",
        type: "ignore",
        origin: "generated",
        x: 60,
        y: 88,
        width: 240,
        height: 116,
        messageIds: ["occ1"],
        interactions: ["i3", "i7"],
      },
      {
        id: "frag_user_1",
        type: "consider",
        origin: "user",
        x: 200,
        y: 100,
        width: 220,
        height: 120,
        messageIds: [],
        interactions: ["i1"],
      },
    ],
  };
}

test("moveLifeline reorders lifelines by x and updates generated fragment bounds only", () => {
  const base = makeSampleLayout();
  const next = moveLifeline(base, "A", 500);

  assert.deepEqual(
    next.lifelines.map((l) => l.id),
    ["B", "C", "A"]
  );
  const gen = next.fragments.find((f) => f.id === "frag_gen_1");
  // occ1 connects A(500) and B(260): x = 260 - 40 = 220, width = (500 - 260) + 80 = 320
  assert.equal(gen.x, 220);
  assert.equal(gen.width, 320);

  const user = next.fragments.find((f) => f.id === "frag_user_1");
  assert.equal(user.x, 200);
  assert.equal(user.width, 220);
});

test("moveMessage updates y without changing sender, receiver, or interaction", () => {
  const base = makeSampleLayout();
  const next = moveMessage(base, "occ1", 250);
  const msg = next.messages.find((m) => m.id === "occ1");
  assert.equal(msg.y, 250);
  assert.equal(msg.sender, "A");
  assert.equal(msg.receiver, "B");
  assert.equal(msg.interaction, "i1");

  const clamped = moveMessage(base, "occ1", 10);
  assert.equal(clamped.messages[0].y, 80);
});

test("moveFragment and resizeFragment respect minimum coordinates and dimensions", () => {
  const base = makeSampleLayout();
  const moved = moveFragment(base, "frag_user_1", -300, -200);
  const mf = moved.fragments.find((f) => f.id === "frag_user_1");
  assert.equal(mf.x, 10);
  assert.equal(mf.y, 10);

  const resized = resizeFragment(base, "frag_user_1", { width: 20, height: 15 });
  const rf = resized.fragments.find((f) => f.id === "frag_user_1");
  assert.equal(rf.width, 80);
  assert.equal(rf.height, 50);
});

test("createUserFragment normalizes reverse drag coordinates and rejects invalid types", () => {
  const base = makeSampleLayout();
  const { model: next, fragment } = createUserFragment(base, {
    type: "ignore",
    x1: 400,
    y1: 300,
    x2: 150,
    y2: 120,
  });

  assert.equal(fragment.origin, "user");
  assert.equal(fragment.type, "ignore");
  assert.equal(fragment.x, 150);
  assert.equal(fragment.y, 120);
  assert.equal(fragment.width, 250);
  assert.equal(fragment.height, 180);
  assert.deepEqual(fragment.interactions, []);
  assert.equal(next.fragments.length, 3);

  assert.throws(() => {
    createUserFragment(base, { type: "alt", x1: 50, y1: 50, x2: 200, y2: 200 });
  });
});

test("addFragmentInteraction and removeFragmentInteraction work on both generated and user fragments", () => {
  let state = makeSampleLayout();

  // Generated fragment
  state = addFragmentInteraction(state, "frag_gen_1", " i9 ");
  state = addFragmentInteraction(state, "frag_gen_1", "i3"); // duplicate ignored
  state = addFragmentInteraction(state, "frag_gen_1", "   "); // blank ignored
  state = removeFragmentInteraction(state, "frag_gen_1", "i7");
  assert.deepEqual(
    state.fragments.find((f) => f.id === "frag_gen_1").interactions,
    ["i3", "i9"]
  );

  // User fragment
  state = addFragmentInteraction(state, "frag_user_1", "i2");
  state = removeFragmentInteraction(state, "frag_user_1", "i1");
  assert.deepEqual(
    state.fragments.find((f) => f.id === "frag_user_1").interactions,
    ["i2"]
  );
});

test("deleteUserFragment removes user fragments but preserves generated fragments", () => {
  let state = makeSampleLayout();
  state = deleteUserFragment(state, "frag_gen_1");
  assert.equal(state.fragments.length, 2);

  state = deleteUserFragment(state, "frag_user_1");
  assert.equal(state.fragments.length, 1);
  assert.equal(state.fragments[0].id, "frag_gen_1");
});
