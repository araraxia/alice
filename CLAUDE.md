# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Alice is a personal Flask/WSGI web server and automation platform. Live at https://araxia.xyz/. It serves a retro Windows 98-styled UI, aggregates live OSRS item price data into PostgreSQL/TimescaleDB, hosts a blog, and runs personal automations. It will also host an organized artwork profile, along with a picture catalogue of my cat, Shrimp.

## Running & Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run dev server — restarts automatically on crash or Ctrl+C (Ctrl+C twice to stop)
python Test_Server_Loop.py

# Run server directly (single run, port 6969)
python alice_app.py
```

## Testing

There is no test suite. Ad-hoc test scripts exist at the repo root:

```bash
python test_graph_methods.py   # Tests OSRS price/volume graph generation
```

## Deployment

Production runs as a systemd service (`alice.service`, waitress on `127.0.0.1:6969`, behind an Apache reverse proxy) from `/mnt/ssd/opt/alice` as user `alice`. The `alice` user's home is `/var/lib/alice`, which holds the GitHub deploy key (`~/.ssh/id_ed25519`) used for pulls. The tree is group `alice` and group-writable (setgid dirs); `aria` is in the `alice` group. Do not make anything world-writable. Deploy via:

```bash
sudo ./deploy.sh                     # Standard deploy
sudo ./deploy.sh --branch develop    # Deploy a specific branch
sudo ./deploy.sh --dry-run           # Preview without applying
sudo ./deploy.sh --skip-reqs         # Skip pip install
sudo ./deploy.sh --tag               # Create git tag on success
```

The script does a fast-forward merge, pip install (hash-cached), health check at `/health`, and auto-rollback on failure. Logs go to `/var/log/alice_deploy.log`.

## Architecture

### Application Entry Point

`alice_app.py` defines an `Alice` class wrapping Flask. It sets up:

- ProxyFix middleware for reverse proxy
- CSRF via flask-wtf
- Rate limiting with Memcached (falls back to in-memory)
- Session timeout: 90 minutes
- Secret key stored as a pickled random hex string at `conf/cred/secret_key.pkl` (generated if missing; rotating it logs everyone out)

Blueprints are registered from `src/util/blueprint_init.py` — 7 total: `fort_route` (/fort), `wiki_route` (/wiki), `osrs_route` (/osrs), `showcase_route` (/showcase), `blog_route` (/blog), `discord_route`, and user routes.

### Database

PostgreSQL 17 (PGDG packages) on port 5454, data at `/mnt/ssd/postgresql/17/main`, with the TimescaleDB extension (`shared_preload_libraries = 'timescaledb'`, telemetry off) installed in the `osrs` database. The app connects as the non-superuser role `alice`, which owns these three databases and everything in them:

- **accounts** — `auth.users` (users), `auth.user_themes` / `auth.theme_ratings`, `settings`; `blog.post` (blog posts with `blog_post_status` ENUM: draft/published/deleted) is created on first use
- **osrs** — `items.map` (item ID → name/properties), `herblore.*`, and OSRS price history in schema `market` (defined in `maintenance/sql/001_market_schema.sql`):
  - `market.latest` (one row per item per *change*; repeats are not stored; 30-day retention), `market.p5min`, `market.p1h` — TimescaleDB hypertables with columnstore compression. 5min/1h rows are keyed on the API's window start timestamp, so upserts are idempotent.
  - `market.latest_state` (last stored `highTime`/`lowTime` per item, used to skip unchanged rows) and `market.fetched_windows` (tracks the gap-filler's re-fetched 5min/1h windows).
  - Data ranges: `latest` is a rolling 30 days (compressed after 2 days); `p5min` (compressed after 7 days) and `p1h` (after 30 days) run from 2025-09-15 and are kept indefinitely. Expected growth is about 1.5 GB/year. About 10% of historical `p5min` windows before the 2026-12-01 cut-over are gaps.
  - The old per-item tables in schema `prices` (`prices."<item_id>_<latest|5min|1h>"`, 13,622 tables, 224 GB) were **dropped on 2026-12-01 with no copy kept**. Do not reintroduce per-item tables.
  - `market._backfill_progress` / `market._fix_progress` are migration leftovers and safe to drop.
- **server** — `notification.*`

The `postgres` superuser has no password (local `sudo -u postgres psql` only). `pg_hba.conf` allows password logins from localhost and the LAN (`192.168.1.0/24`) only. Server tuning for the price ingest is in `/etc/postgresql/17/main/conf.d/` (`checkpoint_timeout=15min`, `max_wal_size=4GB`, `wal_compression=lz4`, `shared_buffers=512MB`).

All DB access goes through `src/util/sql_helper.py` (50KB) — connection management and parameterized queries live there. `add_update_record(..., commit=False)` lets a caller own the transaction.

### OSRS Price Ingest

`src/scripts/get_osrs_item_prices.py`, run from the `alice` user's crontab (`--update-latest-prices` every minute, `--update-5min-prices` every 5 min, `--update-1h-prices` hourly). Every job is wrapped in `flock -w 50 /run/lock/osrs_prices.lock`, so runs queue instead of overlapping. Each endpoint is written to `market.*` as one SQL statement, then committed. After that, a gap-filler re-fetches missing 5min windows (2h lookback) and 1h windows (24h lookback), at most 6 per run. `--no-validate` is still accepted as a hidden no-op so that old crontab lines keep working.

`maintenance/` holds one-off tooling: `sql/002_legacy_migration_procedures.sql` (backfill procedures, already applied) and `refetch_1h.py` (resumable re-fetch of the 1h history from the wiki API, run as systemd unit `osrs-refetch-1h`).

### Authentication

`src/user_auth.py` — `UserAuth(UserMixin)` for Flask-Login. SHA256 password hashing. Rate-limited login (10/15 min). 7-day remember-me. Strong session protection (regenerates session on login).

### OSRS Module (`src/osrs/`)

- `price_store.py` — read API for price history: `fetch_latest_prices` / `fetch_prices_between`. Reads `market.*` and returns dicts with naive US/Eastern timestamps. For 5min/1h data, `timestamp` is the price window start, not the poll time.
- `item_properties.py` — core item data + matplotlib graph generation (price line graphs, volume bar graphs returned as base64 for web embedding); reads prices through `price_store`
- `get_item_data.py` — fetches from OSRS Wiki Real-time Prices API (headers in `conf/osrs_wiki_headers.json`)
- `item_search.py` — fuzzy item search via rapidfuzz
- `calcs/` — standalone calculation modules (herblore, super combats, prayer regen, haemostatic dressing)

### Showcase System

Content-driven: `showcase_content/navigation.json` defines sidebar structure, `showcase_content/topics/*.md` are the individual pages. Client-side rendering via marked.js with hash-based URL navigation. To add a topic: add a markdown file and register it in `navigation.json`.

### Frontend

Retro Windows 98 aesthetic. Key JS modules: `drag_window.js` / `open_window.js` implement draggable windows opened via AJAX. `index_background.js` drives a WebGL lava-lamp shader (`static/glsl/indexBGShader.glsl`) adapted from [Demonin's Item Shop](https://demonin.com/).

### File Hosting

`GET /files/<path>` serves files from `hosted_files/` with directory traversal prevention. Max 64 MB.

## Environment

Public env vars are in `.env_public` (GE tax rate, Zahur fee, alchemy chances). Secrets live in `conf/cred/` (git-ignored, dir 700 / files 600, owner `alice`): `psql.json` (DB host/port/user/password), `secret_key.pkl`, `minecraft_rcon.json` (RCON to the Minecraft server at 192.168.1.50 — Minecraft is not hosted on this machine), `gcloud_service.json`. Python 3.13 (venv at `.venv`, interpreter from `/opt/python3.13`). Optional services: Memcached (rate limiting), Google Cloud Storage (backups), Discord.py (webhook integration).

## Window System

**Status** — v2 is currently in progress, and the old system remains until migration.

The website contains a modular window container system where HTML containers exist as windows that can be opened, closed, moved, minimized and re-opened. Windows can be focused where the are brought to front and are the target of any keybinds, such as pressing escape to close a window. Focused windows and unfocused windows are stylized differently. Windows tie into the menu bar system and the focus status tie together.

**Rules**:

1. There is one method to open a window: `windows.open(type, opts)`. If alternative methods are needed, then the windows.open() method needs to be expanded to accomodate the new feature.
2. State lives on the object. No `xxxInstance` / `openStates` globals, no asking the DOM "is it open?".
3. Scope every lookup to the window. Code inside a window or widget finds elements from its own root, never from `document`.
   - Use `data-ref` for named elements and look them up once per mount: `const ui = refs(el)`, then `ui.familyFilter`. Use classes for styling and for repeated elements.
   - Don't put `id` attributes in window content. When HTML requires one (`label for`, `aria-*`, `datalist`, SVG `url(#…)`), generate it per instance: `${win.id}-name`. Prefer avoiding it, e.g. wrap inputs in their `<label>`.
   - Data-derived identifiers go in `data-*` attributes (`data-item-id`), not `id`.
   - Ids are allowed only on page-level singletons outside windows (taskbar, desktop icons, background canvas).
   - This applies to single-instance windows too: a stale callback from a closed instance must never touch the new one.
4. Everything a window adds is removable: { signal } on every listener. Pass `win.signal` to listeners and fetches. Timers, observers and anything added outside the window are released in the widget's cleanup.
5. HTML declares behavior; one delegated listener handles it. Buttons get attributes, not their own handlers.
   - Vocabulary: `data-opens="type"`, `data-window-close`, `data-window-minimize`, `data-desktop-icon`, `data-widget="name"`. Adding one is a design decision, not a convenience.
   - An attribute names one action and one target. Conditions, sequences or computed values belong in a widget.
   - Extra data rides on the opener (`data-item-id`). Wiring copies it into `opts.params`, and the type's `define()` reads only `params`, so opening from code works the same way. No `onclick-"..."` attributes.
   - Widgets never call `stopPropagation()`; use `preventDefault()` and wiring skips `defaultPrevented` events.
   - Use real `<button type="button">` elements so keyboard and form behaviour come for free.
6. Prefer configuration to code: a new window is a define() entry, and sizes are presets or { width, height } that fit to screen to prevent sizes being ignored.
7. A widget is a mount(el, ctx) that returns a cleanup function. Anything with listeners or timers is a widget, inside a window or on a page (taskbar, desktop icons). Partials contain no `<script>`.
8. Components talk through events and public methods, rather than scripts reaching into window internals.
9. The manager builds the frame; partials return content only.
   - The frame is the outer window, the title bar (icon, title, minimise/close) and the empty body box. Content is anything inside the body.
   - Title bar contents come from `define()` options (`title`, `icon`, `closable`); runtime changes go through `win.setTitle()`. Content never edits the title bar.
   - Windows built in JS (`{ html }`) get the same frame through the same code path.
   - Menu bars and status bars are content until several windows share one.
10. Design for touch first; mouse support follows.
    - Input: pointer events only (no `mouse*`/`touch*` listeners). Drag handles get `touch-action: none` and use `setPointerCapture`; Handle `pointercancel` like `pointerup`; ignore non-primary pointers.
    - Hover, right-click and double-click are never the only way to do something.
    - Tap targets are at least 44px under `(pointer: coarse)`; enlarge the hit area, not the visible Win98 control.
    - Use `dvh`, not `vh`. Windows are clamped so the title bar stays reachable after drags, resizes and rotation.
    - Done means tested on a real phone (portrait and landscape), not only in DevTools device mode.
11. Reopening never duplicates by accident. A window's identity is its type plus an optional `key`. Opening an identity that is already open (or still loading) focuses and returns the existing instance, restoring it if minimized.
    - `key: (params) => value` allows one window per thing (price graph per item, editor per post). Keys are compared as strings, never change while the window is open, and must not be empty.
    - Unlimited duplicates are opt-in per type: `allowMultiple: true` and `stagger` for offset copies. It can't be combined with `key`.
    - `maxInstances` caps how many windows of a type can be open, keyed or not. At the cap, `open()` focuses the most recently used one and returns it.
    - `onReopen: "replace"` closes the existing instance and opens a fresh one instead of focusing it.
    - `disableOpener: true` disables the opening button while the window is open; it's off by default because focusing already prevents duplicates.
12. Every window follows one lifecycle.
    - `state` is `loading`, `ready`, `error` or `closed`; `minimized` is separate. `open()` returns the window immediately, and `win.ready` resolves when the first load ends, whatever the outcome.
    - The frame appears at once, and loading and errors are shown inside it. Load errors are shown inside the window (see rule 13).
    - Finishing a load never changes focus or restores a minimized window.
    - Closing aborts loading, runs cleanup and is safe to call twice. A closed instance is never reused.
    - When the active window closes or minimizes, the highest visible window becomes active.
    - `closable: false` blocks the user (X, Escape, `data-window-close`), not code (`win.close()`)
13. Errors share one panel. `errorPanel()` builds all error content; don't hand-build er ror markup or use `alert()`.
    - show an error where it happened: load failures inside the window, form errors beside the form, background failures in a status line.
    - Use `windows.open("error", { params: { title, message, detail, onRetry } })` only when a user's action fails and has no natural place to report it.
    - Titles say what failed ("Couldn't save draft"). Messages are inserted as text, never HTML.
    - Error windows never depend on a fetch.

**Escape**: One listener in `wiring.js` handles Escape for windows. It calls `requestClose()` on the manager's active window and never falls through to another one.

- X, Escape and `data-window-close` all call `win.requestClose()`, which respects `closable`. Code calls `win.close()`. Cleanup lives in `close()`, never in a button handler
- Content that uses Escape itself (dropdowns, inline editors) handles it first and calls `preventDefault()`.
- Keyboard focus follows the active window.
- Index is `closable: false`. Start can minimize it.

**Modules**: ES Modules plus a single window.windows bridge for inline template scripts.
