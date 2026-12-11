import test from 'node:test';
import assert from 'node:assert/strict';
import { computeInitialLayout } from '../web/layout/layoutEngine.js';
import { HIERARCHY_DEMO } from '../web/shared/demos.js';
import { prepareNavigation, framePath, rootPath, frameKey, changeMode, changeDepth,
  displayBox, fragmentHierarchy, effectiveMode, fitContent } from '../web/editor/hierarchyState.js';
import { renderSequenceModel, renderModelToSvgString } from '../web/renderer/sequenceSvgRenderer.js';
import { createSvgRoot } from '../web/renderer/umlPrimitives.js';
import { zoomAt, boundaryDistance } from '../web/editor/viewport.js';
import { saveLayout, loadLayout, saveWindowView, loadWindowView } from '../web/persistence/storage.js';

const create = () => prepareNavigation(computeInitialLayout(HIERARCHY_DEMO));
const refPath = model => framePath(rootPath(model), 'ref', 'payment-ref');
const altPath = model => framePath(rootPath(model), 'fragment', 'order-alt');
const render = model => renderSequenceModel(createSvgRoot(960, 540), model);
const behavior = ({ navigation, ...model }) => model;

function setMode(model, path, mode) { model.navigation = changeMode(model.navigation, path, mode); }
function memoryStorage() { const data = new Map(); return { setItem: (k,v)=>data.set(k,v), getItem:k=>data.get(k) ?? null, removeItem:k=>data.delete(k) }; }

test('optional hierarchy contract preserves target and supplied participant bindings', () => {
  const model = create();
  assert.equal(model.references[0].targetDiagramId, 'payment');
  assert.deepEqual(model.references[0].participantBindings, { Processor: 'Payment', Gateway: 'Bank' });
  assert.equal(model.navigation.localLayouts.payment.diagramId, 'payment');
  assert.equal(model.navigation.localLayouts.payment.references[0].targetDiagramId, 'authorize');
  assert.equal(model.fragments[1].parentFragmentId, 'order-alt');
  assert.deepEqual(model.interactionDefinitions, HIERARCHY_DEMO.interactionDefinitions);
});

test('collapse preserves behavior, frame width, operator and saved expanded geometry', () => {
  const model = create(); const before = structuredClone(behavior(model));
  setMode(model, refPath(model), 'collapsed'); setMode(model, altPath(model), 'collapsed');
  const output = render(model);
  const ref = output.frameHandles.find(f=>f.frame.id==='payment-ref');
  const alt = output.frameHandles.find(f=>f.frame.id==='order-alt');
  assert.equal(+ref.border.getAttribute('width'), model.references[0].width);
  assert.equal(+ref.border.getAttribute('height'), 38);
  assert.equal(alt.border.parentNode.getAttribute('data-operator'), 'alt');
  assert.equal(output.messages.size, 0);
  assert.ok(!output.frameHandles.some(f=>f.frame.id==='authorize-ref' || f.frame.id==='order-par'));
  assert.deepEqual(behavior(model), before);
  setMode(model, altPath(model), 'expanded'); setMode(model, refPath(model), 'expanded');
  assert.equal(render(model).messages.size, model.messages.length);
  assert.equal(+render(model).frameHandles.find(f=>f.frame.id==='payment-ref').border.getAttribute('height'), before.references[0].height);
});

test('fade and hide preserve geometry; fade only content, hide descendants', () => {
  const model = create();
  setMode(model, altPath(model), 'faded'); setMode(model, refPath(model), 'faded');
  const output = render(model);
  assert.equal(output.messages.get('m1').getAttribute('opacity'), '0.25');
  assert.equal(+output.frameHandles.find(f=>f.frame.id==='order-alt').border.getAttribute('height'), model.fragments[0].height);
  assert.match(renderModelToSvgString(model), /class="dsd-nested-interaction"[^>]*opacity="0.25"/);
  setMode(model, altPath(model), 'hidden'); setMode(model, refPath(model), 'hidden');
  const hidden = render(model);
  assert.equal(hidden.messages.size, 0);
  assert.equal(+hidden.frameHandles.find(f=>f.frame.id==='payment-ref').border.getAttribute('height'), model.references[0].height);
  assert.ok(!hidden.frameHandles.some(f=>f.frame.id==='authorize-ref'));
});

test('recursive compact expansion uses saved local layout and distinct occurrence paths', () => {
  const model = create(); const path = refPath(model);
  setMode(model, path, 'compact'); setMode(model, framePath(path, 'ref', 'authorize-ref'), 'compact');
  const output = render(model);
  assert.equal(output.frameHandles.find(f=>f.frame.id==='authorize-ref').mode, 'compact');
  const svg = renderModelToSvgString(model);
  assert.match(svg, /data-parent-lifeline="Payment"/);
  assert.match(svg, /checkAuthorization/);
  assert.ok(new Set(output.frameHandles.map(h=>frameKey(h.path))).size === output.frameHandles.length);
  const cached = model.navigation.localLayouts.payment;
  cached.messages[0].y = 999;
  assert.equal(prepareNavigation(model).navigation.localLayouts.payment.messages[0].y, 999);
});

test('compact fragments transform their contained messages without changing their coordinates', () => {
  const model = create(); const before = structuredClone(behavior(model));
  setMode(model, altPath(model), 'compact');
  const output = render(model);
  assert.match(renderModelToSvgString(model), /translate\([^)]*\) scale\(/);
  assert.equal(output.frameHandles.find(f=>f.frame.id==='order-par').border.parentNode.getAttribute('transform').includes('scale('), true);
  assert.deepEqual(behavior(model), before);
});

test('depth changes both fragment and reference hierarchy independently of viewport', () => {
  const model = create(); model.navigation.viewport = { zoom: 2, panX: 31, panY: -100 };
  model.navigation = changeDepth(model.navigation, 1);
  assert.equal(render(model).frameHandles.length, 2);
  assert.ok(render(model).frameHandles.every(f=>f.mode==='collapsed'));
  model.navigation = changeDepth(model.navigation, 2);
  assert.equal(render(model).frameHandles.find(f=>f.frame.id==='order-par').mode, 'collapsed');
  assert.equal(render(model).frameHandles.find(f=>f.frame.id==='authorize-ref').mode, 'collapsed');
  model.navigation = changeDepth(model.navigation, 3);
  assert.equal(render(model).frameHandles.find(f=>f.frame.id==='authorize-ref').mode, 'expanded');
  assert.equal(render(model).frameHandles.find(f=>f.frame.id==='bank-ref').mode, 'collapsed');
  assert.deepEqual(model.navigation.viewport, { zoom: 2, panX: 31, panY: -100 });
  setMode(model, refPath(model), 'collapsed');
  assert.equal(effectiveMode(model.navigation, refPath(model), 1), 'collapsed');
});

test('cyclic and unresolved references terminate safely', () => {
  const raw = structuredClone(HIERARCHY_DEMO);
  raw.interactionDefinitions.bank.references = [{ id: 'cycle', targetDiagramId: 'payment' }, { id: 'missing', targetDiagramId: 'unknown' }];
  const model = prepareNavigation(computeInitialLayout(raw));
  assert.match(renderModelToSvgString(model), /Recursive reference/);
  assert.equal(render(model).frameHandles.find(f=>f.frame.id==='missing').target, null);
});

test('old models still render and explicit parent membership beats inference', () => {
  const raw = { diagramId: 'legacy', lifelines: ['A','B'], messages: [], fragments: [], references: [{ id:'old', label:'Old ref' }] };
  const model = prepareNavigation(computeInitialLayout(raw));
  assert.match(renderModelToSvgString(model), /Old ref/);
  const fragments = [{ id:'outer',messageIds:['a'] },{ id:'inner',parentFragmentId:'outer',messageIds:['a'] }];
  assert.deepEqual(fragmentHierarchy({fragments}).chain('inner').map(f=>f.id), ['outer','inner']);
});

test('pointer-centered zoom and boundary hit distances', () => {
  const view = {zoom:2,panX:13,panY:-27}; const x=100,y=70;
  const next = zoomAt(view,x,y,1.7);
  assert.ok(Math.abs((x-view.panX)/view.zoom-(x-next.panX)/next.zoom)<1e-10);
  assert.ok(Math.abs((y-view.panY)/view.zoom-(y-next.panY)/next.zoom)<1e-10);
  assert.equal(boundaryDistance({left:10,right:100,top:20,bottom:90},12,50),2);
  assert.equal(boundaryDistance({left:10,right:100,top:20,bottom:90},8,50),2);
  assert.equal(fitContent({x:0,y:0,width:100,height:100},{x:0,y:0,width:100,height:100},0.5).scale,0.5);
});

test('root and child window persistence are independent and restore saved layouts', () => {
  const store = memoryStorage(); const model = create();
  setMode(model, refPath(model), 'compact'); model.navigation.depth=2;
  model.navigation.viewport.zoom=3;
  const saved = saveLayout(model, store);
  const restored = prepareNavigation(loadLayout(model.diagramId, store));
  assert.deepEqual(restored.navigation, saved.navigation);
  const child = create(); child.navigation.viewport.zoom=0.5; child.navigation.externalContext=false;
  saveWindowView('child', child, store);
  assert.equal(loadWindowView('child', store).navigation.viewport.zoom,0.5);
  assert.equal(loadWindowView('child', store).navigation.externalContext,false);
  assert.equal(loadLayout(model.diagramId, store).navigation.viewport.zoom,3);
});

import { makeWindowSpec, resolveWindowModel, restoreViewGeometry } from '../web/editor/windowView.js';

test('child launch resolves the original definition and retains only genuine external context', () => {
  const parent = create(); const handle = render(parent).frameHandles.find(f=>f.frame.id==='payment-ref');
  const spec = makeWindowSpec(handle, parent, '', {width:1000,height:700});
  assert.equal(spec.targetDiagramId,'payment');
  assert.equal(spec.source,parent);
  assert.deepEqual(spec.context.bindings,[['Processor','Payment'],['Gateway','Bank']]);
  const child = resolveWindowModel(spec);
  assert.equal(child.diagramId, 'payment');
  assert.equal(child.messages[0].interaction,'requestPayment');
  assert.equal(child.navigation.viewport.zoom,1);
  assert.equal(child.navigation.depth,null);
  const saved = structuredClone(child);
  saved.messages[0].y=777; saved.messages[0].interaction='wrong old behavior';
  saved.navigation.viewport.zoom=4; saved.navigation.externalContext=false;
  const restored = restoreViewGeometry(child,saved);
  assert.equal(restored.messages[0].y,777);
  assert.equal(restored.messages[0].interaction,'requestPayment');
  assert.equal(restored.navigation.viewport.zoom,4);
  assert.equal(restored.navigation.externalContext,false);
  assert.equal(parent.navigation.viewport.zoom,1);
  const nested = render(child).frameHandles.find(f=>f.frame.id==='authorize-ref');
  assert.equal(resolveWindowModel(makeWindowSpec(nested,child,spec.key,{width:1000,height:700})).diagramId,'authorize');
});

test('fragment-owned references follow parent visibility and nesting depth', () => {
  const model = create();
  model.references[0].parentFragmentId='order-alt';
  const handle = render(model).frameHandles.find(f=>f.frame.id==='payment-ref');
  assert.deepEqual(handle.path,framePath(altPath(model),'ref','payment-ref'));
  setMode(model,altPath(model),'hidden');
  assert.ok(!render(model).frameHandles.some(f=>f.frame.id==='payment-ref'));
  model.navigation=changeDepth(model.navigation,2);
  assert.equal(render(model).frameHandles.find(f=>f.frame.id==='payment-ref').mode,'collapsed');
  const fragments=[{id:'a',parentFragmentId:'b'},{id:'b',parentFragmentId:'a'}];
  assert.deepEqual(fragmentHierarchy({fragments}).chain('a').map(f=>f.id),['a']);
});

test('a nested reference back to the original root stops safely', () => {
  const raw=structuredClone(HIERARCHY_DEMO);
  raw.interactionDefinitions.bank.references=[{id:'root-cycle',targetDiagramId:raw.diagramId}];
  const model=prepareNavigation(computeInitialLayout(raw));
  assert.match(renderModelToSvgString(model),/Recursive reference/);
  assert.equal(render(model).frameHandles.find(f=>f.frame.id==='root-cycle').target.diagramId,raw.diagramId);
});
