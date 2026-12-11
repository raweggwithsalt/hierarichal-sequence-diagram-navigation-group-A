import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { BUILTIN_DEMOS, HIERARCHY_DEMO } from '../web/shared/demos.js';
import { computeInitialLayout } from '../web/layout/layoutEngine.js';
import { prepareNavigation, changeDepth } from '../web/editor/hierarchyState.js';
import { makeWindowSpec, resolveWindowModel, restoreViewGeometry } from '../web/editor/windowView.js';
import { makeViewFile, readViewFile, makeViewUrl, readViewUrl } from '../web/editor/portableView.js';
import { loadLayout, listSavedDiagramIds, loadOrComputeLayout, saveLayout } from '../web/persistence/storage.js';
import { renderSequenceModel } from '../web/renderer/sequenceSvgRenderer.js';
import { createSvgRoot } from '../web/renderer/umlPrimitives.js';

const root = () => prepareNavigation(computeInitialLayout(HIERARCHY_DEMO));
function spec() {
  const model = root();
  const output = renderSequenceModel(createSvgRoot(960,540), model);
  return makeWindowSpec(output.frameHandles.find(h => h.frame.id === 'payment-ref'), model, null, {width: 960,height:540});
}
test('all four presets embedded; first matches original JSON', () => {
  assert.equal(BUILTIN_DEMOS.length, 4);
  assert.deepEqual(BUILTIN_DEMOS[0].raw, JSON.parse(readFileSync(new URL('../web/shared/sample-raw.json',import.meta.url),'utf8')));
  for (const demo of BUILTIN_DEMOS) assert.equal(computeInitialLayout(demo.raw).diagramId,demo.id);
});
test('file URL launch round-trips the same definition and mappings, not storage or opener', () => {
  const original = spec();
  const href = makeViewUrl('file:///C:/My%20Project/index.html','window-1',original);
  const url = new URL(href);
  assert.equal(url.protocol,'file:'); assert.equal(url.pathname,'/C:/My%20Project/index.html');
  const launch = readViewUrl(url.hash);
  assert.equal(launch.token,'window-1'); assert.deepEqual(launch.spec,original);
  const model = resolveWindowModel(launch.spec);
  assert.equal(model.diagramId,'payment'); assert.deepEqual(launch.spec.context.bindings,[['Processor','Payment'],['Gateway','Bank']]);
});
test('portable child backup restores geometry, mode, zoom, depth and external context', () => {
  const launch = spec(); const child = resolveWindowModel(launch);
  const saved = structuredClone(child); saved.messages[0].y += 15;
  saved.navigation = changeDepth(saved.navigation,2);
  saved.navigation.viewport = {zoom:2,panX:23,panY:-45}; saved.navigation.externalContext=false;
  const file = readViewFile(JSON.parse(JSON.stringify(makeViewFile(launch,saved))));
  const restored = restoreViewGeometry(resolveWindowModel(file.spec), file.model);
  assert.equal(restored.messages[0].y,saved.messages[0].y);
  assert.deepEqual(restored.navigation,saved.navigation);
  assert.equal(launch.source.diagramId,'hierarchy-order');
});
test('blocked browser storage cannot stop initialization and save failure is explicit', () => {
  const old = Object.getOwnPropertyDescriptor(globalThis,'localStorage');
  Object.defineProperty(globalThis,'localStorage',{configurable:true,get(){throw new Error('blocked');}});
  try {
    assert.equal(loadLayout('hierarchy-order'),null); assert.deepEqual(listSavedDiagramIds(),[]);
    assert.equal(loadOrComputeLayout(HIERARCHY_DEMO,computeInitialLayout).source,'computed');
    assert.throws(()=>saveLayout(root()),/blocked/);
  } finally { if(old) Object.defineProperty(globalThis,'localStorage',old); else delete globalThis.localStorage; }
});
test('HTML uses a relative classic script and relative styles', () => {
  const html=readFileSync(new URL('../index.html',import.meta.url),'utf8');
  assert.match(html,/<script src="\.\/web\/app\.bundle\.js"><\/script>/);
  assert.doesNotMatch(html,/type="module"|(?:href|src)="\//);
  const bundle=readFileSync(new URL('../web/app.bundle.js',import.meta.url),'utf8');
  assert.doesNotMatch(bundle,/\bfetch\s*\(/);
});
