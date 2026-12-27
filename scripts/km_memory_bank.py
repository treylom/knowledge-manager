#!/usr/bin/env python3
"""km_memory_bank.py — past conversations for /km:search, through the memory-bank plugin the user already has.

memory-bank is somebody else's plugin (github.com/jung-wan-kim/memory-bank, MIT). km neither ships nor installs it:
this script only looks for it, asks it, and says in one line why there is no answer.

  km_memory_bank.py --query Q [--config km-config.json ...] [--vault folder]   blocks (≤3) + MB_STATE · MB_TAIL · MB_NOTE
  km_memory_bank.py --status  [--config km-config.json ...]   the three lines without searching (setup screen)

Which install — Claude Code's own records, never a folder name: plugins/installed_plugins.json says what is installed
and where, known_marketplaces.json which marketplaces are folders on this computer (their plugins run in that folder, not
from the cache), enabledPlugins in the settings files what is on — no word there = off, as `claude plugin list` shows it.
A plugin that is off or was uninstalled is not read, although its folder stays in the cache for two weeks.
CLAUDE_CONFIG_DIR and CLAUDE_CODE_PLUGIN_CACHE_DIR move those files. Only when the record is missing or unreadable is the
cache folder scanned.

km-config.json search.memoryBank: false anywhere in any of the files = never ask — valid JSON or not, a true beside it or not, under any
name whose letters end in «memorybank» · a file that is there and cannot be read = the same · true (or "true") in the first one = ask even
if the plugin is turned off · "ask" = not before the user has changed it to true · absent or null = follow the plugin · anything else
("false", "off", 0 …) = false.
An off or an "ask" also counts when it is in a file for the same vault somewhere else (where the user ran the setup · km_where.for_vault): the
folder a question is asked from must not turn back on what the user turned off. A true there does not count. A file of another vault
counts for nothing, the one in this folder included.
The first time a past conversation reaches an answer, an MB_NOTE in front of it says where they are searched, who gets them and
how to stop it. ~/.config/km/memory-bank-told remembers that it was said; where that cannot be written it is said every time.

States: ok · empty (nothing indexed yet) · notready (its npm parts are not there yet) · timeout · error · ask · absent ·
disabled(config) · disabled(plugin). In the last three a search prints the MB_STATE line alone, as before this script existed.
Exit code 0 in all of them — a search never stops here. SIGTERM ends the memory-bank process too and prints nothing more.
One call since memory-bank 1.11.0, whose default search weighs words and meaning together: --limit 3, and --text only when that fails.
Two for the versions before it: --vector --limit 2, then --text --limit 1.
Blocks that point at the same lines of the same conversation are shown once.
Standard library only. KM_MB_TIMEOUT = seconds per call (default 30: the first call downloads a ~130 MB model).
"""
import argparse
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode = True
CLI = os.path.join("cli", "memory-bank.js")
PARTS = [os.path.join("node_modules", "better-sqlite3", "build", "Release", "better_sqlite3.node"),   # not there after `npm install --ignore-scripts`
         os.path.join("node_modules", ".package-lock.json")]   # npm writes it when everything else is in place
MAX_BLOCKS = 3
OFFICIAL = "memory-bank@memory-bank-dev"
TOLD = os.path.join(os.path.expanduser("~"), ".config", "km", "memory-bank-told")
CONFIGS = ["km-config.json", os.path.join(os.path.dirname(TOLD), "km-config.json")]   # when the caller names none: this folder's · every folder's
READER = "지금 쓰는 모델" if os.environ.get("CODEX_THREAD_ID") or os.environ.get("CODEX_SANDBOX") else "Claude"
MANAGED = {"darwin": "/Library/Application Support/ClaudeCode", "win32": r"C:\Program Files\ClaudeCode"}.get(sys.platform, "/etc/claude-code")


def load(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


# ---------- what the user said ----------
# Reading for somebody who said no is worse than not reading for somebody who said yes: whatever is not clear is a no.

Q = "\"'“”‘’"   # quotes, the ones a text editor bends included
# In a file that is not valid JSON: (colon in front) (quote) (name) (quote), and what comes after it: (colon) (quotes) (value)
IN_TEXT = re.compile(rf"([:=：]\s*)?([{Q}]?)([^\s{Q}{{}}\[\]:=：,\\][^{Q}{{}}\[\]:=：,\\\n]*)([{Q}]?)(?=\s*([:=：]?)\s*([{Q}]*)\s*([^\s{Q},}}\]]*))")


def there(path):
    """Is there anything under this name? Yes as well where the folder may not be looked into (nobody can tell then), and where a settings
    file is being replaced, or was when the computer stopped (km_where.present)."""
    try:
        os.lstat(path)
    except OSError as e:
        return isinstance(e, PermissionError) or where().present(path)
    return True


def where():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import km_where   # only when needed: km_autoupdate.py borrows this file and has no use for it
    return km_where


def is_memorybank(name):
    """memoryBank under any name whose letters end in it: memory_bank · memory-bank · search.memoryBank. (Not «memoryBank_설명».)"""
    return re.sub(r"[\W\d_]", "", name).lower().endswith("memorybank")


def mentions(path):
    """([(name, value)] of every memoryBank in one km-config.json, at any depth; the value in its own place). OSError = it cannot be read."""
    found, here = [], None

    def keep(pairs):   # a name written twice gives both
        found.extend(p for p in pairs if is_memorybank(p[0]))
        return dict(pairs)

    raw = where().raw(path)
    if raw is None:
        raise FileNotFoundError(2, os.strerror(2), path)
    try:
        d = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=keep)
        s = d.get("search") if isinstance(d, dict) else None
        here = s.get("memoryBank") if isinstance(s, dict) else None
    except ValueError:   # a brace or a comma wrong, bent quotes, UTF-16: go by the text, where a «true» turns nothing on
        text = re.sub(r"\[[^\[\]{}]*\]", "", raw.decode("utf-8", "replace").replace("\0", ""))   # a list holds values, not names
        found = [(name.strip(), None if v == "null" else v or q) for before, a, name, z, colon, q, v in IN_TEXT.findall(text)
                 if is_memorybank(name) and (colon or a and z and not before)]   # with its colon forgotten too, unless it is itself a value
    return found, here


def off(value):
    return not (value is None or value is True or value in ("true", "ask"))


def wish(path):
    """What one km-config.json says: False = an off anywhere in it, or it cannot be read · True (in its own place only) · "ask" · None = nothing."""
    try:
        found, here = mentions(path)
    except OSError:
        return False
    if any(off(v) for _, v in found):
        return False
    return True if here is True or here == "true" else "ask" if any(v == "ask" for _, v in found) else None


def full(path):
    """The whole path of a settings file, as shown to the user (km_where.full)."""
    return where().full(path)


def of_this_vault(vault, files):
    """The given files that are not another vault's, then the other files of this vault that say off or ask (km_where.for_vault).
    Which vault: the one named, else the one the files name, else any."""
    km_where = where()
    vault = km_where.full(vault) if vault else ""
    vault = vault if os.path.isdir(vault) else next(filter(None, map(km_where.vault_of, files)), "")
    files = km_where.of(vault, files)
    seen = {os.path.realpath(p) for p in files}
    mine, every = km_where.for_vault(vault)
    return files, [p for p in mine + every if os.path.realpath(p) not in seen and wish(p) in (False, "ask")]


def lists_unread():
    """A file that names the folders with settings, there but not readable · "" = all read (km_where.unread)."""
    return where().unread()


def why_off(path):
    """Which file, and what in it. The name only: the value may be another tool's settings, with its keys."""
    try:
        names = dict.fromkeys(json.dumps(k, ensure_ascii=False) for k, v in mentions(path)[0] if off(v))
    except OSError as e:
        return f"설정 파일을 읽지 못해 지난 대화를 찾지 않았습니다 — {path}({e.strerror or e})."
    return f'지난 대화 찾기를 꺼 두었습니다 — 켜려면 {path} 의 {" · ".join(names)} 칸을 지우세요(true · "ask" 가 아닌 값은 모두 꺼짐으로 봅니다).'


# ---------- which install ----------

def config_dir():
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def plugins_dir():
    return os.environ.get("CLAUDE_CODE_PLUGIN_CACHE_DIR") or os.path.join(config_dir(), "plugins")


def settings_files():
    """Highest precedence first (code.claude.com/docs/en/settings): managed · project local · shared project · user.
    The local file sits at the root of the repository — for a worktree, of its main checkout; the shared one in the folder
    Claude Code was started in. The shell may have moved into a subfolder since, so both are looked for on the way up,
    never above the repository or into the home folder."""
    dirs, main, home, d = [], [], os.path.realpath(os.path.expanduser("~")), os.getcwd()
    while True:
        dirs.append(d)
        git = os.path.join(d, ".git")
        if os.path.isfile(git):
            with open(git, encoding="utf-8", errors="replace") as f:
                main = re.findall(r"^gitdir: (.+)[/\\]\.git[/\\]worktrees[/\\]", f.read())
        if os.path.exists(git) or d == home or os.path.dirname(d) in (d, home):
            break
        d = os.path.dirname(d)
    managed = sorted(glob.glob(os.path.join(MANAGED, "managed-settings.d", "*.json")), reverse=True) + [os.path.join(MANAGED, "managed-settings.json")]
    return (managed + [os.path.join(x, ".claude", "settings.local.json") for x in main + dirs[::-1]]
            + [os.path.join(x, ".claude", "settings.json") for x in dirs] + [os.path.join(config_dir(), "settings.json")])


def version(root):
    return str(load(os.path.join(root, "package.json")).get("version") or os.path.basename(root))


def version_key(root):
    return [int(x) for x in re.findall(r"\d+", version(root))]


def has_cli(root):
    return bool(root) and os.path.isfile(os.path.join(root, CLI))


def in_place(pid, markets):
    """Where a plugin runs without being copied (a relative path in a marketplace that is a folder on this computer), else None."""
    name, _, market = pid.rpartition("@")
    place = markets.get(market) or {}
    folder = place.get("installLocation")
    if not folder or (place.get("source") or {}).get("source") not in ("directory", "file"):
        return None
    listed = load(os.path.join(folder, ".claude-plugin", "marketplace.json")).get("plugins") or []
    return next((os.path.normpath(os.path.join(folder, x["source"])) for x in listed
                 if x.get("name") == name and isinstance(x.get("source"), str)), None)


def runnable(place, cached):
    """(the folder to run, the folder Claude Code runs). The second one, unless its compiled parts are missing there and another copy has
    them — right after an update the previous version does."""
    others = [d for c in cached for d in glob.glob(os.path.join(glob.escape(os.path.dirname(c)), "*"))]
    tries = [d for d in [place, *cached, *sorted(filter(has_cli, others), key=version_key, reverse=True)] if has_cli(d)]
    return next((d for d in tries if all(os.path.isfile(os.path.join(d, x)) for x in PARTS)), tries[0]), tries[0]


def installs():
    """[(on, plugin id, folder to run, folder Claude Code runs)] of every memory-bank on this computer, best first."""
    lists = [(p, e) for p, e in ((p, load(p).get("enabledPlugins")) for p in settings_files()) if isinstance(e, dict)]
    switches = [e for _, e in lists]
    markets = load(os.path.join(plugins_dir(), "known_marketplaces.json"))
    record = load(os.path.join(plugins_dir(), "installed_plugins.json")).get("plugins")
    copies = {}   # plugin id -> its folders in the cache
    if isinstance(record, dict):
        for pid in [*record, *(p for e in switches for p in e)]:   # an in-place plugin needs no install record
            entries = record.get(pid) or []
            copies[pid] = [e.get("installPath") for e in (entries if isinstance(entries, list) else [entries]) if isinstance(e, dict)]
    else:
        for cli in glob.glob(os.path.join(glob.escape(plugins_dir()), "cache", "*", "*", "*", CLI)):
            root = os.path.dirname(os.path.dirname(cli))
            if not os.path.exists(os.path.join(root, ".orphaned_at")):
                market, plugin = root.split(os.sep)[-3:-1]
                copies.setdefault(f"{plugin}@{market}", []).append(root)
    # neither the record nor the user's settings there: nothing says it is off (an administrator's list of other plugins does not)
    found, unsaid = [], not isinstance(record, dict) and all(p.startswith(MANAGED) for p, _ in lists)
    for pid, cached in copies.items():
        place, cached = in_place(pid, markets), sorted(filter(has_cli, cached), key=version_key, reverse=True)
        if has_cli(place) or cached:
            found.append((next((bool(e[pid]) for e in switches if pid in e), unsaid), pid, *runnable(place, cached)))
    return sorted(found, key=lambda x: (x[0], x[1] == OFFICIAL, version_key(x[2])), reverse=True)


# ---------- asking it ----------

RUNNING = set()
HALVES = [("의미", ["--vector", "--limit", "2"]), ("글자", ["--text", "--limit", "1"])]
TOGETHER = [("의미", ["--limit", str(MAX_BLOCKS)]), ("글자", ["--text", "--limit", str(MAX_BLOCKS)])]   # since 1.11.0; the words alone need no model


def time_limit():
    try:
        return max(1.0, float(os.environ.get("KM_MB_TIMEOUT") or 30))
    except ValueError:
        return 30.0


def end(p):
    """The CLI searches in a child process, so the whole group has to go."""
    try:
        os.killpg(p.pid, signal.SIGKILL) if os.name == "posix" else p.kill()
    except (ProcessLookupError, PermissionError):   # it has just ended by itself (macOS says «not permitted» then)
        pass


def stop(signum, frame):
    for p in list(RUNNING):
        end(p)
    os._exit(128 + signum)


def ask(node, root, *args):
    """(exit code | None on timeout, stdout, stderr)."""
    p = subprocess.Popen([node, os.path.join(root, CLI), *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         encoding="utf-8", errors="replace", start_new_session=os.name == "posix")
    RUNNING.add(p)
    try:
        out, err = p.communicate(timeout=time_limit())
        return p.returncode, out, err
    except subprocess.TimeoutExpired:
        end(p)
        p.communicate()
        return None, "", ""
    finally:
        RUNNING.discard(p)


def blocks(out, label):
    """[(where, text)] of a result list. `where` = the «Lines A-B in <file>» line without its size suffix, and with all lines of the turn:
    since 1.11.0 the line shown is the one to read, «Lines 131-131 in <file> (whole turn: 120-140)». Its remark below the list that not every
    conversation has every word is no part of the last one; the ⚠ of main() says which."""
    found, cur = [], None
    for line in out.splitlines():
        if re.match(r"\d+\. \[", line):
            cur = [None, [f"[mb:{'글자' if line.endswith(' - keyword match') else label}] " + line.split(". ", 1)[1]]]
            found.append(cur)
        elif cur and line.strip() and not line.startswith("_Note: Not every result"):
            if re.match(r"\s*Lines \d+-\d+ in ", line):
                whole = re.search(r" \(whole turn: (\d+-\d+)\)$", line)
                cur[0] = re.sub(r" \([^()]*\)$", "", line.strip())
                if whole:
                    cur[0] = re.sub(r"^Lines \d+-\d+", "Lines " + whole[1], cur[0])
            cur[1].append(line)
    return [(w, "\n".join(t)) for w, t in found]


def said(where):
    """What was said at «Lines A-B in <file>», or None when that cannot be read here (file moved, compressed)."""
    m = re.match(r"Lines (\d+)-(\d+) in (.+\.jsonl)$", where or "")
    if not m or not os.path.isfile(m[3]):
        return None
    words, n = [], 0
    with open(m[3], encoding="utf-8", errors="replace", newline="\n") as f:
        for line in f:
            n += 1
            if n > int(m[2]):
                break
            if n >= int(m[1]):
                try:   # only the talk itself: the keys of the record (type, message, content …) are words of many questions
                    d = json.loads(line)
                    # an attachment is a message the user sent while Claude was working
                    talk = d["message"]["content"] if "message" in d else d["attachment"]["prompt"]
                except (ValueError, KeyError, TypeError):
                    continue
                words += [talk] if isinstance(talk, str) else [str(x.get("text") or "") for x in talk or [] if isinstance(x, dict)]
            n += len(re.findall("[\u2028\u2029]|\r(?!\n)", line))   # memory-bank numbered the lines with Node's readline, which ends one here too
    return " ".join(words).strip() or None


def shared(query, talk):
    """(words of the question in the talk, words of the question). Up to two trailing letters may differ (Korean particles: 배치를 · 배치는).
    A word of one letter (꿈 · 왜) counts when the question has no longer one."""
    talk, query = talk.lower(), query.lower()
    words = dict.fromkeys(re.findall(r"\w{2,}", query) or re.findall(r"\w", query))
    return sum(any(w[:n] in talk for n in ([len(w)] if w.isascii() or len(w) < 3 else range(len(w), max(1, len(w) - 3), -1))) for w in words), len(words)


def lacking(err, root):
    """What npm has to do when memory-bank could not load one of its parts: "install" · "rebuild" · None = something else is wrong.
    All packages there and a compiled file missing (npm was cut off before its last step, --ignore-scripts) or made for another version
    of Node: `rebuild` makes every one of them. `install` passes over a package that is there, so sharp would stay as it is."""
    file = re.search(r"Could not locate the bindings file|ERR_DLOPEN_FAILED|compiled against a different Node|Cannot find module '[^']*\.node'", err)
    if file and os.path.isfile(os.path.join(root, PARTS[1])):
        return "rebuild"
    return "install" if file or re.search(r"ERR_MODULE_NOT_FOUND|Cannot find (package|module)", err) else None


def installing(node, root):
    """Is memory-bank installing its parts there by itself right now? Since 1.11.0 it does when a prompt finds them missing, and .npm.lock names the
    process that does it. A second npm in the same folder makes both of them fail more often than not, so nobody is to be told to start one.
    A lock whose process is gone, or that is older than npm is ever left running (5 minutes a go), was left behind.
    «At work» does not promise that it gets to the end: the npm of a prompt goes on, the npm of the server is ended with the server (30 s)."""
    try:
        with open(os.path.join(root, ".npm.lock"), encoding="utf-8", errors="replace") as f:
            pid = re.search(r"[1-9]\d*", f.read())
            if not pid or time.time() - os.fstat(f.fileno()).st_mtime > 600:
                return False
        # Node only looks, on every system; os.kill(pid, 0) ends the process on Windows. EPERM = it is there: somebody else's, or this runs in a sandbox
        look = "try { process.kill(+process.argv[1], 0) } catch (e) { process.exit(e.code === 'EPERM' ? 0 : 1) }"
        return subprocess.run([node, "-e", look, pid[0]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=time_limit()).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def reason(err):
    lines = [x.strip() for x in err.splitlines() if x.strip()]
    return next((x for x in lines if re.search(r"error|cannot|failed", x, re.I)), lines[0] if lines else "까닭을 말하지 않음")[:160]


# ---------- answer ----------

SAY = {"timeout": "시간 초과", "error": "오류"}


def report(state, hits=0, note="", tail=""):
    print(f"MB_STATE={state} mb_hits={hits}")
    print("MB_TAIL=+ 메모리뱅크" + (tail or f"({SAY.get(state, state)}·{hits}건)"))
    if note:
        print("MB_NOTE=" + note)


def first_time(pid, configs):
    """What the user should know before the first past conversation reaches an answer. The file named is the last place, there or not:
    callers put the one read from every folder last. Off in this folder's own file alone would leave it on in every other."""
    path = full(configs[-1])
    off = '"search": {"memoryBank": false}'
    if not where().present(path, True):
        off = f"{path} 를 만들어 {{{off}}}"
    else:
        off = f'{path} 의 "search" 안에 "memoryBank": false' if isinstance(load(path).get("search"), dict) else f"{path} 에 {off}"
    return (f"지난 대화도 함께 찾습니다. 찾기는 내 PC 안에서 하고, 찾은 조각은 답을 쓸 때 {READER}에게 전달됩니다. 메모리뱅크는 대화를 정리할 때도 "
            f"Claude(Haiku)를 씁니다. KM 에서 끄려면 {off} 를 적고, 메모리뱅크를 통째로 끄려면 claude plugin disable {pid} 를 치세요.")


def remember_told():
    try:
        os.makedirs(os.path.dirname(TOLD), exist_ok=True)
        with open(TOLD, "w", encoding="utf-8") as f:
            f.write("/km:search 가 «지난 대화도 함께 찾습니다» 안내를 보여 주었다는 표시입니다. 지우면 한 번 더 보여 줍니다.\n")
    except OSError:
        pass


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    signal.signal(signal.SIGTERM, stop)
    a = argparse.ArgumentParser()
    a.add_argument("--query", default="")
    a.add_argument("--config", action="append", default=[])
    a.add_argument("--vault", default="")
    a.add_argument("--status", action="store_true")
    o = a.parse_args()
    configs = list(filter(None, o.config)) or CONFIGS
    files, more = of_this_vault(o.vault, list(filter(there, configs)))
    wanted = [wish(p) for p in files[:1]] == [True]
    files += more
    wishes = [wish(p) for p in files]

    def quiet(state, tail, note=""):
        """Nothing to search. Only the setup screen says more than the state."""
        if o.status:
            return report(state, tail=tail, note=note)
        print(f"MB_STATE={state} mb_hits=0")

    if False in wishes:
        return quiet("disabled(config)", " 꺼짐(설정)", " ".join(why_off(full(p)) for p, w in zip(files, wishes) if w is False))
    blind = lists_unread()
    if blind:   # an off may be in one of the files that list names: not knowing is not a yes (km_search_server.choices does the same)
        return quiet("disabled(config)", " 꺼짐(설정을 못 읽음)", f"설정 파일들의 자리를 적은 목록을 읽지 못해 지난 대화를 찾지 않았습니다 — {blind} 를 읽을 수 있게 고친 뒤 다시 하세요.")
    found = installs()
    if not found:
        return quiet("absent", " 없음")
    on, pid, root, newest = found[0]
    if not on and not wanted:
        return quiet("disabled(plugin)", " 꺼짐(플러그인)", f"메모리뱅크 플러그인이 꺼져 있어 지난 대화를 찾지 않았습니다 — 켜기: claude plugin enable {pid} · "
                     f'KM 에서만 쓰기: {full((files or configs)[0])} 에 "search": {{"memoryBank": true}}')
    if "ask" in wishes and not wanted:
        path = full(files[wishes.index("ask")])
        return report("ask", tail=" 켜기 전", note=f'지난 대화도 함께 찾을 수 있지만 아직 켜지 않았습니다. 켜려면 {path} 의 "memoryBank": "ask" 를 "memoryBank": true 로 '
                      f"바꾸세요(찾기는 내 PC 안에서 하고, 찾은 조각은 답을 쓸 때 {READER}에게 전달됩니다).")
    node = shutil.which("node")
    if not node:
        return report("notready", tail=" 준비 중(node 없음)", note="node 를 찾지 못해 메모리뱅크를 부르지 못했습니다 — 메모리뱅크는 Node.js 가 있어야 돕니다.")

    def indexed():
        """(exit code | None on timeout, exchanges in the index | None when it does not say, stderr)."""
        rc, out, err = ask(node, root, "stats")
        m = re.search(r"Total Exchanges:\s*([\d.,]+)", out)
        return rc, int(re.sub(r"\D", "", m[1])) if m else None, err

    def notready(npm):
        """Not «wait, it installs itself»: 1.11.0 stops its own npm when Claude Code gives up on the server that runs it (30 s), and Claude
        Code does not start that server again for a quarter of an hour. This line does it in every version, unless npm is at work there now."""
        if installing(node, newest):
            return report("notready", tail=" 준비 중(부품 까는 중)", note="메모리뱅크가 지금 부품을 깔고 있으니 그대로 두세요(npm 을 또 실행하면 둘이 겹쳐 실패할 수 있습니다). "
                          "몇 분 뒤에 한 번 더 찾아 보고, 그때도 부품이 덜 깔렸다고 나오면 그 답에 나온 한 줄을 실행하세요.")
        npm = npm if root == newest else "install"
        what = "이 아직 덜 깔렸습니다" if npm == "install" else "이 덜 깔렸거나 지금 쓰는 Node.js 와 맞지 않습니다"
        return report("notready", tail=" 준비 중(부품 없음)", note=f"메모리뱅크의 부품{what} — 터미널에서 이 한 줄을 한 번 실행하고, 끝나면 Claude Code 를 "
                      f'다시 켜세요. 지난 대화는 그때부터 찾아집니다: npm --prefix "{newest}" {npm}')

    empty = ("empty", 0, "메모리뱅크에 색인된 지난 대화가 아직 없습니다 — Claude Code 를 한 번 더 켜면 뒤에서 색인합니다"
             f'(지금 하기: node "{os.path.join(root, CLI)}" sync).', " 준비 중(색인 빔)")
    behind = "" if root == newest else (f"메모리뱅크 {version(newest)} 의 부품을 지금 까는 중이라 앞서 쓰던 {version(root)} 로 찾습니다. 그대로 두었다가 몇 분 뒤에 Claude Code 를 "
                                        "다시 켜세요. 그 뒤에도 부품이 덜 깔렸다고 나오면 그 답에 나온 한 줄을 실행하세요.") if installing(node, newest) else (f"메모리뱅크 {version(newest)} 의 부품이 덜 깔려 앞서 쓰던 {version(root)} 로 찾습니다. 새 대화는 그동안 색인되지 않으니, Claude Code 를 "
                                        f'다시 켠 뒤에도 이 말이 나오면 터미널에서 이 한 줄을 한 번 실행하고 다시 켜세요: npm --prefix "{newest}" install')
    notice = first_time(pid, configs)
    if o.status:
        rc, n, err = indexed()
        if rc is None:
            return report("timeout", tail=" 시간 초과", note="메모리뱅크가 제한 시간 안에 답하지 않아 지난 대화를 찾을 수 있는지 확인하지 못했습니다 — 잠시 뒤 다시 해 보세요.")
        if rc:
            npm = lacking(err, root)
            return notready(npm) if npm else report("error", tail=" 오류", note=f"메모리뱅크가 오류로 답하지 못했습니다: {reason(err)}")
        return report(*empty) if n == 0 else report("ok", tail=f" 연결됨({pid} {version(root)}" + (f" · 지난 대화 {n:,}개)" if n else ")"), note=f"{notice} {behind}".strip())

    # a leading dash would be read as an option; a space in front is ignored by both searches
    q = " " + o.query if o.query.startswith("-") else o.query
    hits, weak, seen, state, why, late = 0, 0, set(), "ok", [], ""
    plan = TOGETHER if version_key(root) >= [1, 11] else HALVES
    for label, how in plan:
        if plan is TOGETHER and label == "글자" and state == "ok":
            break   # the first search did not fail, and it has looked at the words too
        rc, out, err = ask(node, root, "search", q, *how)
        if rc is None:
            state, late = "timeout", label
        elif rc != 0:
            npm = lacking(err, root)
            if npm:
                return notready(npm)
            state, why = ("error" if state == "ok" else state), [*why, reason(err)]
        for where, text in blocks(out if rc == 0 else "", label):
            if hits == MAX_BLOCKS or (where and where in seen):
                continue
            # A search always returns its nearest conversations, related or not (an unrelated question scored 77–82% on 1.10.0), so one with none of
            # the words of the question, or one of three or more, is marked. Not a share of them: people wrap what they look for in words of their
            # own («지난번에 … 얘기했던 거 다시 알려줄래»). Measured on 1.11.0 with questions it was not chosen on: of 1,800 that nothing there could
            # answer 537 are told so (57 when only «no word at all» was marked), and 37 of 1,007 right conversations get the mark. A file that
            # cannot be read gets none.
            talk = said(where)
            have, of = shared(o.query, talk) if talk else (1, 1)
            if have <= 1 and have * 3 <= of:
                weak += 1
                text += "\n   ⚠ 질문 낱말이 거의 없음" + (f"({have}/{of})" if of else "") + " — 가장 가까운 대화일 뿐, 무관할 수 있음"
            new = not hits and not os.path.exists(TOLD)
            print(f"MB_NOTE={notice}\n{text}" if new else text, flush=True)   # in one piece: this script may be stopped at any time
            if new:
                remember_told()
            seen.add(where)
            hits += 1
    if state in ("ok", "error") and not hits:
        rc, n, err = indexed()
        npm = lacking(err, root) if rc else None   # since 1.11.0 a search without an index file is an error, said before its parts are loaded
        if npm:
            return notready(npm)
        if n == 0:
            return report(*empty)
    if state == "timeout" and hits:   # the other half did answer
        half, first = ("뜻 찾기", "(처음에는 뜻 찾기 모델 약 130MB 를 받느라 오래 걸립니다)") if late == "의미" else ("글자 찾기", "")
        return report(state, hits, f"메모리뱅크의 {half}가 제한 시간 안에 끝나지 않았습니다{first} — 위 {hits}건은 나머지 찾기에서 나온 것입니다.")
    if state == "timeout":
        return report(state, hits, "메모리뱅크가 제한 시간 안에 답하지 않아 건너뛰었습니다(처음에는 뜻 찾기 모델 약 130MB 를 받느라 오래 걸립니다).")
    if state == "error" and len(why) == 1 and re.search(r"fetch failed|huggingface\.co", why[0]):   # its model is all that a search downloads
        return report(state, hits, "뜻 찾기 모델(약 130MB)을 받지 못해 지난 대화를 글자로만 찾았습니다. 인터넷이 안 되거나 회사 망에서 huggingface.co 가 막혀 있을 때 그렇습니다 — "
                      "되는 망에서 Claude Code 를 한 번 켜 두면 뒤에서 받아 두고, 그 뒤로는 인터넷 없이도 뜻으로 찾습니다.", f"(글자 찾기만·{hits}건)")
    if state == "error":
        return report(state, hits, f"메모리뱅크 오류로 지난 대화를 다 찾지 못했습니다: {why[-1]}")
    if hits and weak == hits:
        return report(state, hits, f"질문 낱말이 든 지난 대화가 거의 없습니다 — 위 {hits}건은 가장 가까운 것일 뿐이니, 보인 글이 질문과 맞지 않으면 «맞는 지난 대화 없음»으로 적습니다. {behind}".strip(),
                      f"(ok·{hits}건 · 질문 낱말 거의 없음)")
    return report(state, hits, behind)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:   # whatever is odd on this machine, the search around it goes on and says so
        report("error", note=f"메모리뱅크를 찾다가 멈췄습니다: {type(e).__name__}: {e}"[:200])
