// Headless-Chrome driver over CDP for review-design-lead. Requires Node 22+ (global WebSocket).
//
//   node cdp.js <url> <width>[x<height>] [js-expression]
//   <width> alone keeps the viewport 1200px high; <width>x<height> sets both (a desktop window, references/desktop.md).
//
// Environment:
//   SHOT=<png>    write a full-page screenshot
//   DUMP=<json>   write a DOM dump: headings, landmarks, controls (with href / type / disabled /
//                 inline), the custom properties declared on :root — including those nested in
//                 @layer, @media and Tailwind's @theme — with their computed values (a colour-valued
//                 property, color-mix included, resolved through a probe element), horizontal
//                 overflow, and the computed colour / background / opacity / font-size /
//                 font-weight / line-height / bounding rect of every element that carries text (a
//                 translucent background comes with `backgroundBase`, the opaque colour under it),
//                 plus fontFamily, textTransform, letterSpacing, backgroundClip and whether the background
//                 image is a gradient (for R16, R19), the padding and border sizes (`pad`, for R21, R22), the page `lang`, and, per box, borderRadius,
//                 backdropFilter, hasMedia and hasHeading (for R17, R18, R20);
//                 and the composition of the first <main> (else <body>): `scope` (its rect),
//                 `boxes` (elements drawn as an enclosure: a border on all four sides, a fill that differs in value from the
//                 background behind it and is narrower than <main>, or a shadow that draws; a list item or a card link by its edge alone; with nesting depth and parent box), and
//                 `gaps` (per parent, the spacing between consecutive children, 0..200px rounded
//                 to 4px)
//                 For the checks ported from impeccable (R25 to R41): per text entry fontStyle, textAlign, hyphens,
//                 hTag, inHeading, inControl, ownH (height of the element's own text), fullLen (length of its subtree
//                 text) and, for a bordered or filled box, `cramp`; per box borderW, borderA, boxShadow and domParent;
//                 and the top-level h1s, labels (the element before each heading, with the raw colour of a dash as
//                 dashColor), edgeText, headingGaps, hiddenText (the whole document; scroll-linked reveals are probed
//                 by scrolling to the largest hidden boxes), occlusions (an elementsFromPoint probe, so only text in the
//                 first viewport), repeatGroups, iconTiles, textOverflow (probed after scrolling to each candidate, 12
//                 at most) and portErrors (the sections of this group that threw, each caught on its own). The page's
//                 scroll position is restored after the probes; SHOT is taken before DUMP runs.
//                 What is rendered (scrollbars are hidden for the capture, so the layout width is the requested width):
//                 the dump root carries `viewportMeta` (the content of <meta name="viewport">, else null), `rootOverflowX`
//                 (overflow-x of html, or of body when html's is visible) and `innerWidth`; `headings` holds the rendered
//                 headings only (visible, outside [hidden], [aria-hidden="true"], [inert] and a closed dialog), `modal` is true while
//                 a dialog is open, and a 1px
//                 screen-reader-only heading carries `srOnly: true`. Per text entry: effOpacity (the product of the computed
//                 opacity over the element and its ancestors), colorAlpha (alpha of the text colour), inNav (inside nav,
//                 [role=navigation] or a breadcrumb), inFixed (the element or an ancestor is fixed or sticky), consent (inside
//                 a cookie-consent banner), preformatted (inside pre or code, or white-space starting with pre), slotted (text
//                 slotted into a custom element with a shadow root, or SVG text: its computed colour is not the drawn one),
//                 disabledLook (inside [disabled] or [aria-disabled=true], or a class naming disabled or inactive), lineW (the
//                 widest rendered line of the text, from client rects grouped by line top), truncated (text-overflow other
//                 than clip with overflow cut, or a line clamp) and clipped (text cut by the box edge with no ellipsis and no
//                 line clamp: overflow-x hidden or clip, own text past the content box by more than 1px, visible, no box of 2px
//                 or less on the chain). ownH counts the lines the padding box shows when the overflow is not visible. Per
//                 control: vis (rendered, and inside the viewport horizontally), url (the resolved href of a link; href stays
//                 as written), radius (border-radius of a drawn button or input), proxy (a visually hidden native input that a
//                 visible label or component stands for), labelW and labelH (the box of the wrapping or associated label), and
//                 for R5 and R6 x and y (page position), interactive, consent, ariaHidden, inText (an inline control inside a
//                 sentence), name, placeholder, inSearch and appearance (checkbox and radio). Per box: hasImg (holds an img),
//                 mediaAboveHeading (an svg or img of 24px or more whose bottom is at or above the first heading top + 8px) and
//                 hasText (a text entry lies inside it); `boxes` lists only enclosures that are rendered (effective opacity 0.1
//                 or more), on screen horizontally, not clipped away by an ancestor, drawn by a border on all four sides, a
//                 shadow that draws an edge or a fill that differs from the ground, with a fill alone of 90% of the scope width
//                 or half the page height left out as page ground. `hiddenText` leaves out hidden boxes in closed interface
//                 (header, nav, menus, tooltips, dialogs, popovers, closed disclosures, sliders) and out-of-flow layers.
//                 `occlusions` probes only rendered text, cut by its own and its ancestors' overflow, with elementsFromPoint;
//                 an open popup (a dialog, a listbox, a menu, a popover) covers the page by design and is left out.
//                 `edgeText` leaves out clipped and screen-reader-only text, takes `listItem` true only when a marker is drawn,
//                 and measures the right edge against the client width; `textOverflow` needs 16px of the spill to show.
//                 For R42 to R48: per box inPattern (inside a data-pattern element), hasPattern (holds one), hasChart (holds a chart) and hasField (holds a form
//                 control); and `patterns`, each data-pattern element with its id, rect, group (index of its
//                 parent among the pattern parents), outer (the pattern it sits in), shortCells (td texts of 3
//                 characters or fewer) and slots (slot, field, text, empty, hidden, root, the strongest
//                 fontSize and fontWeight inside it, textAlign, fontVariantNumeric, rect).
//   CLASS=<name>  add this class to <html> after load and before capture (`dark` renders a
//                 theme.css dark block)
//   PROBE=<list>  `keys`, `messages`, `commands` or a mix, comma-separated; needs DUMP. The probes run after the screenshot and the
//                 dump, and their results go into the dump as `probes` (for R49 to R51, references/profiles.md).
//                 `keys`: Enter is pressed in the first field of the entry form (the element with
//                 data-pattern="entry.slip" or "master.form"), then Shift+Enter; `probes.enter` holds the number of
//                 fields, the index of the field that held the focus after each key (`to`, `back`) and whether the
//                 form was submitted. Then every key a visible control carries in data-key is pressed, and
//                 `probes.keys` lists each with its action, its text and whether the key ran its control (`ran`).
//                 The submit and the clicks are stopped before the page's own handlers, so no operation runs.
//                 `messages`: each element with data-message is recorded from the start of the document with its
//                 type (the attribute's value: `result`, `error`), its kind, its data-duration and the time it stayed (`shownMs`, null while it is still shown); the run
//                 waits for the ones on screen to leave, PROBE_MESSAGE_MS at most (default 8000).
//                 `commands` (a desktop window, references/desktop.md): the `product-ui:command` events on window are recorded; with the
//                 focus on the document body, the key of each enabled element that carries data-command and data-key is pressed (Ctrl+W,
//                 Ctrl+Q and Alt+F4 are skipped), and `probes.commands.keys` lists each with its command id (`id`), its `key` and the ids
//                 that ran (`ran`). Then Alt is pressed, the rendered [data-keytip] elements are counted, and Escape is pressed until none
//                 show, 3 presses at most: `probes.commands.keytips` holds `shown`, `escapes` and `remaining`.
//                 Every dump also carries `regions` (the id and rect of each [data-region] element) and `rootScrolls` (the document
//                 element's scrollHeight or scrollWidth exceeds its client size).
//   CHROME=<exe>  Chrome binary (default: the first of the install paths below that exists)
//   CDP_PORT      debugging port (default: a free port that Chrome picks for this run)
//   CDP_TIMEOUT_MS  wall clock for the whole run (default: 60000); raise it on a loaded machine or a heavy page.
//                   Chrome's start-up wait grows with it (half of the value, 12 s at least)
//
// Stdout: the expression's value (default: document.title) as JSON, then, when the page
// logged any, a line `CONSOLE_ERRORS [...]` holding the errors and warnings it logged and any
// uncaught exception. Exit code 0 on success, 1 on a usage error, 2 when Chrome could not be
// started or reached, the navigation failed, an http(s) URL got no document response or an
// HTTP status of 400 or above, the expression threw, or 60 seconds passed.
//
// Chrome keeps oklch() as the computed value of a colour declared in oklch(), so the dump
// carries colour strings in whatever notation the stylesheet used; check_render.py parses
// them, measures contrast and matches them against tokens.json. An element whose background
// no ancestor paints, or whose nearest painted background is an image or a gradient, is reported
// as white with `backgroundFallback: true`, so the checks can leave it out: that white is a
// colour nobody chose.
//
// The review lead renders through headless Chrome, so no browser extension is involved,
// and hands the auditors files.
const { spawn, spawnSync } = require('child_process');
const http = require('http');
const fs = require('fs');
const [,, url, size, expr] = process.argv;
const sizeMatch = /^(\d+)(?:x(\d+))?$/.exec(size || '');
if (!url || !sizeMatch) { console.error('usage: node cdp.js <url> <width>[x<height>] [js-expression]'); process.exit(1); }
const width = sizeMatch[1];
const CHROME_PATHS = [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser',
];
const CH = process.env.CHROME || CHROME_PATHS.find(p => fs.existsSync(p));
if (!CH) { console.error('no Chrome found in ' + CHROME_PATHS.join(', ') + '; set CHROME=<path to the binary>'); process.exit(2); }
// With no CDP_PORT, Chrome picks a free port and writes it to DevToolsActivePort in its profile, so a run never
// reaches the browser another run left on a shared port.
const fixedPort = Number(process.env.CDP_PORT || 0);
let port = fixedPort;
const HEIGHT = Number(sizeMatch[2]) || 1200;   // viewport height for both the window and the emulated device; 1200 for a bare width
const STARTUP_TRIES = Math.max(40, Math.floor((Number(process.env.CDP_TIMEOUT_MS) || 0) / 600));   // x 300 ms: how long Chrome gets to answer /json; half of a raised wall clock
const LOAD_TRIES = 40;          // x 250 ms: how long the page gets to reach readyState complete
const SETTLE_MS = 700;          // fonts and late layout after readyState complete
const WALL_CLOCK_MS = Number(process.env.CDP_TIMEOUT_MS) || 60000;    // a dead socket ends the run with code 2
const { DUMP_EXPR } = require('./dump_expr');
const PROBE = new Set((process.env.PROBE || '').split(',').map(s => s.trim()).filter(Boolean));
const PROBE_MESSAGE_MS = Number(process.env.PROBE_MESSAGE_MS) || 8000;   // how long a message on screen gets to leave
const profile = (process.env.TEMP || process.env.TMPDIR || '/tmp') + '/cdp-profile-' + fixedPort + '-' + process.pid;

// Chrome refuses to start as root on Linux unless its sandbox is off; everywhere else it keeps the sandbox.
const noSandbox = process.platform === 'linux' && process.getuid && process.getuid() === 0 ? ['--no-sandbox'] : [];
// aislop-ignore-next-line security/shell-injection -- spawn without a shell: CH is the CHROME variable or a path found on disk, and every argument is passed as an array element
const chrome = spawn(CH, ['--headless=new', '--disable-gpu', ...noSandbox, `--remote-debugging-port=${fixedPort}`,
  `--window-size=${width},${HEIGHT}`, '--user-data-dir=' + profile, 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
// The process spawn() returns is not always the browser: Chrome can hand over to another chrome.exe and exit, so
// kill() and a tree kill both miss it. The browser is asked to close over its own endpoint first; the kill is the
// fallback for a browser that never answered.
const closeBrowser = () => new Promise(resolve => {
  if (!port) return resolve();
  const timer = setTimeout(resolve, 1500);
  const done = () => { clearTimeout(timer); resolve(); };
  http.get(`http://127.0.0.1:${port}/json/version`, r => { let b = ''; r.on('data', d => b += d); r.on('end', () => {
    try {
      const bws = new WebSocket(JSON.parse(b).webSocketDebuggerUrl);
      bws.onopen = () => bws.send(JSON.stringify({ id: 1, method: 'Browser.close' }));
      bws.onclose = done; bws.onerror = done;
    } catch (_e) { done(); }
  }); }).on('error', done);
});
const killChrome = () => { try { if (process.platform === 'win32') spawnSync('taskkill', ['/pid', String(chrome.pid), '/T', '/F'], { stdio: 'ignore' }); else chrome.kill(); } catch (_e) { /* the browser is already gone */ } };
let quitting = false;
const quit = code => { if (quitting) return; quitting = true; closeBrowser().then(() => { killChrome(); setTimeout(() => { try { fs.rmSync(profile, { recursive: true, force: true }); } catch (_e) { /* a profile still locked by Chrome stays in the temp folder */ } process.exit(code); }, 200); }); };
const fail = msg => { if (quitting) return; console.error(msg); quit(2); };
chrome.on('error', e => fail('cannot start chrome at ' + CH + ': ' + e.message));
process.on('unhandledRejection', e => fail('REJ ' + (e && e.stack || e)));
// A dump or a screenshot left by an earlier run would pass for this run's when this run fails.
for (const stale of [process.env.SHOT, process.env.DUMP]) if (stale) fs.rmSync(stale, { force: true });
setTimeout(() => fail('timed out after ' + WALL_CLOCK_MS + ' ms'), WALL_CLOCK_MS).unref();

// Runs at the start of every document when PROBE holds `messages`: the time each data-message element stays.
const MESSAGE_WATCH = `(() => {
  const seen = new Map(), log = [];
  window.__productUiMessages = log;
  const scan = () => {
    const now = performance.now();
    const live = new Set(document.querySelectorAll('[data-message]'));
    for (const el of live) if (!seen.has(el)) {
      const entry = { type: el.getAttribute('data-message'), kind: el.getAttribute('data-message-kind'), duration: el.getAttribute('data-duration'),
        text: (el.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 80), shown: now, gone: null };
      seen.set(el, entry); log.push(entry);
    }
    for (const [el, entry] of seen) if (entry.gone === null && !live.has(el)) entry.gone = now;
  };
  new MutationObserver(scan).observe(document, { childList: true, subtree: true });
  document.addEventListener('DOMContentLoaded', scan);
})()`;
// The entry form's fields, in the order lib/keys.ts moves through them; the submit is stopped at the document.
const ENTER_SETUP = `(() => {
  const form = document.querySelector('[data-pattern="entry.slip"], [data-pattern="master.form"]');
  if (!form) return null;
  const own = ['submit', 'button', 'reset', 'image', 'file', 'hidden'];
  const fields = Array.from(form.querySelectorAll('input, select, textarea, [role="combobox"], [role="checkbox"], [role="radio"], [role="switch"]')).filter(el => !el.disabled && !el.readOnly && !own.includes(el.type) && el.tabIndex !== -1 && el.getClientRects().length);
  const state = window.__productUiEnter = { fields, submitted: false };
  document.addEventListener('submit', e => { state.submitted = true; e.stopImmediatePropagation(); e.preventDefault(); }, true);
  if (fields.length) fields[0].focus();
  return { fields: fields.length, marked: form.getAttribute('data-enter') };
})()`;
const ENTER_READ = `(() => { const s = window.__productUiEnter; return { at: s.fields.indexOf(document.activeElement), submitted: s.submitted }; })()`;
// Every key a visible control carries; a click on such a control is recorded and stopped at the document.
const KEYS_SETUP = `(() => {
  const first = new Map();
  for (const el of document.querySelectorAll('[data-key]')) if (el.getClientRects().length && !first.has(el.getAttribute('data-key'))) first.set(el.getAttribute('data-key'), el);
  const ran = window.__productUiKeys = [];
  document.addEventListener('click', e => { const b = e.target && e.target.closest && e.target.closest('[data-key]'); if (!b) return; ran.push(b.getAttribute('data-key')); e.stopImmediatePropagation(); e.preventDefault(); }, true);
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
  return Array.from(first, ([key, el]) => ({ key, action: el.getAttribute('data-action'), text: (el.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 40), disabled: !!el.disabled }));
})()`;

// The keys a desktop window's commands carry: one entry per key and command id among the rendered controls. The probe
// reads them once with the window at rest and once with the file view open (`data-file-tab`), whose items hold keys too.
// A disabled control and a key that closes or reloads the window are left out. The ids that run are logged from the start.
const COMMANDS_SKIP = ['Ctrl+W', 'Ctrl+Q', 'Alt+F4'];
const COMMANDS_INIT = `(() => {
  const ran = window.__productUiRan = [];
  window.addEventListener('product-ui:command', e => ran.push(e.detail && e.detail.id));
  return true;
})()`;
const FILE_TAB_OPEN = `(() => { const tab = document.querySelector('[data-file-tab]'); if (!tab) return false; tab.click(); return true; })()`;
const COMMANDS_SETUP = `(() => {
  const skip = ${JSON.stringify(COMMANDS_SKIP)}, seen = new Set(), out = [];
  for (const el of document.querySelectorAll('[data-command][data-key]')) {
    const id = el.getAttribute('data-command'), key = el.getAttribute('data-key');
    if (!key || key === 'none' || skip.includes(key) || el.disabled || el.getAttribute('aria-disabled') === 'true' || seen.has(id + ' ' + key)) continue;
    seen.add(id + ' ' + key); out.push({ id, key });
  }
  return out;
})()`;
// A text field would take Ctrl+X and the like, so the focus goes to the document body first.
const COMMANDS_BLUR = `(() => { if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); window.__productUiRan.length = 0; return true; })()`;
const COMMANDS_TAKE = `window.__productUiRan.splice(0)`;
const COMMANDS_DIALOG = `Array.from(document.querySelectorAll('[role="dialog"],[role="alertdialog"],dialog[open],[data-region="file-view"]')).some(e => e.getClientRects().length > 0)`;
// Chrome keeps some keys for itself before the page sees them (the clipboard's Ctrl+X, Ctrl+C and Ctrl+V; Ctrl+N and
// Ctrl+T, which open a window or a tab), while Electron hands them to the page. The probe sends these as a keydown
// event on window, and the page's handler is what it measures.
const CLIPBOARD_KEYS = new Set(['Ctrl+X', 'Ctrl+C', 'Ctrl+V', 'Ctrl+N', 'Ctrl+T', 'Ctrl+Shift+N', 'Ctrl+Shift+T']);
const clipboardKeydown = keys => {
  const letter = keys.split('+').pop();
  const shift = keys.includes('Shift+');
  return `window.dispatchEvent(new KeyboardEvent('keydown', { key: '${shift ? letter : letter.toLowerCase()}', code: 'Key${letter}', ctrlKey: true, shiftKey: ${shift}, bubbles: true, cancelable: true }))`;
};
const KEYTIPS_COUNT = `Array.from(document.querySelectorAll('[data-keytip]')).filter(e => e.getClientRects().length > 0).length`;
// The key tip of the first tab after ファイル, among the tips Alt shows in the tab row.
const TAB_KEYTIP = `(() => { const tip = Array.from(document.querySelectorAll('[data-region="tab-row"] [data-keytip]')).find(e => e.getClientRects().length > 0 && e.getAttribute('data-keytip') !== 'F'); return tip ? tip.getAttribute('data-keytip') : null; })()`;
const COMMAND_TIPS_COUNT = `Array.from(document.querySelectorAll('[data-region="command-area"] [data-keytip]')).filter(e => e.getClientRects().length > 0).length`;

// Before a key is pressed: a key that a table row carries (the lines of a slip) runs for the row that holds the focus.
const keysFocus = key => `(() => {
  const el = Array.from(document.querySelectorAll('[data-key]')).find(e => e.getAttribute('data-key') === ${JSON.stringify(key)} && e.getClientRects().length);
  const row = el && el.closest('tbody tr');
  const field = row && row.querySelector('input:not([type="hidden"]):not([disabled]), select:not([disabled])');
  if (field) field.focus(); else if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
  return !!field;
})()`;

(async () => {
  let page;
  for (let i = 0; i < STARTUP_TRIES && !page; i++) {
    await sleep(300);
    if (!port) { try { port = Number(fs.readFileSync(profile + '/DevToolsActivePort', 'utf8').split(/\s/)[0]) || 0; } catch (_e) { /* Chrome has not written the port file yet */ } if (!port) continue; }
    try {
      const targets = await new Promise((res, rej) => http.get(`http://127.0.0.1:${port}/json`, r => { let b = ''; r.on('data', d => b += d); r.on('end', () => { try { res(JSON.parse(b)); } catch (e) { rej(e); } }); }).on('error', rej));
      page = targets.find(t => t.type === 'page' && t.webSocketDebuggerUrl);
    } catch (_e) { /* the endpoint is not listening yet; the loop retries */ }
  }
  if (!page) return fail('chrome did not answer with a page target on port ' + (port || '(none assigned)'));
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0; const pending = {};
  // Resolves with the whole CDP reply, so a command failure ({error}) is visible to the caller.
  const send = (method, params = {}) => new Promise(res => { const i = ++id; pending[i] = res; ws.send(JSON.stringify({ id: i, method, params })); });
  const logs = [];
  let mainStatus = null;   // HTTP status of the document itself; a 404 page renders like any other
  const arg = a => ('value' in a ? String(a.value) : (a.description || a.type));
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.id && pending[m.id]) { pending[m.id](m); delete pending[m.id]; }
    if (m.method === 'Network.responseReceived' && m.params.type === 'Document' && mainStatus === null) mainStatus = m.params.response.status;
    if (m.method === 'Runtime.consoleAPICalled' && (m.params.type === 'error' || m.params.type === 'warning')) logs.push(m.params.type + ': ' + m.params.args.map(arg).join(' '));
    if (m.method === 'Runtime.exceptionThrown') logs.push('exception: ' + m.params.exceptionDetails.text + ' ' + ((m.params.exceptionDetails.exception || {}).description || ''));
  };
  ws.onclose = () => { for (const k in pending) pending[k]({ error: { message: 'socket closed' } }); };
  ws.onerror = () => fail('websocket error');
  await new Promise(r => ws.onopen = r);
  const call = async (method, params) => { const m = await send(method, params); if (m.error) fail(method + ' failed: ' + m.error.message); return m.result || {}; };
  await call('Runtime.enable'); await call('Page.enable'); await call('Network.enable');
  // mobile:false keeps the layout viewport at exactly <width> CSS px; with mobile:true
  // Chrome widens the viewport to fit overflowing content, which hides the overflow
  // this review exists to find.
  await call('Emulation.setDeviceMetricsOverride', { width: Number(width), height: HEIGHT, deviceScaleFactor: 1, mobile: false });
  // Scrollbars take no width, so the layout width equals the requested width.
  await call('Emulation.setScrollbarsHidden', { hidden: true });
  if (PROBE.has('messages')) await call('Page.addScriptToEvaluateOnNewDocument', { source: MESSAGE_WATCH });
  let nav = await call('Page.navigate', { url });
  // Chrome sometimes aborts the first navigation while it is still starting; one more try settles it.
  if (nav.errorText === 'net::ERR_ABORTED') nav = await call('Page.navigate', { url });
  if (nav.errorText) fail('navigate failed: ' + nav.errorText);
  for (let i = 0; i < LOAD_TRIES; i++) { await sleep(250); const r = await call('Runtime.evaluate', { expression: "document.readyState === 'complete'", returnByValue: true }); if (r.result && r.result.value) break; }
  await sleep(SETTLE_MS);
  // A server that has not bound its port yet yields Chrome's own error page, which renders and
  // dumps like any other; the missing document response is what tells them apart.
  if (/^https?:/.test(url) && mainStatus === null) fail('no document response from ' + url + ' (is the server up?)');
  if (mainStatus !== null && mainStatus >= 400) fail('document returned HTTP ' + mainStatus + ' for ' + url);
  if (process.env.CLASS) {
    await call('Runtime.evaluate', { expression: `document.documentElement.classList.add(${JSON.stringify(process.env.CLASS)})` });
    await sleep(SETTLE_MS / 2);
  }
  const evaluate = async expression => {
    const r = await call('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) fail('expression threw: ' + r.exceptionDetails.text + ' ' + ((r.exceptionDetails.exception || {}).description || ''));
    return 'value' in r.result ? r.result.value : r.result;
  };
  console.log(JSON.stringify(await evaluate(expr || 'document.title'), null, 1));
  // The screenshot comes first: the dump scrolls the page to probe reveals and overflow, and a reveal it triggers would show in the picture.
  if (process.env.SHOT) {
    const sc = await call('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true });
    fs.writeFileSync(process.env.SHOT, Buffer.from(sc.data, 'base64'));
  }
  if (process.env.DUMP) {
    const dump = await evaluate(DUMP_EXPR);
    if (PROBE.size) dump.probes = {};
    // A key as the Conventions section writes it (F12, Ctrl+F, Shift+Enter), sent as a trusted key event.
    const press = async keys => {
      const parts = keys.split('+'), key = parts.pop();
      const modifiers = (parts.includes('Alt') ? 1 : 0) | (parts.includes('Ctrl') ? 2 : 0) | (parts.includes('Shift') ? 8 : 0);
      const fn = /^F(\d{1,2})$/.exec(key);
      const vk = fn ? 111 + Number(fn[1]) : ({ Enter: 13, Insert: 45, Delete: 46, Alt: 18, Escape: 27, Esc: 27, Tab: 9, Space: 32, Backspace: 8 })[key] || key.toUpperCase().charCodeAt(0);
      const code = ({ Alt: 'AltLeft', Esc: 'Escape' })[key] || (fn || key.length > 1 ? key : (/\d/.test(key) ? 'Digit' : 'Key') + key.toUpperCase());
      // The modifier key itself carries its own flag; Esc is sent as Escape.
      const base = { modifiers: key === 'Alt' ? modifiers | 1 : modifiers, key: key === 'Esc' ? 'Escape' : key.length === 1 && !(modifiers & 8) ? key.toLowerCase() : key, code, windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk };
      await call('Input.dispatchKeyEvent', key === 'Enter' ? { type: 'keyDown', text: '\r', ...base } : { type: 'rawKeyDown', ...base });
      await call('Input.dispatchKeyEvent', { type: 'keyUp', ...base });
      await sleep(60);
    };
    if (PROBE.has('keys')) {
      const enter = await evaluate(ENTER_SETUP);
      if (enter && enter.fields >= 2) {
        await press('Enter');
        const after = await evaluate(ENTER_READ);
        await press('Shift+Enter');
        const back = await evaluate(ENTER_READ);
        Object.assign(enter, { to: after.at, back: back.at, submitted: after.submitted || back.submitted });
      }
      dump.probes.enter = enter;
      const keys = await evaluate(KEYS_SETUP);
      for (const k of keys) if (!k.disabled) { await evaluate(keysFocus(k.key)); await press(k.key); }
      const ran = await evaluate('window.__productUiKeys');
      dump.probes.keys = keys.map(k => ({ ...k, ran: ran.includes(k.key) }));
    }
    if (PROBE.has('commands')) {
      // A key can open a dialog after its command awaits something (a save asking for a file name), so each key
      // waits for its effects, and Escape closes whatever dialog shows before the next key, so that key reaches the window.
      const closeDialogs = async () => { for (let i = 0; i < 3 && await evaluate(COMMANDS_DIALOG); i++) { await press('Escape'); await sleep(150); } };
      await evaluate(COMMANDS_INIT);
      const commands = await evaluate(COMMANDS_SETUP);
      if (await evaluate(FILE_TAB_OPEN)) {
        await sleep(300);
        const seen = new Set(commands.map(c => c.id + ' ' + c.key));
        for (const c of await evaluate(COMMANDS_SETUP)) if (!seen.has(c.id + ' ' + c.key)) { seen.add(c.id + ' ' + c.key); commands.push(c); }
        await closeDialogs();
      }
      const keys = [];
      for (const c of commands) {
        await closeDialogs();
        await evaluate(COMMANDS_BLUR);
        const synthetic = CLIPBOARD_KEYS.has(c.key);
        if (synthetic) await evaluate(clipboardKeydown(c.key)); else await press(c.key);
        await sleep(300);
        keys.push({ ...c, ran: await evaluate(COMMANDS_TAKE), ...(synthetic ? { synthetic: true } : {}) });
      }
      await closeDialogs();
      await evaluate(COMMANDS_BLUR);
      await press('Alt');
      await sleep(150);
      const shown = await evaluate(KEYTIPS_COUNT);
      // A tab's key tip shows the key tips of that tab's commands.
      const tab = shown > 0 ? await evaluate(TAB_KEYTIP) : null;
      let tabShown = null;
      if (tab) { await press(tab); await sleep(150); tabShown = await evaluate(COMMAND_TIPS_COUNT); }
      let escapes = 0, remaining = await evaluate(KEYTIPS_COUNT);
      while (remaining > 0 && escapes < 3) { await press('Escape'); escapes++; await sleep(100); remaining = await evaluate(KEYTIPS_COUNT); }
      dump.probes.commands = { keys, keytips: { shown, tab, tabShown, escapes, remaining } };
    }
    if (PROBE.has('messages')) {
      const read = '(window.__productUiMessages || []).map(m => ({ type: m.type, kind: m.kind, duration: m.duration, text: m.text, shownMs: m.gone === null ? null : Math.round(m.gone - m.shown), waitedMs: Math.round(performance.now() - m.shown) }))';
      const until = Date.now() + PROBE_MESSAGE_MS;
      let messages = await evaluate(read);
      while (messages.some(m => m.shownMs === null) && Date.now() < until) { await sleep(200); messages = await evaluate(read); }
      dump.probes.messages = messages;
    }
    fs.writeFileSync(process.env.DUMP, JSON.stringify(dump, null, 1));
  }
  if (logs.length) console.log('CONSOLE_ERRORS', JSON.stringify(logs));
  ws.close(); quit(0);
})();
