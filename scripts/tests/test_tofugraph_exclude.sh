#!/usr/bin/env bash
# 2.0.3: tofugraph.sh build passes the local index's excluded folders (/km:index exclude add · db_meta.exclude_dirs)
# to the engine as GRAPHRAG_EXCLUDE_DIRS, unless the caller already set it. Before this, a folder left out of the local index (e.g. 90-정답)
# still went into the graph (and could push the note count past 50).
# A fake engine python records what it got and which notes the engine's name rule would keep
# (vault_filter.is_excluded_path: a path part equal to a listed name, compared byte for byte);
# the local index is a real km_index.py build in a temp db.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
TG="$ROOT/scripts/graphrag-ops/tofugraph.sh"
KI="$ROOT/scripts/km_index.py"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
fail() { echo "FAIL: $*"; exit 1; }
form() { python3 -I -c 'import sys, unicodedata as u; print(u.normalize(sys.argv[1], sys.argv[2]))' "$1" "$2"; }
A_NFC="$(form NFC 90-정답)"; A_NFD="$(form NFD 90-정답)"
B_NFC="$(form NFC 80-보관)"; B_NFD="$(form NFD 80-보관)"
[ "$A_NFC" != "$A_NFD" ] || fail "test setup: NFC and NFD forms should differ"

export HOME="$T/home"; mkdir -p "$HOME"   # this computer's own km settings are not read
mkdir -p "$T/engine/scripts" "$T/vault/10-notes" "$T/vault/90-정답" "$T/vault/Projects/private" "$T/project" "$T/index"
printf '# a\nalpha\n' > "$T/vault/10-notes/a.md"
printf '# key\nanswer\n' > "$T/vault/90-정답/key.md"
printf '# p\nprivate\n' > "$T/vault/Projects/private/p.md"
mkdir -p "$T/vault/$B_NFD"   # a folder name as macOS unzip / download can leave it (NFD)
printf '# old\narchived\n' > "$T/vault/$B_NFD/old.md"
touch "$T/engine/scripts/cli.py"
cat > "$T/engine/walk.py" <<'EOF'
import os, sys
ex = {d.strip() for d in os.environ.get("GRAPHRAG_EXCLUDE_DIRS", "").split(",") if d.strip()}
v = sys.argv[1]
keep = []
for root, _dirs, files in os.walk(v):
    for f in files:
        rel = os.path.relpath(os.path.join(root, f), v)
        if f.endswith(".md") and not any(p in ex for p in rel.split(os.sep)):
            keep.append(rel)
print(",".join(sorted(keep)))
EOF
cat > "$T/engine/python" <<EOF
#!/bin/sh
{ echo "ARGS=\$*"; echo "EXCL=\${GRAPHRAG_EXCLUDE_DIRS:-unset}"; echo "GRAPH=\$(python3 -I "$T/engine/walk.py" "$T/vault")"; } > "$T/called"
EOF
chmod +x "$T/engine/python"
cat > "$T/engine.env" <<EOF
GRAPHRAG_ENGINE_SCRIPTS=$T/engine/scripts
GRAPHRAG_ENGINE_PYTHON=$T/engine/python
GRAPHRAG_INSTALLER=$T/engine/install.sh
GRAPHRAG_DB_PATH=$T/index/vault_graph.db
GRAPHRAG_INDEX_DIR=$T/index
GRAPHRAG_PORT=8498
EOF
printf '{"storage":{"obsidian":{"vaultPath":"%s"}}}\n' "$T/vault" > "$T/project/km-config.json"
build() {  # build <outfile> [env assignments…]
  local out="$1"; shift
  (cd "$T/project" && env -u GRAPHRAG_ROOT -u GRAPHRAG_EXCLUDE_DIRS KM_BODY_FTS_DB="$T/fts.db" \
    GRAPHRAG_ENGINE_ENV="$T/engine.env" "$@" bash "$TG" build >"$out" 2>&1) || fail "build rc != 0: $(cat "$out")"
}

# 1. no local index yet → nothing to pass (negative)
build "$T/out1"
grep -q "EXCL=unset" "$T/called" || fail "no index should pass nothing: $(cat "$T/called")"
grep -q "exclude: <none> (from the local index)" "$T/out1" || fail "no-index line: $(cat "$T/out1")"

# 2. local index excludes 90-정답 → the engine gets it (positive)
KM_BODY_FTS_DB="$T/fts.db" python3 -I -B "$KI" exclude add 90-정답 --vault "$T/vault" >/dev/null 2>&1 || fail "km_index exclude add failed"
build "$T/out2"
grep -qxF "EXCL=$A_NFC,$A_NFD" "$T/called" || fail "excluded folder not passed in both forms: $(cat "$T/called")"
grep -qF "exclude: $A_NFC,$A_NFD (from the local index · 한글 이름은 NFC·NFD 두 꼴로 넘김)" "$T/out2" || fail "index line: $(cat "$T/out2")"
grep "^GRAPH=" "$T/called" | grep -qF "$A_NFC/" && fail "90-정답 left in the graph: $(cat "$T/called")"

# 3. caller's GRAPHRAG_EXCLUDE_DIRS wins over the index (boundary)
build "$T/out3" GRAPHRAG_EXCLUDE_DIRS=99-mine
grep -q "EXCL=99-mine" "$T/called" || fail "env should win: $(cat "$T/called")"

# 3b. a nested path (Projects/private) is not passed: the engine matches folder names, not paths,
#     so it would stay in the graph — the user gets one line saying so; the top-level name still goes (pair)
KM_BODY_FTS_DB="$T/fts.db" python3 -I -B "$KI" exclude add Projects/private --vault "$T/vault" >/dev/null 2>&1 || fail "km_index exclude add nested failed"
build "$T/out3b"
grep -qxF "EXCL=$A_NFC,$A_NFD" "$T/called" || fail "only the top-level name should be passed: $(cat "$T/called")"
grep -qF "exclude: $A_NFC,$A_NFD (from the local index" "$T/out3b" || fail "index line with nested: $(cat "$T/out3b")"
grep -q "exclude: Projects/private/ — 이 폴더는 그래프에서 빠지지 않습니다(맨 위 폴더만 뺄 수 있음)" "$T/out3b" || fail "nested notice missing: $(cat "$T/out3b")"
grep -q "exclude: 90-정답/ — " "$T/out3b" && fail "top-level name must not get the nested notice: $(cat "$T/out3b")"

# 3c. only a nested path left → nothing passed, the notice still shows (negative)
KM_BODY_FTS_DB="$T/fts.db" python3 -I -B "$KI" exclude remove 90-정답 --vault "$T/vault" >/dev/null 2>&1 || fail "km_index exclude remove failed"
build "$T/out3c"
grep -q "EXCL=unset" "$T/called" || fail "nested-only list should pass nothing: $(cat "$T/called")"
grep -q "exclude: <none> (from the local index)" "$T/out3c" || fail "nested-only index line: $(cat "$T/out3c")"
grep -q "exclude: Projects/private/ — " "$T/out3c" || fail "nested-only notice missing: $(cat "$T/out3c")"

# 4. index with no excluded folders (cleared) → nothing passed again (negative)
KM_BODY_FTS_DB="$T/fts.db" python3 -I -B "$KI" exclude clear --vault "$T/vault" >/dev/null 2>&1 || fail "km_index exclude clear failed"
build "$T/out4"
grep -q "EXCL=unset" "$T/called" || fail "cleared list should pass nothing: $(cat "$T/called")"

# 5. NFC name + NFD name (pair): 90-정답 on disk is NFC, 80-보관 on disk is NFD and is typed in its NFD form.
#    The local index keeps NFC; both forms of both names reach the engine, so both folders leave the graph;
#    a plain ASCII name goes once; the nested-path notice is unchanged.
for d in 90-정답 "$B_NFD" archive Projects/private; do
  KM_BODY_FTS_DB="$T/fts.db" python3 -I -B "$KI" exclude add "$d" --vault "$T/vault" >/dev/null 2>&1 || fail "km_index exclude add $d failed"
done
build "$T/out5"
grep -qxF "EXCL=$A_NFC,$A_NFD,$B_NFC,$B_NFD,archive" "$T/called" || fail "NFC+NFD forms not passed: $(cat "$T/called")"
grep -qxF "GRAPH=10-notes/a.md,Projects/private/p.md" "$T/called" || fail "graph should keep only 10-notes and the nested path: $(cat "$T/called")"
grep -qF "exclude: Projects/private/ — 이 폴더는 그래프에서 빠지지 않습니다(맨 위 폴더만 뺄 수 있음)" "$T/out5" || fail "nested notice changed: $(cat "$T/out5")"

# 5b. ASCII-only list → one form each, the plain line without the NFC·NFD note (negative)
KM_BODY_FTS_DB="$T/fts.db" python3 -I -B "$KI" exclude clear --vault "$T/vault" >/dev/null 2>&1 || fail "km_index exclude clear failed"
KM_BODY_FTS_DB="$T/fts.db" python3 -I -B "$KI" exclude add archive --vault "$T/vault" >/dev/null 2>&1 || fail "km_index exclude add archive failed"
build "$T/out5b"
grep -qxF "EXCL=archive" "$T/called" || fail "ASCII name should go once: $(cat "$T/called")"
grep -qxF "exclude: archive (from the local index)" "$T/out5b" || fail "ASCII index line: $(cat "$T/out5b")"

# 6. typed in another letter case: the engine compares names as they are, so the name on disk goes to it (pair: Archive2 stays)
mkdir -p "$T/vault/Archive" "$T/vault/Archive2"
printf '# o\nold\n' > "$T/vault/Archive/o.md"
printf '# n\nnext\n' > "$T/vault/Archive2/n.md"
build "$T/out6"
grep -qxF "EXCL=Archive" "$T/called" || fail "the name on disk should be passed: $(cat "$T/called")"
grep "^GRAPH=" "$T/called" | grep -qF "Archive/o.md" && fail "Archive left in the graph: $(cat "$T/called")"
grep "^GRAPH=" "$T/called" | grep -qF "Archive2/n.md" || fail "Archive2 must stay: $(cat "$T/called")"

# 6b. two folders whose names differ only in case (a file system that tells them apart) → both go
mkdir -p "$T/vault/ARCHIVE"
if [ "$(ls "$T/vault" | grep -ci '^archive$')" = 2 ]; then
  build "$T/out6b"
  grep -qxF "EXCL=ARCHIVE,Archive" "$T/called" || fail "both folders should be passed: $(cat "$T/called")"
else
  echo "skip: 6b (this file system does not tell letter case apart)"
fi

# 6c. a left-out folder that is not in the vault (it may come later) is passed, with one line that names the row, not the folder
printf '{"search":{"excludeDirs":["Archive","Archve"]}}\n' > "$T/vault/km-config.json"
build "$T/out6c"
grep -q "^EXCL=.*Archve" "$T/called" || fail "a folder that is not there yet is still passed: $(cat "$T/called")"
grep -q "^exclude: 볼트에 없는 뺄 폴더 1줄: km-config.json 파일의 1번째 줄(목록의 2번째)" "$T/out6c" || fail "the line about the missing folder: $(cat "$T/out6c")"

# 6d. serve hands the server the same list as build (a fake installer writes down what it got)
printf '#!/bin/sh\n{ echo "ARGS=$*"; echo "EXCL=${GRAPHRAG_EXCLUDE_DIRS:-unset}"; } > "%s"\n' "$T/called" > "$T/engine/install.sh"
WANT="$(grep "^EXCL=" "$T/called")"; rm -f "$T/called"
(cd "$T/project" && env -u GRAPHRAG_ROOT -u GRAPHRAG_EXCLUDE_DIRS KM_BODY_FTS_DB="$T/fts.db" \
  GRAPHRAG_ENGINE_ENV="$T/engine.env" bash "$TG" serve >"$T/out6d" 2>&1) || fail "serve rc != 0: $(cat "$T/out6d")"
grep -qxF "ARGS=--serve" "$T/called" && grep -qxF "$WANT" "$T/called" || fail "serve should pass the same list ($WANT): $(cat "$T/called")"

# 7. not known which folders to leave out → build · serve · search stop before the engine or the server is touched, and say why.
#    a fake curl writes down that somebody asked the server
mkdir -p "$T/bin"
printf '#!/bin/sh\necho asked >> "%s"\nprintf \047{"results":[{"entity":"key","source_note":"90-정답/key.md"}]}\047\n' "$T/asked" > "$T/bin/curl"
chmod +x "$T/bin/curl"
stops() {  # stops <name> <words of the reason> <verbs> [env assignments…]
  local name="$1" why="$2" verbs="$3" verb; shift 3
  for verb in $verbs; do
    rm -f "$T/called" "$T/asked"
    (cd "$T/project" && env -u GRAPHRAG_ROOT -u GRAPHRAG_EXCLUDE_DIRS PATH="$T/bin:$PATH" GRAPHRAG_ENGINE_ENV="$T/engine.env" "$@" bash "$TG" "$verb" alpha >"$T/out7" 2>&1) \
      && fail "$name: $verb should stop: $(cat "$T/out7")"
    [ -e "$T/called" ] && fail "$name: $verb: the engine ran without knowing what to leave out: $(cat "$T/called")"
    [ -e "$T/asked" ] && fail "$name: $verb: the server was asked: $(cat "$T/out7")"
    grep -q "여기서 멈춥니다" "$T/out7" || fail "$name: $verb: no line that it stops here: $(cat "$T/out7")"
    grep -qF "$why" "$T/out7" || fail "$name: $verb: the reason is missing ($why): $(cat "$T/out7")"
    grep -qE "90-정답|Secret-name" "$T/out7" && fail "$name: $verb: the words that were typed are shown: $(cat "$T/out7")"
  done
}
CFG="$T/vault/km-config.json"
#    a. the vault's km-config.json does not read (a link to a file that is gone) — with or without a local index: a folder left out after the index was built is not in it
rm -f "$CFG"; ln -s "$T/gone/km-config.json" "$CFG"
stops "broken link + index" "가리키는 파일이 없는 링크" "build serve search" KM_BODY_FTS_DB="$T/fts.db"
stops "broken link" "가리키는 파일이 없는 링크" "build serve search" KM_BODY_FTS_DB="$T/no-such.db"
#    b. a line that cannot be understood
rm -f "$CFG"; printf '{"search":{"excludeDirs":["Archive",\n"../Secret-name"]}}\n' > "$CFG"
stops "odd line" "km-config.json 파일의 2번째 줄" "build serve search" KM_BODY_FTS_DB="$T/fts.db"
#    c. the list is there but the vault is not known: vaultPath is empty, or names a folder that is gone (build already stops there: «vault path unknown»)
rm -f "$CFG"
for vault in "" "$T/moved-away"; do
  printf '{"storage":{"obsidian":{"vaultPath":"%s"}},"search":{"excludeDirs":["90-정답"]}}\n' "$vault" > "$T/project/km-config.json"
  stops "list without a vault [$vault]" "쓸 볼트를 모름" "serve search" KM_BODY_FTS_DB="$T/no-such.db" KM_BODY_FTS_CACHE_DIR="$T/empty-cache"
done
#    d. pair: no list anywhere and no vault -> the list is not what stops it. 2.0.6: the server is asked only when showOtherVaultIndex is on (its answer would be hidden anyway)
printf '{"storage":{"obsidian":{"vaultPath":""}}}\n' > "$T/project/km-config.json"
rm -f "$T/asked"
(cd "$T/project" && env -u GRAPHRAG_ROOT -u GRAPHRAG_EXCLUDE_DIRS PATH="$T/bin:$PATH" KM_BODY_FTS_DB="$T/no-such.db" KM_BODY_FTS_CACHE_DIR="$T/empty-cache" \
  GRAPHRAG_ENGINE_ENV="$T/engine.env" bash "$TG" search alpha >"$T/out7e" 2>&1) && fail "search with no known vault should stop: $(cat "$T/out7e")"
grep -q "어느 볼트인지 모름" "$T/out7e" || fail "search with no known vault should say why: $(cat "$T/out7e")"
[ ! -e "$T/asked" ] || fail "search with no known vault asked the server"
printf '{"storage":{"obsidian":{"vaultPath":""}},"search":{"showOtherVaultIndex":true}}\n' > "$T/project/km-config.json"
(cd "$T/project" && env -u GRAPHRAG_ROOT -u GRAPHRAG_EXCLUDE_DIRS PATH="$T/bin:$PATH" KM_BODY_FTS_DB="$T/no-such.db" KM_BODY_FTS_CACHE_DIR="$T/empty-cache" \
  GRAPHRAG_ENGINE_ENV="$T/engine.env" bash "$TG" search alpha >"$T/out7d" 2>&1) || fail "search without a list should work: $(cat "$T/out7d")"
[ -e "$T/asked" ] || fail "search without a list should ask the server: $(cat "$T/out7d")"
printf '{"storage":{"obsidian":{"vaultPath":"%s"}}}\n' "$T/vault" > "$T/project/km-config.json"
rm -f "$CFG"; ln -s "$T/gone/km-config.json" "$CFG"
#    e. a list given by hand still wins (boundary)
(cd "$T/project" && env -u GRAPHRAG_ROOT KM_BODY_FTS_DB="$T/no-such.db" GRAPHRAG_EXCLUDE_DIRS=99-mine \
  GRAPHRAG_ENGINE_ENV="$T/engine.env" bash "$TG" build >"$T/out7c" 2>&1) || fail "a hand-given list should build: $(cat "$T/out7c")"
grep -qxF "EXCL=99-mine" "$T/called" || fail "hand-given list: $(cat "$T/called")"

echo "PASS"
