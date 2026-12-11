# Diagram Data Model Specification

All three modules (**Part 1: Layout Engine**, **Part 2: Interactive Editor**, **Part 3: Persistence & App Shell**) share this JSON contract.

## 1. `RawDiagram` (Input to Layout Engine)

```json
{
  "diagramId": "example1",
  "lifelines": ["A", "B", "C", "D", "E", "F"],
  "messages": [
    {
      "id": "occ1",
      "interaction": "i1",
      "sender": "A",
      "receiver": "B"
    }
  ],
  "fragments": [
    {
      "id": "frag1",
      "type": "alt",
      "origin": "generated",
      "messageIds": ["occ1", "occ2"],
      "lifelineIds": [],
      "interactions": [],
      "label": "alt"
    }
  ]
}
```

### Field Notes
- `lifelines`: Array of string IDs (`"A"`) or objects `{ "id": "A", "label"?: "Actor A" }`.
- `messages`:
  - `id`: Unique **message occurrence** ID (the same `interaction` may appear multiple times).
  - `interaction`: Process-algebra interaction identifier (e.g. `"i1"`).
  - `sender`, `receiver`: Lifeline IDs.
- `fragments`:
  - `id`: Unique fragment ID.
  - `type`: `"alt" | "par" | "loop" | "opt" | "break" | "neg" | "critical" | "assert" | "ignore" | "consider"`.
  - `origin`: `"generated"` (from process algebra / initial diagram) or `"user"` (drawn interactively).
  - `messageIds`: Optional array of message occurrence IDs enclosed by this fragment.
  - `lifelineIds`: Optional explicit lifeline IDs (useful if a fragment has no messages yet).
  - `interactions`: Array of interaction names (used especially by `"ignore"` and `"consider"` fragments).
  - `label`: Optional display label.

---

## 2. `LayoutModel` (Output of Layout Engine / Input & Output of Editor & Persistence)

```json
{
  "diagramId": "example1",
  "lifelines": [
    { "id": "C", "x": 100 },
    { "id": "D", "x": 260 },
    { "id": "E", "x": 420 },
    { "id": "A", "x": 580 },
    { "id": "B", "x": 740 },
    { "id": "F", "x": 900 }
  ],
  "messages": [
    {
      "id": "occ1",
      "interaction": "i1",
      "sender": "A",
      "receiver": "B",
      "y": 120
    }
  ],
  "fragments": [
    {
      "id": "frag1",
      "type": "alt",
      "origin": "generated",
      "x": 540,
      "y": 88,
      "width": 400,
      "height": 116,
      "messageIds": ["occ1", "occ2"],
      "interactions": []
    }
  ],
  "layoutMeta": {
    "orderingMethod": "exhaustive",
    "cost": {
      "total": 12,
      "fragmentWidth": 4,
      "messageLength": 4,
      "unwantedLifelines": 0
    }
  }
}
```

---

## 3. Module Integration Contract

- **Part 1 (`web/layout/layoutEngine.js`)**:
  - `computeInitialLayout(rawDiagram, config?) -> LayoutModel`
- **Part 2 (`web/editor/...`)**:
  - Renders `LayoutModel` in SVG, mutates/produces updated `LayoutModel` on drag, resize, right-click `ignore`/`consider` creation, and interaction-list edits.
- **Part 3 (`web/persistence/...` + `index.html`)**:
  - Calls `computeInitialLayout(rawDiagram)` only when no saved `LayoutModel` exists for `diagramId` (or when the user explicitly clicks Reset Layout).
  - Restores saved `LayoutModel` directly on reopen without re-running initial layout.

---

## 4. Backward-Compatible UML 2.5.1 Extensions (Stage 1 Integration)

All existing `RawDiagram` and `LayoutModel` files remain 100% valid without modification. Optional UML 2.5.1 fields supported by the unified renderer (`web/renderer/sequenceSvgRenderer.js`) and interactive editor:

- Top-level: `title?: string`, `showFrame?: boolean` (defaults to `true`, renders `sd <title>`), `activations?: Array`, `references?: Array`, `notes?: Array`.
- `lifelines[]`: `role?: "participant" | "actor" | "boundary" | "control" | "entity" | "database"`, `headerWidth?: number`.
- `messages[]`: `type?: "synchronous" | "asynchronous" | "reply" | "self" | "create" | "destroy" | "found" | "lost"`, `label?: string`, `guard?: string`, `side?: "left" | "right"`.
- `fragments[]`: supports all 12 UML operators (`alt`, `par`, `loop`, `opt`, `break`, `critical`, `neg`, `assert`, `ignore`, `consider`, `strict`, `seq`), plus optional `guard?: string`, `operands?: Array<{ guard?: string, messageIds?: string[], dividerY?: number }>`, `dividers?: number[]`.
- `references[]`: `{ id, label, x, y, width, height, lifelineIds? }` (UML `ref` interaction use frame).
- `activations[]`: `{ id?, lifeline, startMessageId?, endMessageId?, startY?, endY?, level? }`.
- `notes[]`: `{ id, text, x, y, width, height, targetLifeline? }`.

---

## 5. Hierarchical navigation extension (optional)

Existing raw diagrams and saved layouts remain valid. A root diagram may supply a flat registry of **existing** named definitions. The registry is not a new process-algebra parser and the editor does not create links or bindings.

```json
{
  "diagramId": "ProcessOrder",
  "lifelines": ["Order", "Payment"],
  "messages": [],
  "fragments": [],
  "references": [{
    "id": "ref-payment-1",
    "label": "ProcessPayment",
    "targetDiagramId": "ProcessPayment",
    "lifelineIds": ["Order", "Payment"],
    "participantBindings": { "Processor": "Payment", "Client": "Order" },
    "x": 40, "y": 120, "width": 980, "height": 580
  }],
  "interactionDefinitions": {
    "ProcessPayment": {
      "diagramId": "ProcessPayment",
      "lifelines": ["Client", "Processor"],
      "messages": [{ "id": "p1", "interaction": "pay", "sender": "Client", "receiver": "Processor" }],
      "fragments": []
    }
  }
}
```

- `interactionDefinitions`: optional object keyed by `diagramId`. Each value is a `RawDiagram` or previously positioned `LayoutModel`; place all definitions in the root registry, not in nested registries. Use stable unique IDs within each diagram. Raw child definitions are initially laid out by `computeInitialLayout`; saved child layouts are reused.
- `references[].targetDiagramId`: exact ID of an existing definition, not a display label. Old `label`/`target` values remain labels only. An unresolved target remains a reference placeholder; opening it is disabled. A linked raw reference with no height gets a 580-unit initial height; supply suitable expanded `x`, `y`, `width`, `height` in test data. Existing positioned frames are not resized by navigation.
- `references[].participantBindings`: child-lifeline ID → parent-lifeline ID. Only supplied, resolvable IDs are shown. `lifelineIds` continues to identify the parent participants crossed by the reference. No automatic participant binding is performed.
- `fragments[].parentFragmentId` and `references[].parentFragmentId`: optional enclosing fragment ID in the same definition. Explicit `null` declares a top-level fragment. If a fragment has no explicit parent, the closest strict superset of message IDs is used, following the existing layout convention. Equal membership requires explicit parent IDs. Invalid parent links and cycles are ignored. References are not assigned to fragments by visual overlap.
- `notes[].parentFragmentId`, `activations[].parentFragmentId`: optional explicit membership. Activation bars whose two message endpoints share a fragment are also considered part of that fragment. Other notes and activations remain independent.

### Saved layout and viewing state

The expanded geometry is the original `LayoutModel` geometry. Collapse, compact rendering, fading, hiding and depth selection derive temporary display geometry without overwriting it. `navigation` is an optional sibling of the diagram data:

```json
{
  "navigation": {
    "frames": {
      "[[\"diagram\",\"ProcessOrder\"],[\"ref\",\"ref-payment-1\"]]": "compact"
    },
    "depth": 3,
    "viewport": { "zoom": 1.25, "panX": -30, "panY": 15 },
    "externalContext": true,
    "localLayouts": {}
  }
}
```

`frames` keys are serialized occurrence paths containing the root diagram ID, containing fragments and reference occurrence IDs. Modes: `expanded`, `collapsed`, `faded`, `hidden`, `compact`. The `compact` mode is the compact setting. `depth: null` means no global depth override (default); `1`, `2`, `3` collapse frames at and beyond that depth. Pressing a depth hotkey clears manual mode overrides; users can then override individual frames again. `localLayouts` stores the saved child layouts by definition ID, including the original expanded geometry. Zoom and pan are independent of depth. Collapsed frames keep the parent lifeline span but reduce their height; compact children fit inside the frame at a reduced scale. Shared parent lifeline stems remain part of the outer diagram. Child layouts are not generated again on navigation.

The root view is saved in the original `dsd:layout:<diagramId>` key. Child windows use separate `dsd:view:` keys based on occurrence and window token; the last saved occurrence view is reused when reopened from the parent. A launch snapshot of the existing registry is transported in an encoded URL fragment on `index.html`, independent of opener access or storage availability. The fragment is not sent to a server. A portable `dsd-child-view-v1` JSON envelope (`kind`, `spec`, `model`) carries the same target definition ID, source registry, external context and optional saved layout. The editor uses it for exports and fallback saves/launches when file-URL storage is blocked, a popup is blocked, or the launch URL is too large. Root LayoutModel JSON remains unchanged. The new window resolves its definition by ID and restores view geometry by element ID; it does not allocate another behavioral definition. Child-window views have independent pan, zoom and depth and allow local geometry editing, not behavioral creation/deletion. There is no live inter-window synchronization. Older JSON files without `navigation` use default viewing settings.

The renderer stops cyclic reference expansion with a visible notice; the reference can still be opened as a separate view. The maximum inline reference recursion is 40 definitions as a defensive limit. The zoom range is 5%–6400%. Extremely crowded or undersized pre-positioned frames may overlap or require zooming; the editor does not reflow surrounding messages.
