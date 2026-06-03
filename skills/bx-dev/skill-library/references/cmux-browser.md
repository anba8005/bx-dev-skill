# cmux — Complete Reference

> **Read this file before using any cmux browser commands.**
> This is the single source of truth for all cmux browser automation and agent-relevant terminal commands.

---

### Reference metadata

| Key | Value |
|---|---|
| **Reference version** | 4.0 |
| **Written for cmux** | 0.62.2 — 0.63.1 |
| **Last updated** | 2026-03-30 |
| **Changelog coverage** | 0.32.0 — 0.63.1 |
| **Verified on** | cmux 0.63.1 (78) — all commands tested |
| **Sources** | `cmux --help`, `cmux browser --help`, GitHub issues/PRs/CHANGELOG/PROJECTS/TODO, official docs (cmux.com), crash logs, practical tests |

> **To update this reference for a newer cmux version:**
> 1. Run `cmux version` — note the new version number
> 2. Read the cmux CHANGELOG between the version above and your current version:
>    `https://github.com/manaflow-ai/cmux/blob/main/CHANGELOG.md`
> 3. Run `cmux browser --help` and `cmux --help` — diff against the commands documented here
> 4. Check open GitHub issues for new bugs: `gh issue list --repo manaflow-ai/cmux --state open`
> 5. Update affected sections, bump the reference version and "Written for cmux" field

---

### Version check

Run `cmux version` to see your version. Key version differences:

| Feature | v0.62.x | v0.63.0+ |
|---|---|---|
| React form `fill` | Broken — use `type` instead | Fixed (native value setter) |
| Cloudflare CAPTCHA | Blocked — tell user | Fixed |
| Browser blank after reopen | Possible | Fixed |
| Browser freeze after split | Possible | Fixed |
| Browser profile import | Not available | Available |
| `window.open()` popups | Not available | Available with shared OAuth |
| `state save/load` | Broken (js_error) | Works |
| SSH workspaces | Not available | Available (`cmux ssh`) |

If you're on **v0.62.x**, pay special attention to sections 8, 19, 22 — workarounds are mandatory.

## What is cmux

cmux is a **native macOS terminal application** (Ghostty-based) with a built-in browser.
It is NOT an MCP server, NOT a Playwright wrapper, NOT a library.
All cmux commands are **regular shell commands** — run them via **Bash**, never via MCP tools.

Binary: `/Applications/cmux.app/Contents/Resources/bin/cmux`

**Browser engine:** Currently **WKWebView** (WebKit). A Chromium content shell build exists
(`github.com/manaflow-ai/chromium`, arm64) but is not yet integrated as default. Some
CDP-dependent commands (`viewport`, `offline`, `trace`, `screencast`) return `not_supported`.

**Architecture:** cmux CLI (`bin/cmux`) is a thin client. Every command goes through a
**Unix socket** (`~/Library/Application Support/cmux/cmux.sock`) as JSON-RPC to the cmux GUI app:
```
CLI (cmux browser click e3) → Unix socket → cmux.app (Swift/AppKit) → WKWebView.evaluateJavaScript()
```
This means: if WKWebView JavaScript execution is blocked (e.g., by `alert()` dialog),
**all CLI commands hang** — including unrelated ones on the same surface.

**How snapshots work internally:** cmux injects JavaScript via `WKWebView.evaluateJavaScript()`
into an isolated `WKContentWorld`. The script walks the accessibility tree, finds interactive
elements (input, button, a, select, textarea), assigns sequential refs (e1, e2...), and
returns a text tree. Refs are stored **in cmux's memory, not in the DOM** — that's why they
become invalid after any DOM change.

**How fill/type work internally (v0.63.0+):** Both use the native value setter from the
HTMLInputElement prototype (same approach as Playwright/Puppeteer), then dispatch `input`
and `change` events. This ensures React/Vue/Angular state updates work correctly.
In **v0.62.x and earlier**, `fill` used direct `el.value = x` which didn't trigger
React state updates — `type` (keystroke simulation) was the only reliable option.

**Version note:** Check your version with `cmux version`. v0.63.0 fixed React form
compatibility, Cloudflare CAPTCHA, blank browser after reopen, and browser freeze after
pane split. If you're on 0.62.x, the workarounds in this doc are critical.

---

## 1. Opening a Browser

### The correct way (with --json for reliable parsing)

```bash
RAW=$(cmux --json browser open https://example.com)
S=$(echo "$RAW" | python3 -c "import sys,json; print(json.load(sys.stdin)['surface_ref'])")
```

The `--json` output returns structured data:
```json
{
  "surface_ref": "surface:15",
  "pane_ref": "pane:9",
  "workspace_ref": "workspace:4",
  "created_split": true,
  "placement_strategy": "split_right"
}
```

**Simpler alternative** (works in most cases):
```bash
RAW=$(cmux browser open https://example.com)
S=$(echo "$RAW" | grep -o 'surface:[0-9]*' | head -1)
```

`cmux browser open` defaults to `$CMUX_WORKSPACE_ID` when `--workspace` is omitted.
This env var is auto-set by cmux in every terminal — it points to the workspace
where the terminal physically lives. The browser opens **next to the agent**, not
wherever the user is looking.

### Explicit workspace targeting (rare)

```bash
cmux browser open https://example.com --workspace workspace:2
cmux browser open https://example.com --window window:1
```

### Aliases: `open`, `open-split`, `new` are interchangeable

```bash
cmux browser open https://example.com        # all three do the same thing
cmux browser open-split https://example.com
cmux browser new https://example.com
```

### Alternative: new-pane

```bash
RAW=$(cmux new-pane --type browser --url https://example.com)
S=$(echo "$RAW" | grep -o 'surface:[0-9]*' | head -1)
```

### Alternative: new-surface (into existing pane)

```bash
RAW=$(cmux new-surface --type browser --url https://example.com --pane pane:1)
S=$(echo "$RAW" | grep -o 'surface:[0-9]*' | head -1)
```
Opens a browser tab in an existing pane instead of creating a new split.

Both `new-pane` and `new-surface` use `$CMUX_WORKSPACE_ID` automatically if `--workspace` is omitted.

### open-split — UNRELIABLE with --url

`cmux browser open-split --url <url>` has a race condition — the URL may not load.
Use two steps instead:
```bash
RAW=$(cmux browser open-split)
S=$(echo "$RAW" | grep -o 'surface:[0-9]*' | head -1)
sleep 1
cmux browser --surface $S goto https://example.com
```

### DO NOT DO THIS

```bash
# WRONG — finds the user's visible workspace, not the agent's workspace
WORKSPACE=$(cmux list-workspaces 2>/dev/null | grep '\*' | awk '{print $1}')
cmux new-pane --type browser --workspace $WORKSPACE --url {url}
```
This opens the browser in whichever workspace the user is currently viewing,
not where the agent is running. If the agent is in workspace 1 and the user
is in workspace 3, the browser appears in workspace 3.

### Closing (MANDATORY)

```bash
cmux close-surface --surface $S
```
**Always close the browser when done.** Never leave it open while writing reports,
waiting for other agents, or between tasks. One surface per task — open, use, close.

---

## 2. Self-Diagnostics & Context

Before starting automation, the agent can inspect its own context:

### identify — who am I?

```bash
cmux identify
```
Returns JSON with caller context:
```json
{
  "caller": {
    "workspace_ref": "workspace:4",
    "surface_ref": "surface:13",
    "pane_ref": "pane:4",
    "surface_type": "terminal",
    "is_browser_surface": false
  }
}
```
Use this to confirm which workspace you're in, and to verify `$CMUX_WORKSPACE_ID` is set.

### surface-health — is the UI stable?

```bash
cmux surface-health
```
Lists health status for all surfaces in the current workspace:
```
surface:7  type=terminal in_window=true
surface:15 type=browser  in_window=true
```
**Run before automation loops** to confirm the browser surface is stable and visible.
If a surface shows `in_window=false`, it may be in a transitional state — wait and retry.

### browser identify — browser surface info

```bash
cmux browser --surface $S identify
```
Returns browser-specific metadata: URL, title, surface type. Different from `cmux identify`
which returns the caller terminal context.

### tree — workspace hierarchy

```bash
cmux tree                        # current window
cmux tree --all                  # all windows
cmux tree --workspace workspace:2  # specific workspace
cmux tree --json                 # structured JSON output
```
Shows the full hierarchy: window -> workspace -> pane -> surface.
Useful for debugging which surfaces are open where:
```
window window:1 [current]
├── workspace workspace:1 "myproject"
│   └── pane pane:1
│       ├── surface surface:1 [terminal] "Claude Code"
│       └── surface surface:15 [browser] "https://localhost:3000"
```

### Detecting cmux environment

Check if you're running inside cmux:
```bash
if [ -z "$CMUX_WORKSPACE_ID" ]; then
  echo "Not inside cmux — browser commands won't work"
fi
```

### Environment variables

```
$CMUX_WORKSPACE_ID   — UUID of the workspace this terminal lives in (auto-set)
$CMUX_SURFACE_ID     — UUID of this terminal surface (auto-set)
$CMUX_SOCKET_PATH    — Unix socket path (auto-set, rarely needed)
```

---

## 3. Surface Management

All browser commands require a surface handle:
```bash
cmux browser --surface $S <subcommand> [args]
# Short form (surface as first positional arg):
cmux browser $S <subcommand> [args]
```

**One surface per task.** Don't accumulate open surfaces. Close before opening a new one.

Check current viewport size:
```bash
cmux browser --surface $S eval 'window.innerWidth + "x" + window.innerHeight'
```

---

## 4. Navigation

```bash
cmux browser --surface $S goto <url>           # navigate to URL (alias: navigate)
cmux browser --surface $S back                 # history back
cmux browser --surface $S forward              # history forward
cmux browser --surface $S reload               # reload page
cmux browser --surface $S url                  # get current URL (alias: get-url)
```

All navigation commands support `--snapshot-after` for immediate DOM capture.

### Always verify navigation — the get url → wait → snapshot pattern

```bash
# 1. Navigate
cmux browser --surface $S goto https://example.com/dashboard

# 2. Verify URL changed (if still about:blank, navigate didn't happen)
URL=$(cmux browser --surface $S url)

# 3. Only then wait for load
cmux browser --surface $S wait --load-state complete

# 4. Then snapshot
cmux browser --surface $S snapshot -i
```

**If `url` returns `about:blank` or empty** — the page hasn't navigated yet.
Don't call `wait --load-state` on `about:blank` — it will return immediately
and your snapshot will be empty. Navigate first, then wait.

---

## 5. Waiting

```bash
cmux browser --surface $S wait --load-state complete              # page fully loaded
cmux browser --surface $S wait --load-state interactive           # DOM ready (faster)
cmux browser --surface $S wait --selector '#app'                  # element appears
cmux browser --surface $S wait --text 'Welcome'                   # text appears on page
cmux browser --surface $S wait --url-contains '/dashboard'        # URL contains substring
cmux browser --surface $S wait --url '/dashboard'                 # alias for --url-contains
cmux browser --surface $S wait --function 'window.__ready===true' # custom JS condition
```

All wait commands accept `--timeout-ms <ms>` (default varies) or `--timeout <seconds>`:
```bash
cmux browser --surface $S wait --selector '#result' --timeout-ms 10000
```

### What works and what doesn't

| Load state | WKWebView support |
|---|---|
| `interactive` | Works |
| `complete` | Works |
| `networkidle` | NOT supported — use `complete` instead |

**Rule:** Always `wait --load-state complete` after `goto` before taking snapshots.

For SPAs that load data after page load, use `wait --function` or `wait --selector`:
```bash
cmux browser --surface $S wait --function 'document.querySelectorAll(".item").length > 0'
```

---

## 6. DOM Inspection — Snapshots & Refs

### Interactive snapshot (primary tool)

```bash
cmux browser --surface $S snapshot -i
```

Returns an accessibility tree with **element refs** (e1, e2, e3...):
```
- document "My App"
    - textbox "Username" [ref=e1]
    - textbox "Password" [ref=e2]
    - button "Login" [ref=e3]
    - link "Forgot password?" [ref=e4]
```

Use these refs for all subsequent interactions (`click e3`, `fill e1 'admin'`, etc.).

### Snapshot variants

```bash
cmux browser --surface $S snapshot -i                    # interactive elements with refs
cmux browser --surface $S snapshot --compact              # condensed format
cmux browser --surface $S snapshot --interactive --compact # both: refs + condensed
cmux browser --surface $S snapshot --selector '#form'     # scope to specific element
cmux browser --surface $S snapshot --max-depth 3          # limit DOM depth
cmux browser --surface $S snapshot -i --selector '#nav'   # interactive + scoped
```

### Refs are ephemeral

Refs (e1, e2...) are **invalidated after any DOM change**: navigation, click, form submit,
modal open/close, SPA route change. **Always re-snapshot after actions:**

```bash
cmux browser --surface $S click e3
cmux browser --surface $S wait --load-state complete
cmux browser --surface $S snapshot -i   # get fresh refs — old e1/e2/e3 are dead
```

This is the #1 mistake agents make: using stale refs after a page change.

### When snapshot fails (js_error)

Some complex pages break the snapshot JavaScript. Fallback chain:
1. `cmux browser --surface $S url` — confirm navigation happened
2. `cmux browser --surface $S get text 'body'` — plain text content
3. `cmux browser --surface $S get html 'body'` — raw HTML
4. `cmux browser --surface $S screenshot --out /tmp/debug.png` — visual check
5. Navigate to a simpler intermediate page, then retry snapshot

---

## 7. Interaction Commands

### Selectors: refs vs CSS vs accessibility locators

**Priority order (most reliable first):**

1. **Refs from `snapshot -i`** (e1, e2...) — unambiguous, no quoting issues
2. **Accessibility locators via `find`** — resilient to DOM changes
3. **CSS selectors** — fragile, quoting issues, but universal

```bash
# Best: use refs
cmux browser --surface $S click e3

# Good: accessibility locator
cmux browser --surface $S find role button --name 'Submit'

# OK: CSS (watch quoting)
cmux browser --surface $S click '#submit-btn'
cmux browser --surface $S click 'button[type="submit"]'   # single quotes outside
```

CSS selectors with embedded quotes **break** the CLI parser. Always use refs when available.

### focus-webview — give keyboard control to the page

Before typing into the browser, the webview must have keyboard focus:
```bash
cmux browser --surface $S focus-webview
# Verify:
cmux browser --surface $S is-webview-focused   # returns true/false
```
If `is-webview-focused` returns false, keyboard input (`type`, `press`) won't reach the page.

### click / dblclick / hover / focus

```bash
cmux browser --surface $S click e3
cmux browser --surface $S dblclick e5
cmux browser --surface $S hover e2
cmux browser --surface $S focus e1               # focus on element (for forms)
cmux browser --surface $S check e7               # checkbox on
cmux browser --surface $S uncheck e7             # checkbox off
cmux browser --surface $S scroll-into-view e10   # scroll element into view
```

### type vs fill — CRITICAL DIFFERENCE

| | `type` | `fill` |
|---|---|---|
| **Mechanism** | Simulates keystrokes one-by-one (keydown/keypress/input/keyup per char) | Sets value directly (like `element.value = text` + input event) |
| **React/SPA** | Better — triggers all keyboard events that React listens to | May not trigger onChange in controlled inputs |
| **Autocomplete** | Triggers suggestions | Does not trigger |
| **Speed** | Slower (character-by-character) | Faster (instant) |
| **Appends or replaces** | **Appends** to existing value (does not clear first) | **Replaces** entire value (clears first) |
| **Clear field** | No built-in clear. Use: `focus ref`, `press Control+a`, `press Backspace` | `fill ref ""` clears the field |
| **Use when** | React forms, autocomplete, validation-on-keystroke | Simple forms, clearing fields, non-React apps |

**IMPORTANT: `type` appends, `fill` replaces.** If the field already has text and you
use `type`, the new text is added after the existing value. To clear first:
```bash
cmux browser --surface $S focus e1
cmux browser --surface $S press Control+a
cmux browser --surface $S press Backspace
cmux browser --surface $S type e1 'new value'
```

**Syntax (both accept refs or CSS selectors):**
```bash
cmux browser --surface $S type e1 'search query'
cmux browser --surface $S fill e2 'admin@example.com'
cmux browser --surface $S fill e2 ''                    # clear field
```

**With explicit flags (safer — avoids arg parsing issues):**
```bash
cmux browser --surface $S type --selector e1 --text 'search query'
cmux browser --surface $S fill --selector e2 --text 'admin@example.com'
```

### The reliable input pattern (focus → clear → type)

For maximum reliability, especially with React/SPA forms:
```bash
cmux browser --surface $S focus e1            # 1. focus the element
cmux browser --surface $S press Control+a     # 2. select all existing text
cmux browser --surface $S press Backspace     # 3. delete it
cmux browser --surface $S type e1 'new value' # 4. type new value character-by-character
```

### press / keydown / keyup (alias: key)

```bash
cmux browser --surface $S press Enter
cmux browser --surface $S press Tab
cmux browser --surface $S press Escape
cmux browser --surface $S press ArrowDown
cmux browser --surface $S press Control+a       # select all
cmux browser --surface $S press Meta+c          # copy (Cmd on Mac)
cmux browser --surface $S press Shift+Tab       # reverse tab
```

### select (dropdowns)

```bash
cmux browser --surface $S select e5 'option-value'
```

### scroll

```bash
cmux browser --surface $S scroll --dy 300           # scroll down 300px
cmux browser --surface $S scroll --dy -200          # scroll up 200px
cmux browser --surface $S scroll --dx 100           # scroll right
cmux browser --surface $S scroll --selector '#panel' --dy 500   # scroll inside element
```

---

## 8. --snapshot-after Flag

Combines action + re-snapshot in one call. Saves a round-trip:
```bash
cmux browser --surface $S click e3 --snapshot-after
cmux browser --surface $S goto https://example.com --snapshot-after
cmux browser --surface $S reload --snapshot-after
```

With `--json`, returns structured snapshot data:
```bash
cmux --json browser --surface $S click e3 --snapshot-after
```

### SAFE to use with:
`click`, `dblclick`, `hover`, `check`, `uncheck`, `goto`, `back`, `forward`, `reload`, `select`, `press`

### UNSAFE with type/fill (positional args)

```bash
# DANGEROUS — --snapshot-after may be parsed as part of the text value:
cmux browser --surface $S fill e1 admin --snapshot-after
# Result: field contains "admin --snapshot-after" (!!!)
```

**Safe alternatives:**
```bash
# Option 1: Use --text flag explicitly
cmux browser --surface $S fill --selector e1 --text 'admin' --snapshot-after

# Option 2: Separate commands (most reliable)
cmux browser --surface $S fill e1 'admin'
cmux browser --surface $S snapshot -i
```

**Rule of thumb:** When using `type` or `fill`, either use explicit `--selector`/`--text` flags,
or run snapshot as a separate command. Never rely on positional args + `--snapshot-after` together.

---

## 9. Data Extraction

### get (read page data)

```bash
cmux browser --surface $S get url                          # current URL
cmux browser --surface $S get title                        # page title
cmux browser --surface $S get text 'body'                  # text content (selector REQUIRED)
cmux browser --surface $S get html '#app'                  # HTML (selector REQUIRED)
cmux browser --surface $S get value '#email'               # input value
cmux browser --surface $S get attr '#logo' --attr src      # element attribute
cmux browser --surface $S get count '.item'                # number of matching elements
cmux browser --surface $S get box '#header'                # bounding box (x, y, width, height)
cmux browser --surface $S get styles '#btn' --property color  # CSS property value
```

**Important:** `get text` and `get html` REQUIRE a selector argument. Minimum: `'body'`.
Calling without selector is an error.

### is (check element state)

```bash
cmux browser --surface $S is visible '#modal'     # returns true/false
cmux browser --surface $S is enabled '#submit'
cmux browser --surface $S is checked '#agree'
```

### find (locate elements — accessibility-based, more resilient than CSS)

```bash
cmux browser --surface $S find role button                 # by ARIA role
cmux browser --surface $S find role button --name 'Submit' # by role + accessible name
cmux browser --surface $S find text 'Login'                # by visible text
cmux browser --surface $S find text 'Login' --exact        # exact match (not substring)
cmux browser --surface $S find label 'Email'               # by associated label
cmux browser --surface $S find label 'Email' --exact       # exact label match
cmux browser --surface $S find placeholder 'Enter name'    # by placeholder text
cmux browser --surface $S find alt 'Product image'         # by alt text
cmux browser --surface $S find title 'Open settings'       # by title attribute
cmux browser --surface $S find testid 'login-form'         # by data-testid
cmux browser --surface $S find first '.card'               # first matching element
cmux browser --surface $S find last '.card'                # last matching element
cmux browser --surface $S find nth --index 2 '.card'       # nth matching element
```

**Use `find` for resilient selectors** — role, label, placeholder, and testid survive
DOM restructuring better than CSS selectors.

### highlight (visual debug)

```bash
cmux browser --surface $S highlight '#target'   # outlines element on page visually
```

---

## 10. Screenshots

```bash
cmux browser --surface $S screenshot --out /tmp/page.png
cmux browser --surface $S screenshot --out /tmp/page.png --json   # returns metadata
```

Screenshots capture exactly what the browser pane shows — same dimensions as the pane.

**Tip:** Wait for page load and hide overlays before screenshotting:
```bash
cmux browser --surface $S wait --load-state complete
cmux browser --surface $S eval 'document.querySelectorAll(".cookie-banner, .popup").forEach(e => e.style.display="none")'
cmux browser --surface $S screenshot --out /tmp/clean.png
```

---

## 11. JavaScript Execution

```bash
cmux browser --surface $S eval 'document.title'
cmux browser --surface $S eval 'document.querySelectorAll("a").length'
cmux browser --surface $S eval 'window.scrollTo(0, document.body.scrollHeight)'

# Explicit --script flag (safer for scripts with special chars):
cmux browser --surface $S eval --script 'document.title'
```

For multi-line or complex scripts:
```bash
cmux browser --surface $S eval '
  const els = document.querySelectorAll(".widget");
  els.forEach(el => el.style.display = "none");
  "hidden " + els.length + " widgets"
'
```

### Script/style injection (persistent)

```bash
cmux browser --surface $S addinitscript 'window.__testMode = true'   # runs on every page load
cmux browser --surface $S addscript 'console.log("injected")'        # runs once now
cmux browser --surface $S addstyle 'body { outline: 1px solid red }'  # inject CSS
```

### DANGER: alert() / confirm() / prompt() block EVERYTHING

**NEVER call `alert()`, `confirm()`, or `prompt()` via `eval`.** These show native modal
dialogs that block all JavaScript execution in WKWebView. While the dialog is open:
- ALL `eval`, `snapshot`, `wait`, `get`, `fill`, `type` commands **hang with timeout**
- The socket connection between CLI and GUI gets stuck
- Subsequent CLI processes may crash (`SIGABRT` in `NSFileHandle writeData:`)
- The entire browser surface becomes unresponsive

If a page **itself** shows an alert (not caused by you):
```bash
# IMMEDIATELY accept/dismiss before any other command
cmux browser --surface $S dialog accept
# or
cmux browser --surface $S dialog dismiss
```

If commands already hang and `dialog accept` also hangs:
```bash
# Last resort: close the surface from another terminal
cmux close-surface --surface $S
```

**Safe alternative to alert() for debugging:**
```bash
# Instead of eval 'alert("debug")'  — use console.log:
cmux browser --surface $S eval 'console.log("debug message")'
cmux browser --surface $S console list   # read it here
```

### When eval returns js_error

Complex pages can break JS execution. Recovery:
1. **Check for pending dialogs first** — `dialog accept` (an open alert blocks everything)
2. Check `url` — confirm navigation happened
3. Try simpler expressions (`document.title` vs complex queries)
4. Check `errors list` — the page's own JS may be crashing
5. Navigate to a simpler page, retry from there

---

## 12. Cookies, Storage, State

### Cookies

```bash
cmux browser --surface $S cookies get                                # all cookies
cmux browser --surface $S cookies get --name session_id              # specific cookie
cmux browser --surface $S cookies set session_id abc123 --domain example.com --path /
cmux browser --surface $S cookies set token xyz --secure --expires 1735689600  # with flags
cmux browser --surface $S cookies clear                              # clear all
cmux browser --surface $S cookies clear --all                        # explicit clear all
cmux browser --surface $S cookies clear --name test                  # clear specific
```

### localStorage / sessionStorage

```bash
cmux browser --surface $S storage local get                          # all localStorage
cmux browser --surface $S storage local get token                    # specific key
cmux browser --surface $S storage local set token abc123             # set value
cmux browser --surface $S storage local clear                        # clear all
cmux browser --surface $S storage session get                        # sessionStorage
cmux browser --surface $S storage session set flow onboarding
```

### State persistence (save/restore full browser session)

```bash
cmux browser --surface $S state save /tmp/session.json     # save cookies + storage + state (works on v0.63.0+, broken on v0.62.x)
cmux browser --surface $S state load /tmp/session.json     # restore everything
```

**Critical for multi-step workflows:**
1. Login once → `state save /tmp/auth.json`
2. In next task/step → `state load /tmp/auth.json` → `reload`
3. Browser is now authenticated without re-entering credentials

### Browser profile import (v0.63.0+)

cmux can import cookies, history, and settings from Chrome, Firefox, Safari.
This is a GUI feature — use cmux Settings to import profiles. Not available
as a CLI command. Useful for testing with real user sessions without re-login.

---

## 13. Debugging: Console, Errors & Artifacts

### Console & Errors — always check on failure

```bash
cmux browser --surface $S console list     # JS console output
cmux browser --surface $S console clear
cmux browser --surface $S errors list      # JS errors
cmux browser --surface $S errors clear
```

**Rule:** When any interaction fails (click doesn't work, form doesn't submit, page
looks wrong), **immediately** run `errors list` and `console list`. They often reveal
the real problem (CORS error, missing API, JS exception).

### Debug artifact capture pattern

When something goes wrong, capture everything before investigating:
```bash
cmux browser --surface $S url                              # where are we?
cmux browser --surface $S errors list                      # JS errors
cmux browser --surface $S console list                     # console output
cmux browser --surface $S screenshot --out /tmp/failure.png # visual state
cmux browser --surface $S snapshot -i                      # DOM state
```

---

## 14. Frames, Dialogs & Downloads

### iframes

```bash
cmux browser --surface $S frame '#iframe-id'    # switch to iframe
cmux browser --surface $S frame main             # switch back to main page
```

After switching frame, **all commands** (snapshot, click, get, etc.) operate inside that frame.
Don't forget to switch back to `main` when done.

### Dialogs (alert/confirm/prompt)

```bash
cmux browser --surface $S dialog accept            # click OK
cmux browser --surface $S dialog dismiss           # click Cancel
cmux browser --surface $S dialog accept 'my text'  # type text + OK (for prompt())
```

### Downloads

```bash
cmux browser --surface $S click '#download-btn'
cmux browser --surface $S download wait --path /tmp/report.csv --timeout-ms 30000
```

---

## 15. Tabs

```bash
cmux browser --surface $S tab list
cmux browser --surface $S tab new https://example.com
cmux browser --surface $S tab switch 2           # switch to tab by index
cmux browser --surface $S tab switch surface:7   # switch to tab by surface ref
cmux browser --surface $S tab close 2
```

### window.open() popup support (v0.63.0+)

cmux handles `window.open()` popups with shared OAuth context.
Popup windows open in the same workspace, so OAuth flows (Google, GitHub) work.

---

## 16. Viewport & Responsive Testing

### viewport command — NOT SUPPORTED on WKWebView

```bash
# This WILL FAIL with "not_supported":
cmux browser --surface $S viewport 1440 900
```

cmux uses WKWebView (WebKit), not Chromium. The `viewport` subcommand relies on
Chrome DevTools Protocol and is not available.

### Workaround: resize the pane

The browser viewport = the pane size. Control it via `resize-pane`:

```bash
cmux resize-pane --pane pane:N -R --amount 200    # expand right by 200px
cmux resize-pane --pane pane:N -L --amount 100    # expand left
cmux resize-pane --pane pane:N -U --amount 50     # expand up
cmux resize-pane --pane pane:N -D --amount 50     # expand down
```

To find the pane ID:
```bash
cmux list-panes                                   # lists all panes in current workspace
# Or use --json from the browser open command — it includes pane_ref
```

After resizing, verify:
```bash
cmux browser --surface $S eval 'window.innerWidth + "x" + window.innerHeight'
```

### For responsive screenshots

Resize the pane, screenshot, restore:
```bash
CURRENT_WIDTH=$(cmux browser --surface $S eval 'window.innerWidth')
cmux browser --surface $S screenshot --out /tmp/desktop.png

# Narrow for mobile
cmux resize-pane --pane pane:N -L --amount 400
sleep 0.5
cmux browser --surface $S screenshot --out /tmp/mobile.png

# Restore
cmux resize-pane --pane pane:N -R --amount 400
```

---

## 17. Network (Limited on WKWebView)

```bash
cmux browser --surface $S network requests                     # list captured requests
cmux browser --surface $S network route '**/*.png' --abort     # block images
cmux browser --surface $S network route '/api/*' --body '{"mock":true}'  # mock API
cmux browser --surface $S network unroute '**/*.png'           # remove rule
```

Network interception is limited on WKWebView — may not work for all request types.
For reliable API testing, use `curl` directly instead.

---

## 18. NOT Supported on WKWebView

These return `not_supported` or silently fail:

| Command | Why |
|---|---|
| `viewport <w> <h>` | Requires CDP (Chrome DevTools Protocol) |
| `geolocation/geo <lat> <lng>` | Requires CDP |
| `offline true/false` | Requires CDP |
| `trace start/stop` | Requires CDP |
| `screencast start/stop` | Requires CDP |
| `input mouse/keyboard/touch` (low-level) | Requires CDP |
| `wait --load-state networkidle` | Not available on WKWebView — use `complete` |
| Network interception (complex) | Partially works, not reliable for all cases |
| Cloudflare/captcha verification | Fixed in v0.63.0. Broken in v0.62.x — see below |
| Self-signed SSL certificates | WKWebView rejects them with no bypass option ([#2035](https://github.com/manaflow-ai/cmux/issues/2035)) |

Use high-level commands (`click`, `fill`, `type`, `press`, `scroll`, `wait`, `snapshot`)
instead — these all work.

### Cloudflare-protected sites

**v0.63.0+:** Fixed ([PR #1877](https://github.com/manaflow-ai/cmux/pull/1877)).
The fix scoped cmux's injected scripts (`console.log` hook, `__cmux*` globals) to
`forMainFrameOnly: true`, preventing them from running inside cross-origin CAPTCHA iframes
where Cloudflare/reCAPTCHA/hCaptcha would detect them and flag the session as bot.

**v0.62.x and earlier:** Cloudflare verification **does not work**. cmux injected telemetry
scripts into all frames including CAPTCHA iframes, which Cloudflare detected as bot behavior.
If you encounter Cloudflare on v0.62.x — stop and tell the user. Use `curl` for API access,
or ask the user to provide cookies/tokens, or upgrade cmux.

### Self-signed SSL certificates

WKWebView rejects self-signed or invalid SSL certs with no user bypass option.
If testing a local dev server with self-signed cert, use HTTP instead of HTTPS,
or configure the server with a valid cert.

---

## 19. React / SPA Form Handling

**v0.63.0+:** `fill`, `type`, and `select` now use the native value setter from the
HTMLInputElement prototype ([PR #2059](https://github.com/manaflow-ai/cmux/pull/2059)),
same approach as Playwright/Puppeteer. Both `fill` and `type` correctly trigger React/Vue/Angular
state updates. The workarounds below are still good practice but less critical.

**v0.62.x and earlier:** `fill` uses direct `el.value = x` which does NOT trigger React
state updates. Only `type` (keystroke simulation) reliably works with React controlled inputs.

### Recommended approach for React forms (works on all versions):

```bash
# 1. Snapshot to get refs
cmux browser --surface $S snapshot -i

# 2. Focus the input (REQUIRED — without focus, type may not reach the element)
cmux browser --surface $S focus e1

# 3. Clear existing value (if any)
cmux browser --surface $S press Control+a
cmux browser --surface $S press Backspace

# 4. Type the new value (keystroke simulation — triggers React events)
cmux browser --surface $S type e1 'admin@example.com'

# 5. Verify the value was set
cmux browser --surface $S get value e1
```

### If `type` doesn't work either (rare):

Fall back to JavaScript with native event dispatch:
```bash
cmux browser --surface $S eval '
  const input = document.querySelector("input[name=email]");
  const nativeInputValueSetter = Object.getOwnPropertyDescriptor(
    window.HTMLInputElement.prototype, "value"
  ).set;
  nativeInputValueSetter.call(input, "admin@example.com");
  input.dispatchEvent(new Event("input", { bubbles: true }));
  input.dispatchEvent(new Event("change", { bubbles: true }));
'
```

### Login form pattern (universal):

```bash
RAW=$(cmux browser open http://localhost:3000/login)
S=$(echo "$RAW" | grep -o 'surface:[0-9]*' | head -1)
cmux browser --surface $S wait --load-state complete
cmux browser --surface $S snapshot -i
# Output: e1=username, e2=password, e3=submit button

cmux browser --surface $S focus e1
cmux browser --surface $S type e1 'admin'
cmux browser --surface $S focus e2
cmux browser --surface $S type e2 'password123'
cmux browser --surface $S click e3
cmux browser --surface $S wait --load-state complete
cmux browser --surface $S url   # verify redirect to /dashboard
```

---

## 20. Multi-Agent Workflow Isolation

### Problem

When multiple agents run in parallel (e.g., Agent A in workspace 1, Agent B in workspace 3),
browser panes can open in the wrong workspace if workspace targeting is incorrect.
Each agent must be fully independent — its own workspace, its own surfaces.

### Rules

1. **Never use `list-workspaces | grep '\*'`** — it returns the user's visible workspace
2. **Rely on `$CMUX_WORKSPACE_ID`** — auto-set per terminal, always correct
3. **One surface per task** — open, use, close. Don't share surfaces between tasks
4. **Close immediately** — `cmux close-surface` as soon as testing is done,
   before writing reports or signaling results
5. **Don't switch workspaces** — stay in your own workspace
6. **Don't leave state behind** — close all surfaces you opened, even on error
7. **Save/restore sessions** — if another step needs your auth, use `state save/load`

### Workflow isolation pattern

Each agent workflow should follow this lifecycle:
```bash
# === START ===
# Verify we're in cmux
[ -z "$CMUX_WORKSPACE_ID" ] && echo "ERROR: not in cmux" && exit 1

# Open browser in our own workspace (automatic via $CMUX_WORKSPACE_ID)
RAW=$(cmux browser open $URL)
S=$(echo "$RAW" | grep -o 'surface:[0-9]*' | head -1)

# === WORK ===
# ... all browser commands use --surface $S ...

# === CLEANUP (always, even on error) ===
cmux close-surface --surface $S
```

### Surface isolation (important)

Each browser surface is a **completely independent session**: separate cookies,
separate localStorage, separate sessionStorage, separate history. Two surfaces
visiting the same site are like two different browser profiles.

To share auth between surfaces, use `state save` / `state load`:
```bash
# Surface A: login and save
cmux browser --surface $A state save /tmp/auth.json

# Surface B: load the auth
cmux browser --surface $B state load /tmp/auth.json
cmux browser --surface $B reload   # apply loaded cookies
```

### What each agent needs to know

- cmux is NOT an MCP server — all commands run via Bash
- `cmux browser open` automatically uses `$CMUX_WORKSPACE_ID` — never use `list-workspaces`
- refs from `snapshot -i` are ephemeral — re-snapshot after every DOM change
- `type` appends text, `fill` replaces — know the difference
- on v0.62.x: `type` is better than `fill` for React; on v0.63.0+: both work
- close browser before reporting results — always `cmux close-surface`
- check `errors list` when something doesn't work — it reveals the real problem
- `read-screen` / `capture-pane` is for terminals only, NOT for browsers
- `alert()` / `confirm()` / `prompt()` will deadlock everything — never use in eval
- always use `--timeout-ms` on `wait` commands
- don't chain long commands with `&&` — if one hangs, the rest won't run
- self-signed HTTPS certs don't work — use HTTP for local dev
- each surface is an isolated session — use `state save/load` to share auth

---

## 21. Common Agent Mistakes

### Mistake 1: Using `read-screen` on browser surfaces
`read-screen` / `capture-pane` — these are **terminal-only** commands.
They read terminal text output (shell, vim, logs).
For browsers, use `snapshot`, `get text`, `get html`, or `screenshot`.

### Mistake 2: Using stale refs after DOM change
Refs (e1, e2...) from `snapshot -i` become invalid after any click, navigation,
or page update. **Always re-snapshot** to get fresh refs.

### Mistake 3: `--snapshot-after` with fill/type positional args
The flag gets parsed as text content: `fill e1 admin --snapshot-after` → field contains
`"admin --snapshot-after"`. Use `--text` flag or separate commands.

### Mistake 4: Not verifying URL before wait
If the page is still `about:blank`, `wait --load-state complete` returns immediately.
Always check `url` first.

### Mistake 5: Not focusing before type
Without focus, keystrokes may go to the terminal instead of the browser input.
Use `focus e1` before `type e1 'text'`, or at minimum `click e1` first.

### Mistake 6: Opening browser in user's workspace
Using `list-workspaces | grep '\*'` finds the user's visible workspace, not the agent's.
Just use `cmux browser open` — it targets `$CMUX_WORKSPACE_ID` automatically.

### Mistake 7: Never closing the browser
Forgetting `cmux close-surface` leaves orphaned browser panes consuming resources.
Close as soon as you're done, before writing reports.

### Mistake 8: Using `viewport` or `offline` commands
These are CDP-only and return `not_supported` on WKWebView.
Use `resize-pane` for viewport control, and real network conditions for offline testing.

### Mistake 9: Trying to pass Cloudflare verification (v0.62.x)
On v0.62.x, WKWebView cannot complete Cloudflare bot challenges. Stop and tell the user.
On v0.63.0+ this is fixed.

### Mistake 10: Using networkidle load state
`wait --load-state networkidle` is not supported. Use `complete` and optionally
`wait --function` for dynamic content.

### Mistake 11: Calling alert()/confirm()/prompt() via eval
These native dialogs **block all JavaScript** in WKWebView. While open, every
`eval`, `snapshot`, `wait`, `get`, `fill`, `type` command hangs. The CLI process
may crash with SIGABRT when the bash timeout kills it while socket is blocked.
**Never use `alert()` in eval.** Use `console.log()` + `console list` for debugging.

### Mistake 12: Chaining long commands with &&
If one command hangs (e.g., eval on a page with alert, or wait without timeout),
bash won't execute subsequent commands. Run each command separately:
```bash
# BAD: if goto hangs, close-surface never runs
cmux browser --surface $S goto $URL && cmux browser --surface $S wait ... && cmux close-surface --surface $S

# GOOD: separate commands, each can be interrupted
cmux browser --surface $S goto $URL
cmux browser --surface $S wait --load-state complete --timeout-ms 10000
cmux close-surface --surface $S
```

### Mistake 13: Not using --timeout-ms on wait
Without explicit timeout, `wait` uses a default that may be too long (or too short).
Always specify: `--timeout-ms 10000` (10s) or `--timeout-ms 30000` (30s).

### Mistake 14: Opening HTTPS with self-signed cert
WKWebView rejects self-signed SSL certificates with no bypass option.
Use HTTP for local dev servers, or configure a valid cert.

---

## 22. Troubleshooting

### ALL commands hang / return js_error / timeout
**Most likely cause: an open `alert()` / `confirm()` / `prompt()` dialog.**
A native dialog blocks all JavaScript in WKWebView. While open, every command hangs.

Recovery sequence:
```bash
# 1. Try accepting the dialog
cmux browser --surface $S dialog accept

# 2. If that also hangs — the socket is deadlocked.
#    Close the surface from another terminal tab:
cmux close-surface --surface $S

# 3. If cmux itself is unresponsive — the user must manually
#    click OK on the dialog in the browser pane, or close the pane via GUI.
```

**Prevention:** Never call `alert()`, `confirm()`, `prompt()` via `eval`.
Use `console.log()` + `console list` for debugging instead.

### CLI process crashes with SIGABRT
This happens when a long-running command (eval, wait, snapshot) is killed by
bash timeout while the CLI is still waiting for a socket response. The CLI tries
to write an error to stdout, but the pipe is already closed → `NSFileHandle writeData:`
throws → `abort()`. This is a cmux CLI bug, not your fault. To avoid:
- Use `--timeout-ms` on all `wait` commands
- Don't chain long commands with `&&`
- Never trigger blocking dialogs via `eval`

### snapshot -i returns js_error
**First: check for pending dialogs** — `dialog accept`. If that's not it:
```bash
cmux browser --surface $S get url        # confirm we navigated
cmux browser --surface $S get text 'body' # plain text fallback
cmux browser --surface $S screenshot --out /tmp/debug.png
```

### fill/type doesn't work on input
1. `focus e1` first — ensure element has focus
2. Try `type` instead of `fill` (on v0.62.x, `fill` doesn't trigger React state)
3. Clear before typing: `press Control+a` + `press Backspace`
4. Fall back to JS eval (see React section)
5. Check `errors list` — JS errors may be blocking interaction
6. On v0.63.0+, both `fill` and `type` should work with React

### Element not found / stale ref
Refs from `snapshot -i` become stale after any DOM change.
Always re-snapshot after clicks, navigation, or form submissions.

### Browser shows blank / 0x0 viewport
The pane was opened in an invisible workspace. Close and reopen:
```bash
cmux close-surface --surface $S
RAW=$(cmux browser open https://example.com)
S=$(echo "$RAW" | grep -o 'surface:[0-9]*' | head -1)
```
Fixed in v0.63.0 ([PR #2141](https://github.com/manaflow-ai/cmux/pull/2141)).

### Browser freezes after pane split
Known issue on v0.62.x. Fixed in v0.63.0 ([PR #1852](https://github.com/manaflow-ai/cmux/issues/1852)).
If stuck: close the browser surface and reopen.

### Page keeps reloading on workspace switch
Known cmux issue ([#1132](https://github.com/manaflow-ai/cmux/issues/1132)).
**Don't switch workspaces** while browser is open — work in your own workspace.
Switching loses all browser state: scroll position, form data, auth.

### Dark mode text leak on light pages
After scrolling, text may turn white/invisible on light-mode pages
([#2337](https://github.com/manaflow-ai/cmux/issues/2337)). Open issue, no fix yet.
Workaround: reload the page.

### Pasted text invisible in input fields
Text pasted into input fields (especially CJK) renders as white/invisible
([#2083](https://github.com/manaflow-ai/cmux/issues/2083)). Open issue.
Workaround: use `type` or `fill` commands instead of clipboard paste.

### IOSurface exhaustion (long sessions)
After many surfaces opened/closed, cmux can accumulate 947+ IOSurface kernel clients,
causing browser/GPU crashes system-wide
([#2247](https://github.com/manaflow-ai/cmux/issues/2247)). If Chrome/Playwright
start crashing — restart cmux.

### CSS selectors with quotes break
Use refs from `snapshot -i` instead of CSS selectors.
If you must use CSS, use single quotes outside:
```bash
cmux browser --surface $S click 'button[data-action="submit"]'
```

### Sandbox conflicts
Agents in sandbox mode may not reach the cmux socket.
Verify with: `[ -z "$CMUX_WORKSPACE_ID" ] && echo "No cmux"`
Socket path: `${CMUX_SOCKET_PATH:-~/Library/Application Support/cmux/cmux.sock}`

### Screenshot appears blank
Page not fully loaded. Always:
```bash
cmux browser --surface $S wait --load-state complete
sleep 0.5   # extra safety for CSS animations / lazy images
cmux browser --surface $S screenshot --out /tmp/page.png
```

### Self-signed SSL certificates rejected
WKWebView has no bypass for invalid certs ([#2035](https://github.com/manaflow-ai/cmux/issues/2035)).
Use HTTP for local dev, or configure a valid cert.

### Arrow keys stop working in terminal after opening browser
Known issue (listed in TODO). Workaround: click on the terminal pane to restore focus.

---

## 23. Infinite Scroll & Lazy Loading

For pages with infinite scroll or lazy-loaded content:

```bash
# Get initial count
COUNT=$(cmux browser --surface $S get count '.item')

# Scroll down
cmux browser --surface $S scroll --dy 1000

# Wait for new content to load
cmux browser --surface $S wait --function "document.querySelectorAll('.item').length > $COUNT" --timeout-ms 5000

# Repeat as needed
cmux browser --surface $S scroll --dy 1000
cmux browser --surface $S wait --function "document.querySelectorAll('.item').length > $((COUNT + 10))" --timeout-ms 5000
```

For "Load more" buttons:
```bash
cmux browser --surface $S snapshot -i           # find the "Load more" button ref
cmux browser --surface $S click e15             # click it
cmux browser --surface $S wait --selector '.item:nth-child(21)'  # wait for new items
```

---

## 24. Typical Workflows

### Basic: open → inspect → close

```bash
RAW=$(cmux browser open http://localhost:3000)
S=$(echo "$RAW" | grep -o 'surface:[0-9]*' | head -1)
cmux browser --surface $S wait --load-state complete
cmux browser --surface $S snapshot -i
cmux browser --surface $S screenshot --out /tmp/page.png
cmux close-surface --surface $S
```

### Login flow

```bash
RAW=$(cmux browser open http://localhost:3000/login)
S=$(echo "$RAW" | grep -o 'surface:[0-9]*' | head -1)
cmux browser --surface $S wait --load-state complete
cmux browser --surface $S snapshot -i

# Fill form
cmux browser --surface $S focus e1
cmux browser --surface $S type e1 'admin'
cmux browser --surface $S focus e2
cmux browser --surface $S type e2 'password123'
cmux browser --surface $S click e3

# Verify login
cmux browser --surface $S wait --url-contains '/dashboard' --timeout-ms 10000
cmux browser --surface $S url

# Save auth state for other tasks
cmux browser --surface $S state save /tmp/auth.json

cmux close-surface --surface $S
```

### Multi-page testing

```bash
RAW=$(cmux browser open http://localhost:3000)
S=$(echo "$RAW" | grep -o 'surface:[0-9]*' | head -1)
cmux browser --surface $S wait --load-state complete

# Test page 1
cmux browser --surface $S snapshot -i
cmux browser --surface $S screenshot --out /tmp/home.png

# Navigate to page 2
cmux browser --surface $S goto http://localhost:3000/about
cmux browser --surface $S wait --load-state complete
cmux browser --surface $S snapshot -i          # MUST re-snapshot — new page, new refs
cmux browser --surface $S screenshot --out /tmp/about.png

# Navigate to page 3
cmux browser --surface $S goto http://localhost:3000/contact
cmux browser --surface $S wait --load-state complete
cmux browser --surface $S snapshot -i          # MUST re-snapshot again
cmux browser --surface $S screenshot --out /tmp/contact.png

cmux close-surface --surface $S
```

### Debug a failing page

```bash
RAW=$(cmux browser open http://localhost:3000/broken)
S=$(echo "$RAW" | grep -o 'surface:[0-9]*' | head -1)
cmux browser --surface $S wait --load-state complete

# Capture everything
cmux browser --surface $S errors list          # JS errors?
cmux browser --surface $S console list         # console output?
cmux browser --surface $S get text 'body'      # what's on the page?
cmux browser --surface $S screenshot --out /tmp/broken.png
cmux browser --surface $S eval 'document.querySelectorAll("[data-error]").length'

cmux close-surface --surface $S
```

---

## 25. Non-Browser Commands for Agents

These are not browser subcommands but are essential for multi-agent workflows:

### Inter-agent synchronization

```bash
cmux wait-for --signal my-task-done              # block until signal received
cmux wait-for --signal my-task-done --timeout 30 # with timeout in seconds

# From another agent/terminal:
cmux wait-for -S my-task-done                    # send the signal
```

### Progress reporting (sidebar)

```bash
cmux set-status build "Running tests" --icon hammer --color "#ff9500"
cmux set-progress 0.5 --label "50% complete"
cmux log "Step 3 finished" --level info --source qa
cmux log "Auth failed" --level error --source login

# Cleanup
cmux clear-status build
cmux clear-progress
cmux clear-log
```

### Notifications

```bash
cmux notify --title "QA Done" --body "All 12 tests passed" --subtitle "project-name"
cmux list-notifications
cmux clear-notifications
```

### Send text/keys to terminal surfaces

```bash
cmux send 'npm run test'                          # send to focused terminal
cmux send --surface surface:5 'npm run test'      # send to specific terminal
cmux send-key enter                               # send key to focused terminal
cmux send-key --surface surface:5 enter            # send to specific terminal
```
Supported keys: `enter`, `tab`, `escape`, `backspace`, `delete`, `up`, `down`, `left`, `right`

### Terminal output capture

```bash
cmux read-screen                                  # current terminal's visible output
cmux read-screen --surface surface:5              # specific terminal
cmux read-screen --scrollback                     # include scrollback buffer
cmux read-screen --lines 50                       # last 50 lines
```
**Terminal surfaces ONLY.** For browser surfaces, use `snapshot`, `get text`, `screenshot`.

### Markdown viewer

```bash
cmux markdown open /tmp/report.md                 # opens formatted markdown panel with live reload
```

### Pane management

```bash
cmux list-panes                                   # panes in current workspace
cmux list-pane-surfaces                           # surfaces in each pane
cmux new-split right                              # split current pane to the right
cmux new-split down                               # split below
cmux swap-pane --pane pane:1 --target-pane pane:2 # swap two panes
cmux break-pane                                   # move surface to its own pane
cmux join-pane --target-pane pane:1               # move surface into existing pane
```

### Workspace management

```bash
cmux new-workspace --cwd /path/to/project --name 'My Project'
cmux select-workspace --workspace workspace:2
cmux current-workspace
cmux close-workspace --workspace workspace:3
cmux rename-workspace --workspace workspace:2 'New Name'
cmux find-window 'search query'                   # search workspaces by title/content
cmux find-window --content 'error' --select       # search by content, auto-select match
cmux move-workspace-to-window --workspace workspace:2 --window window:1
cmux workspace-action --action rename --title 'New Title' --color '#ff9500'
```

### SSH workspaces (v0.63.0+)

```bash
cmux ssh user@host                                # SSH workspace with browser proxy
cmux ssh user@host --name 'Production'            # with custom name
cmux ssh user@host --port 2222                    # custom port
cmux ssh user@host --identity ~/.ssh/id_ed25519   # specific key
cmux ssh user@host -- 'cd /app && bash'           # remote command
```
Creates a workspace with SSH session + local proxy so browser panes can
load pages from the remote host.

### Tab management

```bash
cmux tab-action --action rename --title 'My Tab'
cmux tab-action --action close
cmux tab-action --action pin
cmux tab-action --action duplicate
cmux rename-tab 'Custom Title'
```

### Pipe terminal output

```bash
cmux pipe-pane --command 'tee /tmp/output.log'    # pipe terminal output to file
```

### Respawn / restart terminal

```bash
cmux respawn-pane                                 # restart the terminal surface
cmux respawn-pane --command 'npm run dev'          # restart with specific command
```

### Clipboard buffers

```bash
cmux set-buffer --name clip1 'some text'
cmux list-buffers
cmux paste-buffer --name clip1 --surface surface:5
```

### Claude lifecycle hooks

```bash
cmux claude-hook session-start                    # signal Claude session started
cmux claude-hook stop                             # signal Claude stopped
cmux claude-hook notification                     # trigger notification
```

---

## 26. Quick Command Index

### Browser commands

| Category | Commands |
|---|---|
| **Open/Close** | `browser open/new [url]`, `new-pane --type browser`, `new-surface --type browser`, `close-surface --surface $S` |
| **Self-Diagnostics** | `identify`, `browser identify`, `surface-health`, `tree [--all] [--json]`, `list-panes` |
| **Navigate** | `goto/navigate`, `back`, `forward`, `reload`, `url` |
| **Wait** | `wait --load-state complete/interactive`, `--selector`, `--text`, `--url-contains/--url`, `--function`, `--timeout-ms` |
| **Snapshot** | `snapshot -i`, `--compact`, `--selector`, `--max-depth` |
| **Click** | `click`, `dblclick`, `hover`, `focus`, `check`, `uncheck`, `scroll-into-view` |
| **Input** | `type` (keystrokes, appends), `fill` (direct set, replaces), `press/key`, `select` |
| **Focus** | `focus-webview`, `is-webview-focused`, `focus <ref>` |
| **Scroll** | `scroll --dy/--dx`, `scroll --selector`, `scroll-into-view` |
| **Read** | `get url/title/text/html/value/attr/count/box/styles` |
| **Check** | `is visible/enabled/checked` |
| **Find** | `find role/text/label/placeholder/alt/title/testid/first/last/nth`, `--exact`, `--name` |
| **JS** | `eval [--script]`, `addinitscript`, `addscript`, `addstyle` |
| **Screenshot** | `screenshot --out /path.png [--json]` |
| **State** | `cookies get/set/clear [--all/--name/--secure/--expires]`, `storage local/session get/set/clear`, `state save/load` |
| **Debug** | `console list/clear`, `errors list/clear`, `highlight` |
| **Frames** | `frame <sel>`, `frame main` |
| **Dialogs** | `dialog accept/dismiss [text]` |
| **Downloads** | `download wait --path <p> --timeout-ms <ms>` |
| **Tabs** | `tab list/new/switch/close` |
| **Network** | `network requests/route/unroute` (limited on WKWebView) |
| **Pane resize** | `resize-pane --pane P -R/L/U/D --amount N` |

### Non-browser commands for agents

| Category | Commands |
|---|---|
| **Sync** | `wait-for -S <name>` (signal), `wait-for <name> [--timeout N]` (wait) |
| **Progress** | `set-status`, `set-progress`, `log`, `clear-status/progress/log` |
| **Notify** | `notify --title --body`, `list-notifications`, `clear-notifications` |
| **Terminal I/O** | `send <text>`, `send-key <key>`, `read-screen [--scrollback]` |
| **Panes** | `list-panes`, `new-split`, `swap-pane`, `break-pane`, `join-pane` |
| **Workspaces** | `new-workspace [--name --cwd]`, `select-workspace`, `close-workspace`, `find-window [--content --select]` |
| **SSH** | `ssh <dest> [--name --port --identity]` (v0.63.0+) |
| **Tabs** | `tab-action [--action rename/pin/close/duplicate]`, `rename-tab` |
| **Other** | `markdown open`, `pipe-pane`, `respawn-pane`, `claude-hook`, `workspace-action [--color]` |
| **Global flags** | `--json`, `--snapshot-after`, `--id-format uuids/both`, `--workspace`, `--surface` |
