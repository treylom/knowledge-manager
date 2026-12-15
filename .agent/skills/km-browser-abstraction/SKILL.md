---
name: km-browser-abstraction
description: How km opens web pages — browser auto-detect (Aside → ego lite), then Claude Code's built-in computer-use where it is turned on, then WebFetch
---

# Browser Abstraction Layer

> One way to open web pages for content extraction
> Order = Aside → ego lite → Claude Code built-in computer-use (macOS sessions that have it on) → WebFetch
> Ordinary web pages and social media both follow this order — see km-content-extraction for per-source details.

---

## Provider Selection

```javascript
config = Read("km-config.json")
provider = config?.browser?.provider || "auto"   // "auto" (default) | "aside" | "ego"
```

Configs that still carry some other value from an older version need no edit — the detector treats it as `auto`.

---

## Browser auto-detect (default · no user setup)

Run this block once, at the moment a page has to be opened in a real browser (the «browser» slot of the order below). It picks the first of Aside → ego lite that is installed and answers; when neither does, the result is `fallback` (Claude Code built-in computer-use → WebFetch). The user does not choose or configure a browser.

```bash
KM_BD="${CLAUDE_PLUGIN_ROOT}/scripts/km_browser_detect.py"
[ -f "$KM_BD" ] || KM_BD="$(find "$HOME/.claude/plugins" "$HOME/.codex/plugins" -name km_browser_detect.py 2>/dev/null | sort | tail -1)"
if [ -f "$KM_BD" ]; then python3 "$KM_BD" --config "./km-config.json" --config "${VAULT_PATH:-.}/km-config.json"; else echo '{"provider":"fallback","reason":"detector missing"}'; fi
```
- The script reads `browser.provider` from km-config.json itself (`--config`; missing or `auto` → auto order). `aside` / `ego` are tried first but fall through to the auto order when that tool is missing. Any other value from an older version is the same as `auto`.
- If this file was read with Read and `${CLAUDE_PLUGIN_ROOT}` is still literal, replace it in the first line with this plugin's folder (this file's path up to `.agent/` / `skills/`).
- Output = one JSON line. `provider` = `aside` | `ego` | `fallback` · `bin` = absolute path of the CLI.
- **`provider=aside`** → open with Aside, using the printed `bin` absolute path as the command (works even when its folder is not on PATH).
  ```bash
  "<bin>" exec "Open [URL] and return the page body text verbatim, without summarizing. Include title, author, date, and image descriptions."
  ```
  Screenshots, form input and clicks use the same `exec` prompt (e.g. "…open and save a full-page capture to [path]").
- **`provider=ego`** → open with ego lite, using the printed `bin` absolute path as the command. If the ego lite app is closed, this command opens its window (measured on macOS; other OSes not yet checked). ego lite runs this work in a separate task space, so the first time in a conversation tell the user in one line: "Click the number button at the top right of the ego lite window, then the ‘km read’ space, to watch the page I am reading." (measured on macOS)
  ```bash
  "<bin>" nodejs -e '
  const task = await taskSpace("km read");
  const page = task.page("p1");
  await page.goto("[URL]");
  console.log(await page.evaluate(() => document.title + "\n\n" + document.body.innerText));
  '
  ```
  For clicks, input or screenshots read `"<bin>" skill` first and use only the APIs it lists (do not guess methods). One task = one TaskSpace.
- **`provider=fallback`** → there is no browser to launch. Follow «When there is no browser» below (built-in computer-use → WebFetch).
- If the chosen browser fails while running, log the reason in one line and move to the next slot (aside → ego → fallback).
- **Exception: when ego lite stops for the user, do not move to the next slot.** If the error mentions `permission prompt`, `user now controls` or `takeOverTaskSpace` (a site's notification/location permission prompt, a device chooser, etc.), it is not a failure. Tell the user and stop: "In the ego lite window, click the number button at the top right → click the space marked ‘Need your action’ → click ‘Block’ (or handle the prompt) → click ‘Return to agent’ at the bottom, then tell me it is done." (measured on macOS; on a Korean-language Mac the button reads ‘차단’) When the user confirms, resume the same space with `const task = await takeOverTaskSpace(<id>)` (`<id>` = the `id` from the error or `listTaskSpaces()`). Never click ‘Allow’ on the user's behalf.
- Never open someone else's login wall, paywall, CAPTCHA, or robots/ToS-forbidden page with any browser.

### Aside (slot 1)

- Command name: macOS = `aside` · WSL/Windows = `aside.exe`. Using the `bin` the detector printed removes the need to tell them apart.
- Where it is needed: public pages anyone can view in a browser but static fetching (WebFetch) cannot open, social media, browser actions (clicks, input, captures).
- Pros: real browser · keeps the login session. Cons: slow to run · requires the Aside app.

### ego lite (slot 2 — when Aside is missing or does not answer)

- Exactly the `provider=ego` line above. Keep the task-space hint and the «stops for the user» exception.

### When there is no browser — built-in computer-use → WebFetch

1. **Claude Code built-in computer-use** — only when this session has the built-in MCP server `computer-use` turned on.
   - Conditions (Claude Code docs, "Let Claude use your computer from the CLI", checked 2026-12): in the CLI it needs macOS 14 or later and an interactive session (not `-p`); it is off by default until the user enables `computer-use` in `/mcp`. The Claude Code CLI on Windows / WSL does not have it. Other agents (Codex, Antigravity) do not have this slot — go straight to WebFetch.
   - What it can do: in the docs' app-permission table browsers are «View only» (seen in screenshots; no clicking or typing). So use it **only to read what is visible when the page is already open in a browser on screen**. Do not ask it to open or page through a site.
   - If it is off or the conditions are not met, skip it (do not push the user to turn it on). The per-app prompt (Allow for this session / Deny) is the user's choice.
2. **WebFetch** — static page body. Pages drawn by JavaScript and social media may come back without the body; in that case add one line to the result: "With Aside or ego lite installed, km can read this page to the end."

---

## Unified Scraping Function

```javascript
function scrape_url(url) {
  const d = run_browser_detect()        // the block above — one JSON line
  switch (d.provider) {
    case "aside":    return Bash(`"${d.bin}" exec "Open ${url} and return the page body text verbatim, without summarizing. Include title, author, date, and image descriptions."`)
    case "ego":      return ego_read(d.bin, url)       // the taskSpace("km read") block
    case "fallback": return computer_use_enabled() && page_is_on_screen(url)
                       ? read_from_screen()            // view only
                       : WebFetch({ url })
  }
}
```

---

## Social Media Detection

```javascript
function is_social_media(url) {
  const patterns = [
    /threads\.(net|com)\//,
    /instagram\.com\/p\//,
    /instagram\.com\/reel\//,
    /twitter\.com\//,
    /x\.com\//
  ]
  return patterns.some(p => p.test(url))
}
```

| URL Pattern | How to open |
|-------------|-------------|
| threads.net · threads.com | browser auto-detect (Aside → ego lite) |
| instagram.com | browser auto-detect (Aside → ego lite) |
| twitter.com / x.com | browser auto-detect (Aside → ego lite) |
| Regular websites | browser auto-detect → built-in computer-use → WebFetch |

WebFetch does not return social media bodies. When neither Aside nor ego lite is installed, do not make the text up — tell the user the post needs a real browser (installing Aside or ego lite is enough; km picks it up by itself) and offer to work from text they paste.

---

## Fallback Strategy

```
Aside fails (log the reason) → try ego lite
ego lite fails (log the reason) → built-in computer-use (on, and the page is on screen) → WebFetch
everything fails → report what failed and ask the user to paste the text
```

ego lite stopping for the user (permission prompt) is not a failure — see the exception above.
