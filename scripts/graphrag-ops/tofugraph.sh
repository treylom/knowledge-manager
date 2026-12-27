#!/bin/bash
# tofugraph — GraphRAG ops adapter for Knowledge Manager (optional adapter).
# Verbs: build | record | search | status | doctor | heal | monitor | install-daemon | uninstall-daemon | guard-set
#
# Best-effort by design: it FIXES what it safely can (stuck/wedged server restart),
# DETECTS-and-REPORTS what needs a human (low disk, semantic-label loss), and stays
# OUT of what it cannot see (OS updates, hardware pressure, corrupted vault content —
# human territory). A stale index gets a build *recommendation*, never an auto-trigger.
# See km-graphrag-ops.md for the full table.
#
# Config resolution: env > auto-detect > default. No paths are hardcoded.
#   GRAPHRAG_ROOT           graphrag home (default: nearest .team-os/graphrag walking up from cwd)
#   GRAPHRAG_API_URL        server base URL (default: http://127.0.0.1:8400)
#   GRAPHRAG_SERVICE_LABEL  launchd label / systemd user unit (default: auto-detect)
#   GRAPHRAG_ENGINE_ENV     engine pointer written by ThisCode install-graphrag.sh --apply
#                           (default: ~/.cache/thiscode/graphrag/engine.env)
#   KM_CONFIG               km-config.json (default: ./km-config.json) — read for
#                           storage.obsidian.vaultPath · graphrag.embedModel · graphrag.rerankerModel
#   GRAPHRAG_EMBED_MODEL / GRAPHRAG_RERANKER_MODEL  override the config keys above; all unset = engine defaults
set -uo pipefail

ENGINE_ENV="${GRAPHRAG_ENGINE_ENV:-$HOME/.cache/thiscode/graphrag/engine.env}"
KM_CONFIG="${KM_CONFIG:-./km-config.json}"
KM_FTS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/km_fts5_ws.py"
E_SCRIPTS="" E_PY="" E_INSTALLER="" E_DB="" E_INDEX="" E_PORT=""

read_engine_env() {
  # KEY=VALUE lines only — read, never sourced or executed.
  [ -f "$ENGINE_ENV" ] || return 1
  local k v
  while IFS='=' read -r k v; do
    case "$k" in
      GRAPHRAG_ENGINE_SCRIPTS) E_SCRIPTS="$v" ;;
      GRAPHRAG_ENGINE_PYTHON)  E_PY="$v" ;;
      GRAPHRAG_INSTALLER)      E_INSTALLER="$v" ;;
      GRAPHRAG_DB_PATH)        E_DB="$v" ;;
      GRAPHRAG_INDEX_DIR)      E_INDEX="$v" ;;
      GRAPHRAG_PORT)           E_PORT="$v" ;;
    esac
  done < "$ENGINE_ENV"
  [ -n "$E_SCRIPTS" ] && [ -f "$E_SCRIPTS/cli.py" ] && [ -x "$E_PY" ]
}
read_engine_env >/dev/null 2>&1 || true

API="${GRAPHRAG_API_URL:-http://127.0.0.1:${E_PORT:-8400}}"

km_cfg() {
  # km_cfg <dotted.key> → string value from $KM_CONFIG, or nothing.
  # A name that is empty for a moment, while another window replaces the file, is waited for (km_where.raw).
  # So nothing here looks first whether the file is there.
  [ -n "$KM_CONFIG" ] || return 0
  python3 -I -c '
import json, sys
sys.path.insert(0, sys.argv[3])
try:
    from km_where import both, raw  # a key written twice: read it the way the other scripts do
    d = json.loads(raw(sys.argv[1]).decode("utf-8-sig"), object_pairs_hook=both)
except Exception:
    sys.exit(0)
for k in sys.argv[2].split("."):
    d = d.get(k) if isinstance(d, dict) else None
print(d if isinstance(d, str) else "")' "$KM_CONFIG" "$1" "$(dirname "$KM_FTS")"
}

model_env() {
  # 2.0.2: the user picks the embedding / reranker models in km-config.json
  # (graphrag.embedModel · graphrag.rerankerModel). Env wins; nothing set = engine defaults.
  local e r
  e=$(km_cfg graphrag.embedModel); r=$(km_cfg graphrag.rerankerModel)
  if [ -n "$e" ] && [ -z "${GRAPHRAG_EMBED_MODEL:-}" ]; then export GRAPHRAG_EMBED_MODEL="$e"; fi
  if [ -n "$r" ] && [ -z "${GRAPHRAG_RERANKER_MODEL:-}" ]; then export GRAPHRAG_RERANKER_MODEL="$r"; fi
  echo "models: embed=${GRAPHRAG_EMBED_MODEL:-<engine default>} reranker=${GRAPHRAG_RERANKER_MODEL:-<engine default>}"
}

search_probe() {
  # One real search ("test"). Prints the HTTP code; a 200 that is not a search answer prints "200 no-results".
  # The answer holds a note's name and text: it goes through this pipe and is never written to a file.
  { curl -s -m 25 -w '\n%{http_code}' "$API/api/search?q=test&mode=hybrid&top_k=1" 2>/dev/null || echo ERR; } \
    | python3 -I -c '
import json, re, sys
body, _, code = sys.stdin.buffer.read().rstrip(b"\n").rpartition(b"\n")
code = code.decode("ascii", "replace")
if not re.fullmatch("[0-9]{3}(ERR)?|ERR", code):  # curl was killed before it wrote the code: this is a piece of the answer
    code = "ERR"
if code == "200":
    try:
        d = json.loads(body)
    except ValueError:
        d = None
    if not (isinstance(d, dict) and "results" in d):
        code = "200 no-results"
print(code)'
}

drop_old_probe() {
  # Before 2.0.3 the answer of that search stayed in this file, readable by every user of the computer. Removes that one
  # file and says so — only a plain file that belongs to this user, never a link.
  local f=/tmp/tofugraph_probe.json
  [ -f "$f" ] && [ ! -L "$f" ] && [ -O "$f" ] || return 0
  rm -f "$f" 2>/dev/null && echo "removed $f (an older version left one search result in it)"
}

exclude_why() {
  # 2.0.3: why it is not known which folders are left out (/km:index exclude); prints nothing when it is known. Not known =
  # the list cannot be read, holds a line that cannot be understood, or the vault is not set (or is not there) while
  # $KM_CONFIG or some vault on this computer leaves folders out.
  local why
  why="$(KM_CONFIG="$KM_CONFIG" python3 -I -B "$KM_FTS" drop-excluded --check --vault "$1")" || echo "${why:-뺀 폴더를 확인하지 못했습니다($KM_FTS)}"
}

exclude_absent() {
  # A left-out folder that is not in the vault is allowed (it may come later), but its name may be a typing mistake.
  [ -z "$1" ] || python3 -I -B "$(dirname "$KM_FTS")/km_index.py" exclude list --vault "$1" 2>/dev/null | sed -n 's/^- \(볼트에 없는 뺄 폴더 .*\)/\1/p'
}

exclude_known() {
  # Before building, starting or asking the server. Says why and returns 1 — the caller stops; nothing that means
  # "unknown" goes to the engine.
  local why; why="$(exclude_why "$1")"
  [ -n "$why" ] || return 0
  echo "exclude: $why"
  echo "exclude: 뺀 폴더의 노트가 검색 서버에 들어가거나 검색 결과로 나오지 않게 여기서 멈춥니다. 고친 뒤 다시 하세요(이번 한 번만 볼트를 정하려면 앞에 GRAPHRAG_VAULT_PATH=<볼트 폴더> 를 붙임)"
  return 1
}

exclude_env() {
  # 2.0.3: folders left out of the local body index (/km:index exclude add · vault km-config.json search.excludeDirs ∪ db_meta.exclude_dirs) are
  # left out of the graph too. A non-empty GRAPHRAG_EXCLUDE_DIRS from the caller wins; a folder name with a comma cannot
  # be passed (the engine splits the list on commas) and is named below as staying in the graph.
  # The engine matches one folder NAME at any depth (vault_filter.is_excluded_path), never a path:
  # a top-level name like 90-정답 also leaves out Other/90-정답, and a nested path like Projects/private
  # matches nothing. Nested paths are not passed; each gets one line saying it stays in the graph.
  # Engines up to 1.6.0 also compare names byte for byte, while the local index ignores letter case and NFC/NFD.
  # So the names passed are the ones the top-level folders have on disk (every folder that matches; the name as
  # it was typed when there is no such folder yet), each in both NFC and NFD forms — a Korean folder unpacked or
  # downloaded on macOS can carry an NFD name (one entry when the forms are the same, as for plain ASCII names).
  local vault="$1" ex="" km_index lines nested
  if [ -n "${GRAPHRAG_EXCLUDE_DIRS:-}" ]; then
    echo "exclude: $GRAPHRAG_EXCLUDE_DIRS (from GRAPHRAG_EXCLUDE_DIRS)"; return 0
  fi
  exclude_known "$vault" || exit 1
  km_index="$(dirname "$KM_FTS")/km_index.py"
  if [ -n "$vault" ] && [ -f "$km_index" ]; then
    lines=$(python3 -I -B "$km_index" exclude list --vault "$vault" --format json 2>/dev/null | python3 -I -c '
import json, os, sys, unicodedata
try:
    got = json.load(sys.stdin)
except Exception:
    sys.exit(9 if os.path.isdir(sys.argv[1]) else 0)
d = [x for x in got.get("exclude_dirs") or [] if isinstance(x, str) and x and "\n" not in x]
try:
    here = sorted(e.name for e in os.scandir(sys.argv[1]) if e.is_dir())
except OSError:
    here = []
fold = lambda s: unicodedata.normalize("NFC", s).casefold()   # km_fts5_ws.fold_path
top = []
for x in d:
    if "/" in x or "," in x:
        continue
    for name in [n for n in here if fold(n) == fold(x)] or [x]:
        for f in (unicodedata.normalize("NFC", name), unicodedata.normalize("NFD", name)):
            if f not in top:
                top.append(f)
print(",".join(top))
for x in d:
    if "/" in x or "," in x:
        print(x)' "$vault")
    [ $? != 9 ] || { echo "exclude: 뺀 폴더 목록을 읽지 못했습니다($km_index). 뺀 폴더가 그래프에 들어가지 않게 여기서 멈춥니다"; exit 1; }
    ex=$(printf '%s\n' "$lines" | sed -n '1p')
    nested=$(printf '%s\n' "$lines" | sed -n '2,$p')
  fi
  if [ -n "$ex" ]; then export GRAPHRAG_EXCLUDE_DIRS="$ex"; fi
  if [ -n "$ex" ] && [ "$(printf '%s' "$ex" | python3 -I -c 'import sys, unicodedata as u; s = sys.stdin.read(); print(int(s != u.normalize("NFC", s)))')" = 1 ]; then
    echo "exclude: $ex (from the local index · 한글 이름은 NFC·NFD 두 꼴로 넘김)"
  else
    echo "exclude: ${ex:-<none>} (from the local index)"
  fi
  if [ -n "${nested:-}" ]; then
    printf '%s\n' "$nested" | while IFS= read -r p; do
      case "$p" in
        "") ;;
        *,*) echo "exclude: $p/ — 이 폴더는 그래프에서 빠지지 않습니다(이름에 쉼표가 든 폴더는 뺄 수 없음)" ;;
        *) echo "exclude: $p/ — 이 폴더는 그래프에서 빠지지 않습니다(맨 위 폴더만 뺄 수 있음)" ;;
      esac
    done
  fi
  nested="$(exclude_absent "$vault")"
  [ -z "$nested" ] || echo "exclude: $nested"
  return 0
}

vault_path() {
  if [ -n "${GRAPHRAG_VAULT_PATH:-}" ]; then echo "$GRAPHRAG_VAULT_PATH"; return; fi
  km_cfg storage.obsidian.vaultPath
}

resolve_root() {
  if [ -n "${GRAPHRAG_ROOT:-}" ]; then echo "$GRAPHRAG_ROOT"; return; fi
  local d="$PWD"
  while [ "$d" != "/" ]; do
    if [ -d "$d/.team-os/graphrag" ]; then echo "$d/.team-os/graphrag"; return; fi
    d=$(dirname "$d")
  done
  echo ""
}
ROOT=$(resolve_root)
LOGS="${ROOT:+$ROOT/logs}"

resolve_service() {
  # Prefer the *server* unit — a graphrag deployment may also run worker/build
  # units (embedding worker, daily rebuild) and restarting those heals nothing.
  if [ -n "${GRAPHRAG_SERVICE_LABEL:-}" ]; then echo "$GRAPHRAG_SERVICE_LABEL"; return; fi
  local all
  if [[ "$OSTYPE" == darwin* ]]; then
    all=$(launchctl list 2>/dev/null | awk '{print $3}' | grep -i graphrag)
  else
    all=$(systemctl --user list-units --type=service --all 2>/dev/null \
      | awk '{print $1}' | grep -i graphrag)
  fi
  echo "$all" | grep -i -E 'serve|server' | head -1 || echo "$all" | head -1
}

can_heal() {
  # heal and the hourly check restart a registered service; the public installer registers none — there `serve` starts the
  # server again.
  [ -n "$ROOT" ] || [ -n "$(resolve_service)" ]
}

service_ports() {  # service_ports <label> → the ports its process and the processes under it listen on · "?" = cannot tell · nothing = not running
  local pid family ports=""
  if [[ "$OSTYPE" == darwin* ]]; then pid=$(launchctl list 2>/dev/null | awk -v l="$1" '$3 == l {print $1; exit}')
  else pid=$(systemctl --user show -p MainPID "$1" 2>/dev/null | sed -n 's/^MainPID=//p'); fi
  case "$pid" in ""|0|*[!0-9]*) return ;; esac
  family=$(ps -Ao pid=,ppid= 2>/dev/null | awk -v top="$pid" '{ up[$1] = $2 }
    END { got[top] = 1; do { more = 0; for (p in up) if (!(p in got) && (up[p] in got)) { got[p] = 1; more = 1 } } while (more)
          for (p in got) { printf "%s%s", comma, p; comma = "," } }')
  if command -v lsof >/dev/null 2>&1; then
    ports=$(lsof -nP -a -p "${family:-$pid}" -iTCP -sTCP:LISTEN -Fn 2>/dev/null | sed -n 's/^n.*:\([0-9][0-9]*\)$/\1/p')
  elif command -v ss >/dev/null 2>&1; then
    ports=$(ss -ltnp 2>/dev/null | awk -v all="${family:-$pid}" 'BEGIN { n = split(all, p, ",") }
      { for (i = 1; i <= n; i++) if (index($0, "pid=" p[i] ",")) { sub(/.*:/, "", $4); print $4; next } }')
  fi
  printf '%s\n' "${ports:-?}" | sort -un
}

other_server() {  # other_server <label> → why this service is not the server at $API (it runs, and listens only on other ports) · fails when it may be
  local port ports
  port="${API#*://}"; port="${port%%/*}"; port="${port##*]}"
  case "$port" in *:*) port="${port##*:}" ;; *) case "$API" in https:*) port=443 ;; *) port=80 ;; esac ;; esac
  ports=$(service_ports "$1")
  case "$ports" in ""|"?") return 1 ;; esac
  printf '%s\n' "$ports" | grep -qx "$port" && return 1
  echo "not restarted: service $1 is running on port $(echo $ports | tr ' ' ',') and $API is another server. Start that one: tofugraph.sh serve"
}

restart_server() {  # 2 = the service is another server
  local label why; label=$(resolve_service)
  if [ -z "$label" ]; then
    if can_heal; then echo "  → cannot restart: no service registered (run install-daemon, or start the server manually)"
    else echo "  → cannot restart: no service registered. Start it: tofugraph.sh serve"; fi
    return 1
  fi
  if why=$(other_server "$label"); then echo "  → $why"; return 2; fi
  [ "$(service_ports "$label")" != "?" ] || echo "  → restarting service $label (cannot tell which port it listens on)"
  if [[ "$OSTYPE" == darwin* ]]; then
    launchctl kickstart -k "gui/$(id -u)/$label"
  else
    systemctl --user restart "$label"
  fi
}

wait_ready() {  # up to 60s
  for _ in $(seq 1 12); do
    sleep 5
    if curl -s -m 5 "$API/ready" 2>/dev/null \
      | python3 -c "import sys,json; d=json.load(sys.stdin); sys.exit(0 if d.get('ready') else 1)" 2>/dev/null; then
      return 0
    fi
  done
  return 1
}

# ---------------------------------------------------------------- doctor ----
doctor() {
  local fails=0 warns=0
  echo "tofugraph doctor — $(date '+%F %T')"
  echo "api=$API root=${ROOT:-'(not found)'}"
  echo

  # 1. server answering?
  local health
  health=$(curl -s -m 5 -o /dev/null -w '%{http_code}' "$API/health" 2>/dev/null || echo ERR)
  if [ "$health" = "200" ]; then
    echo "[OK]   1. server /health 200"
  else
    echo "[FAIL] 1. server /health=$health — server down or hung."
    echo "       fix: re-check in 60s (transient hiccups self-recover);"
    if can_heal; then echo "            if still down, this tool can restart it: tofugraph.sh heal"
    else echo "            if still down, start it: tofugraph.sh serve"; fi
    fails=$((fails+1))
  fi

  # 2. ready (index loaded)?
  if curl -s -m 5 "$API/ready" 2>/dev/null \
    | python3 -c "import sys,json; d=json.load(sys.stdin); sys.exit(0 if d.get('ready') else 1)" 2>/dev/null; then
    echo "[OK]   2. /ready true (index loaded)"
  else
    echo "[WARN] 2. /ready not true — warming up (normal ~1-2min after restart) or index missing."
    echo "       fix: wait 60s and re-run; if persistent, run: tofugraph.sh build"
    warns=$((warns+1))
  fi

  # 3. real search round-trip (health can be false-green while search is wedged)
  if [ "$health" = "200" ]; then
    local probe
    probe=$(search_probe)
    if [ "$probe" = "200" ]; then
      echo "[OK]   3. search probe answered (results key present)"
    else
      echo "[FAIL] 3. search probe http=${probe%% *} — 'wedge': health OK but search stuck."
      if can_heal; then echo "       fix: tofugraph.sh heal  (restarts only after a second confirmation — no false-positive kills)"
      else echo "       fix: re-check in 60s; if it is still stuck, start the server again: tofugraph.sh serve"; fi
      fails=$((fails+1))
    fi
  else
    echo "[SKIP] 3. search probe (server not answering)"
  fi
  local old; old=$(drop_old_probe)
  if [ -n "$old" ]; then
    echo "[WARN] 3. $old."
    [ -z "$ROOT" ] || echo "       fix: if auto management is on, turn it on once more (tofugraph.sh install-daemon) — it keeps calling the version it was turned on with."
    warns=$((warns+1))
  fi

  # 4. index freshness — $GRAPHRAG_ROOT/index, or the public installer's index (engine.env · 2.0.2)
  local idx_db=""
  if [ -n "$ROOT" ] && [ -f "$ROOT/index/vault_graph.db" ]; then idx_db="$ROOT/index/vault_graph.db"
  elif [ -n "$E_DB" ] && [ -f "$E_DB" ]; then idx_db="$E_DB"; fi
  if [ -n "$idx_db" ]; then
    local mtime now age_h
    if [[ "$OSTYPE" == darwin* ]]; then mtime=$(stat -f '%m' "$idx_db"); else mtime=$(stat -c '%Y' "$idx_db"); fi
    now=$(date +%s); age_h=$(( (now - mtime) / 3600 ))
    if [ "$age_h" -le 168 ]; then
      echo "[OK]   4. index freshness: updated ${age_h}h ago"
    else
      echo "[WARN] 4. index is ${age_h}h old (>7 days) — new notes are invisible to search."
      echo "       fix: tofugraph.sh build   (or check why the scheduled build stopped)"
      warns=$((warns+1))
    fi
  else
    echo "[WARN] 4. index db not found (\$GRAPHRAG_ROOT/index or $ENGINE_ENV) — not built yet?  fix: tofugraph.sh build"
    warns=$((warns+1))
  fi

  # 4b. left-out folders (/km:index exclude) — said only when there is something to look at
  local left; left=$(exclude_why "$(vault_path)")
  if [ -n "$left" ]; then
    echo "[WARN] 4b. $left"
    echo "       until then build · serve · search stop here, and /km:search shows no note."
    warns=$((warns+1))
  else
    left=$(exclude_absent "$(vault_path)")
    [ -z "$left" ] || echo "[INFO] 4b. $left"
  fi

  # 5. disk headroom (builds need transient space; low disk blocks everything)
  local free_gi
  free_gi=$(df "$([[ "$OSTYPE" == darwin* ]] && echo -g || echo -BG)" "${ROOT:-$PWD}" 2>/dev/null | tail -1 | awk '{print $4}' | tr -dc '0-9')
  if [ "${free_gi:-0}" -ge 10 ] 2>/dev/null; then
    echo "[OK]   5. disk ${free_gi}Gi free"
  else
    echo "[WARN] 5. disk ${free_gi:-?}Gi free (<10Gi) — REPORT-ONLY: freeing space / OS updates need a human."
    warns=$((warns+1))
  fi

  # 6. update/worker state (don't fight a running rebuild)
  local upd
  upd=$(curl -s -m 5 "$API/api/index/status" 2>/dev/null | python3 -c \
    "import json,sys
try: d=json.load(sys.stdin); print(('updating:'+d.get('phase','?')) if d.get('update_in_progress') else 'idle')
except Exception: print('unknown')" 2>/dev/null || echo unknown)
  echo "[INFO] 6. index update state: $upd  (while updating, slow probes are expected — do not restart)"

  # 6b. deep-search step rerank (2.0.2): the server issues snapshot_id only when KURE-Reranker-nano is usable for
  #     POST /api/rerank — without it /km:search still works but its deep-search S2 is skipped (s2=skip(no-snapshot)).
  local snap
  snap=$(curl -s -m 10 "$API/api/search?q=test&top_k=1&mode=hybrid" 2>/dev/null | python3 -c \
    "import json,sys
try: d=json.load(sys.stdin); print('on' if d.get('snapshot_id') else ('off' if 'snapshot_id' in d else 'old-server'))
except Exception: print('unknown')" 2>/dev/null || echo unknown)
  case "$snap" in
    on)  echo "[OK]   6b. deep-search step rerank: on (snapshot_id issued · KURE-Reranker-nano loaded)" ;;
    off) echo "[WARN] 6b. deep-search step rerank: off — KURE-Reranker-nano not in the model cache, so deep search skips S2."
         echo "       fix: ThisCode scripts/install-graphrag.sh --apply (fetches it) or GRAPHRAG_KM_RERANKER_MODEL=<local KURE folder>, then tofugraph.sh serve"
         warns=$((warns+1)) ;;
    old-server) echo "[INFO] 6b. deep-search step rerank: server has no snapshot contract (older engine) — deep search runs 1:1 only" ;;
    *)   echo "[SKIP] 6b. deep-search step rerank (server not answering)" ;;
  esac

  # 7. service registration (auto mode)
  local label; label=$(resolve_service)
  if [ -n "$label" ]; then
    echo "[OK]   7. service registered: $label (auto-restart possible)"
  elif [ -n "$ROOT" ]; then
    echo "[INFO] 7. no service registered — manual mode. For auto-heal: tofugraph.sh install-daemon"
  else
    echo "[INFO] 7. no service registered — manual mode. If the server is off: tofugraph.sh serve"
  fi

  # 8. semantic-label guard (a rebuild/merge bug can silently wipe enriched
  #    relationship labels; counting is cheap, losing them is not — the baseline
  #    ratchets up on growth and any drop below it is a hard FAIL)
  local dbf="${ROOT:+$ROOT/index/vault_graph.db}" basef="${ROOT:+$ROOT/index/label-guard.baseline}"
  if [ -n "$ROOT" ] && [ -f "$dbf" ] && command -v sqlite3 >/dev/null 2>&1; then
    local labels
    labels=$(sqlite3 "$dbf" \
      "SELECT COUNT(*) FROM relationships WHERE type NOT IN ('related_to','mentions');" 2>/dev/null)
    if [ -z "$labels" ]; then
      echo "[INFO] 8. semantic-label guard: n/a (no relationships table — older index schema)"
    elif [ ! -f "$basef" ]; then
      echo "$labels" > "$basef"
      echo "[OK]   8. semantic-label guard: $labels labels — baseline recorded"
    else
      local base; base=$(tr -dc '0-9' < "$basef")
      if [ "$labels" -ge "${base:-0}" ] 2>/dev/null; then
        [ "$labels" -gt "${base:-0}" ] && echo "$labels" > "$basef"
        echo "[OK]   8. semantic-label guard: $labels labels (baseline $base) — no loss"
      else
        echo "[FAIL] 8. semantic-label guard: $labels < baseline $base — enriched labels LOST."
        echo "       fix: restore the index from a backup taken before the losing build;"
        echo "            if the drop is intentional (notes deleted), re-baseline: tofugraph.sh guard-set"
        fails=$((fails+1))
      fi
    fi
  else
    echo "[SKIP] 8. semantic-label guard (index db or sqlite3 not available)"
  fi

  # 9. asset inventory (an optional asset can vanish and every other check still
  #    passes: the loader returns empty instead of raising, so a whole retrieval
  #    channel goes dark with no error, no log, no metric. Worse, generation
  #    dirs are built by copying the previous one — so one missing file is
  #    faithfully reproduced forever. Only counting the files that must exist
  #    catches it; "the search answered" does not, because the surviving
  #    channels fill the results.)
  local gen_link="${ROOT:+$ROOT/index-generations/current}"
  if [ -n "$gen_link" ] && [ -d "$gen_link" ]; then
    local required=(embeddings.npy concept_embeddings.npy)
    local missing=() f
    for f in "${required[@]}"; do
      [ -f "$gen_link/$f" ] || missing+=("$f")
    done
    if [ "${#required[@]}" -eq 0 ]; then
      echo "[FAIL] 9. asset inventory: required-list is empty — this check can detect nothing (a green here would be meaningless)."
      fails=$((fails+1))
    elif [ "${#missing[@]}" -eq 0 ]; then
      echo "[OK]   9. asset inventory: ${#required[@]}/${#required[@]} generation assets present"
    else
      local gen_name; gen_name=$(readlink "$gen_link" 2>/dev/null || echo current)
      echo "[FAIL] 9. asset inventory: MISSING ${missing[*]}  (generation: ${gen_name##*/})"
      echo "       a missing asset surfaces nowhere else — that channel returns empty, not an error,"
      echo "       and a rebuild copies the absence into the next generation."
      echo "       fix: restore the file(s) into the current generation — older generations under"
      echo "            \$GRAPHRAG_ROOT/index-generations/ or \$GRAPHRAG_ROOT/index/ may still hold a copy;"
      echo "            then re-run a search and confirm that channel contributes candidates again."
      fails=$((fails+1))
    fi
  else
    echo "[SKIP] 9. asset inventory (no index-generations/ layout — this install does not use generations)"
  fi

  echo
  echo "summary: ${fails} fail, ${warns} warn — $( [ $fails -eq 0 ] && echo 'usable' || echo 'needs attention' )"
  return $fails
}

# ------------------------------------------------------------------ heal ----
heal() {
  # Manual one-shot heal: confirm twice (60s apart) before restarting — the
  # double-check is what prevents false-positive kill loops (measured in prod).
  local h1 probe1
  h1=$(curl -s -m 5 -o /dev/null -w '%{http_code}' "$API/health" 2>/dev/null || echo ERR)
  probe1=$(curl -s -m 25 -o /dev/null -w '%{http_code}' "$API/api/search?q=test&mode=hybrid&top_k=1" 2>/dev/null || echo ERR)
  if [ "$h1" = "200" ] && [ "$probe1" = "200" ]; then
    echo "server healthy (health 200, search answers) — nothing to heal"; return 0
  fi
  echo "unhealthy (health=$h1 probe=$probe1) — confirming in 60s (transients self-recover)..."
  sleep 60
  h1=$(curl -s -m 5 -o /dev/null -w '%{http_code}' "$API/health" 2>/dev/null || echo ERR)
  probe1=$(curl -s -m 25 -o /dev/null -w '%{http_code}' "$API/api/search?q=test&mode=hybrid&top_k=1" 2>/dev/null || echo ERR)
  if [ "$h1" = "200" ] && [ "$probe1" = "200" ]; then
    echo "recovered on its own — no restart needed"; return 0
  fi
  echo "confirmed stuck → restarting service..."
  local rc=0; restart_server || rc=$?
  if [ "$rc" = 0 ]; then
    if wait_ready; then echo "recovered: restart + /ready GREEN"; return 0
    else echo "partial: restarted but /ready timed out — wait another 1-2min (model warm-up) and run doctor"; return 1; fi
  else
    if [ "$rc" != 2 ] && can_heal; then echo "restart unavailable — start the server manually, then run doctor"; fi
    return 1
  fi
}

# ---------------------------------------------------------------- status ----
status() {
  doctor | head -4
  local qlog="${LOGS:+$LOGS/query-log.jsonl}"
  if [ -n "$qlog" ] && [ -f "$qlog" ]; then
    python3 - "$qlog" << 'PY'
import json, sys, statistics as st, datetime
cut = (datetime.datetime.now().astimezone() - datetime.timedelta(hours=24)).isoformat()
el = []
with open(sys.argv[1]) as f:
    for line in f:
        try: r = json.loads(line)
        except Exception: continue
        if r.get('timestamp_kst','') >= cut and r.get('top_k') != 1:
            el.append(r['elapsed_ms']/1000)
if el:
    el.sort(); n = len(el)
    p90 = el[min(n-1, int(0.9*n))]
    print(f"last 24h: {n} queries | median {st.median(el):.2f}s | p90 {p90:.2f}s | >10s {sum(1 for e in el if e>10)}/{n}")
else:
    print("last 24h: no queries logged")
PY
  else
    echo "query log not found (server logs to \$GRAPHRAG_ROOT/logs/query-log.jsonl)"
  fi
}

# --------------------------------------------------------------- monitor ----
monitor() {
  # One daemon tick: dead-server double-check → wedge double-check → restart+verify.
  # State lives next to the logs so consecutive ticks share the wedge counter.
  [ -z "$ROOT" ] && { echo "monitor needs GRAPHRAG_ROOT"; return 1; }
  mkdir -p "$LOGS"
  local heal_log="$LOGS/auto-heal.log" wedge_state="$LOGS/wedge-consecutive-count.state"
  local ts; ts=$(date '+%F %T')
  local old; old=$(drop_old_probe)
  [ -z "$old" ] || echo "[$ts] $old" >> "$heal_log"

  # the registered service is another server: one line, and no more until something else is written — nobody has to come every hour
  local label why; label=$(resolve_service)
  not_ours() {
    [ -n "$label" ] && why=$(other_server "$label") || return 1
    case "$(tail -1 "$heal_log" 2>/dev/null)" in *"] $why") ;; *) echo "[$ts] $why" >> "$heal_log" ;; esac
  }

  local health
  health=$(curl -s -m 5 -o /dev/null -w '%{http_code}' "$API/health" 2>/dev/null || echo ERR)
  if [ "$health" != "200" ]; then
    not_ours && { echo 0 > "$wedge_state"; return 0; }
    echo "[$ts] health=$health (1st,5s) → recheck in 60s" >> "$heal_log"
    sleep 60
    health=$(curl -s -m 5 -o /dev/null -w '%{http_code}' "$API/health" 2>/dev/null || echo ERR)
    if [ "$health" != "200" ]; then
      echo "[$ts] health=$health persists → dead server → restart" >> "$heal_log"
      if restart_server >> "$heal_log" 2>&1 && wait_ready; then
        echo "[$ts] recovered: dead-server restart + /ready GREEN" >> "$heal_log"
      else
        echo "[$ts] UNHEALED: restart failed or /ready timeout — needs a human" >> "$heal_log"
      fi
      echo 0 > "$wedge_state"; return 0
    fi
    echo "[$ts] health recovered on 2nd check (transient)" >> "$heal_log"
  fi

  # skip probe while a rebuild is running (probing then = self-inflicted wedge alarms)
  local upd
  upd=$(curl -s -m 5 "$API/api/index/status" 2>/dev/null | python3 -c \
    "import json,sys
try: d=json.load(sys.stdin); print('busy' if d.get('update_in_progress') or (d.get('embedding_worker') or {}).get('phase')=='activating' else 'idle')
except Exception: print('idle')" 2>/dev/null || echo idle)
  if [ "$upd" = "busy" ]; then
    echo "[$ts] index update in progress → probe skipped this tick" >> "$heal_log"; return 0
  fi

  local wedge="" probe
  probe=$(search_probe)
  case "$probe" in 200) ;; "200 "*) wedge="probe_no_results_key" ;; *) wedge="probe_http=$probe" ;; esac

  local count; count=$(cat "$wedge_state" 2>/dev/null || echo 0)
  if [ -n "$wedge" ]; then count=$((count+1)); else count=0; fi
  echo "$count" > "$wedge_state"
  [ -n "$wedge" ] && not_ours && return 0
  if [ -n "$wedge" ] && [ "$count" -lt 2 ]; then
    echo "[$ts] wedge=$wedge (1st) → hold, need 2 consecutive" >> "$heal_log"; return 0
  fi
  if [ -n "$wedge" ]; then
    echo "[$ts] wedge=$wedge (x$count) → restart" >> "$heal_log"
    if restart_server >> "$heal_log" 2>&1 && wait_ready; then
      echo "[$ts] recovered: wedge restart + /ready GREEN" >> "$heal_log"
    else
      echo "[$ts] UNHEALED wedge — needs a human" >> "$heal_log"
    fi
  fi
}

# ---------------------------------------------------------- install-daemon --
# On Linux/WSL the hourly check is one crontab line. KM never writes the crontab: between reading it and saving it back, an edit
# made elsewhere would be lost, and there is no way to lock it. We only show the line to add and the lines to delete.
# (cron hands the whole line to sh, so the mark is a comment there; a % would end the command.)
CRON_MARK="# km:tofugraph-monitor"
own_path() { echo "$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"; }
# cron_todo [line to have] → 0 = nothing left to do, 1 = told the user what to change, 2 = the crontab cannot be read
cron_todo() {
  local all why line want="${1:-}" have="" old="" like=""
  if ! all=$(crontab -l 2>/dev/null); then
    all=""; why=$(crontab -l 2>&1)
    case "$why" in ""|*"no crontab"*) ;; *) echo "지금 crontab 을 읽지 못했습니다: $why"; return 2 ;; esac
  fi
  while IFS= read -r line; do
    if [ -n "$want" ] && [ "$line" = "$want" ]; then have=1; continue; fi
    case "$line" in
      \#*) ;;
      *"$CRON_MARK") old="$old
  지울 줄: $line" ;;
      *tofugraph.sh*monitor*) like="$like
  비슷한 줄(직접 적은 것이면 두고, 2.0.5 까지의 KM 이 넣은 것이면 지우세요 — 두 줄이 함께 있으면 점검이 두 번씩 돕니다): $line" ;;
    esac
  done <<< "$all"
  if [ -n "$old$like" ] || { [ -n "$want" ] && [ -z "$have" ]; }; then
    echo "KM 은 crontab 을 고치지 않습니다. 터미널에서 crontab -e 로 열어 직접 해 주세요.$old$like"
    [ -z "$want" ] || [ -n "$have" ] || echo "  넣을 줄: $want"
  fi
  if [ -z "$want" ]; then [ -z "$old$like" ]; else [ -z "$old" ] && [ -n "$have" ]; fi
}

install_daemon() {
  if [ -z "$ROOT" ]; then      # the hourly check works only with GRAPHRAG_ROOT (monitor stops at once without it)
    if [ -n "$E_SCRIPTS" ]; then
      echo "이 설치 방식에서는 자동으로 되살리는 기능을 아직 쓸 수 없습니다. 꺼졌으면 tofugraph.sh serve"
    else
      echo ".team-os/graphrag 폴더를 찾지 못했습니다. 그 폴더가 있는 곳에서 다시 하거나 GRAPHRAG_ROOT 를 적으세요"
    fi
    return 1
  fi
  local self; self=$(own_path)
  if [[ "$OSTYPE" == darwin* ]]; then
    local plist="$HOME/Library/LaunchAgents/com.km.tofugraph-monitor.plist"
    cat > "$plist" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.km.tofugraph-monitor</string>
  <key>ProgramArguments</key><array>
    <string>/bin/bash</string><string>$self</string><string>monitor</string>
  </array>
  <key>EnvironmentVariables</key><dict>
    <key>GRAPHRAG_ROOT</key><string>${ROOT}</string>
    <key>GRAPHRAG_API_URL</key><string>${API}</string>
  </dict>
  <key>StartInterval</key><integer>3600</integer>
  <key>RunAtLoad</key><false/>
</dict></plist>
EOF
    launchctl unload "$plist" 2>/dev/null; launchctl load "$plist" \
      && echo "installed: hourly monitor (launchd com.km.tofugraph-monitor). uninstall: tofugraph.sh uninstall-daemon"
  else
    local line="0 * * * * GRAPHRAG_ROOT='$ROOT' GRAPHRAG_API_URL='$API' /bin/bash '$self' monitor $CRON_MARK"
    case "$ROOT$API$self" in *[%\']*) echo "경로에 % 나 ' 가 있으면 crontab 에 적을 수 없습니다"; return 1 ;; esac
    if cron_todo "$line"; then echo "installed: hourly monitor (crontab). uninstall: tofugraph.sh uninstall-daemon"
    else echo "아직 다 되지 않았습니다. 고친 뒤 install-daemon 을 한 번 더 하면 맞게 들어갔는지 봅니다"; return 1; fi
  fi
}

uninstall_daemon() {
  if [[ "$OSTYPE" == darwin* ]]; then
    local plist="$HOME/Library/LaunchAgents/com.km.tofugraph-monitor.plist"
    launchctl unload "$plist" 2>/dev/null; rm -f "$plist"; echo "removed launchd monitor"
  else
    if cron_todo; then echo "crontab 에 이 점검이 없습니다"
    else echo "아직 끄지 않았습니다. 그 줄을 지우면 꺼집니다"; return 1; fi
  fi
}

# -------------------------------------------------------------- guard-set ---
guard_set() {
  # Re-baseline the semantic-label guard after an *intentional* label decrease.
  local dbf="${ROOT:+$ROOT/index/vault_graph.db}" basef="${ROOT:+$ROOT/index/label-guard.baseline}"
  [ -n "$ROOT" ] && [ -f "$dbf" ] || { echo "no index db under \$GRAPHRAG_ROOT — nothing to baseline"; return 1; }
  command -v sqlite3 >/dev/null 2>&1 || { echo "sqlite3 not available"; return 1; }
  local labels
  labels=$(sqlite3 "$dbf" \
    "SELECT COUNT(*) FROM relationships WHERE type NOT IN ('related_to','mentions');" 2>/dev/null)
  [ -n "$labels" ] || { echo "no relationships table — older index schema, guard not applicable"; return 1; }
  echo "$labels" > "$basef" && echo "baseline set: $labels semantic labels ($basef)"
}

# ---------------------------------------------------------- build / search --
index_record() {  # index_record <build|record> <index> <vault> <engine scripts> <engine python> [options]
  # 2.0.6: a finished build writes into the index whose it is, and an index that may hold another vault's notes is set aside
  # and built anew. `record` only checks an index something else built, and writes that. (km_index_record.py)
  local verb="$1" db="$2" vault="$3" scripts="$4" py="$5" rec; shift 5
  rec="$(dirname "$KM_FTS")/km_index_record.py"
  if [ "$verb" = record ]; then "$py" -I -B "$rec" record --db "$db" --vault "$vault" --engine "$scripts" "$@"; return; fi
  python3 -I -B "$rec" build --db "$db" --vault "$vault" --engine "$scripts" -- "$py" "$scripts/cli.py" --db "$db" --vault "$vault" "$verb" "$@"
}

delegate_engine() {
  # delegate_engine <build [options]|record>. The GraphRAG engine (indexer/server) ships with ThisCode's vendor tree —
  # this adapter never bundles a second copy (single-source principle).
  local verb="$1"; shift
  if [ -n "$ROOT" ] && [ -f "$ROOT/scripts/cli.py" ]; then
    local own; own=$(vault_path)
    model_env
    exclude_env "$own"
    # Where this engine builds, and which vault, is what its own config.yaml says (as before 2.0.6); then the usual place and the KM vault.
    local db="$ROOT/index/vault_graph.db" said="" line
    [ ! -f "$ROOT/config.yaml" ] || said=$("$ROOT/.venv/bin/python3" -B -c 'import os, sys
sys.path.insert(0, sys.argv[1])
import cli
c = cli._load_config(sys.argv[2])
v = cli._get_vault(c)
print(cli._get_db(c), v if os.path.isdir(v) else "", sep="\n")' "$ROOT/scripts" "$ROOT/config.yaml" 2>/dev/null) || said=""
    if [ -n "$said" ]; then
      db=$(printf '%s\n' "$said" | sed -n 1p); line=$(printf '%s\n' "$said" | sed -n 2p); [ -z "$line" ] || own="$line"
    fi
    if [ -z "$own" ] || [ ! -d "$own" ]; then echo "vault path unknown — set storage.obsidian.vaultPath in $KM_CONFIG (or GRAPHRAG_VAULT_PATH)"; return 1; fi
    index_record "$verb" "$db" "$own" "$ROOT/scripts" "$ROOT/.venv/bin/python3" "$@"; return
  fi
  if [ -n "$ROOT" ] && [ -d "$ROOT/scripts" ]; then
    echo "engine found at $ROOT/scripts — run its documented build entry (see ThisCode docs/06-graphrag-setup.md)."
    return 0
  fi
  # 2.0.2: the public installer's layout (venv + index under ~/.cache/thiscode/graphrag) via its pointer file.
  if [ -n "$E_SCRIPTS" ] && [ -x "$E_PY" ]; then
    local vault; vault=$(vault_path)
    if [ -z "$vault" ] || [ ! -d "$vault" ]; then
      echo "vault path unknown — set storage.obsidian.vaultPath in $KM_CONFIG (or GRAPHRAG_VAULT_PATH)"
      return 1
    fi
    model_env
    exclude_env "$vault"
    mkdir -p "$E_INDEX"
    (cd "$E_INDEX" && index_record "$verb" "$E_DB" "$vault" "$E_SCRIPTS" "$E_PY" "$@") || return $?
    [ "$verb" = "build" ] && echo "next: tofugraph.sh serve   (starts the search server on this index)"
    return 0
  fi
  cat << 'EOF'
GraphRAG engine not installed yet. This adapter operates an engine; it doesn't bundle one.
Install once (public, keyless local-embedding default):
  git clone https://github.com/treylom/ThisCode && ThisCode/scripts/install-graphrag.sh --apply
then re-run: tofugraph.sh build
EOF
  return 1
}

serve_engine() {
  # (Re)start the server the public installer manages, on the index build made, with the same models.
  if [ -z "$E_INSTALLER" ] || [ ! -f "$E_INSTALLER" ]; then
    echo "no installed engine pointer ($ENGINE_ENV) — run ThisCode scripts/install-graphrag.sh --apply first"
    return 1
  fi
  local vault; vault=$(vault_path)
  model_env
  exclude_env "$vault"   # the server's incremental updates read the same list
  # 2.0.6: an index from an earlier version does not say whose it is — look once, so its results are not hidden until the next build
  if [ -n "$vault" ] && [ -f "$E_DB" ]; then index_record record "$E_DB" "$vault" "$E_SCRIPTS" "$E_PY" --quiet 2>/dev/null; fi
  # 2.0.3: say which port this server uses before it starts — the search side must read this address
  # (engine.env GRAPHRAG_PORT, else 8400), not assume 8400.
  echo "serve: port=${E_PORT:-8400} api=http://127.0.0.1:${E_PORT:-8400}"
  # 2.0.6: when another program uses that port, an engine of 1.6.1 or later takes the next free one (GRAPHRAG_PORT_AUTO)
  # and keeps it in engine.env. An older engine stops, as before.
  local asked="${E_PORT:-8400}"
  GRAPHRAG_VAULT_PATH="$vault" GRAPHRAG_PORT="$asked" GRAPHRAG_PORT_AUTO="${GRAPHRAG_PORT_AUTO:-1}" \
    GRAPHRAG_INDEX_DIR="$E_INDEX" GRAPHRAG_DB_PATH="$E_DB" bash "$E_INSTALLER" --serve || return $?
  read_engine_env >/dev/null 2>&1 || true
  [ "${E_PORT:-8400}" = "$asked" ] || echo "serve: port=${E_PORT:-8400} api=http://127.0.0.1:${E_PORT:-8400}"
  # The search side reads its address from this vault's km-config.json: write it there (never over one the user set).
  [ -z "$vault" ] || python3 -I -B "$(dirname "$KM_FTS")/km_config.py" endpoint --api "http://127.0.0.1:${E_PORT:-8400}" \
    --vault "$vault" --config "$KM_CONFIG" || true
}

case "${1:-help}" in
  doctor)  doctor ;;
  status)  status ;;
  heal)    heal ;;
  monitor) monitor ;;
  install-daemon)   install_daemon ;;
  uninstall-daemon) uninstall_daemon ;;
  guard-set) guard_set ;;
  build)   shift; delegate_engine build "$@" ;;
  record)  delegate_engine record ;;
  serve)   serve_engine ;;
  search)  shift; q="${1:-}"; [ -z "$q" ] && { echo "usage: tofugraph.sh search <query>"; exit 1; }
           vault="$(vault_path)"; exclude_known "$vault" || exit 1
           # 2.0.6: the same two looks as /km:search — off in this vault's settings = no request; only this vault's notes are shown
           srv="$(dirname "$KM_FTS")/km_search_server.py"
           API="$(GRAPHRAG_API_URL="$API" python3 -I -B "$srv" address --vault "$vault")" || exit 1
           curl -s -m 30 "$API/api/search?q=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$q")&mode=hybrid&top_k=5" \
             | python3 -I -B "$KM_FTS" drop-excluded --json --vault "$vault" \
             | python3 -I -B "$srv" whose --plain --endpoint "$API" --vault "$vault" \
             | python3 -m json.tool ;;
  *) echo "tofugraph — GraphRAG ops adapter"
     echo "usage: tofugraph.sh {doctor|status|heal|monitor|install-daemon|uninstall-daemon|guard-set|build|record|serve|search <q>}"
     echo "env: GRAPHRAG_ROOT, GRAPHRAG_API_URL, GRAPHRAG_SERVICE_LABEL, GRAPHRAG_ENGINE_ENV, KM_CONFIG" ;;
esac
