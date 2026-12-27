#!/usr/bin/env python3
"""KM auto-routing detector — UserPromptSubmit hook (suggests at most one /km: command).

Reads the hook payload (JSON with "prompt", or raw text) on stdin and, when the prompt matches
a KM situation from scripts/km_route_words.json, prints one hookSpecificOutput.additionalContext
line naming one command, and one line telling where km-config.json is (scripts/km_where.py).
It never runs the command, never reads the notes, never uses the network.
Any error = no output and exit 0 (fail-open).

Off switches: environment KM_AUTO_ROUTE=off, or km-config.json {"routing": {"auto": false}}
(looked up in $KM_CONFIG, $CLAUDE_PROJECT_DIR, the current folder).

«Search first» is off unless km-config.json has {"routing": {"searchFirst": true}} (/km:setup search-first on).
When it is on and no command is suggested, FIRST is added instead: Claude sees the conversation, so Claude picks the command or skips.

Test use:  python3 km_route_detect.py --route "<text>"   → prints the command or NONE.
Standard library only.
"""
import os
import sys
import unicodedata

json = re = None  # imported on first use (see _libs) so prompts without any KM word exit before loading them

# Every route needs at least one of these (lower-cased, NFC). Same list as "prefilter_any" in km_route_words.json
# (tests check both stay equal and that no public case routes without one of them).
PREFILTER = ("km", "볼트", "옵시디언", "vault", "obsidian", "노트", "note", "메모", "저장", "정리", "saved", "clipped",
             "wrote", "what did i", "bulk", "index", "색인", "인덱스", "graph", "그래프", "티로", "tiro", "sqlite")

def _libs():
    global json, re
    if re is None:
        import json as _json
        import re as _re
        json, re = _json, _re


def prefilter_pass(text):
    """True when the text holds at least one KM word; otherwise no rule can fire."""
    t = unicodedata.normalize("NFC", text).lower()
    return any(w in t for w in PREFILTER)


HERE = os.path.dirname(os.path.abspath(__file__))
WORDS_PATH = os.path.join(HERE, "km_route_words.json")
F = 2  # re.IGNORECASE


def _utf8_stdio():
    for stream in (sys.stdout, sys.stderr):
        enc = getattr(stream, "encoding", None)
        rc = getattr(stream, "reconfigure", None)
        if enc and enc.lower().replace("-", "") != "utf8" and rc:
            rc(encoding="utf-8", errors="replace")


def load_words(path=WORDS_PATH):
    _libs()
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _any(patterns, text):
    if isinstance(patterns, str):
        patterns = [patterns]
    return any(re.search(p, text, F) for p in patterns)


def switched_off(words, env=None, cwd=None):
    env = os.environ if env is None else env
    sw = words.get("off_switch", {})
    if str(env.get(sw.get("env", "KM_AUTO_ROUTE"), "")).strip().lower() in sw.get("env_off_values", ["off"]):
        return True
    name = sw.get("config_file", "km-config.json")
    cands = []
    if env.get("KM_CONFIG"):
        cands.append(env["KM_CONFIG"])
    for base in (env.get("CLAUDE_PROJECT_DIR"), cwd or os.getcwd()):
        if base:
            cands.append(os.path.join(base, name))
    for p in cands:
        # 있는지 먼저 보지 않고 바로 읽는다(raw) — 이름이 잠깐 빈 순간에 «없음»으로 넘기지 않게
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        from km_where import both, raw   # 같은 칸을 두 번 적은 파일 · 다른 창이 바꾸는 중인 파일도 다른 대본과 같게 읽는다(끔은 끔)
        try:
            text = raw(p)
            if text is None:
                continue
            cfg = json.loads(text.decode("utf-8-sig"), object_pairs_hook=both)
        except ValueError:
            continue
        except OSError:      # 못 읽었다(바꾸다 꺼져 빈 것도) — 꺼 두었을 수 있다
            return True
        node = cfg
        for k in sw.get("config_key", "routing.auto").split("."):
            node = node.get(k) if isinstance(node, dict) else None
        return node is sw.get("config_off_value", False)
    return False


FIRST = """<km-search-first>
The user's own notes may hold part of the answer. Before you answer or start, run the one command that fits, once, with words you choose:
- something said, decided or written before → /km:search-w (if notes disagree, the latest one counts; give its date)
- where something is → /km:search-q
- another question or a writing task that personal notes could help with → /km:search
- the user wants something saved and did not name a file or folder → /km:knowledge-manager, instead of writing a file yourself
Name the notes you used. If nothing fits, say that you searched the notes and found nothing.
Skip all of this for a short reply, code work, a web search, general knowledge, text the user already gave you, or a topic you already searched in this conversation.
</km-search-first>"""


def settings_here(env=None, cwd=None):
    """The settings file that counts here, or "": $KM_CONFIG, this folder, the project, then the folders above."""
    env, folder = os.environ if env is None else env, cwd or os.getcwd()
    folders = [folder, env.get("CLAUDE_PROJECT_DIR")]
    while folder != os.path.dirname(folder):
        folder = os.path.dirname(folder)
        folders.append(folder)
    tried = [env.get("KM_CONFIG")] + [os.path.join(d, "km-config.json") for d in folders if d]
    return next((p for p in tried if p and os.path.isfile(p)), "")


def search_first(path):
    """Is «search first» on in that file? Read the way /km:setup reads it; anything unreadable counts as off."""
    try:
        with open(path, "rb") as f:
            text = f.read()
        if b'"searchFirst"' not in text:
            return False
        import json
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        from km_where import at, both
        return at(json.loads(text.decode("utf-8-sig"), object_pairs_hook=both), "routing", "searchFirst") is True
    except (OSError, ValueError, RecursionError):
        return False


PART = 2000


def ends(text, code):
    """A long text → its first and last PART characters, without the code blocks: a request stands at the start or the end of a paste,
    and the rules in km_route_words.json take time by the square of the length."""
    if len(text) <= 2 * PART:
        return text
    text = re.sub(code, " ", text) if code else text
    if len(text) <= 2 * PART:
        return text
    return (text[:PART].rsplit(None, 1) or [""])[0] + "\n" + (text[-PART:].split(None, 1) or [""])[-1]      # no half word at the cut


def unwrap(words, text, env=None):
    """Returns (is_bot, inner_text). Only sender_is_bot (or a listed bot user) marks a bot message."""
    env = os.environ if env is None else env
    bw = words["bot_wrapper"]
    last = text.rfind(">") + 1      # a tag ends with «>», so nothing after the last one is searched (many open tags would take minutes)
    tags = list(re.finditer(bw["tag"], text[:last], F))
    if not tags:
        return False, text
    bot_users = {u.strip() for u in env.get(bw.get("bot_users_env", ""), "").split(",") if u.strip()}
    for m in tags:
        attrs = m.group(1)
        if re.search(bw["bot_attr"], attrs, F):
            return True, ""
        u = re.search(bw["user_attr"], attrs, F)
        if u and u.group(1) in bot_users:
            return True, ""
    inner = re.sub(bw["tag"], " ", text[:last], flags=F) + text[last:]
    inner = re.sub(bw["close"], " ", inner, flags=F)
    return False, inner


def search_mode(words, text):
    s = words["search"]
    t = text
    if re.search(s["negation_to_quick"], t, F):
        return "search-q", "negated exhaustive / key-only → quick"
    auto, extra = s["search_auto_words"], s["extra_words"]

    def has(ws):
        for w in ws:
            if re.fullmatch(r"[a-z ]+", w):
                if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", t, F):
                    return True
            elif w.replace(" ", "") in t.replace(" ", ""):
                return True
        return False

    if has(extra.get("quick", [])) and not has(extra.get("strong_wide", [])):
        return "search-q", "quick mode word"
    if has(auto["wide"]) or has(extra["wide"]):
        return "search-w", "exhaustive / list / timeline words"
    items = [x for x in re.split(s["item_separator"], t) if x.strip()]
    if len(items) >= s.get("wide_items_min", 4):
        return "search-w", "4+ named items"
    if has(auto["deep"]) or has(extra["deep"]):
        return "search-d", "analysis / comparison words"
    return "search-q", "lookup (default)"


def route(words, raw, env=None):
    """Returns (command or None, rule label)."""
    if not isinstance(raw, str) or not raw.strip():
        return None, "empty"
    text = unicodedata.normalize("NFC", raw)
    is_bot, text = unwrap(words, text, env)
    if is_bot:
        return None, "bot message"
    text = ends(text.strip(), next((s["re"] for s in words["strip"] if s["name"] == "code_block"), "")).strip()
    if not text:
        return None, "empty"

    # 1. explicit /km:<command> (anywhere outside quotes/code)
    sl = words["slash"]
    bare = text
    for s in words["strip"]:
        bare = re.sub(s["re"], " ", bare, flags=F)
    m = re.search(sl["re"], bare, F)
    if m:
        cmd = sl["map"].get(m.group(1).lower())
        if not cmd:
            return None, "unknown slash command"
        if cmd == "search":
            rest = bare[m.end():]
            for mode in ("q", "w", "d"):
                if re.search(sl["search_flags"][mode], rest, F):
                    return "search-" + mode, "slash + flag"
            return search_mode(words, rest)[0], "slash search command, AUTO mode"
        return cmd, "explicit slash command"

    # 2. explicit prefix «km <sub>» at the very start
    pf = words["prefix"]
    m = re.match(pf["re"], text, F)
    if m:
        cmd = pf["map"][m.group(1).lower()]
        rej = pf.get("reject", {}).get(cmd)
        if rej and re.search(rej, text[m.end():], F):
            return None, "prefix rejected (question / narration)"
        if cmd == "search":
            return search_mode(words, text[m.end():])[0], "prefix km search AUTO"
        return cmd, "explicit prefix"

    # 3. natural language — strip quotes/code, mask collisions, then hard blocks (whole text)
    t = text
    for s in words["strip"]:
        t = re.sub(s["re"], " ", t, flags=F)
    for s in words["mask"]:
        t = re.sub(s["re"], " ", t, flags=F | re.M)
    t = re.sub(r"[ \t]+", " ", t).strip()
    if not t:
        return None, "nothing left after quotes/code"
    segs = [x.strip() for x in re.split(words["segment_split"], t) if x and x.strip()]

    blocks = words["blocks"]
    for name, b in blocks.items():
        if b.get("applies") == "natural" and not b.get("beaten_by") and re.search(b["re"], t, F | re.M):
            return None, "blocked: " + name
    ss = words["save_strong"]
    strong = bool(re.search(ss["km_save"], t, F)) or any(
        _any(ss["save"], g) and re.search(ss["target"], g, F) and re.search(ss["source"], g, F) for g in segs)
    for name, b in blocks.items():
        if b.get("applies") == "natural" and b.get("beaten_by") and re.search(b["re"], t, F | re.M):
            if b["beaten_by"] == "save_strong" and strong:
                continue
            return None, "blocked: " + name

    cmds = words["commands"]
    srch = words["search"]
    web_code = any(re.search(b["re"], t, F) for b in blocks.values() if b.get("applies") == "search")
    for name in words["natural_order"]:
        key = "natural"
        if name.endswith(":strong"):
            name, key = name.split(":")[0], "natural_strong"
        for g in segs:
            if name == "search":
                if web_code:
                    return None, "blocked: web/code search"
                uk = srch.get("use_km")
                if uk and re.search(uk["re"], g, F) and not re.search(uk["none"], g, F):
                    return search_mode(words, g)[0], uk["rule"]
                if srch.get("not_search") and re.search(srch["not_search"], t, F):
                    return None, "vault is the thing to look at, not a place to search"
                if _any(srch["anchor"], g) and _any(srch["lookup"], g):
                    return search_mode(words, g)[0], "vault anchor + lookup"
                continue
            for rule in cmds[name].get(key, []):
                if all(re.search(p, g, F) for p in rule["all"]) and not _any(rule.get("none", []), g):
                    return name, rule.get("rule", "natural")
    return None, "no vault anchor / no match"


def names_settings(text):
    return "km-config" in text.lower()


def place_line(env=None, cwd=None):
    """One line telling where km-config.json is, so nobody searches the whole disk for it (that took minutes)."""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import km_where as w
    stop = "This is the exact place: do not search the disk (find, mdfind, locate) for it."
    path = w.here(env, cwd)
    if path:
        return "KM settings file: %s. %s" % (w.lines([(path, w.vault_of(path))])[0], stop)
    rows = w.elsewhere(env, cwd)
    if rows:
        return "This folder has no km-config.json. KM settings are at: %s. %s" % (" · ".join(w.lines(rows)), stop)
    return "There is no km-config.json in this folder or in any place KM knows. Do not search the disk (find, mdfind, locate) for it."


def context_line(words, cmd, label, raw_prompt, place=""):
    c = words["commands"].get(cmd, {})
    safety = c.get("safety", "read")
    note = c.get("note", "")
    lines = ["<km-route-suggestion>",
             "MATCHED KM COMMAND: /km:%s — Detected %s (safety: %s)" % (cmd, label, safety),
             "Suggestion only: use this command once if it fits what the user asked. If the user already typed it, do not run it a second time."]
    if note:
        lines.append("Limit: " + note + ".")
    if place:
        lines.append(place)
    lines.append("</km-route-suggestion>")
    return "\n".join(lines)


def main():
    _utf8_stdio()
    if len(sys.argv) >= 3 and sys.argv[1] == "--route":
        words = load_words()
        cmd, label = route(words, sys.argv[2])
        print(("/km:" + cmd if cmd else "NONE") + "\t" + label)
        return
    try:
        data = sys.stdin.read()
    except Exception:
        return
    try:
        settings = settings_here()
        first = search_first(settings)
        # JSON may escape non-ASCII (\uXXXX); only then the raw text cannot be pre-checked
        if not first and "\\u" not in data and not prefilter_pass(data):
            return
        words = load_words()
        off = switched_off(words)
        if off and not first:
            return
        prompt = data
        s = data.strip()
        if s.startswith("{"):
            try:
                payload = json.loads(s)
                if isinstance(payload, dict) and isinstance(payload.get("prompt"), str):
                    prompt = payload["prompt"]
            except ValueError:
                pass
        cmd, label = (None, "") if off or not prefilter_pass(prompt) else route(words, prompt)
        place, (bot, text) = "", unwrap(words, prompt)
        # a typed command reads the settings itself — its suggestion stays as it was
        if not off and not bot and (names_settings(prompt) or cmd and "slash" not in label and "prefix" not in label):
            try:
                place = place_line()
            except Exception:
                pass
        said = context_line(words, cmd, label, prompt, place) if cmd else place and "<km-settings-place>\n%s\n</km-settings-place>" % place
        if not said and first and not bot and len(text.strip()) > 5 and text.strip()[0] not in "/<!#{":
            said = FIRST if os.path.dirname(settings) == os.getcwd() else FIRST + "\n" + place_line()
        if not said:
            return
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": said}},
                         ensure_ascii=False))
    except Exception:
        return


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
