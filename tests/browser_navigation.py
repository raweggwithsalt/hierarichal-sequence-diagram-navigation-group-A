"""Optional end-to-end acceptance check. Defaults to opening index.html directly.
Usage: python tests/browser_navigation.py [--embedded]
--embedded checks actual DOM interactions with in-memory HTML/CSS/JS and mocked
storage/window transport. It does NOT verify actual file:// loading or popups.
Requires Playwright and a browser installed locally (see IMPLEMENTATION_REPORT.md).
"""
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit, unquote
from playwright.sync_api import sync_playwright, expect

PROJECT = Path(__file__).resolve().parents[1]
EMBEDDED = '--embedded' in sys.argv
URL = sys.argv[1] if len(sys.argv) > 1 and not EMBEDDED else (PROJECT / 'index.html').as_uri()
ROOT = 'hierarchy-order'
PAYMENT = '.dsd-reference[data-id="payment-ref"]'
AUTHORIZE = '.dsd-reference[data-id="authorize-ref"]'
BANK = '.dsd-reference[data-id="bank-ref"]'
ALT = '.dsd-fragment[data-id="order-alt"]'
PAR = '.dsd-fragment[data-id="order-par"]'
VIEW = '.dsd-viewport'

def menu(page, frame, command=None):
    border = page.locator(frame + ' [data-frame-key]').first if 'reference' in frame else page.locator(frame + ' > rect[data-frame-key]')
    box = border.bounding_box()
    assert box, f'Frame not visible: {frame}'
    # Click the edge, not the interior. Two pixels outside also tests tolerance.
    page.mouse.click(box['x'] + box['width'] / 2, box['y'] - 1, button='right')
    expect(page.get_by_text('Interaction Display', exact=True)).to_be_visible()
    if command:
        page.get_by_role('button', name=command, exact=True).click()

def mode(page, selector, expected):
    expect(page.locator(selector)).to_have_attribute('data-display-mode', expected)

def dimensions(page, selector):
    rect = page.locator(selector + (' > .dsd-reference-handle > rect' if 'reference' in selector else ' > rect[data-frame-key]'))
    return tuple(float(rect.get_attribute(key)) for key in ('x','y','width','height'))

def transform(page):
    return page.locator(VIEW).get_attribute('transform')

def saved(page):
    return page.evaluate(f'JSON.parse(localStorage.getItem("dsd:layout:{ROOT}"))')

def geometry(model):
    return {name:model.get(name) for name in ('lifelines','messages','fragments','references','interactionDefinitions')}

def load_embedded(page, initial=None, blocked=False):
    html = (PROJECT / 'index.html').read_text(encoding='utf-8')
    for path in ('web/editor/editor.css', 'web/styles.css'):
        html = html.replace(f'<link rel="stylesheet" href="./{path}" />', '<style>' + (PROJECT / path).read_text(encoding='utf-8') + '</style>')
    bundle = (PROJECT / 'web/app.bundle.js').read_text(encoding='utf-8').replace('</script', '<\\/script')
    html = html.replace('<script src="./web/app.bundle.js"></script>', '<script>' + bundle + '</script>')
    # The browser policy may prohibit file navigation. This harness only checks
    # actual DOM events, not that policy. Simulate available/denied storage and
    # capture the popup URL and exported blobs rather than opening/downloading.
    seed = json.dumps(initial or {}).replace('<', '\\u003c')
    shim = f"""<script>
    window.testStorage = {{}}; window.testDownloads = [];
    for (const name of ['localStorage','sessionStorage']) {{
      const data = new Map(Object.entries(({seed})[name] || {{}}));
      window.testStorage[name] = data;
      Object.defineProperty(window,name,{{configurable:true,get(){{
        if ({str(blocked).lower()}) throw new Error('storage blocked by test');
        return {{getItem:k=>data.get(k)??null,setItem:(k,v)=>data.set(k,String(v)),removeItem:k=>data.delete(k),key:i=>[...data.keys()][i]??null,get length(){{return data.size;}}}};
      }}}});
    }}
    window.open = url => {{ window.testPopupUrl = url; return {{}}; }};
    URL.createObjectURL = blob => {{ window.testDownloads.push(blob.text()); return 'blob:mock'; }};
    URL.revokeObjectURL = () => {{}};
    HTMLAnchorElement.prototype.click = function() {{}};
    </script>"""
    page.set_content(html.replace('<head>', '<head>' + shim))

def snapshot(page):
    return page.evaluate('Object.fromEntries(Object.entries(window.testStorage).map(([k,v])=>[k,Object.fromEntries(v)]))')

def import_data(page, data):
    page.locator('#input-import').set_input_files({'name':'view.json','mimeType':'application/json','buffer':json.dumps(data).encode()})

def exported_json(page):
    page.get_by_role('button', name='Export JSON', exact=True).click()
    return page.evaluate('async () => JSON.parse(await window.testDownloads.at(-1))')

with sync_playwright() as playwright:
    launch = {'headless': True}
    if os.environ.get('CHROMIUM_PATH'):
        launch['executable_path'] = os.environ['CHROMIUM_PATH']
    browser = playwright.chromium.launch(**launch)
    context = browser.new_context(viewport={'width': 1440, 'height': 1500})
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    if EMBEDDED: load_embedded(page)
    else: page.goto(URL)
    expect(page.locator(VIEW)).to_be_visible()
    page.select_option('#select-demo', ROOT)
    expect(page.locator(PAYMENT)).to_be_visible()
    page.get_by_role('button', name='Save Layout', exact=True).click()
    original = saved(page)
    ref_dims = dimensions(page,PAYMENT)
    alt_dims = dimensions(page,ALT)
    menu(page,PAYMENT,'Collapse'); mode(page,PAYMENT,'collapsed')
    assert dimensions(page,PAYMENT)[3] < ref_dims[3]
    assert page.locator(AUTHORIZE).count() == 0
    menu(page,PAYMENT,'Expand'); mode(page,PAYMENT,'expanded')
    assert dimensions(page,PAYMENT) == ref_dims
    menu(page,PAR,'Collapse'); mode(page,PAR,'collapsed')
    assert page.locator(PAR).get_attribute('data-operator') == 'par'
    menu(page,PAR,'Expand')
    menu(page,ALT,'Collapse'); mode(page,ALT,'collapsed')
    assert page.locator(ALT).get_attribute('data-operator') == 'alt'
    menu(page,ALT,'Expand')
    assert dimensions(page,ALT)==alt_dims
    menu(page,PAYMENT,'Fade Contents'); mode(page,PAYMENT,'faded')
    assert dimensions(page,PAYMENT)==ref_dims
    expect(page.locator(PAYMENT + ' > .dsd-nested-interaction')).to_have_attribute('opacity','0.25')
    menu(page,PAYMENT,'Show Normally')
    menu(page,PAYMENT,'Hide Contents'); mode(page,PAYMENT,'hidden')
    assert dimensions(page,PAYMENT)==ref_dims
    assert page.locator(AUTHORIZE).count()==0
    menu(page,PAYMENT,'Show Normally'); mode(page,PAYMENT,'expanded')
    menu(page,ALT,'Fade Contents'); mode(page,ALT,'faded')
    expect(page.locator('.dsd-message[data-id="m1"]')).to_have_attribute('opacity','0.25')
    menu(page,ALT,'Show Normally')
    menu(page,ALT,'Hide Contents'); mode(page,ALT,'hidden')
    assert page.locator('.dsd-message[data-id="m1"]').count()==0
    assert dimensions(page,ALT)==alt_dims
    menu(page,ALT,'Show Normally')
    menu(page,PAYMENT,'Collapse'); menu(page,PAYMENT,'Expand Compactly'); mode(page,PAYMENT,'compact')
    menu(page,AUTHORIZE,'Collapse'); menu(page,AUTHORIZE,'Expand Compactly'); mode(page,AUTHORIZE,'compact')
    label = page.locator('.dsd-message[data-id="a1"] .dsd-message-label').first
    before = label.bounding_box()
    assert before and before['height']>0
    page.mouse.move(before['x'] + before['width']/2,before['y']+before['height']/2)
    previous = transform(page)
    page.mouse.wheel(0,-600)
    page.wait_for_function('(old) => document.querySelector(".dsd-viewport").getAttribute("transform") !== old',arg=previous)
    assert label.bounding_box()['height']>before['height']
    # Use reset to return to a convenient viewport for the remaining checks.
    page.get_by_role('button',name='Reset Auto Layout',exact=True).click()
    page.locator('.dsd-svg-canvas').focus()
    page.keyboard.press('Control+='); assert transform(page)!='translate(0 0) scale(1)'
    zoomed=transform(page); page.keyboard.press('Control+-'); assert transform(page)!=zoomed
    canvas = page.locator('.dsd-svg-canvas').bounding_box()
    x,y=canvas['x']+canvas['width']-70,canvas['y']+150
    previous=transform(page)
    page.mouse.move(x,y); page.mouse.down(); page.mouse.move(x-50,y+40,steps=8); page.mouse.up()
    assert transform(page)!=previous
    page.locator('.dsd-svg-canvas').focus(); viewport=transform(page)
    page.keyboard.press('1'); mode(page,PAYMENT,'collapsed'); mode(page,ALT,'collapsed')
    page.keyboard.press('2'); mode(page,PAYMENT,'expanded'); mode(page,AUTHORIZE,'collapsed'); mode(page,PAR,'collapsed')
    page.keyboard.press('3'); mode(page,AUTHORIZE,'expanded'); mode(page,BANK,'collapsed'); mode(page,PAR,'expanded')
    assert transform(page)==viewport
    page.get_by_role('button',name='Save Layout',exact=True).click()
    latest=saved(page); assert geometry(latest)==geometry(original)
    assert latest['navigation']['depth']==3
    if EMBEDDED: load_embedded(page, snapshot(page))
    else: page.reload()
    expect(page.locator(PAYMENT)).to_be_visible(); mode(page,BANK,'collapsed')
    assert transform(page)==viewport
    menu(page,PAYMENT)
    if EMBEDDED:
        page.get_by_role('button',name='Open in New Window',exact=True).click()
        url = page.evaluate('window.testPopupUrl')
        launch_data = json.loads(unquote(urlsplit(url).fragment.removeprefix('dsd-view=')))
        child = context.new_page()
        load_embedded(child, blocked=True)
        import_data(child, launch_data)
    else:
        with page.expect_popup() as popup:
            page.get_by_role('button',name='Open in New Window',exact=True).click()
        child=popup.value
    child.on('pageerror',lambda err: errors.append(str(err)))
    expect(child.locator('#status-text')).to_contain_text('Opened interaction "payment"')
    expect(child.locator('#external-context-panel')).to_contain_text('Processor → Payment')
    child.get_by_label('Show External Context').uncheck()
    expect(child.locator('#external-context-panel')).to_be_hidden()
    child.get_by_label('Show External Context').check()
    expect(child.locator('#external-context-panel')).to_be_visible()
    child.locator('.dsd-svg-canvas').focus(); child.keyboard.press('Control+='); child.keyboard.press('1')
    assert transform(page)==viewport
    mode(child,AUTHORIZE,'collapsed')
    child.get_by_label('Show External Context').uncheck()
    child.get_by_role('button',name='Save Layout',exact=True).click()
    child_view=transform(child)
    if EMBEDDED:
        expect(child.locator('#status-text')).to_contain_text('JSON backup downloaded')
        child_backup = child.evaluate('async () => JSON.parse(await window.testDownloads.at(-1))')
        assert child_backup['kind'] == 'dsd-child-view-v1'
        assert child_backup == exported_json(child)
        child.close(); child = context.new_page(); load_embedded(child, blocked=True)
        import_data(child, child_backup)
        expect(child.locator('#status-text')).to_contain_text('Opened interaction "payment"')
    else: child.reload()
    expect(child.locator(VIEW)).to_be_visible()
    assert transform(child)==child_view
    mode(child,AUTHORIZE,'collapsed')
    expect(child.locator('#external-context-panel')).to_be_hidden()
    assert saved(page)['navigation']==latest['navigation']
    child.close()
    # Old editing controls and focus isolation in the root editor.
    page.get_by_role('button',name='Reset Auto Layout',exact=True).click()
    page.get_by_role('button',name='+ Lifeline',exact=True).click()
    input_field=page.locator('.dsd-element-modal input').first
    input_field.fill('Test'); input_field.press('1'); input_field.press('2'); input_field.press('3')
    assert input_field.input_value()=='Test123'
    page.get_by_role('button',name='Cancel',exact=True).click()
    # Zoom around the header itself; keyboard zoom around the center would
    # move the top lifeline headers outside the viewport on tall diagrams.
    header = page.locator('.dsd-layer-lifelines > .dsd-lifeline[data-id="Order"] .dsd-lifeline-box').first
    line = header.bounding_box(); assert line
    page.mouse.move(line['x']+line['width']/2,line['y']+line['height']/2)
    previous=transform(page); page.mouse.wheel(0,-90)
    page.wait_for_function('(old) => document.querySelector(".dsd-viewport").getAttribute("transform") !== old',arg=previous)
    line=header.bounding_box(); assert line
    page.mouse.move(line['x']+line['width']/2,line['y']+line['height']/2)
    page.mouse.down(); page.mouse.move(line['x']+line['width']/2+36,line['y']+line['height']/2,steps=6); page.mouse.up()
    page.get_by_role('button',name='Save Layout',exact=True).click()
    assert next(l['x'] for l in saved(page)['lifelines'] if l['id']=='Order') != next(l['x'] for l in original['lifelines'] if l['id']=='Order')
    msg=page.locator('.dsd-layer-messages > .dsd-message[data-id="m1"] .dsd-message-line').first.bounding_box()
    assert msg
    mx,my=msg['x']+msg['width']/2,msg['y']+msg['height']/2
    page.mouse.move(mx,my); page.mouse.down(); page.mouse.move(mx,my+18,steps=6); page.mouse.up()
    page.get_by_role('button',name='Save Layout',exact=True).click()
    assert next(m['y'] for m in saved(page)['messages'] if m['id']=='m1') != next(m['y'] for m in original['messages'] if m['id']=='m1')
    assert not errors, errors
    if EMBEDDED:
        fallback = context.new_page(); load_embedded(fallback, blocked=True)
        expect(fallback.locator(VIEW)).to_be_visible()
        for demo in ['demo-sequence-1','uml-25-showcase','login-retry-flow','hierarchy-order']:
            fallback.select_option('#select-demo', demo)
            expect(fallback.locator('#status-text')).to_contain_text(demo)
        fallback.locator('.dsd-svg-canvas').focus(); fallback.keyboard.press('2')
        fallback.get_by_role('button',name='Save Layout',exact=True).click()
        expect(fallback.locator('#status-text')).to_contain_text('JSON backup downloaded')
        backup = fallback.evaluate('async () => JSON.parse(await window.testDownloads.at(-1))')
        assert backup['navigation']['depth'] == 2
        assert backup == exported_json(fallback)
        fallback.get_by_role('button',name='Export SVG',exact=True).click()
        assert '<svg' in fallback.evaluate('async () => await window.testDownloads.at(-1)')
        reopened = context.new_page(); load_embedded(reopened, blocked=True); import_data(reopened,backup)
        expect(reopened.locator('#status-text')).to_contain_text('Imported saved layout')
        mode(reopened,AUTHORIZE,'collapsed')
        print('Embedded Chromium DOM checks passed (mock storage, popup transport and download capture; not file:// end-to-end).')
    else:
        print('Direct-file browser acceptance checks completed without assertion failures.')
    browser.close()
