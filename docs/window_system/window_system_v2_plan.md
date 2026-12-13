# Window System v2 — Tutorial Plan

A staged plan for rebuilding the window system so that windows are trackable objects with duplicate protection you can turn off, and so that everything is modular or a widget wherever possible.

## The model

The core change is to separate a **window type** from a **window instance**.

- **Type (definition):** a recipe, written once. For example, `"blog"` = this URL, size `lg`, at most one copy.
- **Instance (`AppWindow`):** a live object created from a type. It has its own id, state, root element and cleanup handle.
- **Manager:** keeps a map of all live instances and decides whether a call to `open("blog")` creates a new instance or focuses the existing one.

```js
windows.define("price-graph", {
  title: (params) => params.itemName,
  size: "lg",
  key: (params) => params.itemId,  // one window per item
  maxInstances: 8,
});

const w = windows.open("price-graph", { params: { itemId: 4151, itemName: "Abyssal whip" } });
w.state;         // "loading" | "ready" | "error" | "closed"
w.minimized;     // true | false
await w.ready;   // resolves when the first load ends, whatever the outcome
w.close();
windows.instancesOf("price-graph");   // → [AppWindow, AppWindow, …]
```

### Identity and duplicates

A window's identity is its type plus an optional `key`. Opening an identity that already exists focuses that window.

| Type | Setting | Result |
| --- | --- | --- |
| Blog, Login, OSRS Tools | no `key` | One window |
| Price graph | `key: (params) => params.itemId` | One window per item |
| Blog editor | `key: (params) => params.postId ?? "new"` | One per post, plus one blank editor |
| Glitch error | `allowMultiple: true`, `stagger` | Unlimited copies, up to `maxInstances` |

- Convert keys to strings. `dataset` gives `"4151"` but code may pass `4151`, and a `Map` treats those as different keys.
- Throw if a `key` function returns `undefined`, `null` or an empty string. Otherwise every window with a missing id shares one identity.
- `define()` throws if a type sets both `key` and `allowMultiple`.
- Add the instance to the map before its fetch starts, so a double-click can't open two windows.
- `onReopen` and `disableOpener` apply per identity. Opening item A doesn't replace B's window or disable B's button.

### Params

A type reads its data only from `opts.params`, so a button and a line of code open a window the same way:

```js
windows.open("price-graph", { params: { itemId: 4151 } });        // from code
windows.open(type, { opener: btn, params: { ...btn.dataset } });  // from wiring.js
```

### Lifecycle

The frame appears on the first click and the content loads inside it, with the cat as the loading image. The window can then be focused, minimized or closed while it loads.

`minimized` is separate from `state` because a window can be minimized while it's loading.

| Case | Behaviour |
| --- | --- |
| Reopened while minimized | Restore and focus |
| Load finishes | Swap in the content without changing focus or restoring the window |
| Load fails | Show `errorPanel()` with Retry inside the window |
| Closed while loading | Abort the fetch and ignore any late response |
| Active window closed or minimized | Activate the highest visible window, or none |
| `closable: false` | The user can't close it, but `win.close()` still works |

```js
async load() {
  this.state = "loading";
  this.showLoading();
  try {
    const res = await fetch(this.url, { signal: this.signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const html = await res.text();
    if (this.signal.aborted) return;   // closed while loading
    this.setContent(html);
    this.state = "ready";
  } catch (err) {
    if (this.signal.aborted) return;   // closing isn't an error
    this.state = "error";
    this.showError(err);               // Retry calls load() again
  }
}
```

### Closing and Escape

- `requestClose()` is for the user: X, Escape and `data-window-close`. It respects `closable`.
- `close()` is for code. All cleanup lives here, so no way of closing can skip it.

```js
// wiring.js: the only Escape listener for windows
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || e.defaultPrevented || e.repeat || e.isComposing) return;
  if (windows.active?.requestClose()) e.preventDefault();
});
```

- `defaultPrevented`: something inside the window, such as a dropdown, already used Escape.
- `repeat`: holding the key down must not close every window in turn.
- `isComposing`: the user is cancelling input-method text.

Keyboard focus follows the active window, or content inside it may never receive the key. Each window root gets `tabindex="-1"` and is focused on activation, unless focus is already inside. When the last window closes, focus returns to its opener if that still exists.

### Errors

`errorPanel()` builds all error content. A failed load shows it inside the window, and the `"error"` type shows it as a popup.

```js
windows.define("error", {
  title: (params) => params.title ?? "Error",
  content: (params, win) => errorPanel(params, win),
  size: "sm",
  key: (params) => `${params.title}|${params.message}`,
  onReopen: "replace",   // repeats leave one popup, with the latest onRetry
  maxInstances: 5,
});
```

| Situation | Where it shows |
| --- | --- |
| A window's content fails to load | `errorPanel()` inside that window |
| A user's action fails with no natural place to report it (logout) | `"error"` popup |
| Invalid form input or a wrong password | Next to the form |
| Background work fails (blog autosave) | That window's status line |

## Rules

The rules live in the "Window System" section of [`CLAUDE.md`](../../CLAUDE.md), which wins if the two disagree. This plan explains the design behind them and when each part gets built.

## Lessons

Each lesson leaves the site working. The old system keeps running until Lesson 9.

| # | Lesson | You'll write | Checkpoint |
| --- | --- | --- | --- |
| 0 | **Setup** | A `window-system-v2` branch, plus a manual test checklist of current behaviour: open/close/drag/Escape/taskbar for each window, on desktop and phone | The checklist exists, and it doubles as your regression test |
| 1 | **Principles** | A "Window System" section in `CLAUDE.md` with your edited rules | You agree with every rule, and any you rejected are cut |
| 2 | **Frame and sizes** | `static/js/windows/frame.js`: `buildFrame(opts)` returns the frame's parts (`root`, `titleBar`, `body`), plus `static/css/windows.css` with the size presets and fit-to-screen limits, and the module entry point `static/js/windows/index.js` loaded with `type="module"` | From the console, a frame with any title, icon, preset or custom size renders like the current windows, keeps its title bar visible when the content is too tall, and fits at phone width |
| 3a | **`AppWindow`: the window** | `static/js/windows/app_window.js`: `el`, `signal`, `minimized`, `requestClose/close/minimize/focus/center/resize`, and pointer-event dragging in place of `DragWindow` | From the console you can create, drag (mouse and touch), focus, minimize and close a window, with no listeners left behind |
| 3b | **`AppWindow`: loading and errors** | `state`, `ready`, `load()`, the loading view, and `static/js/windows/error_panel.js` | A slow load can be closed or minimized, and a failed one shows Retry inside the window |
| 4 | **Manager and duplicate protection** | `static/js/windows/manager.js`: `define`, `open`, the instances map, `key`, z-order, `active`, events, `allowMultiple`/`maxInstances`/`stagger`/`onReopen`, plus `static/js/windows/types.js` with the `define()` calls, starting with `"error"` | `open("x")` twice gives one window; two keys give two windows; `allowMultiple` gives offset copies; the cap holds |
| 5 | **Declarative wiring** | `static/js/windows/wiring.js`: one shared click listener for `data-opens`, `data-window-close`, `data-window-minimize` and `data-desktop-icon`, copying the opener's `dataset` into `params`, plus the Escape listener | Buttons work with no per-button JavaScript, including buttons inside windows loaded later, and Escape only ever affects the active window |
| 6 | **Widgets** | `static/js/widgets.js`: `widgets.register(name, { mount })`, with the manager mounting widgets when content loads and cleaning them up on close | One inline partial `<script>`, item search for example, becomes a widget |
| 7 | **Taskbar as a widget** | Rebuild the taskbar to work from manager events, labelling multiple copies "Error (3)" | Opening, closing, minimizing and multiple copies all show correctly |
| 8 | **Migration** | Turn `WindowInitializer` into a thin wrapper, then move the windows over: login/register → theme ×3 → blog → showcase → minecraft → OSRS and its sub-tools → popups and price graphs | Your Lesson 0 checklist passes after each window is moved |
| 9 | **Capstone: glitch error** | A `"glitch-error"` type that reuses `errorPanel()` and spawns N staggered copies on a timer, with a "close all" option. It's separate from `"error"` because it needs `allowMultiple` | It looks broken on purpose and cleans up completely |
| 10 | **Cleanup** | Delete `WindowInitializer`, `OpenWindow`, `DragWindow`, `openStates`, `escapeWindowStack` and the dead manager methods, and update `CLAUDE.md` | No old references remain (`grep` finds nothing) and the checklist passes |

### Extra checks

Test these as well as each lesson's checkpoint.

**Lesson 3a**
- [ ] Calling `close()` twice does nothing the second time
- [ ] With `closable: false`, `requestClose()` does nothing and `close()` still works

**Lesson 3b** (use DevTools network throttling and offline mode)
- [ ] Closing while loading cancels the request, and nothing appears later
- [ ] A window minimized while loading stays minimized when the load finishes
- [ ] Two windows loading at once each keep their own cat until they finish
- [ ] Retry works after going back online
- [ ] The window recentres after loading only if the user hasn't moved it
- [ ] An error message containing `<b>` shows as plain text

**Lesson 4**
- [ ] Opening a minimized window restores and focuses it
- [ ] `itemId: 4151` and `itemId: "4151"` give one window
- [ ] A missing key throws, and so does `key` with `allowMultiple`
- [ ] Closing or minimizing the active window activates the next visible one
- [ ] The same error twice leaves one popup, and its Retry uses the latest callback
- [ ] The `"error"` popup works offline

**Lesson 5**
- [ ] With Index active, Escape closes nothing
- [ ] After closing a window with X, the next Escape closes the new active window
- [ ] Holding Escape closes only one window
- [ ] A dropdown that handles Escape closes without closing its window

### Migration notes (Lesson 8)

Some checklist rows record old bugs, such as duplicate windows. Where the checklist and the rules disagree, the rules describe the target.

- **Index:** `closable: false`. Start minimizes and restores it.
- **Login and Register:** errors move beside the form, replacing the popup built by hand in `login.js`.
- **Logout and other failed actions:** replace `alert()` with the `"error"` type.
- **Blog editor:** key by post id. A new post's key never goes stale, because the editor closes after the first save. Autosave only covers existing posts, so add a `canClose` hook to `requestClose()` that asks before discarding unsaved text.
- **Price graph:** key by item id. Item Search and Herblore each have their own `openItemGraphWindow()`; replace both with `data-opens="price-graph"`.
- **Cat loader:** window loading moves inside each frame. The price graph and Showcase topic loaders should show the cat inside their own content too.

**Fix before migrating:** closing the blog editor with Escape doesn't stop its autosave timer. It keeps posting the old text every 30 seconds and could overwrite later edits to that post.

### Decisions

**Settled: ES modules.** New files are ES modules, with one `window.windows` global for inline template scripts and old code. Modules run after the page is parsed, so an inline script can't use `window.windows` while the page is still loading. Use it inside event handlers or after `DOMContentLoaded`.

**Open, before Lesson 4: what `open()` does at `maxInstances`.**

- **Focus the most recently used window and return it.** This is what `CLAUDE.md` says now. The catch is that asking for item C can return item A's window.
- **Show a short notice and return `null` (recommended).** Callers never get the wrong window, but they must handle `null`. If `"error"` itself is full, log to the console instead, so the notice can't trigger itself.

## How each lesson works

1. Explanation: the concept and why it's designed that way, the API shape and the tricky parts as small snippets, and common mistakes.
2. You write it.
3. Review: whether it works, whether it follows the rules, and whether it passes the checkpoint.
4. Move on. If a lesson turns out bigger than it looks (Lessons 4 and 8 probably will), split it.

## Progress

- [√] 0 — Setup
- [√] 1 — Principles
- [ ] 2 — Frame and sizes
- [ ] 3a — `AppWindow`: the window
- [ ] 3b — `AppWindow`: loading and errors
- [ ] 4 — Manager and duplicate protection
- [ ] 5 — Declarative wiring
- [ ] 6 — Widgets
- [ ] 7 — Taskbar as a widget
- [ ] 8 — Migration
- [ ] 9 — Capstone: glitch error
- [ ] 10 — Cleanup
