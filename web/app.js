import { computeInitialLayout } from "./layout/layoutEngine.js";
import { mountEditor } from "./editor/svgEditor.js";
import {
  deleteSavedLayout,
  loadOrComputeLayout,
  parseImportedJson,
  saveLayout,
  loadLayout, listSavedDiagramIds, saveWindowView, loadWindowView, deleteWindowView,
} from "./persistence/storage.js";
import { BUILTIN_DEMOS } from "./shared/demos.js";
import { makeWindowSpec, resolveWindowModel, restoreViewGeometry } from './editor/windowView.js';
import { makeViewFile, readViewFile, makeViewUrl, readViewUrl, newViewToken } from './editor/portableView.js';

const canvasEl = document.getElementById("diagram-canvas");
const statusEl = document.getElementById("status-text");
const demoSelect = document.getElementById("select-demo");
const addLifelineBtn = document.getElementById("btn-add-lifeline");
const addMessageBtn = document.getElementById("btn-add-message");
const addFragmentBtn = document.getElementById("btn-add-fragment");
const addRefBtn = document.getElementById("btn-add-ref");
const saveBtn = document.getElementById("btn-save");
const resetBtn = document.getElementById("btn-reset");
const exportSvgBtn = document.getElementById("btn-export-svg");
const exportBtn = document.getElementById("btn-export");
const importInput = document.getElementById("input-import");

let currentRaw = null;
let resetModel = null;
let windowSpec = null;
const contextToggle = document.getElementById('external-context-toggle');
const contextPanel = document.getElementById('external-context-panel');
const rootHints = document.querySelector('.hints').textContent;
let viewToken = null;
let editorNavigationOnly = false;

function rememberSelection(id) {
  for (const name of ['sessionStorage', 'localStorage']) {
    try { window[name].setItem('dsd:last-diagram', id); } catch { /* optional storage */ }
  }
}
function lastSelection() {
  for (const name of ['sessionStorage', 'localStorage']) {
    try { const id = window[name].getItem('dsd:last-diagram'); if (id) return id; } catch { /* optional storage */ }
  }
  return null;
}
function downloadJson(data, filename) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url; a.download = filename; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function showContext() {
  const model = editor?.getModel();
  const visible = Boolean(windowSpec && model?.navigation.externalContext);
  contextToggle.hidden = !windowSpec;
  contextToggle.checked = visible;
  document.getElementById('external-context-label').hidden = !windowSpec;
  contextPanel.hidden = !visible;
  if (!windowSpec) return;
  const { context } = windowSpec;
  contextPanel.replaceChildren();
  const lines = [`Interaction: ${model.title || model.diagramId}`, `Referenced from: ${context.parentTitle}`];
  if (context.fragment) lines.push(`Fragment: ${context.fragment}`);
  if (context.bindings.length) lines.push('Participants:', ...context.bindings.map(([child, parent]) => `${child} → ${parent}`));
  for (const line of lines) {
    const div = document.createElement('div');
    div.textContent = line;
    contextPanel.appendChild(div);
  }
}

function mountModel(model) {
  if (editor && editorNavigationOnly !== Boolean(windowSpec)) { editor.destroy(); editor = null; }
  if (!editor) {
    editorNavigationOnly = Boolean(windowSpec);
    editor = mountEditor(canvasEl, model, {
      onChange() { setStatus('Unsaved edits (click Save Layout to persist)', true); },
      onViewChange() { setStatus('Unsaved viewing changes (click Save Layout to persist)', true); },
      onOpenFrame: openFrame,
      navigationOnly: Boolean(windowSpec),
    });
  } else editor.setModel(model);
  showContext();
}

function openFrame(handle, source) {
  const spec = makeWindowSpec(handle, source, windowSpec?.key, { width: canvasEl.clientWidth, height: canvasEl.clientHeight });
  if (!spec) return;
  try {
    const url = makeViewUrl(location.href, newViewToken(), spec);
    // Very large diagrams can exceed browser URL limits; use the same portable
    // view file in another editor window instead of truncating the definition.
    if (url.length > 1_500_000) {
      downloadJson(makeViewFile(spec), `${spec.targetDiagramId}-view.json`);
      setStatus('Large interaction: view JSON downloaded. Open index.html in another window and import it.', hasUnsavedChanges);
      return;
    }
    const child = window.open(url, '_blank', 'popup,width=1150,height=850');
    if (!child) {
      downloadJson(makeViewFile(spec), `${spec.targetDiagramId}-view.json`);
      setStatus('Browser blocked the popup: view JSON downloaded. Allow popups or import it in another index.html window.', hasUnsavedChanges);
    }
  } catch (err) { setStatus(`Could not open interaction: ${err.message}`, hasUnsavedChanges); }
}

contextToggle.addEventListener('change', () => {
  editor?.setExternalContext(contextToggle.checked);
  showContext();
});
let editor = null;
let hasUnsavedChanges = false;

function setStatus(text, isDirty = false) {
  hasUnsavedChanges = isDirty;
  statusEl.textContent = text;
  saveBtn.classList.toggle("is-dirty", isDirty);
}

function resolveDemoRaw(demo) {
  return JSON.parse(JSON.stringify(demo.raw));
}

async function loadDemoById(demoId) {
  const demo = BUILTIN_DEMOS.find((d) => d.id === demoId) || BUILTIN_DEMOS[0];
  currentRaw = resolveDemoRaw(demo);

  const { model, source } = loadOrComputeLayout(currentRaw, computeInitialLayout);

  resetModel = null;
  mountModel(model);
  rememberSelection(demo.id);

  if (source === "saved") {
    const savedTime = model.savedAt ? ` (${new Date(model.savedAt).toLocaleTimeString()})` : "";
    setStatus(`Restored saved layout for "${model.diagramId}"${savedTime}`, false);
  } else {
    const costInfo =
      model.layoutMeta?.cost !== undefined
        ? `, unwanted lifelines: ${model.layoutMeta.cost.unwantedLifelines}`
        : "";
    setStatus(
      `Computed initial layout for "${model.diagramId}" (${model.layoutMeta?.orderingMethod || "auto"}${costInfo})`,
      false
    );
  }
}

function populateDemoSelect() {
  if (!demoSelect) return;
  demoSelect.innerHTML = "";
  for (const demo of BUILTIN_DEMOS) {
    const opt = document.createElement("option");
    opt.value = demo.id;
    opt.textContent = demo.name;
    demoSelect.appendChild(opt);
  }
  for (const id of listSavedDiagramIds()) {
    if (BUILTIN_DEMOS.some(d => d.id === id)) continue;
    const opt = document.createElement('option');
    opt.value = id;
    opt.textContent = `Saved: ${id}`;
    demoSelect.appendChild(opt);
  }
}

async function loadSelection(id) {
  if (BUILTIN_DEMOS.some(d => d.id === id)) return loadDemoById(id);
  const saved = loadLayout(id);
  if (!saved) return loadDemoById(BUILTIN_DEMOS[0].id);
  currentRaw = null;
  resetModel = saved;
  mountModel(saved);
  rememberSelection(id);
  setStatus(`Restored saved layout for "${id}"`);
}

function activateChild(spec, token, importedModel = null) {
  const base = resolveWindowModel(spec);
  windowSpec = spec;
  viewToken = token;
  currentRaw = null;
  resetModel = base;
  demoSelect.hidden = true;
  for (const button of [addLifelineBtn, addMessageBtn, addFragmentBtn, addRefBtn]) button.hidden = true;
  document.querySelector('.hints').textContent = 'Child view: right-click frame boundaries for display · Wheel / Ctrl± to zoom · Drag background to pan · Focus diagram then press 1–3 · Drag visible local elements to adjust their layout';
  const saved = importedModel || loadWindowView(`${spec.key}:${token}`) || loadWindowView(spec.key);
  mountModel(restoreViewGeometry(base, saved));
  document.title = `${base.title || base.diagramId} — Sequence Diagram Editor`;
  setStatus(`Opened interaction "${base.diagramId}"`);
}

async function init() {
  populateDemoSelect();
  const launch = readViewUrl(location.hash);
  if (launch) {
    activateChild(launch.spec, launch.token, loadWindowView(`${launch.spec.key}:${launch.token}`) || launch.model);
    return;
  }
  const id = lastSelection();
  if (id && Array.from(demoSelect.options).some(o => o.value === id)) demoSelect.value = id;
  await loadSelection(demoSelect.value || BUILTIN_DEMOS[0].id);
}

demoSelect?.addEventListener("change", () => {
  loadSelection(demoSelect.value).catch((err) => {
    setStatus(`Failed to load preset: ${err.message}`, hasUnsavedChanges);
  });
});

addLifelineBtn?.addEventListener("click", () => {
  editor?.openAddLifeline();
});

addMessageBtn?.addEventListener("click", () => {
  editor?.openAddMessage();
});

addFragmentBtn?.addEventListener("click", () => {
  editor?.startDrawMode("alt");
});

addRefBtn?.addEventListener("click", () => {
  editor?.startDrawMode("ref");
});

saveBtn.addEventListener("click", () => {
  if (!editor) return;
  try {
    const model = editor.getModel();
    const saved = windowSpec ? saveWindowView(`${windowSpec.key}:${viewToken}`, model) : saveLayout(model);
    if (windowSpec) saveWindowView(windowSpec.key, model);
    else {
      populateDemoSelect();
      demoSelect.value = model.diagramId;
      rememberSelection(model.diagramId);
    }
    setStatus(`Saved "${saved.diagramId}" at ${new Date(saved.savedAt).toLocaleTimeString()}`, false);
  } catch (err) {
    // A file URL may have no storage at all, or its quota may be exhausted.
    const model = editor.getModel();
    downloadJson(windowSpec ? makeViewFile(windowSpec, model) : model,
      `${model.diagramId}-${windowSpec ? 'view' : 'layout'}.json`);
    setStatus('Browser storage unavailable: JSON backup downloaded. Import it to restore this view.', false);
  }
});

resetBtn.addEventListener("click", () => {
  if (!editor || (!currentRaw && !resetModel)) return;
  if (windowSpec) {
    deleteWindowView(`${windowSpec.key}:${viewToken}`); deleteWindowView(windowSpec.key);
    try { history.replaceState(null, '', makeViewUrl(location.href, viewToken, windowSpec)); } catch { /* optional */ }
  }
  else deleteSavedLayout(editor.getModel().diagramId);
  const fresh = currentRaw ? computeInitialLayout(currentRaw) : resetModel;
  mountModel(fresh);
  setStatus(`Reset "${fresh.diagramId}" to automatic layout`, false);
});

exportSvgBtn?.addEventListener("click", () => {
  if (!editor) return;
  const model = editor.getModel();
  const svgString = editor.exportSvg();
  const blob = new Blob([svgString], { type: "image/svg+xml;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${model.diagramId || "diagram"}.svg`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  setStatus(`Exported ${a.download}`, hasUnsavedChanges);
});

exportBtn.addEventListener("click", () => {
  if (!editor) return;
  const model = editor.getModel();
  const filename = `${model.diagramId || 'diagram'}-${windowSpec ? 'view' : 'layout'}.json`;
  downloadJson(windowSpec ? makeViewFile(windowSpec, model) : model, filename);
  setStatus(`Exported ${filename}`, hasUnsavedChanges);
});

importInput.addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file || !editor) return;
  try {
    const text = await file.text();
    const portable = readViewFile(JSON.parse(text));
    if (portable) {
      const token = newViewToken();
      activateChild(portable.spec, token, portable.model);
      try { const url = makeViewUrl(location.href, token, portable.spec, portable.model); if (url.length <= 1_500_000) history.replaceState(null, '', url); } catch { /* importing still works without history access */ }
      return;
    }
    const { model, source } = parseImportedJson(text, computeInitialLayout);
    if (windowSpec) {
      windowSpec = null; viewToken = null;
      demoSelect.hidden = false;
      for (const button of [addLifelineBtn, addMessageBtn, addFragmentBtn, addRefBtn]) button.hidden = false;
      document.title = 'UML Sequence Diagram Editor';
      document.querySelector('.hints').textContent = rootHints;
      try { history.replaceState(null, '', location.href.split('#')[0]); } catch { /* optional */ }
    }
    currentRaw = source === 'imported-raw' ? JSON.parse(text) : null;
    resetModel = model;
    mountModel(model);
    setStatus(
      source === "imported-layout"
        ? `Imported saved layout "${model.diagramId}" (not yet saved to browser storage)`
        : `Imported raw diagram "${model.diagramId}" with auto layout`,
      true
    );
  } catch (err) {
    setStatus(`Import error: ${err.message}`, hasUnsavedChanges);
  } finally {
    importInput.value = "";
  }
});

init().catch((err) => {
  setStatus(`Initialization error: ${err.message}`);
});
