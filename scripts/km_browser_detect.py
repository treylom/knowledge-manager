#!/usr/bin/env python3
"""km browser auto-detect — pick the browser km uses when a page needs a real browser.

Order (first one that is installed AND answers wins):
  1. Aside      — `aside` CLI (`aside --version` exits 0)
  2. ego lite   — `ego-browser` CLI (`ego-browser skill` prints a guide ending in "end of guide")
  3. fallback   — no browser CLI to launch: the docs then use Claude Code's built-in
                  `computer-use` (only where the session has it turned on) → WebFetch.
                  This script cannot see the session's tools, so it only says "fallback".

The user does not configure anything: km runs this once per task and uses the printed
absolute path, so it works even when the CLI's folder (~/.local/bin) is not on PATH.

`--config <km-config.json>` (repeatable) reads `browser.provider`; `--prefer` overrides it:
  - "aside" / "ego" → used first when it is detected; otherwise the auto order.
  - anything else   → auto order. That covers "auto", "" and the values older versions
    accepted ("playwright", "hyperbrowser", "antigravity"): those tools are no longer
    part of km, so an old config keeps working and simply follows the auto order.

Output: one JSON line on stdout. `--get provider|bin` prints one field instead.
Exit code: 0 (a decision is always printed) · 2 = bad arguments.
Standard library only. Windows: PATH lookup only (PATHEXT via shutil.which) — fixed
install folders below are macOS/Linux; Windows folders are not measured yet.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

ORDER = ("aside", "ego")
# browser.provider values of older versions — no longer browser choices, treated as "auto"
LEGACY_PREFER = ("playwright", "hyperbrowser", "antigravity")

# names searched on PATH, then fixed install folders (relative to the home folder)
CANDIDATES = {
    "ego": {
        "names": ("ego-browser",),
        "paths": (
            ".local/bin/ego-browser",
            ".local/share/ego/active_version_dir/Helpers/ego-browser",
        ),
    },
    "aside": {
        "names": ("aside", "aside.exe"),
        "paths": (
            ".local/bin/aside",
            ".aside/cli/Aside CLI.app/Contents/MacOS/aside",
            ".aside/bin/aside",
        ),
    },
}


def _timeout() -> float:
    try:
        return max(0.5, float(os.environ.get("KM_BROWSER_PROBE_TIMEOUT", "15")))
    except ValueError:
        return 15.0


def find_bin(kind: str, home: str, path: str | None) -> str | None:
    spec = CANDIDATES[kind]
    for name in spec["names"]:
        hit = shutil.which(name, path=path)
        if hit:
            return os.path.abspath(hit)
    for rel in spec["paths"]:
        cand = os.path.join(home, rel)
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return os.path.abspath(cand)
    return None


def probe(kind: str, binpath: str) -> tuple[bool, str]:
    """True when the CLI answers. Never hangs longer than the probe timeout."""
    args = [binpath, "skill"] if kind == "ego" else [binpath, "--version"]
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=_timeout(),
                           stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return False, "probe timeout"
    except OSError as e:
        return False, f"probe failed: {e.__class__.__name__}"
    if r.returncode != 0:
        return False, f"probe exit {r.returncode}"
    if kind == "ego" and "end of guide" not in (r.stdout or ""):
        return False, "guide incomplete"
    return True, "ok"


def detect(prefer: str = "auto", do_probe: bool = True, home: str | None = None,
           path: str | None = None) -> dict:
    home = home or os.path.expanduser("~")
    prefer = (prefer or "auto").strip().lower()
    found: dict[str, dict] = {}
    for kind in ORDER:
        b = find_bin(kind, home, path)
        ready, why = (False, "not installed")
        if b:
            ready, why = probe(kind, b) if do_probe else (True, "not probed")
        found[kind] = {"found": bool(b), "bin": b, "ready": ready, "why": why}

    order = list(ORDER)
    if prefer in ORDER:
        order.remove(prefer)
        order.insert(0, prefer)
    provider, reason = "fallback", "no Aside / ego lite answered"
    for kind in order:
        if found[kind]["ready"]:
            provider = kind
            reason = ("preferred " if kind == prefer else "auto: ") + kind
            break
    if prefer in LEGACY_PREFER:
        reason += f" (browser.provider={prefer} is from an older version — auto order)"

    return {
        "provider": provider,
        "bin": found.get(provider, {}).get("bin"),
        "reason": reason,
        "prefer": prefer,
        "order": [*ORDER, "fallback"],
        "detected": found,
    }


def provider_from_config(paths: list[str]) -> str | None:
    """browser.provider from the first km-config.json that exists and parses."""
    for p in paths or []:
        if not p:
            continue
        try:
            here = os.path.dirname(os.path.abspath(__file__))
            if here not in sys.path:
                sys.path.insert(0, here)
            from km_where import both, raw   # 같은 칸을 두 번 적은 파일 · 다른 창이 바꾸는 중인 파일도 다른 대본과 같게 읽는다
            v = (json.loads((raw(p) or b"{}").decode("utf-8-sig"), object_pairs_hook=both).get("browser") or {}).get("provider")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(v, str) and v.strip():
            return v
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--prefer", default=None,
                    help="browser.provider override (beats --config; default auto)")
    ap.add_argument("--config", action="append", default=[],
                    help="km-config.json to read browser.provider from (repeatable; first readable wins)")
    ap.add_argument("--no-probe", action="store_true", help="skip the answer check")
    ap.add_argument("--get", choices=("provider", "bin", "reason"))
    a = ap.parse_args(argv)
    prefer = a.prefer or provider_from_config(a.config) or os.environ.get("KM_BROWSER_PROVIDER") or "auto"
    res = detect(prefer=prefer, do_probe=not a.no_probe)
    if a.get:
        print(res.get(a.get) or "")
    else:
        print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
