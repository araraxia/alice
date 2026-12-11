# Window System v2 — Tutorial Plan

A staged plan for rebuilding the window system so that windows are trackable objects with duplicate protection you can turn off, and so that everything is modular or a widget wherever possible.

## The model

The core change is to separate a **window type** from a **window instance**.

- **Type (definition):** a recipe, written once. For example, `"blog"` = this URL, size `lg`, at most one copy.
- **Instance (`AppWindow`):** a live object created from a type. It has its own id, state, root element and cleanup handle.
- **Manager:** keeps a map of all live instances and decides whether a call to `open("blog")` creates a new instance or focuses the existing one.

```js
windows.define("error", {
  html: errorTemplate,
  size: "sm",
  allowMultiple: true,             // turns off duplicate protection
  maxInstances: 12,                // safety cap so a loop can't freeze the page
  stagger: { x: 24, y: 24 },       // each new copy is offset from the last
});

const w = await windows.open("error");   // returns an AppWindow
w.state;     // "loading" | "open" | "minimized" | "closed"
w.close();
windows.instancesOf("error");            // → [AppWindow, AppWindow, …]
```

With `allowMultiple: false`, the default, duplicate protection works in two layers:

1. If the window is already open, `open()` focuses it and returns it.
2. If it's still loading, `open()` returns the same promise, so double-clicking can't start two requests.

## Rules

This is a draft. Lesson 1 moves your own version into `CLAUDE.md`.

1. **There is one way to open a window:** `windows.open(type, options)`. Nothing else creates windows.
2. **State lives on the object.** Use no `window.xxxInstance` or `openStates` globals, and don't look in the DOM to ask "is it open?"
3. **Don't use element ids inside window content.** Multiple instances would create duplicate ids. Look things up from the window's own root (`win.el.querySelector(".x")`) and use classes or `data-*` attributes.
4. **Everything a window or widget adds must be removable.** Every listener gets `{ signal }` from the instance's `AbortController`, and closing the window aborts it.
5. **HTML declares behaviour and one listener handles it.** Use attributes like `data-opens="blog"`, `data-window-close`, `data-widget="price-graph"` and `data-desktop-icon` instead of a handler per button.
6. **Prefer configuration to code.** A new window is a `define()` entry. Sizes are presets (`sm`/`md`/`lg`/`xl`) or `{ width, height }`, and always fit inside the screen.
7. **A widget is anything with a `mount(el, ctx)` that returns a cleanup function.** Window content, the taskbar, desktop icons and graphs all follow this same contract.
8. **Components talk through events and methods.** Widgets listen to window or manager events and call public methods, never reaching into another component's internals.
9. **The server renders content and a macro renders the frame.** Partials never hand-write the title bar or close button.
10. **Design for touch first.** Use pointer events for dragging, and test at a phone-sized viewport.

## Lessons

Each lesson leaves the site working. The old system keeps running until Lesson 9.

| # | Lesson | You'll write | Checkpoint |
| --- | --- | --- | --- |
| 0 | **Setup** | A `window-system-v2` branch, plus a manual test checklist of current behaviour: open/close/drag/Escape/taskbar for each window, on desktop and phone | The checklist exists, and it doubles as your regression test |
| 1 | **Principles** | A "Window System" section in `CLAUDE.md` with your edited rules | You agree with every rule, and any you rejected are cut |
| 2 | **Frame and sizes** | `statis/js/windows/frame.js`: `buildFrame(opts)` returns the frame's part (`root`, `titleBar`, `body`), plus `static/css/windows.css` with the size presets and fit-to-screen limits, and the module entry point `static/js/windows/index.js` loaded with `type="module"` | From the console, a frame with any title, icon, preset or custom size renders like the current windows, keeps its title bar visible when the content is too tall, and fits at phone width |
| 3 | **`AppWindow` class** | `static/js/windows/app_window.js`: state machine, `el`, `signal`, `open/close/minimize/focus/center/resize`, and pointer-event dragging in place of `DragWindow` | You can create, drag (mouse and touch), focus and close a window from the console with no listeners left behind |
| 4 | **Manager and duplicate protection** | `static/js/windows/manager.js`: `define`, `open`, the instances map, z-order, active window, events, `allowMultiple`/`maxInstances`/`stagger` | `open("x")` twice gives one window; with `allowMultiple` it gives two offset copies; the cap holds |
| 5 | **Declarative wiring** | `static/js/windows/wiring.js`: one shared listener for `data-opens`, `data-window-close` and `data-desktop-icon`, with Escape closing the active window | Buttons work with no per-button JavaScript, including buttons inside windows loaded later |
| 6 | **Widgets** | `static/js/widgets.js`: `widgets.register(name, { mount })`, with the manager mounting widgets when content loads and cleaning them up on close | One inline partial `<script>`, item search for example, becomes a widget |
| 7 | **Taskbar as a widget** | Rebuild the taskbar to work from manager events, labelling multiple copies "Error (3)" | Opening, closing, minimizing and multiple copies all show correctly |
| 8 | **Migration** | Turn `WindowInitializer` into a thin wrapper, then move the windows over: login/register → theme ×3 → blog → showcase → minecraft → OSRS and its sub-tools → popups and price graphs | Your Lesson 0 checklist passes after each window is moved |
| 9 | **Capstone: glitch error** | An `"error"` type that spawns N staggered copies on a timer, with a "close all" option | It looks broken on purpose and cleans up completely |
| 10 | **Cleanup** | Delete `WindowInitializer`, `OpenWindow`, `DragWindow`, `openStates`, `escapeWindowStack` and the dead manager methods, and update `CLAUDE.md` | No old references remain (`grep` finds nothing) and the checklist passes |

### Open decision (before Lesson 3)

Recommended: write the new files as **ES modules** (`<script type="module">`) and put one `window.windows` global on the page for inline template scripts and old code. Modules make the "no globals" rule something the browser enforces rather than a habit, and Flask serves them without any build step. Plain scripts also work, but then the rules aren't enforced for you.

## How each lesson works

1. Explanation: the concept and why it's designed that way, the API shape and the tricky parts as small snippets, and common mistakes.
2. You write it.
3. Review: whether it works, whether it follows the rules, and whether it passes the checkpoint.
4. Move on. If a lesson turns out bigger than it looks (Lessons 4 and 8 probably will), split it.

## Progress

- [√] 0 — Setup
- [wip] 1 — Principles
- [ ] 2 — Frame and sizes
- [ ] 3 — `AppWindow` class
- [ ] 4 — Manager and duplicate protection
- [ ] 5 — Declarative wiring
- [ ] 6 — Widgets
- [ ] 7 — Taskbar as a widget
- [ ] 8 — Migration
- [ ] 9 — Capstone: glitch error
- [ ] 10 — Cleanup
