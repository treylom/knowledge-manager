#!/usr/bin/env bash
# 2.0.2: tofugraph.sh finds the engine the public installer set up (engine.env pointer) and passes
# the index/vault paths and the km-config model keys to it. A fake engine python records what it got.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
TG="$ROOT/scripts/graphrag-ops/tofugraph.sh"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
fail() { echo "FAIL: $*"; exit 1; }

mkdir -p "$T/engine/scripts" "$T/vault" "$T/project" "$T/index"
touch "$T/engine/scripts/cli.py"
cat > "$T/engine/python" <<EOF
#!/bin/sh
{ echo "ARGS=\$*"; echo "EMBED=\${GRAPHRAG_EMBED_MODEL:-unset}"; echo "RERANK=\${GRAPHRAG_RERANKER_MODEL:-unset}"; echo "PWD=\$(pwd)"; } > "$T/called"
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

# 1. no model keys → engine defaults, db/vault from pointer + km-config
printf '{"storage":{"obsidian":{"vaultPath":"%s"}}}\n' "$T/vault" > "$T/project/km-config.json"
(cd "$T/project" && env -u GRAPHRAG_ROOT -u GRAPHRAG_EMBED_MODEL -u GRAPHRAG_RERANKER_MODEL \
  GRAPHRAG_ENGINE_ENV="$T/engine.env" bash "$TG" build >"$T/out1" 2>&1) || fail "build rc != 0: $(cat "$T/out1")"
grep -q "ARGS=$T/engine/scripts/cli.py --db $T/index/vault_graph.db --vault $T/vault build" "$T/called" || fail "args: $(cat "$T/called")"
grep -q "EMBED=unset" "$T/called" || fail "embed should stay unset: $(cat "$T/called")"
grep -q "RERANK=unset" "$T/called" || fail "reranker should stay unset: $(cat "$T/called")"

# 2. no vault path anywhere → refuses, engine not called
rm -f "$T/called"; echo '{}' > "$T/project/km-config.json"
(cd "$T/project" && env -u GRAPHRAG_ROOT -u GRAPHRAG_VAULT_PATH GRAPHRAG_ENGINE_ENV="$T/engine.env" bash "$TG" build >"$T/out2" 2>&1) \
  && fail "build without vault should fail"
[ ! -e "$T/called" ] || fail "engine called without vault"
grep -q "vault path unknown" "$T/out2" || fail "no vault message: $(cat "$T/out2")"

# 3. km-config model keys reach the engine
printf '{"storage":{"obsidian":{"vaultPath":"%s"}},"graphrag":{"embedModel":"BAAI/bge-m3","rerankerModel":"nlpai-lab/KURE-Reranker-nano"}}\n' \
  "$T/vault" > "$T/project/km-config.json"
(cd "$T/project" && env -u GRAPHRAG_ROOT -u GRAPHRAG_EMBED_MODEL -u GRAPHRAG_RERANKER_MODEL \
  GRAPHRAG_ENGINE_ENV="$T/engine.env" bash "$TG" build >"$T/out3" 2>&1) || fail "build rc != 0: $(cat "$T/out3")"
grep -q "EMBED=BAAI/bge-m3" "$T/called" || fail "embed key not passed: $(cat "$T/called")"
grep -q "RERANK=nlpai-lab/KURE-Reranker-nano" "$T/called" || fail "reranker key not passed: $(cat "$T/called")"

# 4. env wins over the config key
(cd "$T/project" && env -u GRAPHRAG_ROOT GRAPHRAG_EMBED_MODEL=my/embed \
  GRAPHRAG_ENGINE_ENV="$T/engine.env" bash "$TG" build >"$T/out4" 2>&1) || fail "build rc != 0"
grep -q "EMBED=my/embed" "$T/called" || fail "env should win: $(cat "$T/called")"

# 5. search goes to the pointer's port when GRAPHRAG_API_URL is unset (curl shim records the URL)
mkdir -p "$T/bin"
cat > "$T/bin/curl" <<EOF
#!/bin/sh
for a in "\$@"; do case "\$a" in http*) echo "\$a" > "$T/url";; esac; done
echo "{}"
EOF
chmod +x "$T/bin/curl"
(cd "$T/project" && env -u GRAPHRAG_API_URL PATH="$T/bin:$PATH" GRAPHRAG_ENGINE_ENV="$T/engine.env" bash "$TG" search "q" >/dev/null 2>&1)
grep -q '^http://127.0.0.1:8498/api/search' "$T/url" || fail "API port not from engine.env: $(cat "$T/url" 2>/dev/null)"

# 6. doctor: index found through engine.env · deep-search step rerank on/off from the server's snapshot_id
touch "$T/index/vault_graph.db"
doctor_with() {  # doctor_with <snapshot json value>
  cat > "$T/bin/curl" <<EOF
#!/bin/sh
for a in "\$@"; do case "\$a" in
  *api/search*q=test*) echo '{"results":[],"snapshot_id":$1}'; exit 0;;
  *api/search*) echo '{"results":[]}'; exit 0;;
  *health*) echo '{"status":"ok"}'; exit 0;;
  *ready*) echo '{"ready":true}'; exit 0;;
esac; done
echo '{}'
EOF
  chmod +x "$T/bin/curl"
  (cd "$T/project" && env -u GRAPHRAG_ROOT -u GRAPHRAG_API_URL PATH="$T/bin:$PATH" GRAPHRAG_ENGINE_ENV="$T/engine.env" \
    bash "$TG" doctor 2>&1)
}
OUT=$(doctor_with null)
echo "$OUT" | grep -q "4. index freshness" || fail "doctor did not find the engine.env index: $OUT"
echo "$OUT" | grep -q "6b. deep-search step rerank: off" || fail "doctor 6b off: $OUT"
OUT=$(doctor_with '"snap-1"')
echo "$OUT" | grep -q "6b. deep-search step rerank: on" || fail "doctor 6b on: $OUT"

# 7. the answer of the test search (a note's name and text) stays in no file and on no screen — doctor and monitor.
#    A copy of the script looks for the old version's file inside $T, so this test never touches the real /tmp.
#    launchctl · systemctl are fakes that do nothing: no real service is listed or restarted from here.
OLD="$T/old_probe.json"; COPY="$T/copy/graphrag-ops/tofugraph.sh"; ROOT7="$T/root7"; LOGS7="$ROOT7/logs"; HOME7="$T/home7"; KEEP="$T/keep.json"
mkdir -p "$T/copy/graphrag-ops" "$ROOT7" "$HOME7" "$T/tmp7"
[ "$(grep -c '/tmp/tofugraph_probe.json' "$TG")" = 1 ] || fail "the old file's name should stand in the script once"
sed "s#/tmp/tofugraph_probe.json#$OLD#" "$TG" > "$COPY"
for s in launchctl systemctl; do printf '#!/bin/sh\nexit 1\n' > "$T/bin/$s"; chmod +x "$T/bin/$s"; done
cat > "$T/bin/curl" <<'EOF'
#!/bin/sh
# understands -o FILE and -w FORMAT as curl does; CASE says how the test search ends
url=""; out=""; fmt=""; prev=""
for a in "$@"; do
  case "$prev" in -o) out="$a" ;; -w) fmt="$a" ;; esac
  case "$a" in http*) url="$a" ;; esac; prev="$a"
done
body='{}'; code=200
case "$url" in
  *api/search*q=test*)
    body='{"results":[{"entity":"ZQ-NOTE","source_note":"private/ZQ-NOTE.md","description":"ZQ-TEXT"}]}'
    case "$CASE" in
      noresults) body='{"detail":"ZQ-TEXT"}' ;;
      http500) code=500 ;;
      killed) printf '%s\nZQ-TEXT' "$body"; kill -TERM $$ ;;
    esac ;;
  *ready*) body='{"ready":true}' ;;
esac
if [ -n "$out" ]; then printf '%s' "$body" > "$out"; else printf '%s' "$body"; fi
[ -z "$fmt" ] || printf "$(printf '%s' "$fmt" | sed "s/%{http_code}/$code/")"
EOF
run7() {  # run7 <verb> <case> → the screen
  (cd "$T/project" && env -u GRAPHRAG_API_URL GRAPHRAG_ROOT="$ROOT7" HOME="$HOME7" TMPDIR="$T/tmp7" CASE="$2" PATH="$T/bin:$PATH" \
    GRAPHRAG_ENGINE_ENV="$T/engine.env" bash "$COPY" "$1" 2>&1)
}
nothing_left() {  # nothing_left <screen> <which>
  printf '%s' "$1" | grep -q 'ZQ-' && fail "$2: a piece of the answer on the screen: $1"
  LEFT="$(grep -rl 'ZQ-' "$HOME7" "$T/tmp7" "$ROOT7" "$T/project" "$T/index" "$T/copy" "$OLD" 2>/dev/null)"
  [ -z "$LEFT" ] || fail "$2: a piece of the answer was left in $LEFT"
}
rm -f "$OLD"
OUT=$(run7 doctor good); nothing_left "$OUT" doctor
echo "$OUT" | grep -q "\[OK\]   3. search probe answered" || fail "doctor probe: $OUT"
echo "$OUT" | grep -q "removed" && fail "doctor talks about an old file that is not there: $OUT"
for c in noresults:200 http500:500 killed:ERR; do
  OUT=$(run7 doctor "${c%%:*}"); nothing_left "$OUT" "doctor ${c%%:*}"
  echo "$OUT" | grep -q "\[FAIL\] 3. search probe http=${c##*:} " || fail "doctor ${c%%:*}: $OUT"
done
LOG7="$LOGS7/auto-heal.log"; WEDGE7="$LOGS7/wedge-consecutive-count.state"
OUT=$(run7 monitor good); nothing_left "$OUT" monitor
[ "$(cat "$WEDGE7" 2>/dev/null)" = 0 ] || fail "monitor: a good answer counted as stuck: $(cat "$LOG7" 2>/dev/null)"
for c in noresults:probe_no_results_key http500:probe_http=500 killed:probe_http=ERR; do
  OUT=$(run7 monitor "${c%%:*}"); nothing_left "$OUT" "monitor ${c%%:*}"
  tail -1 "$LOG7" | grep -q "wedge=${c##*:} (1st)" || fail "monitor ${c%%:*}: $(cat "$LOG7")"
  echo 0 > "$WEDGE7"   # one stuck answer per case: two in a row would restart the server
done

# 7b. auto management needs the .team-os layout: with the public installer it is refused and nothing is registered,
#     doctor does not recommend it, and one that is already on can still be turned off
auto7() {  # auto7 <verb> [GRAPHRAG_ROOT] → the screen
  (cd "$T/project" && env -u GRAPHRAG_API_URL GRAPHRAG_ROOT="${2:-}" HOME="$HOME7" CASE="${CASE7:-good}" PATH="$T/bin:$PATH" \
    GRAPHRAG_ENGINE_ENV="$T/engine.env" bash "$COPY" "$1" 2>&1)
}
printf '#!/bin/sh\ncase "$1" in -l) cat "%s" 2>/dev/null ;; *) cat > "%s.new"; mv "%s.new" "%s" ;; esac\n' "$T/cron" "$T/cron" "$T/cron" "$T/cron" > "$T/bin/crontab"
chmod +x "$T/bin/crontab"
PLIST="$HOME7/Library/LaunchAgents/com.km.tofugraph-monitor.plist"; mkdir -p "$(dirname "$PLIST")"
registered() { [ -e "$PLIST" ] || grep -q tofugraph "$T/cron" 2>/dev/null; }
OUT=$(auto7 install-daemon) && fail "install-daemon should fail without a .team-os folder: $OUT"
[ "$OUT" = "이 설치 방식에서는 자동으로 되살리는 기능을 아직 쓸 수 없습니다. 꺼졌으면 tofugraph.sh serve" ] || fail "install-daemon said: $OUT"
registered && fail "install-daemon registered a check that does nothing"
OUT=$(auto7 doctor)
echo "$OUT" | grep -q "install-daemon" && fail "doctor recommends install-daemon where it does nothing: $OUT"
echo "$OUT" | grep -q "7. no service registered — manual mode. If the server is off: tofugraph.sh serve" || fail "doctor does not say serve: $OUT"
OUT=$(CASE7=http500 auto7 doctor)
echo "$OUT" | grep -q "start the server again: tofugraph.sh serve" || fail "doctor, search stuck: $OUT"
echo "$OUT" | grep -q "tofugraph.sh heal" && fail "doctor recommends heal where it can restart nothing: $OUT"
printf '#!/bin/sh\nexit 0\n' > "$T/bin/sleep"; chmod +x "$T/bin/sleep"      # heal waits 60 s between its two looks
OUT=$(CASE7=http500 auto7 heal) && fail "heal should fail with nothing to restart: $OUT"
echo "$OUT" | grep -q "Start it: tofugraph.sh serve" || fail "heal does not say serve: $OUT"
echo "$OUT" | grep -q "install-daemon" && fail "heal recommends what does not work here: $OUT"
echo "$OUT" | grep -q "manually" && fail "heal does not say how: $OUT"
rm "$T/bin/sleep"
OUT=$(run7 doctor good)
echo "$OUT" | grep -q "For auto-heal: tofugraph.sh install-daemon" || fail "the .team-os layout lost its hint: $OUT"
auto7 install-daemon "$ROOT7" >/dev/null; registered || fail "install-daemon does not work in the .team-os layout any more"
auto7 uninstall-daemon >/dev/null; registered && fail "uninstall-daemon should work with the public installer too"

# 8. the file an older version left: a plain file is removed and said · a link and a folder of that name are left alone
echo '{"results":[{"entity":"ZQ-NOTE"}]}' > "$OLD"
OUT=$(run7 doctor good)
[ ! -e "$OLD" ] || fail "doctor left the old file"
echo "$OUT" | grep -q "removed $OLD" || fail "doctor did not say so: $OUT"
echo "$OUT" | grep -q "install-daemon" || fail "doctor did not say how to renew auto management: $OUT"
echo '{"results":[]}' > "$OLD"; run7 monitor good >/dev/null
[ ! -e "$OLD" ] || fail "monitor left the old file"
tail -1 "$LOG7" | grep -q "removed $OLD" || fail "monitor did not log it: $(cat "$LOG7")"
echo keep > "$KEEP"; ln -s "$KEEP" "$OLD"
OUT=$(run7 doctor good)
[ -L "$OLD" ] && [ "$(cat "$KEEP")" = keep ] || fail "a link of that name was touched"
echo "$OUT" | grep -q "removed" && fail "doctor says it removed a link: $OUT"
rm "$OLD"; mkdir "$OLD"; echo keep > "$OLD/f"; run7 doctor good >/dev/null
[ -f "$OLD/f" ] || fail "a folder of that name was touched"
echo PASS
