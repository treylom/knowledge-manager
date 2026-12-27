#!/usr/bin/env python3
"""test_km_memory_bank.py — does /km:search find the memory-bank plugin a user really has, and say why when it cannot?

Every case builds a throw-away HOME that looks like what `claude plugin install|update|disable|uninstall` leaves behind
(plugins/installed_plugins.json + settings.json enabledPlugins + the cache folder, `.orphaned_at` on a removed version)
with a small fake CLI, then runs the Tier 0 block taken verbatim from commands/search.md under bash and zsh.
Shapes were copied from real installs of memory-bank 1.10.0 (2026-12-22) and 1.11.0 (2026-12-23); nothing here touches the real HOME.

The same file run against the block of 2.0.2 fails on the name, location, state and consent cases — that is the bug.
Needs node (missing node = failure, not a skip). Standard library only.
"""
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SCRIPT = os.path.join(REPO, "scripts", "km_memory_bank.py")
SHELLS = ["/bin/bash"] + ([shutil.which("zsh")] if shutil.which("zsh") else [])
OFFICIAL_ID = "memory-bank@memory-bank-dev"

# Same output shape as memory-bank 1.6.0 / 1.10.0. Behaviour is chosen by files next to the CLI, so each installed
# version can differ: the compiled part missing = the import error of an unfinished install · `exchanges` = index size.
# As 1.11.0 does: `no-index` = a search without an index file is an error · `one-line` = it names one line of the turn ·
# `no-bindings` · `other-node` · `no-sharp` = what it says when a package is there and its compiled file is not, or does not fit ·
# neither --vector nor --text = its default search: one list, best first, no longer than --limit · `no-model` = the model could not be fetched
# (with a text in it: what it says then).
# In its order too: a search looks for the index file first and loads the compiled files after that, `stats` loads them at once.
FAKE = r"""#!/usr/bin/env node
'use strict';
const fs = require('fs'), path = require('path');
const root = path.join(__dirname, '..'), has = (f) => fs.existsSync(path.join(root, f));
const read = (f) => fs.readFileSync(path.join(root, f), 'utf8').trim();
if (process.env.FAKE_LOG) fs.appendFileSync(process.env.FAKE_LOG, read('who') + ' ' + process.argv.slice(2).join('|') + '\n');
if (!has('node_modules/better-sqlite3/build/Release/better_sqlite3.node')) {
  process.stderr.write("node:internal/modules/package_json_reader:301\nError [ERR_MODULE_NOT_FOUND]: Cannot find package 'better-sqlite3' imported from " + root + "/dist/db.js\n");
  process.exit(1);
}
const a = process.argv.slice(2), n = Number(read('exchanges'));
const part = root + '/node_modules/better-sqlite3/build/Release/better_sqlite3.node', broken = (text) => { process.stderr.write('Error: ' + text + '\n'); process.exit(1); };
if (a[0] === 'search' && has('no-index')) broken('There is no conversation index yet: ' + root + '/db.sqlite — the first sync creates it\nUsage: memory-bank search [OPTIONS] <query>');
if (has('no-bindings')) broken('Could not locate the bindings file. Tried:\n → ' + part);
if (has('other-node')) broken("The module '" + part + "'\nwas compiled against a different Node.js version using\nNODE_MODULE_VERSION 141. This version of Node.js requires\nNODE_MODULE_VERSION 137. Please try re-compiling or re-installing\nthe module (for instance, using `npm rebuild` or `npm install`).");
if (a[0] === 'stats' && has('stats-broken')) { process.stderr.write('SqliteError: database disk image is malformed\n'); process.exit(1); }
if (a[0] === 'stats' && has('stats-hang')) { require('child_process').spawnSync(process.execPath, ['-e', 'setTimeout(() => {}, 40000)'], { stdio: 'inherit' }); process.exit(0); }
if (a[0] === 'stats') { console.log('Episodic Memory Index Statistics\n\nTotal Conversations: ' + n + '\nTotal Exchanges: ' + n.toLocaleString('en-US') + '\n'); process.exit(0); }
// the real CLI runs its search in a child process that inherits stdout — a time limit has to end both
if (has('hang')) { require('child_process').spawnSync(process.execPath, ['-e', 'setTimeout(() => {}, 40000)'], { stdio: 'inherit' }); process.exit(0); }
const mode = a.includes('--vector') ? 'vector' : a.includes('--text') ? 'text' : 'both';
if (has('slow-' + mode)) {
  require('child_process').spawnSync(process.execPath, ['-e', 'require("fs").writeFileSync(process.argv[1], String(process.pid)); setTimeout(() => {}, 40000)', path.join(root, 'pid')], { stdio: 'inherit' });
  process.exit(0);
}
if (has('no-model') && mode !== 'text') broken(read('no-model') || 'fetch failed');
if (has('no-sharp') && mode !== 'text') broken('\nSomething went wrong installing the "sharp" module\n\nCannot find module \'../build/Release/sharp-darwin-arm64v8.node\'\nRequire stack:\n- ' + root + '/node_modules/sharp/lib/sharp.js');
if (has('locked')) { process.stderr.write('Error searching: SqliteError: database is locked\n'); process.exit(1); }
const q = [];
for (let i = 1; i < a.length; i++) {
  if (a[i] === '--limit') i++;
  else if (a[i] === '--vector' || a[i] === '--text') continue;
  else if (a[i].startsWith('-')) { process.stderr.write('Error: unknown option: ' + a[i] + '\n'); process.exit(1); }
  else q.push(a[i]);
}
console.log('Loading embedding model Xenova/multilingual-e5-small (first run may take time)...');
const words = q.join(' ').split(/\s+/).filter(Boolean);
const talks = n === 0 ? [] : JSON.parse(read('talks.json'));
const said = (t) => words.every((w) => t.text.includes(w)), limit = Number(a[a.indexOf('--limit') + 1]);
const hits = { vector: talks.slice(0, 2), text: talks.filter(said).slice(0, 1), both: [...talks.filter(said), ...talks.filter((t) => !said(t))].slice(0, limit) }[mode];
if (hits.length === 0) { console.log('No results found.'); process.exit(0); }
console.log('Found ' + hits.length + ' relevant conversations:\n');
const at = (t) => has('one-line') ? [mode === 'text' ? '1-1' : '2-2', 'whole turn: 1-2'] : [t.lines || '1-2', '1.1KB, 2 lines'];
const match = (t, i) => mode === 'text' || has('far-in-meaning') && said(t) ? ' - keyword match' : ' - ' + (90 - i) + '% match' + (mode === 'both' && said(t) ? ' (semantic + keyword)' : '');
hits.forEach((t, i) => console.log((i + 1) + '. [-proj, 2026-11-0' + (3 + i) + ']' + match(t, i)
  + '\n   "' + t.text.slice(0, 40) + '"\n   Lines ' + at(t)[0] + ' in ' + t.file + ' (' + at(t)[1] + ')\n'));
"""
# The memory-bank part of the Tier 0 block of km 2.0.2 (43aae9c), verbatim: what everybody saw before this script existed.
OLD_BLOCK = r'''# 6.4판: km-config.json 의 search.memoryBank 가 JSON false 면 조회 0회(파일 없음·깨짐·키 없음 = 켜짐 · 셸 변수는 호출 사이에 안 남아 여기서 다시 읽는다)
MB_CFG="$(python3 -I -c 'import json,os,sys
for p in sys.argv[1:]:
    if p and os.path.isfile(p):
        try: s=json.load(open(p,encoding="utf-8")).get("search")
        except Exception: s=None
        print("off" if isinstance(s,dict) and s.get("memoryBank") is False else "on"); break
else: print("on")' ./km-config.json "${VAULT_PATH:+${VAULT_PATH}/km-config.json}" 2>/dev/null)"
MB_CLI="$(ls -d "$HOME/.claude/plugins/cache/memory-bank-dev/memory-bank"/*/cli/memory-bank.js 2>/dev/null | sort -V | tail -1)"
MB_OUT=""; MB_STATE=absent; MB_HITS=0
if [ "$MB_CFG" = off ]; then MB_CLI=""; MB_STATE="disabled(config)"; fi
if [ -n "$MB_CLI" ]; then
  MB_V="$(node "$MB_CLI" search "${QUERY}" --vector --limit 2 2>/dev/null)"; MB_RV=$?
  MB_T="$(node "$MB_CLI" search "${QUERY}" --text --limit 1 2>/dev/null)"; MB_RT=$?
  if [ "$MB_RV" -eq 0 ] && [ "$MB_RT" -eq 0 ]; then MB_STATE=ok; else MB_STATE=error; fi
  MB_OUT="$( { printf '%s\n' "$MB_V" | awk '{print "V\t" $(0)}'; printf '%s\n' "$MB_T" | awk '{print "T\t" $(0)}'; } | awk '
    function flush() { if (blk != "" && (key == "" || !(key in seen)) && n < 3) { if (key != "") seen[key] = 1; n++; print blk } blk = ""; key = "" }
    { src = substr($(0), 1, 1); line = substr($(0), 3) }
    src != cur { flush(); cur = src }
    line ~ /^[0-9]+\. \[/ { flush(); sub(/^[0-9]+\. /, "", line); blk = (src == "V" ? "[mb:의미] " : "[mb:글자] ") line; next }
    blk != "" && line ~ /^ *Lines [0-9]+-[0-9]+ in / { key = line; sub(/^ */, "", key); sub(/ \([^()]*\)$/, "", key) }
    blk != "" && line != "" { blk = blk "\n" line }
    END { flush() }')"
  MB_HITS=$(printf '%s\n' "$MB_OUT" | grep -c '^\[mb:' || true)
fi
[ -n "$MB_OUT" ] && printf '%s\n' "$MB_OUT"
echo "MB_STATE=${MB_STATE} mb_hits=${MB_HITS}"'''
BAIT = "보라고래 정산 배치는 결제사 점검과 겹치지 않게 03:12 로 옮기기로 정함"
OTHER = "교토 여행 둘째 날은 아라시야마를 오전에 보는 순서가 덜 붐빔"
WEAK = "질문 낱말이 거의 없음"


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def tier0_block(path):
    """The memory-bank part of the first bash block under «## Tier 0», verbatim (the rules-corpus part after it has its own tests)."""
    text = read(os.path.join(REPO, path))
    sec = text[re.search(r"^## Tier 0\b.*$", text, re.M).end():]
    start = sec.index("```bash\n") + len("```bash\n")
    return sec[start:sec.index("\n```", start)].split("\n# 규칙 원본 축", 1)[0]


class Home:
    """A HOME as Claude Code leaves it. `plugins` may live elsewhere (CLAUDE_CONFIG_DIR · CLAUDE_CODE_PLUGIN_CACHE_DIR)."""

    def __init__(self, tmp, config=None, plugins=None, told=True):
        self.dir = os.path.join(tmp, "home")
        self.told = os.path.join(self.dir, ".config", "km", "memory-bank-told")
        self.config = os.path.join(tmp, config) if config else os.path.join(self.dir, ".claude")
        self.plugins = os.path.join(tmp, plugins) if plugins else os.path.join(self.config, "plugins")
        self.work = os.path.join(tmp, "work")
        self.registry, self.enabled, self.env = {}, {}, {}
        for d in (self.dir, self.plugins, self.work):
            os.makedirs(d, exist_ok=True)
        if told:   # somebody who has already seen the first-time note
            os.makedirs(os.path.dirname(self.told))
            open(self.told, "w").close()
        if config:
            self.env["CLAUDE_CONFIG_DIR"] = self.config
        if plugins:
            self.env["CLAUDE_CODE_PLUGIN_CACHE_DIR"] = self.plugins

    def install(self, pid=OFFICIAL_ID, version="1.10.0", parts=True, exchanges=7, files=(), scope="user", project=None, root=None):
        plugin, market = pid.split("@")
        root = root or os.path.join(self.plugins, "cache", market, plugin, version)
        os.makedirs(os.path.join(root, "cli"), exist_ok=True)
        os.makedirs(os.path.join(root, "node_modules", "better-sqlite3", "build", "Release"), exist_ok=True)
        if parts:   # without it: the packages are there but were installed with --ignore-scripts, or npm was cut off
            open(os.path.join(root, "node_modules", "better-sqlite3", "build", "Release", "better_sqlite3.node"), "w").close()
            if parts != "npm is still at it":
                open(os.path.join(root, "node_modules", ".package-lock.json"), "w").close()
        talks = []
        for i, t in enumerate((BAIT, OTHER)):
            p = os.path.join(self.dir, f"talk-{i}.jsonl")
            with open(p, "w", encoding="utf-8") as f:
                for role, body in (("user", t), ("assistant", "알겠습니다")):
                    f.write(json.dumps({"type": role, "message": {"role": role, "content": body}}, ensure_ascii=False) + "\n")
            talks.append({"text": t, "file": p})
        put = {"cli/memory-bank.js": FAKE, "talks.json": json.dumps(talks, ensure_ascii=False), "exchanges": str(exchanges), "who": f"{pid}#{version}"}
        for name, body in {**put, **{n: "" for n in files}}.items():
            with open(os.path.join(root, name), "w", encoding="utf-8") as f:
                f.write(body)
        if not root.startswith(self.plugins):
            return root
        entry = {"scope": scope, "installPath": root, "version": version, **({"projectPath": project} if project else {})}
        self.registry.setdefault(pid, []).append(entry)
        self.enabled.setdefault(pid, True)
        return root

    def local_market(self, pid, parts=True, kind="directory"):
        """The plugin in a marketplace added from a folder on this computer; only known_marketplaces.json points at that folder."""
        plugin, market = pid.split("@")
        folder = os.path.join(self.dir, "my-plugins")
        os.makedirs(os.path.join(folder, ".claude-plugin"))
        with open(os.path.join(folder, ".claude-plugin", "marketplace.json"), "w") as f:
            json.dump({"name": market, "plugins": [{"name": plugin, "source": "./mb"}]}, f)
        with open(os.path.join(self.plugins, "known_marketplaces.json"), "w") as f:
            path = folder if kind == "directory" else os.path.join(folder, ".claude-plugin", "marketplace.json")
            json.dump({market: {"source": {"source": kind, "path": path}, "installLocation": folder}}, f)
        return self.install(pid, version="in-place", parts=parts, root=os.path.join(folder, "mb"))

    def save(self, registry=True):
        if registry:
            with open(os.path.join(self.plugins, "installed_plugins.json"), "w", encoding="utf-8") as f:
                json.dump({"version": 2, "plugins": self.registry}, f)
        os.makedirs(self.config, exist_ok=True)
        with open(os.path.join(self.config, "settings.json"), "w", encoding="utf-8") as f:
            json.dump({"enabledPlugins": self.enabled}, f)

    def km_config(self, value, folder=None):
        self.km_file({"search": {"memoryBank": value}}, folder)

    def km_file(self, body, folder=None):
        os.makedirs(folder or self.work, exist_ok=True)
        with open(os.path.join(folder or self.work, "km-config.json"), "w", encoding="utf-8") as f:
            json.dump(body, f, ensure_ascii=False)


class Base(unittest.TestCase):
    FILE = "commands/search.md"

    def setUp(self):
        self.assertTrue(shutil.which("node"), "node is required")
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="km-mb-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def run_block(self, home, query="보라고래 정산 배치", shell=SHELLS[0], cwd=None, extra=None, block=None):
        """The block exactly as Claude Code hands it over: ${CLAUDE_PLUGIN_ROOT} replaced, value line in front, eval in the user's shell."""
        block = (block or tier0_block(self.FILE)).replace("${CLAUDE_PLUGIN_ROOT}", REPO)
        quoted = re.sub(r'(["\\$`])', r"\\\1", query)
        log = os.path.join(self.tmp, "calls.log")
        open(log, "w").close()
        env = {"PATH": os.environ["PATH"], "HOME": home.dir, "LANG": "en_US.UTF-8", "FAKE_LOG": log, **home.env, **(extra or {})}
        t0 = time.time()
        p = subprocess.run([shell, "-c", 'eval "$1" < /dev/null', "sh", f'VAULT_PATH="{self.tmp}/vault"; QUERY="{quoted}"\n{block}\necho "VARS=${{MB_STATE}}|${{MB_HITS}}"'],
                           cwd=cwd or home.work, env=env, capture_output=True, encoding="utf-8", timeout=120)
        secs, calls = time.time() - t0, read(log).splitlines()
        lines = re.findall(r"^MB_STATE=(\S+) mb_hits=(\d+)$", p.stdout, re.M)
        return {
            "text": p.stdout, "err": p.stderr, "secs": secs,
            "state": lines[0][0] if len(lines) == 1 else f"{len(lines)} MB_STATE lines", "hits": int(lines[0][1]) if len(lines) == 1 else None,
            "note": "".join(re.findall(r"^MB_NOTE=(.*)$", p.stdout, re.M)), "tail": "".join(re.findall(r"^MB_TAIL=(.*)$", p.stdout, re.M)),
            "vars": "".join(re.findall(r"^VARS=(.*)$", p.stdout, re.M)), "bait": "보라고래 정산 배치는" in p.stdout, "weak": p.stdout.count(WEAK),
            "calls": [c.split(" ", 1)[1] for c in calls], "called": sorted({c.split(" ", 1)[0] for c in calls}),
        }

    def expect(self, home, note_has=None, shells=SHELLS, query="보라고래 정산 배치", cwd=None, extra=None, **want):
        """Run the block in every shell and compare the named fields; returns the last output."""
        got = None
        for sh in shells:
            with self.subTest(shell=os.path.basename(sh)):
                got = self.run_block(home, query=query, shell=sh, cwd=cwd, extra=extra)
                self.assertEqual({k: got[k] for k in want}, want, got["text"] + got["err"])
                self.assertEqual(got["vars"], f"{got['state']}|{got['hits']}")   # the receipt block and one-shell runners read these
                if note_has:
                    self.assertIn(note_has, got["note"])
        return got

    def script(self, home, *args, **kw):
        """The script by itself, for what the block of search.md does not use."""
        return subprocess.Popen([sys.executable, "-I", "-B", SCRIPT, *args], cwd=home.work, env={"PATH": os.environ["PATH"], "HOME": home.dir, **home.env},
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", **kw)


class Attach(Base):
    """A memory-bank that is installed and turned on is found, whatever its marketplace, plugin name or folder is."""

    def test_official_name(self):
        h = Home(self.tmp); h.install(); h.save()
        self.expect(h, state="ok", hits=2, bait=True, calls=["search|보라고래 정산 배치|--vector|--limit|2", "search|보라고래 정산 배치|--text|--limit|1"])

    def test_other_marketplace_name(self):
        h = Home(self.tmp); h.install("memory-bank@my-memory"); h.save()
        self.expect(h, state="ok", bait=True)

    def test_other_plugin_name(self):
        h = Home(self.tmp); h.install("memory-bank-tofu@memory-bank-tofu-local"); h.save()
        self.expect(h, state="ok", bait=True)

    def test_config_dir_moved(self):
        h = Home(self.tmp, config="cc"); h.install(); h.save()
        self.expect(h, state="ok", bait=True)

    def test_plugin_dir_moved(self):
        h = Home(self.tmp, plugins="pl"); h.install(); h.save()
        self.expect(h, state="ok", bait=True)

    def test_registry_missing_or_broken_falls_back_to_the_cache_folder(self):
        h = Home(self.tmp); h.install(); h.save(registry=False)
        self.expect(h, state="ok", bait=True)
        with open(os.path.join(h.plugins, "installed_plugins.json"), "w") as f:
            f.write("{broken")
        self.expect(h, state="ok", bait=True)

    def test_the_one_turned_on_wins_over_the_one_turned_off(self):
        # two builds on one machine: the official one off in user settings, a fork on in this project only
        h = Home(self.tmp); h.install(version="1.6.0"); h.install("memory-bank-fork@fork-local", version="1.6.0", scope="local", project="/somewhere/else")
        h.enabled = {OFFICIAL_ID: False}; h.save()
        os.makedirs(os.path.join(h.work, ".claude")); sub = os.path.join(h.work, "notes", "deep"); os.makedirs(sub)
        with open(os.path.join(h.work, ".claude", "settings.local.json"), "w") as f:
            json.dump({"enabledPlugins": {"memory-bank-fork@fork-local": True}}, f)
        for cwd in (h.work, sub):
            self.expect(h, cwd=cwd, state="ok", bait=True, called=["memory-bank-fork@fork-local#1.6.0"])

    def test_settings_above_the_project_are_not_read(self):
        # found by the sealed Tier 0 suite: the search for project settings walked past the project into another user's home
        h = Home(self.tmp); h.install(); h.save(); outer = os.path.join(self.tmp, ".claude"); os.makedirs(outer)
        with open(os.path.join(outer, "settings.json"), "w") as f:
            json.dump({"enabledPlugins": {OFFICIAL_ID: False}}, f)
        os.makedirs(os.path.join(h.work, ".git"))
        self.expect(h, state="ok", bait=True)

    def test_an_administrators_list_of_other_plugins_says_nothing_about_this_one(self):
        # found by the sealed Tier 0 suite on a computer whose managed-settings.d turns two other plugins on
        h = Home(self.tmp); h.install(); managed = os.path.join(self.tmp, "managed", "managed-settings.d"); os.makedirs(managed)
        run = "import sys; sys.path.insert(0, sys.argv[1]); import km_memory_bank as m; m.MANAGED = sys.argv[2]; print([on for on, *_ in m.installs()])"
        for listed, want in (({"other@somewhere": True}, "[True]"), ({OFFICIAL_ID: False}, "[False]"), ({OFFICIAL_ID: True}, "[True]")):
            with open(os.path.join(managed, "50-others.json"), "w") as f:
                json.dump({"enabledPlugins": listed}, f)
            p = subprocess.run([sys.executable, "-I", "-B", "-c", run, os.path.dirname(SCRIPT), os.path.dirname(managed)], cwd=h.work,
                               env={"PATH": os.environ["PATH"], "HOME": h.dir}, capture_output=True, encoding="utf-8", timeout=60)
            self.assertEqual(p.stdout.strip(), want, p.stderr)

    def test_local_settings_live_at_the_root_of_the_main_checkout(self):
        # code.claude.com/docs/en/settings «Where Claude Code keeps the local file in a git repository»
        main, tree = os.path.join(self.tmp, "main"), os.path.join(self.tmp, "tree")
        h = Home(self.tmp); h.install(scope="local", project=main); h.enabled.clear(); h.save()
        for d in (os.path.join(main, ".git", "worktrees", "tree"), os.path.join(main, ".claude"), os.path.join(main, "sub", ".claude"), tree):
            os.makedirs(d)
        with open(os.path.join(tree, ".git"), "w") as f:
            f.write(f"gitdir: {main}/.git/worktrees/tree\n")
        for d, value in ((main, True), (os.path.join(main, "sub"), False)):   # both files set the key: the root's value applies
            with open(os.path.join(d, ".claude", "settings.local.json"), "w") as f:
                json.dump({"enabledPlugins": {OFFICIAL_ID: value}}, f)
        for cwd in (main, os.path.join(main, "sub"), tree):
            self.expect(h, cwd=cwd, state="ok", bait=True)

    def test_marketplace_added_from_a_local_folder_runs_in_place(self):
        # code.claude.com/docs/en/plugins/loading «In-place and copied plugins»: such a plugin runs from its own folder («readFromFolder»
        # in `claude plugin list --json`). The copy the install record points at was installed with --ignore-scripts, so its compiled
        # parts never arrive (seen on a real machine)
        pid = "memory-bank-fork@fork-local"
        for kind in ("directory", "file"):   # `claude plugin marketplace add <folder>` · `… add <folder>/.claude-plugin/marketplace.json`
            h = Home(os.path.join(self.tmp, kind)); h.install(pid, version="1.6.0", parts=False); h.local_market(pid, kind=kind); h.save()
            self.expect(h, state="ok", bait=True, called=[pid + "#in-place"])
        h.registry.clear(); h.save()   # turned on in settings only: no install record is needed for these
        self.expect(h, state="ok", bait=True, called=[pid + "#in-place"])
        h.enabled = {pid: False}; h.save()
        self.expect(h, state="disabled(plugin)", calls=[])

    def test_local_folder_without_parts_uses_the_installed_copy(self):
        pid = "memory-bank-fork@fork-local"
        h = Home(self.tmp); h.install(pid, version="1.6.0"); place = h.local_market(pid, parts=False); h.save()
        self.expect(h, note_has=f'npm --prefix "{place}" install', state="ok", bait=True, called=[pid + "#1.6.0"])

    def test_updated_version_without_parts_uses_the_previous_one(self):
        # `claude plugin update` leaves a new folder without node_modules and marks the old one orphaned
        h = Home(self.tmp); old = h.install(version="1.10.0"); h.registry.clear(); new = h.install(version="1.11.0", parts=False)
        open(os.path.join(old, ".orphaned_at"), "w").close(); h.save()
        note = self.expect(h, state="ok", bait=True)["note"]
        # until its parts are there the new version indexes nothing, and the answers from the old one do not show that
        self.assertIn("1.10.0", note); self.assertIn("1.11.0", note)
        self.assertTrue(note.endswith(f'npm --prefix "{new}" install'), note)
        with self.subTest("setup screen"):
            out = self.script(h, "--status").communicate(timeout=60)[0]
            self.assertIn("MB_STATE=ok", out); self.assertIn(f'npm --prefix "{new}" install\n', out)
        with self.subTest("a question no conversation answers"):
            note = self.expect(h, query="토성 고리 관측 망원경", state="ok", weak=2)["note"]
            self.assertIn("맞는 지난 대화 없음", note); self.assertTrue(note.endswith(f'npm --prefix "{new}" install'), note)
        with self.subTest("the old version does not run either"):   # Node was updated too: repairing the one nobody starts any more helps nobody
            open(os.path.join(old, "other-node"), "w").close()
            self.assertTrue(self.expect(h, state="notready", hits=0)["note"].endswith(f'npm --prefix "{new}" install'))
            os.remove(os.path.join(old, "other-node"))
        h.registry.clear(); h.install(version="1.12.0", parts="npm is still at it"); h.save()   # some parts are there, others come later
        self.expect(h, state="ok", bait=True, called=[OFFICIAL_ID + "#1.10.0"])

    def test_query_that_starts_with_a_dash(self):
        h = Home(self.tmp); h.install(); h.save()
        for q in ("-p 보라고래 옵션", "-보라고래"):   # one word alone would be taken for an option of the script itself
            self.expect(h, query=q, state="ok", bait=True)


class OneSearch(Base):
    """Since 1.11.0 the default search weighs words and meaning together and gives as many as it is asked for: that one is asked, once."""

    def test_asked_once(self):
        h = Home(self.tmp); h.install(version="1.11.0"); h.save()
        got = self.expect(h, state="ok", hits=2, weak=1, bait=True, note="", calls=["search|보라고래 정산 배치|--limit|3"])
        self.assertIn("[mb:의미] [-proj, 2026-11-03] - 90% match (semantic + keyword)", got["text"])   # the one with the words of the question is the first

    def test_the_label_says_what_found_it(self):
        h = Home(self.tmp); h.install(version="1.11.0", files=("far-in-meaning",)); h.save()
        got = self.expect(h, state="ok", hits=2)
        self.assertEqual(re.findall(r"^\[mb:(\S+)\] .*( - .*)$", got["text"], re.M), [("글자", " - keyword match"), ("의미", " - 89% match")])

    def test_newer_and_older_versions(self):
        for version, calls in (("1.9.0", 2), ("1.10.0", 2), ("1.10.12", 2), ("1.11.0", 1), ("1.12.3", 1), ("2.0.0", 1)):
            h = Home(os.path.join(self.tmp, version)); h.install(version=version); h.save()
            self.assertEqual(len(self.expect(h, shells=SHELLS[:1], state="ok", hits=2, bait=True)["calls"]), calls, version)

    def test_the_version_that_runs_decides(self):
        # right after an update the previous version is asked, and in the way it knows
        h = Home(self.tmp); h.install(version="1.10.0"); h.registry.clear(); h.install(version="1.11.0", parts=False); h.save()
        got = self.expect(h, shells=SHELLS[:1], state="ok", hits=2, bait=True, called=[OFFICIAL_ID + "#1.10.0"])
        self.assertEqual(got["calls"], ["search|보라고래 정산 배치|--vector|--limit|2", "search|보라고래 정산 배치|--text|--limit|1"])

    def test_the_words_alone_when_it_fails(self):
        # the first search downloads the model of the meaning search; the words are found without it
        both, text = "search|보라고래 정산 배치|--limit|3", "search|보라고래 정산 배치|--text|--limit|3"
        for flag, state, why in (("no-model", "error", "글자로만 찾았습니다"), ("slow-both", "timeout", "뜻 찾기가 제한 시간")):
            h = Home(os.path.join(self.tmp, flag)); h.install(version="1.11.0", files=(flag,)); h.save()
            got = self.expect(h, note_has=why, shells=SHELLS[:1], extra={"KM_MB_TIMEOUT": "8"}, state=state, hits=1, weak=0, bait=True, calls=[both, text])
            self.assertIn("[mb:글자] ", got["text"])

    def test_a_model_that_cannot_be_fetched_is_named(self):
        # an office network without huggingface.co, a train without a net: what is missing and what to do, not «fetch failed»
        for n, (version, says) in enumerate((("1.10.0", ""), ("1.11.0", ""), ("1.11.0", 'Forbidden access to file: "https://huggingface.co/Xenova/multilingual-e5-small/resolve/main/tokenizer.json".'))):
            h = Home(os.path.join(self.tmp, str(n))); root = h.install(version=version, files=("no-model",)); h.save()
            with open(os.path.join(root, "no-model"), "w") as f:
                f.write(says)
            for query, hits in (("보라고래 정산 배치", 1), ("토성 고리 관측", 0)):
                got = self.expect(h, note_has="huggingface.co", shells=SHELLS[:1], query=query, state="error", hits=hits, tail=f"+ 메모리뱅크(글자 찾기만·{hits}건)")
                self.assertNotRegex(got["note"], "fetch failed|Forbidden|오류")
        h = Home(os.path.join(self.tmp, "both")); h.install(version="1.11.0", files=("no-model", "locked")); h.save()   # the words were not looked for either
        self.expect(h, note_has="database is locked", shells=SHELLS[:1], state="error", hits=0, tail="+ 메모리뱅크(오류·0건)")

    def test_nothing_indexed_yet(self):
        h = Home(self.tmp); h.install(version="1.11.0", exchanges=0); h.save()
        self.expect(h, state="empty", hits=0, calls=["search|보라고래 정산 배치|--limit|3", "stats"])


class Consent(Base):
    """Past conversations are only read while the user keeps memory-bank installed and turned on (or says so in km-config.json)."""

    def test_disabled_plugin_is_not_read(self):
        h = Home(self.tmp); h.install(); h.enabled = {OFFICIAL_ID: False}; h.save()
        self.expect(h, state="disabled(plugin)", hits=0, bait=False, calls=[], note="")
        self.assertIn(f"claude plugin enable {OFFICIAL_ID}", self.script(h, "--status").communicate(timeout=60)[0])

    def test_disabled_plugin_but_km_config_says_yes(self):
        h = Home(self.tmp); h.install(); h.enabled = {OFFICIAL_ID: False}; h.save(); h.km_config(True)
        self.expect(h, state="ok", bait=True)

    def test_uninstalled_plugin_is_not_read(self):
        h = Home(self.tmp); root = h.install(); h.registry.clear(); h.enabled.clear(); h.save()
        open(os.path.join(root, ".orphaned_at"), "w").close()
        self.expect(h, state="absent", hits=0, bait=False, calls=[])
        os.remove(os.path.join(h.plugins, "installed_plugins.json"))
        self.expect(h, state="absent", calls=[])

    def test_km_config_off(self):
        h = Home(self.tmp); h.install(); h.save(); h.km_config(False)
        self.expect(h, state="disabled(config)", hits=0, calls=[])

    def test_only_four_values_are_known_and_the_rest_is_off(self):
        # 2.0.2 knew JSON false only: somebody who wrote "false", "off" or 0 went on being read
        at = '{"search": {"memoryBank": %s}}'
        rows = [(at % v, "disabled(config)") for v in ("false", '"false"', '"off"', '"no"', '"끔"', "0", '""', "[]", "False", "off")]
        rows += [(at % "null", "ok"), (at % '"ask"', "ask"), ('{"search": {"memoryBank":', "disabled(config)")]
        # the name of the plugin instead of the setting · with a dot, as our changelog once showed it
        rows += [('{"search": {"memory-bank": false}}', "disabled(config)"), ('{"search.memoryBank": false}', "disabled(config)")]
        # a broken file or the wrong place: the same four · a «true» there says nothing · every place counts · quotes bent by a text editor · UTF-16
        rows += [('"search": { "memoryBank": "off" }', "disabled(config)"), ('{"search": {"memoryBank": true,}}', "ok"), ('{"search": {"memoryBank": null,}}', "ok"),
                 ('{"a": {"memoryBank": true}, "b": {"memoryBank": "off"},}', "disabled(config)"), ('{"a": {"memoryBank": "ask"}, "b": {"memoryBank": false},}', "disabled(config)"),
                 ("{“search”: {“memoryBank”: false}}", "disabled(config)"), ("{'search': {'memoryBank': 'off'}}", "disabled(config)"), ("{search: {memoryBank: false}}", "disabled(config)"),
                 ((at % "false").encode("utf-16"), "disabled(config)")]
        # an off beside a true · another spelling of the name · a sentence about the setting is not the setting
        rows += [('{"search": {"memoryBank": false, "memoryBank": true}}', "disabled(config)"), ('{"memoryBank": false, "search": {"memoryBank": true}}', "disabled(config)"),
                 ('{"search": {"memory_bank": false}}', "disabled(config)"), ('{"_help": "search.memoryBank: false 로 적으면 꺼집니다", "search": {}}', "ok")]
        for i, (body, state) in enumerate(rows):
            h = Home(os.path.join(self.tmp, str(i))); h.install(); h.save()
            with open(os.path.join(h.work, "km-config.json"), "wb") as f:
                f.write(body if isinstance(body, bytes) else body.encode("utf-8"))
            got = self.expect(h, shells=SHELLS[:1], state=state)
            self.assertEqual(bool(got["calls"]), state == "ok", body)

    @staticmethod
    def module():
        spec = importlib.util.spec_from_file_location("kmb", os.path.join(REPO, "scripts", "km_memory_bank.py"))
        kmb = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(kmb)
        return kmb

    def test_an_off_anywhere_in_a_file_beats_a_true_in_it(self):
        kmb = self.module()
        at = '{"search": {"memoryBank": %s}}'
        rows = {False: ['{"search": {"memoryBank": true, "memoryBank": false}}', '{"search": {"memoryBank": "off", "memoryBank": "true"}}', '{"search": {"memoryBank": false}, "search": {"memoryBank": true}}',
                        '{"search": {"memoryBank": false}, "search": {"graphrag": true}}', '{"a": [{"memoryBank": 0}], "search": {"memoryBank": true}}', '{"search": {"memoryBank": false, "memoryBank": true},}',
                        '{"search": {"memorybank": false}}', '{"search": {"MemoryBank": "off"}}', '{"search": {"MEMORY_BANK": "off", "memoryBank": true}}', "{search: {memory_bank: false}}",
                        '{"search.memoryBank": false, "search": {"memoryBank": true}}', '{"search": {"memory-bank": "off", "memoryBank": true}}', '{"km memory bank 2": 0}',
                        '{"search.memoryBank": false,}', "{search: {memory-bank: off}}", '{"search": "memoryBank": false}',
                        # the name is there and what it says cannot be made out
                        '{"search": {"memoryBank":', '{"search": {"memoryBank": }}', '{"search": {"memoryBank": , "graphrag": true}}', '{"search": {"memoryBank" false}}', '{"search": {"memoryBank"}}',
                        at % "{}", at % "1", at % '"True"', '{"search": {"memoryBank": " off"},}', '{"search": {"memoryBank": ""},}', "{search: {memoryBank = false}}"],
                True: [at % "true", at % '"true"', "\ufeff" + at % "true", '{"_help": "search.memoryBank: false 로 적으면 꺼집니다", "search": {"memoryBank": true}}',
                       '{"search": {"memoryBank": "ask", "memoryBank": true}}', '{"memoryBank": "ask", "search": {"memoryBank": true}}',
                       # a note beside it, a folder of that name
                       '{"search": {"memoryBank": true, "memoryBank_설명": "끄려면 false", "_memoryBank_help": "off"}}', '{"search": {"memoryBank": true, "excludeDirs": ["memory-bank"]}}'],
                "ask": [at % '"ask"', '{"memoryBank": "ask"}', '{"search": {"memory_bank": "ask"}}', '{"search.memoryBank": "ask"}'],
                # «true» under another name or in another place turns nothing on
                None: [at % "null", '{"search": {"memory_bank": true}}', '{"memoryBank": true}', '{"search": {"memoryBankPath": "/x"}}', '{"_help": "memoryBank: off", "search": {"memoryBank": null}}', "", "[1, 2]",
                       '{"search.memoryBank": true}', '{"search": {"memory-bank": true}}', '{"memory": false, "bank": false}', '{"plugin": "memory-bank"}',
                       # a file broken somewhere else goes on saying nothing: a comma · a Windows path · the word as a value, in a list, in a sentence
                       '{"search": {"graphrag": true,}}', read(os.path.join(REPO, "km-config.example.json")).replace(",\n", "\n", 1), r'{"vaultPath": "C:\Users\me\memory-bank"}',
                       '{"plugin": "memory-bank",}', '{"search": {"excludeDirs": ["Archive", "memory-bank"],}}', '{"_note": "memory-bank 플러그인은 따로 깝니다",}', '{"search": {"memoryBank" true}}']}
        path = os.path.join(self.tmp, "km-config.json")
        for want, bodies in rows.items():
            for body in bodies:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(body)
                self.assertEqual(repr(kmb.wish(path)), repr(want), body)

    def test_true_in_quotes_is_a_true(self):
        h = Home(self.tmp); h.install(); h.enabled = {OFFICIAL_ID: False}; h.save(); h.km_config("true")
        self.expect(h, shells=SHELLS[:1], state="ok", bait=True)
        with open(os.path.join(h.work, "km-config.json"), "w", encoding="utf-8") as f:   # in a broken file it turns nothing on
            f.write('{"search": {"memoryBank": true,}}')
        self.expect(h, shells=SHELLS[:1], state="disabled(plugin)", calls=[])

    def test_an_off_written_the_wrong_way_still_turns_it_off(self):
        # the line of the README typed into a new file without the outer braces · a comma too many · the mark Notepad may put in front ·
        # pasted inside another section · without «search» around it. The last three say nothing: half a file · another key · our own example file
        for i, (body, state) in enumerate((('"search": { "memoryBank": false }', "disabled(config)"), ('{"search": {"memoryBank": false,}}', "disabled(config)"),
                                           ('\ufeff{"search": {"memoryBank": false}}', "disabled(config)"), ('"search": { "memoryBank": "ask" }', "ask"),
                                           ('{"storage": {"primary": "obsidian", "search": {"memoryBank": false}}}', "disabled(config)"), ('{"memoryBank": false}', "disabled(config)"),
                                           ('{"search": ', "ok"), ('{"search": {"graphrag": false}}', "ok"), (read(os.path.join(REPO, "km-config.example.json")), "ok"))):
            h = Home(os.path.join(self.tmp, str(i))); h.install(); h.save()
            with open(os.path.join(h.dir, ".config", "km", "km-config.json"), "w", encoding="utf-8") as f:
                f.write(body)
            got = self.expect(h, shells=SHELLS[:1], state=state)
            self.assertEqual(bool(got["calls"]), state == "ok", body)

    def test_a_file_that_is_there_and_cannot_be_read_is_an_off(self):
        # what it says is not known. Not there at all = nothing said, as before
        for name in ("a folder", "a link to nothing", "no permission", "not there"):
            h = Home(os.path.join(self.tmp, name)); h.install(); h.save(); path = os.path.join(h.work, "km-config.json")
            if name == "a folder":
                os.makedirs(path)
            elif name == "a link to nothing":
                os.symlink(os.path.join(self.tmp, "gone.json"), path)
            elif name == "no permission":
                h.km_config(True); os.chmod(path, 0)
                if os.access(path, os.R_OK):   # root reads everything
                    continue
            got = self.expect(h, shells=SHELLS[:1], state="ok" if name == "not there" else "disabled(config)", note="")
            self.assertEqual(bool(got["calls"]), name == "not there", name)
            out = self.script(h, "--status", "--config", path).communicate(timeout=60)[0]
            self.assertEqual(f"MB_NOTE=설정 파일을 읽지 못해 지난 대화를 찾지 않았습니다 — {path}(" in out, name != "not there", out)
            if name != "not there":
                self.assertIs(self.module().wish(path), False)

    def set_up_again(self, guide, old, shell, extra=""):
        """The block of the guide that writes km-config.json, as it stands there, in a folder whose file says `old` (None = no file)."""
        work = tempfile.mkdtemp(dir=self.tmp); path = os.path.join(work, "km-config.json")
        text = read(os.path.join(REPO, guide)); text = text[re.search("^##+ .*km-config.json.*$", text, re.M).start():]
        block = re.search("```bash\n(.*?)\n```", text, re.S)[1].replace("${CLAUDE_PLUGIN_ROOT}", REPO)
        for place, answer in (("<노트 폴더>", "/v"), ("<notes folder>", "/v"), ("<on|off>", "on")):
            block = block.replace(place, answer)
        if old is not None:
            with open(path, "w", encoding="utf-8") as f:
                f.write(old)
        p = subprocess.run([shell, "-c", block + extra], cwd=work, env={"PATH": os.environ["PATH"], "HOME": work}, capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return json.loads(read(path))

    def test_setting_up_again_keeps_what_was_said(self):
        # an off anywhere in the old km-config.json stays an off after the setup; nobody is turned on or off who was not
        rows = [('{"search": {"memoryBank": false, "graphrag": false}, "routing": {"auto": false}}', {"memoryBank": False, "graphrag": False}), ('{"memoryBank": false}', {"memoryBank": False}),
                ('{"search.memoryBank": false, "search": {"memoryBank": true, "excludeDirs": ["a"]}}', {"memoryBank": False, "excludeDirs": ["a"]}), ('{"search": {"memory-bank": "off"}}', {"memory-bank": "off", "memoryBank": False}),
                ('{"search": {"memoryBank": false,}}', {"memoryBank": False}), ('{"memoryBank": "ask"}', {"memoryBank": "ask"}), ('{"search": {"memoryBank": true}}', {"memoryBank": True}),
                ('{"search": {"graphrag": false}}', {"graphrag": False}), ('{"storage": {}}', None), ('{"storage": {},}', None), (None, None)]
        for guide in ("commands/knowledge-manager-setup.md", ".agent/skills/km-setup/SKILL.md"):
            for old, search in rows:
                for shell in SHELLS if old and "search." in old else SHELLS[:1]:
                    with self.subTest(guide=guide, old=old, shell=shell):
                        new = self.set_up_again(guide, old, shell)
                        self.assertEqual(new.get("search"), search)
                        self.assertEqual(new.get("routing"), {"auto": False} if old and "routing" in old else None)
                        self.assertEqual(new["storage"]["obsidian"]["vaultPath"], "/v")
        for shell in SHELLS:
            for old, search in rows[:3]:
                self.assertEqual(self.set_up_again("commands/knowledge-manager-setup.md", old, shell, " --backup").get("search"), search, old)

    def test_one_km_config_that_says_no_is_enough(self):
        # the block hands over three files: a «no» counts in any of them, a «yes» (even for a plugin turned off) in the first only
        h = Home(self.tmp); h.install(); h.save(); vault = os.path.join(self.tmp, "vault")
        h.km_config(True); h.km_config(False, folder=vault)
        self.expect(h, state="disabled(config)", calls=[])
        h.enabled = {OFFICIAL_ID: False}; h.save(); h.km_file({"search": {}}); h.km_config(True, folder=vault)
        self.expect(h, state="disabled(plugin)", calls=[])
        h.km_config(True)
        self.expect(h, state="ok", bait=True)

    def test_no_settings_file_mentions_it(self):
        # `claude plugin list` (2.1.346) shows such a plugin as disabled: installed for another project, or its line was removed by hand
        for name, where in (("user", {}), ("local", {"scope": "local", "project": "/somewhere/else"})):
            h = Home(os.path.join(self.tmp, name)); h.install(**where); h.enabled.clear(); h.save()
            self.expect(h, state="disabled(plugin)", calls=[])

    def test_the_guide_forbids_reading_it_another_way(self):
        # seen with 2.0.2: told «absent», the model looked through the cache folders and ran the CLI it found there by itself
        for f in ("commands/search.md", ".agent/skills/km-search/SKILL.md"):
            line = next(x for x in read(os.path.join(REPO, f)).splitlines() if x.startswith("- 상태(`MB_STATE`)"))
            self.assertIn("CLI·도구를 직접 부르지 않고", line, f)
            self.assertIn("대신 켜지도 않는다", line, f)


class SameAsBefore(Base):
    """Not installed, or turned off: what the block prints is, letter for letter, what it printed before this script existed."""

    def test_not_installed_or_off_in_km_config(self):
        nobody = Home(os.path.join(self.tmp, "nobody")); nobody.save()
        off = Home(os.path.join(self.tmp, "off")); off.install(); off.save(); off.km_config(False)
        user = Home(os.path.join(self.tmp, "user")); user.install(); user.save()   # control: here the two must differ
        for h, same in ((nobody, True), (off, True), (user, False)):
            for sh in SHELLS:
                old, new = (self.run_block(h, shell=sh, block=b)["text"] for b in (OLD_BLOCK, None))
                self.assertEqual(new == old, same, f"--- before\n{old}--- now\n{new}")

    def test_a_normal_user_gets_the_same_conversations(self):
        # the official name, indexed, turned on: the same blocks in the same order and the same MB_STATE line — the new lines only add to them
        h = Home(self.tmp); h.install(); h.save()
        for q in ("보라고래 정산 배치", "토성 고리 망원경"):   # related · not related
            for sh in SHELLS:
                old, new = (self.run_block(h, query=q, shell=sh, block=b)["text"].splitlines() for b in (OLD_BLOCK, None))
                self.assertIn("MB_STATE=ok mb_hits=2", old)
                self.assertEqual([x for x in new if not x.startswith(("MB_TAIL=", "MB_NOTE=", "   ⚠ "))], old)

    def test_plugin_turned_off(self):
        # the old block read these conversations. Now: what somebody without the plugin gets, except for the name of the state
        nobody = Home(os.path.join(self.tmp, "nobody")); nobody.save()
        h = Home(os.path.join(self.tmp, "off"), told=False); h.install(); h.enabled = {OFFICIAL_ID: False}; h.save()
        for sh in SHELLS:
            self.assertEqual(self.run_block(h, shell=sh)["text"], self.run_block(nobody, shell=sh)["text"].replace("absent", "disabled(plugin)"))


class FirstTime(Base):
    """Before the first past conversation reaches an answer the user is told, once, where it was looked for, who gets it and how to stop it."""

    TEXT = "지난 대화도 함께 찾습니다. 찾기는 내 PC 안에서 하고, 찾은 조각은 답을 쓸 때 Claude에게 전달됩니다. 메모리뱅크는 대화를 정리할 때도 Claude(Haiku)를 씁니다. "

    def test_told_once(self):
        h = Home(self.tmp, told=False); h.install(); h.save()
        got = self.run_block(h)
        self.assertTrue(got["note"].startswith(self.TEXT), got["text"])
        self.assertIn(f"claude plugin disable {OFFICIAL_ID} ", got["note"])
        self.assertLess(got["text"].index(self.TEXT), got["text"].index("[mb:"))   # never a conversation without it
        self.expect(h, state="ok", hits=2, note="")

    def test_nothing_read_nothing_told(self):
        for name in ("absent", "off", "cfg", "ask", "empty", "new"):
            h = Home(os.path.join(self.tmp, name), told=False)
            if name != "absent":
                h.install(exchanges=0 if name == "empty" else 7, parts=name != "new")
            if name == "off":
                h.enabled = {OFFICIAL_ID: False}
            h.save()
            if name in ("cfg", "ask"):
                h.km_config({"cfg": False, "ask": "ask"}[name])
            self.assertNotIn("함께 찾습니다", self.run_block(h)["text"], name)
            self.assertFalse(os.path.exists(h.told), name)

    def test_doing_what_it_says_turns_it_off_in_every_folder(self):
        # The folder has a file of its own, as /km:setup leaves it: off in that one alone would leave it on in every other.
        for name, body in (("no file", None), ("no search key", {"storage": {"primary": "obsidian"}}), ("search key", {"search": {"graphrag": False}}), ("on", {"search": {"memoryBank": True}})):
            h = Home(os.path.join(self.tmp, name), told=False); h.install(); h.save(); h.km_file({"storage": {"primary": "obsidian"}})
            if body:
                h.km_file(body, folder=os.path.dirname(h.told))
            note = self.run_block(h)["note"]
            m = re.search(r'KM 에서 끄려면 (/.+/km-config\.json) (에|의 "search" 안에|를 만들어) (.+?) 를 적고, ', note)
            self.assertTrue(m, note)
            have = json.loads(read(m[1])) if os.path.exists(m[1]) else {}
            self.assertEqual((m[2] == "를 만들어", m[2].startswith("의")), (not have, "search" in have), note)
            new = json.loads(m[3] if m[2] == "를 만들어" else "{" + m[3] + "}")
            (have["search"] if m[2].startswith("의") else have).update(new)
            with open(m[1], "w", encoding="utf-8") as f:
                json.dump(have, f)
            for h.work in (h.work, os.path.join(self.tmp, name, "another folder")):
                os.makedirs(h.work, exist_ok=True)
                self.expect(h, state="disabled(config)", calls=[])

    def test_the_file_it_names_is_read_from_every_folder(self):
        # README says to write it in ~/.config/km. The setup screen and the Codex copy name that file too.
        h = Home(self.tmp, told=False); h.install(); h.save(); everywhere = os.path.join(h.dir, ".config", "km")
        h.km_file({"storage": {}}); h.km_file({"storage": {}}, folder=everywhere)
        args = lambda *folders: [x for d in folders for x in ("--config", os.path.join(d, "km-config.json"))]
        for mode in (("--query", "보라고래 정산 배치"), ("--status",)):
            out = self.script(h, *mode, *args(h.work, everywhere)).communicate(timeout=60)[0]
            named = re.search(r"KM 에서 끄려면 (/.+/km-config\.json) 에 ", out)
            self.assertTrue(named, out)
            self.assertEqual(os.path.dirname(named[1]), everywhere, mode)
        h.km_config(False, folder=everywhere)
        for folders in ((h.work, everywhere), (everywhere,)):   # the folder it was said in · any other
            self.assertEqual(self.script(h, "--query", "보라고래 정산 배치", *args(*folders)).communicate(timeout=60)[0], "MB_STATE=disabled(config) mb_hits=0\n")
        for f in (self.FILE, CodexCopy.FILE):   # the commands hand that file over too
            got = self.run_block(h, cwd=self.tmp, block=tier0_block(f))
            self.assertEqual((got["state"], got["calls"]), ("disabled(config)", []), f)

    def test_without_a_settings_file_it_names_one_read_from_every_folder(self):
        # a caller that names none. A new file in this folder would leave it on in every other.
        h = Home(self.tmp, told=False); h.install(); h.save()
        out = self.script(h, "--query", "보라고래 정산 배치").communicate(timeout=60)[0]
        named = re.search(r"KM 에서 끄려면 (/.+/km-config\.json) 를 만들어 (\{.+?\}\}) 를 적고, ", out)
        self.assertTrue(named, out)
        os.makedirs(os.path.dirname(named[1]), exist_ok=True)
        with open(named[1], "w", encoding="utf-8") as f:
            f.write(named[2])
        h.work = os.path.join(self.tmp, "another folder"); os.makedirs(h.work)
        self.assertEqual(self.script(h, "--query", "보라고래 정산 배치").communicate(timeout=60)[0], "MB_STATE=disabled(config) mb_hits=0\n")

    def test_a_home_that_cannot_be_written_does_not_stop_the_search(self):
        h = Home(self.tmp, told=False); h.install(); h.save(); open(os.path.join(h.dir, ".config"), "w").close()
        for _ in range(2):
            self.expect(h, shells=SHELLS[:1], note_has="함께 찾습니다", state="ok", hits=2, bait=True)

    def test_the_reader_is_named_only_when_known(self):
        for name, var, claude in (("codex", "CODEX_THREAD_ID", False), ("sandbox", "CODEX_SANDBOX", False), ("claude", "CODEX_COMPANION_SESSION_ID", True)):
            h = Home(os.path.join(self.tmp, name), told=False); h.install(); h.save()
            note = self.run_block(h, extra={var: "x"})["note"]
            self.assertEqual("답을 쓸 때 Claude에게" in note, claude, note)
            self.assertEqual("지금 쓰는 모델에게" in note, not claude, note)

    def test_the_guides_say_the_same(self):
        self.assertIn(self.TEXT.strip(), read(os.path.join(REPO, "docs", "guide.ko.md")))
        h = Home(self.tmp, told=False); h.install(); h.save()   # the setup screen prints it from the script; it does not count as told
        self.assertIn("MB_NOTE=" + self.TEXT, self.script(h, "--status").communicate(timeout=60)[0])
        self.assertFalse(os.path.exists(h.told))


class AskFirst(Base):
    """search.memoryBank: "ask" — memory-bank is not called before the user writes true."""

    def test_not_called_before_yes(self):
        for name, folder in (("work", None), ("vault", os.path.join(self.tmp, "vault"))):
            h = Home(os.path.join(self.tmp, name), told=False); h.install(); h.save(); h.km_file({}); h.km_config("ask", folder=folder)
            got = self.expect(h, state="ask", hits=0, calls=[], tail="+ 메모리뱅크 켜기 전", bait=False)
            m = re.search(r'(/.+/km-config\.json) 의 ("memoryBank": "ask") 를 ("memoryBank": true) 로 ', got["note"])
            self.assertTrue(m, got["note"])
            body = read(m[1]); self.assertIn(m[2], body)
            with open(m[1], "w", encoding="utf-8") as f:
                f.write(body.replace(m[2], m[3]))
            self.expect(h, shells=SHELLS[:1], state="ok", hits=2, bait=True)

    def test_not_installed_or_off(self):
        for name, state in (("nobody", "absent"), ("off", "disabled(plugin)")):
            h = Home(os.path.join(self.tmp, name)); h.km_config("ask")
            if name == "off":
                h.install(); h.enabled = {OFFICIAL_ID: False}
            h.save()
            self.expect(h, state=state, hits=0, calls=[], note="", tail="")


class Late(Base):
    """A search that takes too long, or a km that is stopped: what came in time is complete and nothing is left running."""

    def ended(self, root):
        pid = int(read(os.path.join(root, "pid")))
        for _ in range(100):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return True
            time.sleep(0.05)
        return False

    def test_what_came_in_time_is_kept(self):
        for slow, hits, late in (("slow-vector", 1, "뜻 찾기가 제한 시간"), ("slow-text", 2, "글자 찾기가 제한 시간")):
            h = Home(os.path.join(self.tmp, slow)); root = h.install(files=(slow,)); h.save()
            got = self.expect(h, shells=SHELLS[:1], extra={"KM_MB_TIMEOUT": "8"}, state="timeout", hits=hits, bait=True)
            self.assertIn(late, got["note"]); self.assertIn(f"위 {hits}건", got["note"])   # which half is missing, not «skipped» under a conversation it has just shown
            self.assertNotIn("건너뛰었", got["note"])
            self.assertTrue(self.ended(root))

    @unittest.skipUnless(os.name == "posix", "signals")
    def test_stopped_from_outside(self):
        h = Home(self.tmp, told=False); root = h.install(files=("slow-text",)); h.save()
        p = self.script(h, "--query", "보라고래 정산 배치")
        first = p.stdout.readline(); second = p.stdout.readline()
        self.assertTrue(first.startswith("MB_NOTE=" + FirstTime.TEXT) and second.startswith("[mb:"), first + second)
        for _ in range(400):
            if os.path.exists(os.path.join(root, "pid")) and read(os.path.join(root, "pid")):
                break
            time.sleep(0.05)
        t0 = time.time(); p.send_signal(signal.SIGTERM); rest, err = p.communicate(timeout=30)
        self.assertLess(time.time() - t0, 5)
        self.assertNotIn("MB_STATE", rest + err)
        self.assertTrue(self.ended(root))


class States(Base):
    """«Nothing found», «not indexed yet», «not finished installing» and «broken» are different answers."""

    def test_absent_is_quiet(self):
        h = Home(self.tmp); h.save()
        got = self.expect(h, state="absent", hits=0, note="")
        self.assertNotIn("no matches found", got["err"] + got["text"])

    def test_no_claude_folder_at_all(self):
        h = Home(self.tmp); shutil.rmtree(h.config)
        self.expect(h, state="absent", hits=0)

    def test_just_installed(self):
        h = Home(self.tmp); root = h.install(parts=False); h.save()
        note = self.expect(h, state="notready", hits=0)["note"]
        # 1.11.0 does not finish installing by itself when that takes longer than Claude Code waits for a server: the line is what helps
        self.assertTrue(note.endswith(f'npm --prefix "{root}" install'), note)
        self.assertNotRegex(note, r"저절로|\d분")

    def test_while_it_installs_itself_nobody_is_told_to_run_npm(self):
        # Since 1.11.0 a prompt that finds the parts missing starts an npm in the background. Two at once in one folder make both fail.
        gone = subprocess.Popen([sys.executable, "-c", ""]); gone.wait()
        for what, pid, minutes, busy in (("at work", os.getpid(), 0, True), ("at work for a while", os.getpid(), 4, True), ("may not be asked", 1, 0, True),
                                         ("its process is gone", gone.pid, 0, False), ("left behind long ago", os.getpid(), 11, False), ("names nobody", "", 0, False)):
            with self.subTest(what):
                h = Home(os.path.join(self.tmp, what.replace(" ", "-"))); old = h.install(version="1.10.0"); h.registry.clear(); root = h.install(version="1.11.0", parts=False)
                open(os.path.join(old, ".orphaned_at"), "w").close(); h.save()
                lock = os.path.join(root, ".npm.lock")
                with open(lock, "w", encoding="utf-8") as f:
                    f.write(str(pid))
                then = time.time() - 60 * minutes; os.utime(lock, (then, then))
                line, later = f'npm --prefix "{root}" install', "그 답에 나온 한 줄을 실행하세요"   # that npm may be ended midway, so «wait» alone would be wrong
                got = self.expect(h, state="ok", bait=True)   # the version used before still answers
                self.assertIn("1.10.0", got["note"]); self.assertEqual((line in got["note"], later in got["note"]), (not busy, busy), got["note"])
                shutil.rmtree(old)
                got = self.expect(h, state="notready", hits=0)
                self.assertEqual((line in got["note"], later in got["note"]), (not busy, busy), got["note"])
                self.assertEqual(got["tail"], "+ 메모리뱅크 준비 중(부품 까는 중)" if busy else "+ 메모리뱅크 준비 중(부품 없음)")
                out = self.script(h, "--status").communicate(timeout=60)[0]   # the setup screen says the same
                self.assertEqual(line in out, not busy, out)

    def test_packages_that_are_there_without_their_compiled_file(self):
        # npm was cut off before its last step, or Node was updated since: `install` passes over a package that is there already
        for how in ("no-bindings", "other-node", "no-sharp"):
            for parts, npm in ((True, "rebuild"), ("npm is still at it", "install")):
                with self.subTest(how=how, npm=npm):
                    h = Home(os.path.join(self.tmp, f"{how}-{npm}")); root = h.install(version="1.11.0", parts=parts, files=(how,)); h.save()
                    got = self.expect(h, state="notready", hits=0)
                    self.assertTrue(got["note"].endswith(f'npm --prefix "{root}" {npm}'), got["note"])
                    self.assertEqual(got["tail"], "+ 메모리뱅크 준비 중(부품 없음)")

    def test_no_index_file_and_parts_that_do_not_load(self):
        # A first install that was cut off. The search only says that there is no index yet; which part is missing, `stats` says.
        for how in ("no-bindings", "other-node"):
            for parts, npm in ((True, "rebuild"), ("npm is still at it", "install")):
                with self.subTest(how=how, npm=npm):
                    h = Home(os.path.join(self.tmp, f"{how}-{npm}")); root = h.install(version="1.11.0", parts=parts, exchanges=0, files=(how, "no-index")); h.save()
                    got = self.expect(h, state="notready", hits=0)
                    self.assertTrue(got["note"].endswith(f'npm --prefix "{root}" {npm}'), got["note"])
                    self.assertEqual(got["tail"], "+ 메모리뱅크 준비 중(부품 없음)")
                    self.assertNotIn("There is no", got["text"])
                    out = self.script(h, "--status").communicate(timeout=60)[0]   # the setup screen says the same
                    self.assertIn("MB_STATE=notready ", out); self.assertIn(f'npm --prefix "{root}" {npm}\n', out)

    def test_index_empty(self):
        h = Home(self.tmp); h.install(exchanges=0); h.save()
        self.expect(h, note_has="sync", state="empty", hits=0)

    def test_no_index_file_yet(self):
        # the parts were installed by hand and Claude Code has not been started since
        h = Home(self.tmp); h.install(version="1.11.0", exchanges=0, files=("no-index",)); h.save()
        got = self.expect(h, note_has="sync", state="empty", hits=0)
        self.assertEqual(got["tail"], "+ 메모리뱅크 준비 중(색인 빔)")
        self.assertNotIn("There is no", got["text"])

    def test_locked_database_says_why(self):
        h = Home(self.tmp); h.install(files=("locked",)); h.save()
        self.expect(h, note_has="database is locked", state="error", hits=0)

    def test_hanging_cli_is_cut_off_with_its_child(self):
        h = Home(self.tmp); h.install(files=("hang",)); h.save()
        got = self.expect(h, shells=SHELLS[:1], extra={"KM_MB_TIMEOUT": "1"}, state="timeout", hits=0)
        self.assertLess(got["secs"], 15)

    def test_helper_that_does_not_run_is_an_error_not_an_absence(self):
        # no python3, or the one of the Windows store that only says where to get it. Without the plugin: the one line it always was
        h = Home(self.tmp); h.install(); h.save(); fake = os.path.join(self.tmp, "bin"); os.makedirs(fake)
        with open(os.path.join(fake, "python3"), "w") as f:
            f.write("#!/bin/sh\necho 'Python was not found' >&2\nexit 49\n")
        os.chmod(os.path.join(fake, "python3"), 0o755)
        path = {"PATH": fake + os.pathsep + os.environ["PATH"]}
        self.expect(h, note_has="km_memory_bank.py", extra=path, state="error", hits=0)
        nobody = Home(os.path.join(self.tmp, "nobody")); nobody.save()
        self.assertEqual(self.expect(nobody, extra=path, state="absent", hits=0)["text"], "MB_STATE=absent mb_hits=0\nVARS=absent|0\n")

    def test_odd_time_limit_value_is_ignored(self):
        h = Home(self.tmp); h.install(); h.save()
        self.expect(h, shells=SHELLS[:1], extra={"KM_MB_TIMEOUT": "soon"}, state="ok")

    def test_unrelated_question_is_flagged(self):
        h = Home(self.tmp); h.install(); h.save()
        self.expect(h, query="토성 고리 관측 망원경", note_has="맞는 지난 대화 없음", state="ok", hits=2, weak=2)
        # words that only occur as JSON keys of the transcript are not «said» there
        self.expect(h, query="message content type role", shells=SHELLS[:1], state="ok", weak=2)

    def test_one_word_of_three_or_more_is_not_enough(self):
        # a common word is in many conversations. Two are enough in a question of any length: most of its words may be the way it was asked
        h = Home(self.tmp); h.install(); h.save()
        for query, marks in (("정산 서버 이전 견적 업체", ["(1/5)", "(0/5)"]), ("정산 서버 이전", ["(1/3)", "(0/3)"]), ("정산 정산 정산 서버", ["(0/2)"]), ("정산 서버", ["(0/2)"]),
                             ("정산 배치 서버 이전 견적", ["(0/5)"]), ("지난번에 정산 배치 얘기했던 거 있잖아 그거 다시 한번만 알려줄래?", ["(0/9)"])):
            got = self.expect(h, query=query, shells=SHELLS[:1], state="ok", hits=2, weak=len(marks))
            self.assertEqual(re.findall(WEAK + r"(\(\d+/\d+\))", got["text"]), marks, query)
            self.assertEqual("맞는 지난 대화 없음" in got["note"], len(marks) == 2, query)

    def test_a_question_without_a_word_of_two_letters(self):
        h = Home(self.tmp); h.install(); h.save()   # one letter is looked for when there is nothing longer; no letters, nothing to count
        for query, marks in (("왜?", ["(0/1) ", "(0/1) "]), ("둘", ["(0/1) "]), ("왜 둘", ["(0/2) "]), ("둘 정산", ["(0/1) "]), ("?!", [" ", " "])):
            got = self.expect(h, query=query, shells=SHELLS[:1], state="ok", hits=2, weak=len(marks))
            self.assertEqual(re.findall(WEAK + r"(\(\d+/\d+\) | )—", got["text"]), marks, query)

    def test_a_conversation_that_cannot_be_read_here_is_not_flagged(self):
        h = Home(self.tmp); h.install(); h.save()   # another program compressed them (memory-bank reads those too): what was said there is not known here
        for i in (0, 1):
            os.rename(os.path.join(h.dir, f"talk-{i}.jsonl"), os.path.join(h.dir, f"talk-{i}.jsonl.zst"))
        self.expect(h, query="토성 고리 관측 망원경", shells=SHELLS[:1], state="ok", hits=2, weak=0, note="")

    def test_related_question_is_not_flagged(self):
        h = Home(self.tmp); h.install(); h.save()   # particles attached to the words on purpose
        got = self.expect(h, query="보라고래의 정산을 배치로 왜 옮겼지", state="ok", hits=2, weak=1, note="")
        self.assertNotIn(WEAK, got["text"].split("[mb:의미]")[1])

    def test_one_line_of_a_turn_stands_for_the_whole_turn(self):
        # The words of the question are in line 1 and the best passage is in line 2 of the same turn. Asked by halves, the other one points at line 1.
        for version in ("1.10.0", "1.11.0"):
            h = Home(os.path.join(self.tmp, version)); h.install(version=version, files=("one-line",)); h.save()
            got = self.expect(h, state="ok", hits=2, weak=1)
            self.assertNotIn(WEAK, got["text"].split("[mb:의미]")[1])
            self.assertIn("Lines 2-2 in ", got["text"])   # what is shown is still the line to read

    def test_the_lines_named_are_read_the_way_the_memory_bank_counts_them(self):
        # Node's readline also ends a line at U+2028, so «Lines 4-5» are the 2nd and 3rd line of this file. The 2nd is a message sent
        # while Claude was working: an `attachment` line, never a `user` one
        h = Home(self.tmp); root = h.install(); h.save()
        said = lambda role, content: {"type": role, "message": {"role": role, "content": content}}
        rows = [said("user", [{"type": "tool_result", "content": "한\u2028두\u2028줄"}]),
                {"type": "attachment", "attachment": {"type": "queued_command", "commandMode": "prompt", "prompt": BAIT}},
                said("assistant", "알겠습니다"), said("user", OTHER), said("assistant", "알겠습니다")]
        with open(os.path.join(h.dir, "talk-0.jsonl"), "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        talks = json.loads(read(os.path.join(root, "talks.json"))); talks[0]["lines"] = "4-5"
        with open(os.path.join(root, "talks.json"), "w", encoding="utf-8") as f:
            json.dump(talks, f)
        got = self.expect(h, query="보라고래의 정산을 배치로 왜 옮겼지", shells=SHELLS[:1], state="ok", hits=2, weak=1)
        self.assertNotIn(WEAK, got["text"].split("[mb:의미]")[1])


class Tail(Base):
    """The last-line cell is printed ready to copy, in plain Korean."""

    def test_tails(self):
        want = {"ok": "+ 메모리뱅크(ok·2건)", "absent": "", "off": "", "cfg": "",   # these three: as before this script, search.md says how
                "new": "+ 메모리뱅크 준비 중(부품 없음)", "empty": "+ 메모리뱅크 준비 중(색인 빔)"}
        got = {}
        for name in want:
            h = Home(os.path.join(self.tmp, name))
            if name != "absent":
                h.install(parts=name != "new", exchanges=0 if name == "empty" else 7)
            if name == "off":
                h.enabled = {OFFICIAL_ID: False}
            h.save()
            if name == "cfg":
                h.km_config(False)
            got[name] = self.run_block(h)["tail"]
        self.assertEqual(got, want)

    def test_status_of_the_setup_screen(self):
        for name, parts, exchanges, want in (("ok", True, 1234, f"+ 메모리뱅크 연결됨({OFFICIAL_ID} 1.10.0 · 지난 대화 1,234개)"),
                                             ("new", False, 7, "+ 메모리뱅크 준비 중(부품 없음)"), ("empty", True, 0, "+ 메모리뱅크 준비 중(색인 빔)")):
            h = Home(os.path.join(self.tmp, name)); h.install(parts=parts, exchanges=exchanges); h.save()
            p = subprocess.run([sys.executable, "-I", os.path.join(REPO, "scripts", "km_memory_bank.py"), "--status"], cwd=h.work,
                               env={"PATH": os.environ["PATH"], "HOME": h.dir}, capture_output=True, encoding="utf-8", timeout=120)
            self.assertIn(f"MB_TAIL={want}\n", p.stdout, p.stderr)
            self.assertNotIn("보라고래", p.stdout)   # it says how many, never what was said

    def test_status_names_every_file_that_turns_it_off(self):
        h = Home(self.tmp); h.install(); h.save(); everywhere = os.path.join(h.dir, ".config", "km"); vault = os.path.join(self.tmp, "vault")
        h.km_config(False); h.km_config(True, folder=vault); h.km_config(False, folder=everywhere)
        files = [os.path.join(d, "km-config.json") for d in (h.work, vault, everywhere)]
        ask = lambda *mode: self.script(h, *mode, *[x for f in files for x in ("--config", f)]).communicate(timeout=60)[0]
        out = ask("--status")
        self.assertIn("MB_STATE=disabled(config) mb_hits=0\nMB_TAIL=+ 메모리뱅크 꺼짐(설정)\n", out)
        named = re.findall(r'켜려면 (\S+) 의 "memoryBank" 칸을 지우세요', re.search("^MB_NOTE=(.*)$", out, re.M)[1])
        self.assertEqual(named, [files[0], files[2]], out)
        self.assertEqual(ask("--query", "보라고래 정산 배치"), "MB_STATE=disabled(config) mb_hits=0\n")   # a search still says nothing
        for f in named:   # doing what it says turns it on again
            with open(f, "w") as out_f:
                json.dump({"search": {}}, out_f)
        self.assertIn("MB_STATE=ok ", ask("--status"))
        with open(files[0], "w") as f:   # each name that says no, and never what stands behind it
            json.dump({"mcp": {"memory-bank": {"env": {"KEY": "sentinel-1"}}}, "search.memoryBank": "off", "search": {"memoryBank": True}}, f)
        out = ask("--status")
        self.assertIn(f'켜려면 {files[0]} 의 "memory-bank" · "search.memoryBank" 칸을 지우세요', out)
        self.assertNotIn("sentinel-1", out)

    def test_status_does_not_call_a_broken_one_connected(self):
        for name, state, why in (("stats-broken", "error", "database disk image is malformed"), ("stats-hang", "timeout", "답하지 않아")):
            h = Home(os.path.join(self.tmp, name)); h.install(files=(name,)); h.save(); h.env["KM_MB_TIMEOUT"] = "3"
            out, err = self.script(h, "--status").communicate(timeout=60)
            self.assertIn(f"MB_STATE={state} ", out, err)
            self.assertRegex(out, f"MB_NOTE=.*{why}")
            self.assertNotIn("연결됨", out)

    def test_said(self):
        # the talk itself, from both sides, whatever shape the record has; None when it cannot be read
        sys.path.insert(0, os.path.dirname(SCRIPT)); self.addCleanup(sys.path.remove, os.path.dirname(SCRIPT))
        from km_memory_bank import said, shared
        talk = os.path.join(self.tmp, "talk.jsonl")
        with open(talk, "w", encoding="utf-8") as f:
            for role, body in (("user", "KM Search 는 왜 느려?"), ("assistant", [{"type": "text", "text": "Vault 를 통째로 읽어서요"}])):
                f.write(json.dumps({"type": role, "message": {"role": role, "content": body}}, ensure_ascii=False) + "\n")
        where = f"Lines 1-2 in {talk}"
        self.assertEqual(said(where), "KM Search 는 왜 느려? Vault 를 통째로 읽어서요")
        self.assertIsNone(said(f"Lines 1-2 in {talk}.gone"))
        self.assertEqual(shared("vault", said(where)), (1, 1))
        self.assertEqual(shared("Vault 저장소는 왜 느려?", said(where)), (2, 3))

    def test_what_the_memory_bank_says_about_the_words_is_no_conversation(self):
        # since 1.11.0 it says below the list that not every conversation has every word: our ⚠ says which, and in the language of the user
        sys.path.insert(0, os.path.dirname(SCRIPT)); self.addCleanup(sys.path.remove, os.path.dirname(SCRIPT))
        from km_memory_bank import blocks
        found = 'Found 1 relevant conversation:\n\n1. [-proj, 2026-12-01] - keyword match\n   "_Note: Not every"\n   Lines 1-2 in /t/a.jsonl\n\n'
        words = "_Note: Not every result has every word of the query: too few turns do, so turns with some of them follow._\n"
        self.assertEqual(blocks(found + words, "글자"), [("Lines 1-2 in /t/a.jsonl", '[mb:글자] [-proj, 2026-12-01] - keyword match\n   "_Note: Not every"\n   Lines 1-2 in /t/a.jsonl')])
        self.assertIn("incomplete", blocks(found + "_Note: Keyword results are incomplete: only the first 1000 could be examined._\n" + words, "글자")[0][1])


class CodexCopy(Base):
    FILE = ".agent/skills/km-search/SKILL.md"

    def test_same_behaviour(self):
        h = Home(self.tmp); h.install("memory-bank@my-memory"); h.save()
        self.expect(h, state="ok", bait=True)


if __name__ == "__main__":
    unittest.main(verbosity=1)
