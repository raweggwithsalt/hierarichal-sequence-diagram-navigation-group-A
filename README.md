# Run the Sequence Diagram Editor directly from disk

## Use the website (Windows, macOS or Linux)

1. Extract the entire project ZIP into a normal folder. Keep `index.html` and `web/` together.
2. Double-click `index.html`, or use **Open with → Chrome / Microsoft Edge**. The address begins with `file:///`.
3. Choose **4. Hierarchical Order Navigation (ref, alt, par)** in the preset dropdown.

No Python, Node.js, npm install, Internet connection, build step, localhost, or browser security flags are needed for normal use. A managed browser may explicitly prohibit opening local HTML; use a browser permitted by your organization. The project includes the generated classic script `web/app.bundle.js` and both relative stylesheets.

## Quick acceptance demonstration

- Right-click the border of `ProcessPayment`. Collapse, Expand, Fade Contents, Show Normally, Hide Contents and Show Normally. Check that the following messages do not move. Collapse the `alt` and `par` frames and verify their operator labels remain unchanged.
- Collapse `ProcessPayment` again and choose **Expand Compactly**. Compact its inner `AuthorizePayment` frame too. Scroll up over the small labels; scroll down to zoom out.
- Drag empty background to pan. Drag a visible lifeline or message to verify the original editing controls still work. Click the canvas then press Ctrl+Plus or Ctrl+Minus. Press 1, 2 and 3 and observe that the pan and zoom do not change. Number keys typed into dialog input fields still type normally.
- Right-click a resolved reference border and choose **Open in New Window**. Toggle **Show External Context**; verify the supplied participant mappings. Pan/zoom in the child and check that the parent does not move. The original window remains open.
- Click **Save Layout**, reload and verify the saved settings. Repeat in the child. If your browser does not provide persistent storage for file URLs, Save Layout downloads JSON instead; use **Import JSON** to restore it. Export JSON is also available at any time, including in child views.
- Import `examples/hierarchy-compact-layout.json` for a pre-compacted example and `examples/mixed-hierarchy-layout.json` for a reference nested within an alt fragment. Export SVG or JSON to verify the existing export features.

## Browser restrictions and portable fallback

File-URL storage is browser-dependent and may be disabled, isolated by filename, or quota-limited. The editor starts and renders even if storage access throws. A failed Save Layout writes a downloadable JSON backup; import it later to restore modes, geometry and viewport. For maximum portability, export JSON before moving the folder, changing browsers or clearing browser storage. Child backups include the existing definition registry and target ID, supplied external context and saved local view; open a fresh `index.html` and import the `*-view.json` file to restore the child without replacing the original parent window. A normal `*-layout.json` restores a root view. Import JSON uses the browser file picker, not a network request.

Child-window navigation uses a fragment on the same `index.html` URL (the fragment is not sent to a server), rather than access to another file window's storage. If a browser blocks popups or if a launch snapshot exceeds the conservative 1.5-million-character URL limit, the editor downloads a child-view JSON file. Open another `index.html` window and import that file. No browser security settings need to be disabled. Browser policies can still block local files or downloads; the program cannot override those policies. There is no server-only website feature. The repository's separate `groupctl` collaboration CLI still requires its original Python/Git tooling and is not part of the website.

## For developers only

Source modules remain under `web/`, using the existing ES-module architecture. If you change them, rebuild the classic bundle so `index.html` uses the updated source:

```sh
npm install
npm run build:offline
npm run check:offline
npm test
```

TypeScript 5.8.3 is a development-only transpiler; it is not loaded by the website. `npm test` alone uses the built-in Node test runner and requires no install. The checked-in generated bundle contains the entire app, not a second independently maintained editor. The default JSON fixture is embedded in `web/shared/demos.js`; tests ensure the embedded version equals `web/shared/sample-raw.json`.

Optional direct-file browser test (requires Python and Playwright only for testing):

```sh
python -m pip install playwright
python -m playwright install chromium
python tests/browser_navigation.py
```

On Windows, `py` can replace `python`. No server is started. `python tests/browser_navigation.py --embedded` is a distinct in-memory Chromium DOM harness; it checks interaction behavior and simulated storage/popup/download transport but is **not** proof that file URLs are allowed. See `IMPLEMENTATION_REPORT.md` for the actual verification status.
