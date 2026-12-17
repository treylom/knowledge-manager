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
echo PASS
