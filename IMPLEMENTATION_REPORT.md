# Hierarchical Sequence Diagram Navigation — revised offline implementation report

Basis: all 15 sections and the acceptance table of `TaskHierarchicalSequenceDiagramNavigation_A.docx`; repository snapshot previously delivered as `dynamic_sequence_diagrams-hierarchical-navigation.zip`. The original main-branch archive and its existing tests are retained as the starting point. This revision also satisfies the requested direct `file://` entry point. No GitHub commit/push was performed.

## 1. Design and actual changed files

The existing model, initial layout, SVG drawing primitives, editor interactions and persistence modules remain in place. Navigation is presentation-only. An optional hierarchy contract supplies `targetDiagramId`, `interactionDefinitions`, `participantBindings` and explicit `parentFragmentId` where needed; no participant bindings or behavioral definitions are inferred or created by navigation. The `navigation` object records modes by stable occurrence paths, depth, zoom/pan, external-context flag and saved local layouts; existing layout coordinates are not overwritten during navigation. Older diagrams continue to work.

| Path | Role / change in this revision |
|---|---|
| `index.html` | Relative classic `<script src="./web/app.bundle.js"></script>` replaces ES-module entry point. Stylesheets already use relative paths. |
| `web/app.bundle.js` | Generated classic-script bundle of 15 existing/source modules; included for direct launch. |
| `scripts/build-offline.cjs`, `package.json` | Reproducible build and stale-bundle check, using TypeScript 5.8.3 as a developer-only dependency. |
| `web/shared/demos.js` | All four demos embedded, including exact original `sample-raw.json`; no fetch. Original JSON stays available for imports and tests. |
| `web/app.js` | Storage-safe initialization, fragment-based child launches, portable import/export and save fallback. Browser file picker and Blob export remain entirely local. |
| `web/editor/portableView.js` | Encodes/decodes child-view URL fragments and validates portable child JSON envelopes. |
| `web/persistence/storage.js` | Safe default-storage reads/listing/deletion; write failures are surfaced to the application for portable download. |
| `web/editor/hierarchyState.js`, `web/editor/viewport.js`, `web/editor/windowView.js` | Existing navigation state, geometry, transformations and definition-ID resolution from previous implementation; reused unchanged. |
| `web/renderer/sequenceSvgRenderer.js`, `web/editor/svgEditor.js`, `web/editor/interactionModal.js`, `web/layout/layoutEngine.js` | Existing recursive renderer, viewport/event routing, mode-specific menus and initial layout metadata support; reused unchanged in this revision. |
| `tests/offline.test.js`, `tests/browser_navigation.py` | Five new offline regression tests; direct-file browser test default, fixed ambiguous selectors and viewport-sensitive drag test, added embedded harness, portable fallback and export checks. |
| `README_OFFLINE.md`, `USER_MANUAL.md`, `web/shared/DATA_MODEL.md`, `IMPLEMENTATION_REPORT.md` | Direct-use steps, full requirement audit and updated storage/launch semantics. |

No runtime dependencies or network calls are needed. The bundle is generated from the source, not a separate implementation. Rebuild only when developing (`npm install`, `npm run build:offline`). No new layout engine, parser, hierarchy editor, or general-purpose renderer was introduced. The existing unrelated `groupctl` CLI is retained; it requires its own Python/Git dependencies but is not required for website use.

## 2. Full audit of the assignment (sections 1–15)

| Section | Requirement and evidence | Status |
|---|---|---|
| 1 Objective | Existing browser editor supports collapsing, expansion, fading, hiding, scale, pan/zoom, levels, child windows and save/restore. No hierarchy modification by navigation. | Implemented |
| 2 Hierarchy | References and combined fragments, including nested `alt`, `par`, `loop`, `opt`, `neg`, `assert`, use stable occurrence paths. Explicit parents take precedence; older fragment membership uses the existing strict-superset convention. Operators preserved. | Implemented |
| 3 Display modes | `displayBox()` preserves original positions and lifeline span; compact/collapsed heights are smaller; expanded restores original geometry. Faded internal content uses opacity 0.25, hidden content is not rendered, original solid boundary retained. Show Normally restores expanded mode. | DOM + Node checks |
| 4 Context menus | Existing canvas menu remains; nearest visible boundary within four screen pixels selected, deeper frame wins ties. Menu actions depend on mode. | DOM checks + boundary math |
| 5 Recursive display | Existing renderer called recursively for referenced definitions with their cached local layouts; nested combined-fragment transforms and compact scales compose. Uses supplied bindings for local lifeline labels/context; preserves message membership/order. | DOM + Node checks |
| 6 Zoom | Mouse wheel and Ctrl+Plus/Minus scale one viewport group, pointer-centered wheel zoom, no layout recomputation; labels scale with diagram. | DOM + Node checks |
| 7 Pan | Background drag moves viewport only; original lifeline/message drag controls still work. | DOM checks, saved geometry comparison |
| 8 Depth | Focus-aware 1/2/3 for references and fragments; zoom/pan unchanged; manual overrides can follow depth change; typing unaffected. | DOM + Node checks |
| 9 Separate windows | Existing `index.html` with target ID and original registry snapshot in fragment. Distinct window token and viewport state. External context comes from actual supplied mappings, can toggle and persist. No semantic copy created; local layout view only. | DOM transport/context checks + Node; real popup pending |
| 10 Persistence | Stable model path identity, mode including compact, original geometry, internal layouts, current diagram ID, zoom/pan/depth/context. Root storage and distinct child-view keys; portable JSON fallback including child context. | DOM with mocked storage + Node; real file storage pending |
| 11 Layout exclusions | Original placement algorithm reused; no automatic rearrangement, gap filling, message crossing optimization or new activation/arrow styles. Navigation tests compare geometry before/after. | Node + DOM checks |
| 12 Other exclusions | No parser/conversion, process-algebra editing, semantics changes, new binding algorithm or sophisticated synchronization. Existing unrelated root editing tools remain intact. | Code audit |
| 13 Acceptance tests | All 18 checks covered below, with original test diagrams plus ref/alt/par/three-level and recursive compact fixtures. | Implemented; actual direct-file run pending |
| 14 Deliverables | All 10 deliverables represented: integrated code, display modes, recursion, mouse pan/zoom, Ctrl zoom, depth keys, child windows, external context, persistence, demonstrations and report. | Included; real browser demo pending |
| 15 Design principle | Navigation preserves lifelines, ordering, definitions and participant relationships without repeated rearrangement. | Node + DOM checks |

## 3. Acceptance table (assignment section 13)

**DOM** means the in-memory Chromium harness executed actual DOM events/rendering, but with embedded assets and simulated storage and popup/download transport. **Node** means the native regression tests cover the model, math or renderer. **Pending** means direct `file://` browser-policy/integration verification is still needed. No file-URL end-to-end pass is claimed.

| # | Acceptance criterion | Evidence |
|---:|---|---|
| 1 | Right-click a hierarchical frame opens display menu | DOM: nearest-boundary click and correct commands. |
| 2 | Collapse ref frame | DOM + Node: compact height, descendants removed. |
| 3 | Collapse alt/par preserves operator | DOM + Node: both operators retained. |
| 4 | Expand restores internals and positions | DOM + Node: dimensions and saved behavioral geometry unchanged. |
| 5 | Fade keeps size | DOM + Node: frame dimensions and internal opacity checked. |
| 6 | Hide keeps size | DOM + Node: descendant visibility and original dimensions checked. |
| 7 | Show Normally | DOM: transition to expanded state. |
| 8 | Expand Compactly | DOM + Node: recursive nested compact modes. |
| 9 | Zoom into compact frame | DOM: internal label bounding-box height increases; visual readability at desired zoom should be demonstrated manually. |
| 10 | Mouse-wheel zoom | DOM + Node: wheel events, transform and pointer-centered math. |
| 11 | Ctrl+Plus / Minus | DOM: key events change viewport. |
| 12 | Drag empty background | DOM: viewport changes; model geometry does not. |
| 13 | Keys 1, 2, 3 | DOM + Node: both types of frame at expected depths. |
| 14 | Depth/zoom independence | DOM + Node: identical viewport across depth changes. |
| 15 | Open reference in new window | Node: file launch URL and definition resolution; DOM: menu constructs launch payload and a second page imports it; real popup pending. |
| 16 | Show External Context | DOM: panel appears and actual Processor → Payment mapping is displayed. |
| 17 | Hide External Context | DOM + Node: panel hides and saved false value restores. |
| 18 | Save and reopen | DOM: simulated persistent storage restart and blocked-storage JSON fallback/root & child import; Node: persisted geometry and view state; real browser file storage/download/reload pending. |

Required fixtures: built-in **4. Hierarchical Order Navigation (ref, alt, par)** with ProcessOrder → ProcessPayment → AuthorizePayment → ContactBank and nested alt/par/loop; `examples/hierarchy-order-raw.json`, `examples/hierarchy-compact-layout.json` (two compact levels), `examples/mixed-hierarchy-layout.json` (ref in alt); corresponding `hierarchy-compact.svg` and `mixed-hierarchy.svg` actual renderer exports. Open and test the three-level example with zoom and keys 1–3. See `README_OFFLINE.md` for the step-by-step demonstration.

## 4. Actual verification

- Original repository: 21 original JavaScript tests retained. Previous implementation: 13 hierarchy regression tests. Revision: 5 offline tests. **39/39 passed**, zero failures, with Node 22.
- `npm run build:offline`, `npm run check:offline`, and `node --check web/app.bundle.js` passed. All four embedded presets compute; the first matches the original JSON. HTML uses relative stylesheet/script paths and the compiled script contains no fetch call.
- `CHROMIUM_PATH=/usr/bin/chromium python tests/browser_navigation.py --embedded` passed. This tests real SVG rendering, click/drag/wheel/keyboard events, nested frame commands, actual file-picker JSON import, root restart using simulated storage, independent child view via captured launch data, blocked-storage save backup, restored root/child settings, and SVG/JSON export blob contents. Existing lifeline/message drag and focus isolation were also checked. Actual browser downloading/opening popups is not simulated as a successful OS operation; only data and event handling were verified.
- `CHROMIUM_PATH=/usr/bin/chromium python tests/browser_navigation.py` attempted the direct file URL but Chromium returned `net::ERR_BLOCKED_BY_ADMINISTRATOR` before loading. This is a restriction in this execution environment. Thus direct filesystem script/style loading, actual popups, browser-local storage across real reloads and actual downloaded files need one final test on an unrestricted local browser. Do not present those as verified until then.
- The Python collaboration CLI was not modified or retested. No actual process-algebra parsing/conversion was added. No GitHub changes pushed.

## 5. Explicit design decisions and limitations

- Existing refs lacking a resolvable target remain graphical placeholders; no contents or bindings are guessed. Teammates must supply the approved optional hierarchy contract. Root editing tools are preserved; child windows are local-geometry and navigation views of existing definitions, not behavioral editing or live synchronization. A combined fragment's Open in New Window focuses the same containing definition instead of fabricating a separate one.
- Collapse/compact reduce height while retaining horizontal lifeline span; surrounding positions remain fixed. Normal expansion fits the supplied expanded frame if the local diagram exceeds it. Shared parent lifeline stems are not separate local lifelines; fragment masks preserve the exterior stems. A compact inline child is inspected in its own window for local geometry editing. Non-normal frames do not accept frame resizing until expanded. The assignment permits small text and overlap; no automatic reflow is added.
- Depth hotkeys reset manual overrides and allow later manual changes. Inline cycles show a notice; recursion capped at 40 references. Zoom limited to 0.05–64. These are defensive implementation choices.
- File-URL browser storage is implementation-dependent. When unavailable or full, the editor runs and Save Layout downloads root or child JSON instead of promising automatic persistence. Import that file to reopen. Export JSON always provides a portable backup. A child view's URL fragment transports a read-only launch snapshot by existing ID; no server required. Very large snapshots (over 1.5 million URL characters) or blocked popups use downloadable child-view JSON; open a separate `index.html` window and import it. Local browser policy can block file access, popups or downloads; this cannot be overridden by a web app.

## 6. Direct-file test instructions

Extract the whole ZIP and open `index.html` in a current Chrome/Edge browser. No server, Node, Python, npm install, or build step for use. Keep `web/` beside the HTML file. Execute the manual checklist in `README_OFFLINE.md`. Optional automated direct-file test: install Playwright (`python -m pip install playwright`, `python -m playwright install chromium`), then run `python tests/browser_navigation.py`. For development, `npm test` verifies the 39 Node checks; regenerate bundle only after modifying source with `npm install` and `npm run build:offline`.
