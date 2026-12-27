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
printf '# a\nalpha\n' > "$T/vault/a.md"   # build does not start on a vault without notes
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
grep -q "ARGS=$T/engine/scripts/cli.py --db $T/index/.km-building/vault_graph.db --vault $T/vault build" "$T/called" || fail "args: $(cat "$T/called")"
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

# 4. env wins over the config key · what the user adds to build reaches the engine
(cd "$T/project" && env -u GRAPHRAG_ROOT GRAPHRAG_EMBED_MODEL=my/embed \
  GRAPHRAG_ENGINE_ENV="$T/engine.env" bash "$TG" build --skip-embeddings --apply >"$T/out4" 2>&1) || fail "build rc != 0"
grep -q "vault build --skip-embeddings --apply$" "$T/called" || fail "options not passed: $(cat "$T/called")"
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
printf '#!/bin/sh\ncase "$1" in -l) cat "%s" 2>/dev/null ;; *) echo "$*" >> "%s.wrote" ;; esac\n' "$T/cron" "$T/cron" > "$T/bin/crontab"
chmod +x "$T/bin/crontab"
PLIST="$HOME7/Library/LaunchAgents/com.km.tofugraph-monitor.plist"; mkdir -p "$(dirname "$PLIST")"
registered() { [ -e "$PLIST" ] || [ -n "${TOLD:-}" ]; }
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
# 7c. heal and the hourly check never restart a service that is another server: it runs, and listens only on a port that was not asked.
#     Everything that touches a service is a fake: launchctl · systemctl · lsof · ss · ps. Both kinds of computer are played on this one (OSTYPE).
mkdir -p "$T/svc"
printf '#!/bin/sh\ncase "$1" in list) printf "PID\\tStatus\\tLabel\\n%%s\\t0\\tcom.other.graphrag-server\\n" "$PID8" ;; kickstart) echo x >> "$KICKS" ;; esac\n' > "$T/svc/launchctl"
printf '#!/bin/sh\ncase "$*" in *list-units*) echo "graphrag-server.service loaded" ;; *MainPID*) echo "MainPID=$(echo "$PID8" | tr - 0)" ;; *restart*) echo x >> "$KICKS" ;; esac\n' > "$T/svc/systemctl"
printf '#!/bin/sh\nprintf "1 0\\n77 1\\n78 77\\n79 78\\n90 1\\n"\n' > "$T/svc/ps"
printf '#!/bin/sh\ncase ",$4," in *,79,*) for p in $PORTS8; do printf "p79\\nf3\\nn127.0.0.1:%%s\\n" "$p"; done ;; esac\n' > "$T/svc/lsof"
printf '#!/bin/sh\nexit 0\n' > "$T/svc/sleep"
cp "$T/bin/curl" "$T/bin/crontab" "$T/svc/"
chmod +x "$T/svc/"*
heal8() {  # heal8 <verb> <OSTYPE> <pid or -> <ports it listens on> [GRAPHRAG_ROOT] [label] → the screen · $KICKS = one line per restart
  for f in launchctl systemctl lsof ps; do [ "$(PATH="$T/svc:$PATH" command -v $f)" = "$T/svc/$f" ] || fail "$f is not the fake one"; done
  : > "$T/kicks"
  (cd "$T/project" && env GRAPHRAG_API_URL=http://127.0.0.1:8401 GRAPHRAG_ROOT="${5:-}" GRAPHRAG_SERVICE_LABEL="${6:-}" HOME="$HOME7" CASE=http500 OSTYPE="$2" PID8="$3" PORTS8="$4" KICKS="$T/kicks" \
    PATH="$T/svc:$PATH" GRAPHRAG_ENGINE_ENV="$T/engine.env" bash "$COPY" "$1" 2>&1)
}
kicks() { wc -l < "$T/kicks" | tr -d ' '; }
for os in darwin25 linux-gnu; do
  for given in "" com.other.graphrag-server; do
    [ "$os$given" != linux-gnucom.other.graphrag-server ] || given=graphrag-server.service
    OUT=$(heal8 heal $os 77 "8400 9000" "" "$given") && fail "$os: heal should fail when the service is another server: $OUT"
    [ "$(kicks)" = 0 ] || fail "$os: heal restarted another server: $OUT"
    echo "$OUT" | grep -q "graphrag-server.* is running on port 8400,9000 and http://127.0.0.1:8401 is another server. Start that one: tofugraph.sh serve" || fail "$os: heal does not say why: $OUT"
    if echo "$OUT" | grep -q "manually"; then fail "$os: heal says two things: $OUT"; fi
    OUT=$(heal8 heal $os - "" "" "$given") || true; [ "$(kicks)" = 1 ] || fail "$os: a dead service was not started again: $OUT"
    OUT=$(heal8 heal $os 77 "9000 8401" "" "$given") || true; [ "$(kicks)" = 1 ] || fail "$os: a stuck server on the asked port was not restarted: $OUT"
    if echo "$OUT" | grep -q "cannot tell"; then fail "$os: says it cannot tell when it can: $OUT"; fi
    OUT=$(heal8 heal $os 77 "" "" "$given") || true; [ "$(kicks)" = 1 ] || fail "$os: not restarted when the port is not known: $OUT"
    echo "$OUT" | grep -q "restarting service .*graphrag-server.* (cannot tell which port it listens on)" || fail "$os: does not name what it restarts: $OUT"
  done
  ROOT8="$T/root8-$os"; mkdir -p "$ROOT8"
  for i in 1 2 3; do heal8 monitor $os 77 8400 "$ROOT8" >/dev/null || true; [ "$(kicks)" = 0 ] || fail "$os: the hourly check restarted another server"; done
  LOG8="$ROOT8/logs/auto-heal.log"
  [ "$(grep -c . "$LOG8")" = 1 ] && grep -q "is another server" "$LOG8" || fail "$os: the hourly check should write one line, not one every hour: $(cat "$LOG8")"
  heal8 monitor $os - "" "$ROOT8" >/dev/null || true
  [ "$(kicks)" = 1 ] || fail "$os: the hourly check does not restart its own dead service: $(cat "$LOG8")"
done
rm "$T/svc/lsof"      # Linux without lsof: ss
printf '#!/bin/sh\necho "State Recv-Q Send-Q Local Peer Process"\nfor p in $PORTS8; do echo "LISTEN 0 128 127.0.0.1:$p 0.0.0.0:* users:((\\"python\\",pid=79,fd=3))"; done\necho "LISTEN 0 128 127.0.0.1:8401 0.0.0.0:* users:((\\"other\\",pid=790,fd=3))"\n' > "$T/svc/ss"
chmod +x "$T/svc/ss"
mkdir -p "$T/bare"
for f in bash sh env awk sed sort grep tr tail cat date id head seq python3 dirname basename mkdir wc rm stat; do ln -sf "$(command -v $f)" "$T/bare/$f"; done
ss8() { : > "$T/kicks"; (cd "$T/project" && env -i GRAPHRAG_API_URL=http://127.0.0.1:8401 HOME="$HOME7" CASE=http500 OSTYPE=linux-gnu PID8=77 PORTS8="$1" KICKS="$T/kicks" PATH="$T/svc:$T/bare" GRAPHRAG_ENGINE_ENV="$T/engine.env" bash "$COPY" heal 2>&1); }
OUT=$(ss8 8400) || true; [ "$(kicks)" = 0 ] && echo "$OUT" | grep -q "on port 8400 and" || fail "ss: heal restarted another server: $OUT"
OUT=$(ss8 8401) || true; [ "$(kicks)" = 1 ] || fail "ss: a stuck server was not restarted: $OUT"
rm "$T/bin/sleep"
OUT=$(run7 doctor good)
echo "$OUT" | grep -q "For auto-heal: tofugraph.sh install-daemon" || fail "the .team-os layout lost its hint: $OUT"
TOLD=$(auto7 install-daemon "$ROOT7" | grep "넣을 줄: "); registered || fail "install-daemon does not work in the .team-os layout any more"
TOLD=""; auto7 uninstall-daemon >/dev/null; registered && fail "uninstall-daemon should work with the public installer too"

# 7c. the crontab is never written: we show the line to add, our own old lines to delete, and lines that only look like ours
cron7() { (OSTYPE=linux-gnu; export OSTYPE; auto7 "$@"); }
cat > "$T/cron" <<'EOF'
5 4 * * * /home/me/backup.sh
30 3 * * 0 /bin/bash /home/me/tofugraph.sh build
# 0 * * * * /bin/bash /home/me/tofugraph.sh monitor
EOF
cp "$T/cron" "$T/cron.mine"
OUT=$(cron7 install-daemon "$ROOT7") && fail "install-daemon says it is on although nothing was added: $OUT"
LINE=$(echo "$OUT" | sed -n 's/^  넣을 줄: //p')
[ -n "$LINE" ] && ! echo "$OUT" | grep -q "지울 줄\|비슷한 줄\|installed" || fail "install-daemon, clean crontab: $OUT"
[ "$(sh -c "$(echo "$LINE" | sed "s/^0 \* \* \* \* //; s#/bin/bash '[^']*'#printf '%s|'#")")" = "monitor|" ] || fail "the mark reaches the command: $LINE"
echo "$LINE" >> "$T/cron"      # the user adds it
OUT=$(cron7 install-daemon "$ROOT7") && echo "$OUT" | grep -q "^installed: hourly monitor" || fail "install-daemon does not see its line: $OUT"
echo "$OUT" | grep -q "줄: " && fail "install-daemon asks for more although it is right: $OUT"
MINE="0 * * * * GRAPHRAG_ROOT='/home/me/vault' GRAPHRAG_API_URL='http://127.0.0.1:8400' /bin/bash '$(cd "$(dirname "$COPY")" && pwd)/$(basename "$COPY")' monitor"
OLD7="0 * * * * GRAPHRAG_ROOT='/home/me/other' GRAPHRAG_API_URL='http://127.0.0.1:8400' /bin/bash '/old/tofugraph.sh' monitor # km:tofugraph-monitor"
cp "$T/cron" "$T/cron.right"; printf '%s\n' "$MINE" >> "$T/cron"      # a line typed by hand does not stop ours from counting as on
OUT=$(cron7 install-daemon "$ROOT7") && echo "$OUT" | grep "비슷한 줄" | grep -qF "$MINE" && echo "$OUT" | grep -q "^installed: hourly monitor" || fail "install-daemon, ours and one typed by hand: $OUT"
mv "$T/cron.right" "$T/cron"
printf '%s\n%s\n' "$MINE" "$OLD7" >> "$T/cron"; cp "$T/cron" "$T/cron.mine"
OUT=$(cron7 install-daemon "$ROOT7") && fail "install-daemon is content with an old line of ours: $OUT"
echo "$OUT" | grep -qF "지울 줄: $OLD7" && echo "$OUT" | grep "비슷한 줄" | grep -qF "$MINE" && ! echo "$OUT" | grep -q "넣을 줄" || fail "install-daemon said: $OUT"
OUT=$(cron7 uninstall-daemon) && fail "uninstall-daemon says it is off although the lines are there: $OUT"
[ "$(echo "$OUT" | grep -c "지울 줄: ")" = 2 ] && echo "$OUT" | grep "비슷한 줄" | grep -qF "$MINE" || fail "uninstall-daemon said: $OUT"
OUT=$(cron7 install-daemon "$ROOT7/100%") && fail "install-daemon says it is on with a path cron cannot read: $OUT"
echo "$OUT" | grep -q "적을 수 없습니다" && ! echo "$OUT" | grep -q "넣을 줄" || fail "a path cron cannot read was shown: $OUT"
cmp -s "$T/cron" "$T/cron.mine" && [ ! -e "$T/cron.wrote" ] || fail "KM wrote the crontab: $(cat "$T/cron" "$T/cron.wrote" 2>/dev/null)"
cp "$T/bin/crontab" "$T/bin/crontab.good"
printf '#!/bin/sh\ncase "$1" in -l) echo "crontab: permission denied" >&2; exit 1 ;; *) echo wrote >> "%s.wrote" ;; esac\n' "$T/cron" > "$T/bin/crontab"
OUT=$(cron7 uninstall-daemon) && fail "uninstall-daemon is content with a crontab it could not read: $OUT"
echo "$OUT" | grep -q "읽지 못했습니다" && [ ! -e "$T/cron.wrote" ] || fail "a crontab that cannot be read: $OUT"
mv "$T/bin/crontab.good" "$T/bin/crontab"; rm -f "$T/cron" "$T/cron.mine"
OUT=$(cron7 uninstall-daemon) && echo "$OUT" | grep -q "이 점검이 없습니다" || fail "uninstall-daemon, nothing there: $OUT"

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
