#!/bin/bash
# test_search_tier2_axes.sh — Contract tests for /km:search Tier 2 Obsidian CLI 4-axis
# routing (backlinks/links/properties/search:context) + obsidianCli.vault config key.
# Static checks always run. Live smoke checks only run when a real obsidian-cli
# executable is found (SKIP + rc 0 otherwise).
# Spec: CHANGELOG.md 1.7.0 (query decompose → reassemble → execute; 1.6.0 Tier 2 rule pipeline retained)
# Spec: CHANGELOG.md 1.8.1 (Tier 1 L1-a target binding → tier1-contract)
# 2.0: the Obsidian CLI 4-axis procedure lives in commands/search-references/tier2-cli.txt (read only with
#      KM_OBSIDIAN_CLI=on, or when the stage script is missing); both entry files hold the stage-script call.
#      So the procedure counts are taken on that reference file (R), and the entry files (A, B) are checked
#      for the stage-script call, the gated reference read and the end-line lane instead.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
cd "${REPO_ROOT}"

GREP=/usr/bin/grep
PASS_COUNT=0
FAIL_COUNT=0

pass() {
  echo "PASS ${1}"
  PASS_COUNT=$(( PASS_COUNT + 1 ))
}

fail() {
  echo "FAIL ${1} — ${2}" >&2
  FAIL_COUNT=$(( FAIL_COUNT + 1 ))
}

check_count() {
  # check_count <label> <file> <pattern> <expected>
  local label="$1" file="$2" pattern="$3" expected="$4"
  local actual
  actual=$("$GREP" -c -e "$pattern" "$file")
  if [ "$actual" -eq "$expected" ]; then
    pass "${label} (${file} '${pattern}' = ${actual})"
  else
    fail "${label}" "${file} '${pattern}' expected ${expected}, got ${actual}"
  fi
}

check_min_count() {
  # check_min_count <label> <file> <pattern> <min>
  local label="$1" file="$2" pattern="$3" min="$4"
  local actual
  actual=$("$GREP" -c -e "$pattern" "$file")
  if [ "$actual" -ge "$min" ]; then
    pass "${label} (${file} '${pattern}' = ${actual} >= ${min})"
  else
    fail "${label}" "${file} '${pattern}' expected >= ${min}, got ${actual}"
  fi
}

A="commands/search.md"
B=".agent/skills/km-search/SKILL.md"
C="km-config.example.json"
E=".claude-plugin/plugin.json"

R="commands/search-references/tier2-cli.txt"

# ── 정적: CLI 4축 절차 계수 = 그 절차가 사는 참조 파일(R) 한 곳 ─────────────
#    (예전 칸 이름 그대로 · 예전엔 입구 파일 A·B 에서 셌다 · 2.0 에서 절차가 R 로 옮겨 감)
F="$R"
check_count "backlinks-count" "$F" 'backlinks file=' 3            # 분해표 relation · 규칙표 ① · 1단 확장 ② (예전 4 = 이 셋 + 입구 2.5-B 줄 → 아래 entry 칸)
check_count "links-count" "$F" '} links file=' 1                  # 볼트 인자를 앞에 둔 꼴(`… ${OBSIDIAN_VAULT:+vault=…} links file=`) · 예전 꼴 '" links file=' 은 볼트 인자를 뒤에 둔 옛 명령
check_count "properties-count" "$F" 'properties file=' 3
check_count "search-context-count" "$F" 'search:context' 4         # 예전 3 + 0-γ 질의 이스케이프 규칙 줄(모든 search·search:context 공통)
check_count "obsidian-vault-count" "$F" 'OBSIDIAN_VAULT' 12
check_count "no-matches-count" "$F" 'No matches found\.' 1
check_count "tags-vault-count" "$F" '} tags counts' 1              # 볼트 인자를 앞에 둔 꼴 · 예전 꼴 '" tags vault=' 은 옛 명령
check_count "query-tag-count" "$F" 'query="tag:' 3
check_count "tag-label-count" "$F" '\[tag:#' 2
check_count "rule-expansion-count" "$F" '1단 규칙 확장' 2
check_min_count "topn-count" "$F" 'TOPN' 2
check_count "prop-label-count" "$F" '\[prop\]' 1
check_count "bl-label-count" "$F" '\[bl\]' 1
check_count "ln-label-count" "$F" '\[ln\]' 1
check_count "ctx-label-count" "$F" '\[ctx\]' 1
check_count "decomp-beta-count" "$F" '0-β 질문 분해' 1
check_count "decomp-gamma-count" "$F" '0-γ 재조립' 1
check_count "vault-info-path-count" "$F" 'vault info=path' 1
check_count "intent-enum-count" "$F" '"intent":"nav|content|relation|meta|tag|temporal|mixed"' 1
check_min_count "decomp-sub-flag-count" "$F" '--decomp=sub' 1    # 예전 ≥2 = 절차 1 + 입구 제약 줄 1 → 입구 쪽은 아래 entry 칸
check_count "fallback-pipeline-count" "$F" '1.6.0 규칙 파이프라인 그대로' 1
check_min_count "name-label-count" "$F" '\[name\]' 1
check_min_count "mention-label-count" "$F" '\[mention\]' 1
check_count "nav-synonym-count" "$F" 'meeting|minutes' 1
for d in ZZQXDECOMP ZZQXFIX2 ZZQXSYN; do check_count "decoy-${d}" "$F" "$d" 0; done

# ── 정적: 입구 파일 A·B 의 Tier 2 = 단계 대본 한 줄(2.0) ──────────────────────
extract_tier2() {
  awk '/^### Tier 2 — Obsidian CLI/{flag=1} /^### Tier 3 — Obsidian MCP/{flag=0} flag' "$1"
}
# Direct Obsidian CLI call = an OBSIDIAN_CLI expansion (quoted or not, $X or ${X…}) followed by a space and an
# argument, in code or in prose (`"$OBSIDIAN_CLI" vault info=path`). Counted per occurrence.
# Not a call: putting the value in a variable (X="${OBSIDIAN_CLI:-…}"), passing it to the stage script
# (--cli "${OBSIDIAN_CLI:-}" …), a file test ([ -x "$OBSIDIAN_CLI" ]), the end of a command (; & | )),
# the KM_OBSIDIAN_CLI switch. A call through another variable name (C="$OBSIDIAN_CLI"; "$C" …) is not seen.
DIRECT_CLI_RE='(--cli[[:space:]]+|=)?"?\$(\{OBSIDIAN_CLI(:-[^}]*)?\}|OBSIDIAN_CLI)"?[[:space:]]+[^]);|&[:space:]]'
count_direct_cli() { "$GREP" -o -E -e "$DIRECT_CLI_RE" | "$GREP" -c -v -E -e '^(--cli|=)'; }
CLI_CALL_SAMPLES=(
  'Read `"$OBSIDIAN_CLI" vault info=path` first'
  '"$OBSIDIAN_CLI" search query=x'
  '$OBSIDIAN_CLI search query=x'
  '${OBSIDIAN_CLI} backlinks file=x'
  '"${OBSIDIAN_CLI:-/Applications/Obsidian.app/Contents/MacOS/obsidian-cli}" tags counts'
  'OUT=$("$OBSIDIAN_CLI" search query=x)'
  'X=1; $OBSIDIAN_CLI links file=y'
  'if $OBSIDIAN_CLI vault >/dev/null; then :; fi'
  '  timeout 20 $OBSIDIAN_CLI search query=x'
  '[ -x "$OBSIDIAN_CLI" ] && "$OBSIDIAN_CLI" vault'
)
CLI_NOT_CALL_SAMPLES=(
  'CLI="${OBSIDIAN_CLI:-/Applications/Obsidian.app/Contents/MacOS/obsidian-cli}"'
  'python3 -I -B "$KM_STAGE" --cli "${OBSIDIAN_CLI:-}" --vault-mode x'
  'case "${KM_OBSIDIAN_CLI:-off}" in on) ;; esac'
  'Obsidian CLI 는 환경값 `KM_OBSIDIAN_CLI=on` 일 때만'
  'export OBSIDIAN_CLI=/usr/local/bin/obsidian-cli'
  '[ -x "$OBSIDIAN_CLI" ] && echo ok'
  'X="$OBSIDIAN_CLI"; echo "$X"'
)
n=$(printf '%s\n' "${CLI_CALL_SAMPLES[@]}" | count_direct_cli)
[ "$n" -eq "${#CLI_CALL_SAMPLES[@]}" ] && pass "direct-cli-pattern-catches (${n}/${#CLI_CALL_SAMPLES[@]})" || fail "direct-cli-pattern-catches" "expected ${#CLI_CALL_SAMPLES[@]} call samples caught, got ${n}"
n=$(printf '%s\n' "${CLI_NOT_CALL_SAMPLES[@]}" | count_direct_cli)
[ "$n" -eq 0 ] && pass "direct-cli-pattern-spares (0/${#CLI_NOT_CALL_SAMPLES[@]})" || fail "direct-cli-pattern-spares" "expected 0 of ${#CLI_NOT_CALL_SAMPLES[@]} non-call samples caught, got ${n}"
for F in "$A" "$B"; do
  T2="$(extract_tier2 "$F")"
  n=$(printf '%s\n' "$T2" | "$GREP" -c -F 'python3 -I -B "$KM_STAGE"')
  [ "$n" -eq 1 ] && pass "entry-stage-call (${F} = 1)" || fail "entry-stage-call" "${F} expected 1 stage-script call in Tier 2, got ${n}"
  n=$(printf '%s\n' "$T2" | "$GREP" -F 'python3 -I -B "$KM_STAGE"' | "$GREP" -c -F -e '--keywords "${KEYWORDS_TOP:-}" --query "${QUERY:-}"')
  m=$(printf '%s\n' "$T2" | "$GREP" -F 'python3 -I -B "$KM_STAGE"' | "$GREP" -F -e '--tier1-paths' | "$GREP" -c -F -e '--graphrag-state')
  [ "$n" -eq 1 ] && [ "$m" -eq 1 ] && pass "entry-stage-args (${F})" || fail "entry-stage-args" "${F} stage call lacks keywords/query/tier1-paths/graphrag-state"
  n=$(printf '%s\n' "$T2" | count_direct_cli)
  [ "$n" -eq 0 ] && pass "entry-no-direct-cli (${F} Tier 2 = 0)" || fail "entry-no-direct-cli" "${F} Tier 2 calls the Obsidian CLI directly ${n} times"
  n=$(printf '%s\n' "$T2" | "$GREP" -F 'python3 -I -B "$KM_STAGE"' | "$GREP" -c -F -e 'else echo "KM_STAGE=대본 없음 — search-references/tier2-cli.txt 를 Read 해 그 블록으로 간다"; fi')
  [ "$n" -eq 1 ] && pass "entry-stage-missing-echo (${F})" || fail "entry-stage-missing-echo" "${F} stage call lacks the 'KM_STAGE=대본 없음' else-branch"
  n=$(printf '%s\n' "$T2" | "$GREP" -c -F -e '- 대본이 `KM_STAGES` 줄을 못 찍었으면(`KM_STAGE=대본 없음`) `search-references/tier2-cli.txt` 를 Read 해 그 절차로 간다.')
  [ "$n" -eq 1 ] && pass "entry-stage-missing-read (${F})" || fail "entry-stage-missing-read" "${F} Tier 2 lacks the line telling to Read tier2-cli.txt when the stage script printed no KM_STAGES"
  n=$("$GREP" -F 'tier2-struct-prelude.txt' "$F" | "$GREP" -c -F '`KM_OBSIDIAN_CLI=on` 일 때만')
  [ "$n" -eq 1 ] && pass "entry-cli-refs-gated (${F})" || fail "entry-cli-refs-gated" "${F} reads the CLI axis references without KM_OBSIDIAN_CLI=on"
  check_count "entry-endline-lane" "$F" '<로컬|CLI> <상태>(N건)' 1
  check_count "entry-intent-enum" "$F" '"intent":"nav|content|relation|meta|tag|temporal|mixed"' 1
  check_min_count "entry-decomp-sub-flag" "$F" '--decomp=sub' 1
  check_count "entry-25b-cli-backlinks" "$F" 'backlinks file="$STEM" format=json' 1
  for d in ZZQXDECOMP ZZQXFIX2 ZZQXSYN; do check_count "decoy-${d}" "$F" "$d" 0; done
done
check_count "config-vault-key" "$C" '"vault"' 1
check_count "plugin-version" "$E" '2.0.1' 1
check_count "plugin-version-codex" ".codex-plugin/plugin.json" '2.0.1' 1

# ── 정적: 음성 — 미끼 ZZQXTIER2 (같은 명령 안, 0 기대) ──────
for F in "$A" "$B" "$C"; do
  actual=$("$GREP" -c 'ZZQXTIER2' "$F")
  if [ "$actual" -eq 0 ]; then
    pass "decoy-ZZQXTIER2 (${F} = 0)"
  else
    fail "decoy-ZZQXTIER2" "${F} expected 0, got ${actual}"
  fi
done

# ── 사본 정합: A·B Tier 2 절(Tier 2-D 포함) diff 0 ─────────────────────
#    B 만 대본 찾기에 ~/.codex/plugins 를 더 본다(다른 하네스용) — 그 한 낱말만 지우고 견준다.
DIFF_TIER2=$(diff <(extract_tier2 "$A") <(extract_tier2 "$B" | sed 's# "$HOME/.codex/plugins"##g'))
if [ -z "$DIFF_TIER2" ] && [ -n "$(extract_tier2 "$A")" ]; then
  pass "copy-parity-tier2 (A/B diff 0 · B 의 ~/.codex/plugins 한 낱말 제외)"
else
  fail "copy-parity-tier2" "A/B Tier 2 section differs: ${DIFF_TIER2}"
fi

# ── 사본 정합: Phase 2.5-B 의 CLI 역링크 줄 동일(KM_OBSIDIAN_CLI=on 일 때만 도는 줄) ───────────
LINE_A=$("$GREP" -F 'backlinks file="$STEM" format=json' "$A")
LINE_B=$("$GREP" -F 'backlinks file="$STEM" format=json' "$B")
if [ "$LINE_A" = "$LINE_B" ] && [ -n "$LINE_A" ]; then
  pass "copy-parity-25b-insert"
else
  fail "copy-parity-25b-insert" "A='${LINE_A}' B='${LINE_B}'"
fi

# ── Tier 1 contract anchors(1.8.1): origin/master 대비 diff 는 INFO(FAIL 아님) + 앵커 6개 + 미끼 0 ──
extract_tier1() {
  awk '/^### Tier 1 — GraphRAG/{flag=1} /^### Tier 2 — Obsidian CLI/{flag=0} flag' "$1"
}
TIER1_TXT=$(extract_tier1 "$A")
if git rev-parse --verify -q origin/master >/dev/null 2>&1; then
  TIER1_DIFF_LINES=$(diff <(git show origin/master:"$A" | extract_tier1 /dev/stdin) <(printf '%s\n' "$TIER1_TXT") | "$GREP" -c '^[<>]')
  echo "INFO tier1-diff-vs-origin/master = ${TIER1_DIFF_LINES} lines (1.8.1 L1-a 의도 변경 — FAIL 아님)"
else
  echo "SKIP tier1-diff — origin/master not resolvable in this checkout"
fi
for anchor in 'gr_fetch()' 'GRAPHRAG_STATE=' '--max-time 60' 'ENDPOINT_SWITCHED' 'T1_QUERY=' 'tier1-query.txt'; do
  n=$(printf '%s\n' "$TIER1_TXT" | "$GREP" -c -F -- "$anchor")
  [ "$n" -ge 1 ] && pass "tier1-contract (${anchor} = ${n})" || fail "tier1-contract" "${anchor} expected ≥1, got ${n}"
done
n=$(printf '%s\n' "$TIER1_TXT" | "$GREP" -c 'ZZQXTIER1'); [ "$n" -eq 0 ] && pass "decoy-ZZQXTIER1 (tier1 = 0)" || fail "decoy-ZZQXTIER1" "expected 0, got ${n}"

# ── 라이브 스모크 (31 §3) — OBSIDIAN_CLI 있음 + KM_TEST_VAULT 지정 시만 ─
CLI="/Applications/Obsidian.app/Contents/MacOS/obsidian-cli"
VAULT="${KM_TEST_VAULT:-}"
if [ -x "$CLI" ] && [ -n "$VAULT" ]; then
  OUT1=$("$CLI" search query="GraphRAG" vault="$VAULT" format=json limit=3); RC1=$?
  [ "$RC1" -eq 0 ] && [ -n "$OUT1" ] && pass "smoke-1-search" || fail "smoke-1-search" "rc=$RC1 bytes=${#OUT1}"

  OUT2=$("$CLI" backlinks file="MOC-Map" vault="$VAULT" format=json); RC2=$?
  FIRST2="${OUT2:0:1}"
  [ "$RC2" -eq 0 ] && [ -n "$OUT2" ] && [ "$FIRST2" = "[" ] && pass "smoke-2-backlinks" || fail "smoke-2-backlinks" "rc=$RC2 bytes=${#OUT2} first='${FIRST2}'"

  OUT3=$("$CLI" links file="MOC-Map" vault="$VAULT"); RC3=$?
  [ "$RC3" -eq 0 ] && [ -n "$OUT3" ] && pass "smoke-3-links" || fail "smoke-3-links" "rc=$RC3 bytes=${#OUT3}"

  OUT4=$("$CLI" properties file="MOC-Map" vault="$VAULT" format=json); RC4=$?
  FIRST4="${OUT4:0:1}"
  [ "$RC4" -eq 0 ] && [ "$FIRST4" = "{" ] && pass "smoke-4-properties" || fail "smoke-4-properties" "rc=$RC4 first='${FIRST4}'"

  OUT5=$("$CLI" search:context query="GraphRAG" vault="$VAULT" limit=3); RC5=$?
  [ "$RC5" -eq 0 ] && [ -n "$OUT5" ] && pass "smoke-5-search-context" || fail "smoke-5-search-context" "rc=$RC5 bytes=${#OUT5}"

  DECOY6="ZZQX$(date +%s)R${RANDOM}"  # 런타임 무작위 — 고정 리터럴은 spec note 에 실려 vault 에 존재하게 됨(2026-09-07 자기오염)
  OUT6=$("$CLI" search query="$DECOY6" vault="$VAULT" format=json); RC6=$?
  if [ "$RC6" -eq 0 ] && [ "$OUT6" = "No matches found." ]; then
    pass "smoke-6-decoy-no-matches"
  else
    fail "smoke-6-decoy-no-matches" "rc=$RC6 out='${OUT6}'"
  fi

  OUT7=$("$CLI" tags vault="$VAULT" counts format=json); RC7=$?
  FIRST7="${OUT7:0:1}"
  [ "$RC7" -eq 0 ] && [ "$FIRST7" = "[" ] && pass "smoke-7-tags-counts" || fail "smoke-7-tags-counts" "rc=$RC7 first='${FIRST7}'"

  OUT8=$("$CLI" search query="tag:graphrag" vault="$VAULT" format=json limit=50); RC8=$?
  TOTAL8=$(printf '%s' "$OUT8" | python3 -c 'import json,sys
try:
    print(len(json.load(sys.stdin)))
except Exception:
    print(0)' 2>/dev/null)
  [ "$RC8" -eq 0 ] && [ -n "$TOTAL8" ] && [ "$TOTAL8" -ge 1 ] && pass "smoke-8-tag-search-total" || fail "smoke-8-tag-search-total" "rc=$RC8 total=${TOTAL8}"

  # ── 31 §7 v1.3: 1단 규칙 확장 파이프라인 스모크 — 노트 1건(MOC-Map) ①~⑤ ──
  P1=$("$CLI" properties file="MOC-Map" vault="$VAULT" format=json); RCP1=$?
  [ "$RCP1" -eq 0 ] && [ -n "$P1" ] && pass "smoke-9-rule-prop" || fail "smoke-9-rule-prop" "rc=$RCP1 bytes=${#P1}"

  P2=$("$CLI" backlinks file="MOC-Map" vault="$VAULT" format=json); RCP2=$?
  [ "$RCP2" -eq 0 ] && [ -n "$P2" ] && pass "smoke-10-rule-backlinks" || fail "smoke-10-rule-backlinks" "rc=$RCP2 bytes=${#P2}"

  P3=$("$CLI" links file="MOC-Map" vault="$VAULT"); RCP3=$?
  [ "$RCP3" -eq 0 ] && [ -n "$P3" ] && pass "smoke-11-rule-links" || fail "smoke-11-rule-links" "rc=$RCP3 bytes=${#P3}"

  P4=$("$CLI" search:context query="MOC" vault="$VAULT" format=json limit=3); RCP4=$?
  [ "$RCP4" -eq 0 ] && [ -n "$P4" ] && pass "smoke-12-rule-ctx" || fail "smoke-12-rule-ctx" "rc=$RCP4 bytes=${#P4}"

  P1_TAG=$(printf '%s' "$P1" | python3 -c 'import json,sys
try:
    d = json.load(sys.stdin)
    tags = d.get("tags") if isinstance(d, dict) else None
    print(tags[0] if tags else "")
except Exception:
    print("")' 2>/dev/null)
  if [ -n "$P1_TAG" ]; then
    P5=$("$CLI" search query="tag:${P1_TAG}" vault="$VAULT" format=json limit=20); RCP5=$?
    [ "$RCP5" -eq 0 ] && [ -n "$P5" ] && pass "smoke-13-rule-tag" || fail "smoke-13-rule-tag" "rc=$RCP5 bytes=${#P5}"
  else
    echo "SKIP smoke-13-rule-tag — MOC-Map properties.tags empty"
  fi
else
  echo "SKIP live-smoke — OBSIDIAN_CLI not found/executable at ${CLI}, or KM_TEST_VAULT not set (run: KM_TEST_VAULT=<vault name> bash $0)"
fi

echo "----"
echo "PASS_COUNT=${PASS_COUNT} FAIL_COUNT=${FAIL_COUNT}"
if [ "$FAIL_COUNT" -eq 0 ]; then
  exit 0
else
  exit 1
fi
