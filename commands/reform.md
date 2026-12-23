---
description: 대량 변형 — plan(dry-run) 기본, apply 명시 시 이동·프론트매터·링크 일괄 + git 스냅샷·롤백 · check = 링크 게이트 · 이럴 때(한) — km reform / 볼트 폴더 재편 / 노트 일괄 이동 / 깨진 링크 점검 · when (en) — km reform / reorganize vault / bulk move notes / audit broken links
allowedTools: Read, Write, Bash, Glob, Grep
---

# /km:reform — 대량 변형 (plan/apply/check)

$ARGUMENTS

> **엔진 인용 계약**: 이 커맨드는 이동·frontmatter·링크 수정 로직을 새로 구현하지 않는다. `apply` ② 단계는 `${CLAUDE_PLUGIN_ROOT}/skills/km-archive-reorganization.md`(이동 — Mode R)와 `${CLAUDE_PLUGIN_ROOT}/skills/km-batch-python.md`(frontmatter·links)의 기존 절차를 그대로 따른다. 여기서 하는 일은 그 절차를 순서대로 호출하고, 실행 전후로 스냅샷·감사·게이트를 배선하는 것뿐이다.

## 0. 문법

```
/km:reform <plan|apply|move|frontmatter|links|check> [경로|계획서]
```

- **인자 없음 = `plan`**(vault 전체를 대상으로 계획서만 만든다).
- `move`·`frontmatter`·`links` = 그 유형 하나만 다루는 `plan` 단축이다(예: `/km:reform move` → 이동 대상만 계획서에 담는다). `apply` 는 항상 먼저 만든 `plan` 산출물(계획서)을 인자로 받는다.
- `VAULT_PATH` 는 `commands/search.md` Phase -1 과 동일 규칙으로 정한다(추측 ❌ — `km-config.json` → `obsidian.json` `"open": true` 판정 → 그래도 없으면 사용자에게 1회 질문). 플러그인 폴더 = `${CLAUDE_PLUGIN_ROOT}`(Claude Code 가 이 명령 글의 그 글자를 지금 쓰는 판의 절대 경로로 바꿔 넣는다) — 대본·스킬 문서는 모두 이 폴더 아래에서 읽고, `~/.claude/plugins/cache` 를 뒤져 다른 판 폴더를 고르지 않는다(옛 판 폴더가 남은 기계에서 옛 대본을 읽던 문제 · 12-16 실측).
- 아래 절의 bash 블록은 `$VAULT_PATH`·(있다면) `$ARGUMENTS` 두 값이 이미 정해져 있다고 가정한다. 블록의 `PLUGIN_ROOT="${CLAUDE_PLUGIN_ROOT}"` 는 고치지 않고 그대로 친다(셸 변수는 Bash 호출 사이에 안 남는다).

> **뺀 폴더(`/km:index exclude`)도 대상에 든다**: 이 명령은 뺀 폴더를 거르지 않는다. 볼트 설정의 `search.excludeDirs` 에 적힌 폴더가 대상에 들면, 계획서의 «대상»에 그 폴더 이름과 노트 수를 따로 적어 사용자가 보게 한다. 목록은 ⑦ 블록의 앞 세 줄로 `KM_INDEX` 를 정한 뒤 `python3 -I -B "$KM_INDEX" exclude list --vault "$VAULT_PATH"` 로 본다(설정 파일을 통째로 열지 않는다).

## 1. plan (dry-run · 쓰기 = 계획서 1개뿐)

입력은 `_meta/KM-DESIGN.md` §G(있으면) 또는 사용자 서술이다. 이 단계는 **노트·폴더를 건드리지 않는다** — vault 안에서 쓰는 파일은 계획서 1개뿐이다.

```bash
TS=$(date +%Y%m%d-%H%M%S)
SOURCE="${VAULT_PATH}/_meta/KM-DESIGN.md"
if [ -f "$SOURCE" ]; then SOURCE_DESC="$SOURCE (§G)"; else SOURCE_DESC="사용자 서술(대화 맥락) — $SOURCE 없음"; fi
PLAN="${VAULT_PATH}/_meta/REFORM-PLAN-${TS}.md"
mkdir -p "${VAULT_PATH}/_meta"

# 대상 계수(근사) — move|frontmatter|links 로 좁혀 부르면 그 유형 범위만 센다.
TARGET_COUNT=$(find "$VAULT_PATH" -name '*.md' -not -path '*/_meta/*' | wc -l | tr -d ' ')
LINK_COUNT=$(grep -rho '\[\[[^]]*\]\]' "$VAULT_PATH" --include='*.md' 2>/dev/null | wc -l | tr -d ' ')

# 헤더는 변수로 우회한다(heredoc 안 리터럴 '## ' 가 바깥 절 목차 grep 을 오염시키지 않게).
SEC_TARGET="## 대상"; SEC_LINK="## 예상 링크 영향"; SEC_ROLLBACK="## 롤백 방법"; SEC_ETA="## 소요 예측"

cat > "$PLAN" <<EOF
---
schema_version: km-reform-plan-v1
source: ${SOURCE_DESC}
created: $(date +%F)
---

# Reform Plan — ${TS}

${SEC_TARGET}
- 파일 수(근사, .md 전체 — 유형 지정 시 해당 범위만): ${TARGET_COUNT}
- 변경 유형: ${ARGUMENTS:-plan(전체)}

${SEC_LINK}
- 현재 wikilink 총량(근사): ${LINK_COUNT}
- 예상 깨짐 수: 이동 대상 파일명을 위 근사값에서 별도로 grep 해 채운다(노트·폴더는 이 단계에서 건드리지 않는다)

${SEC_ROLLBACK}
- apply 는 커밋하지 않은 것이 없을 때만 시작하고, 시작하기 전에 태그를 남긴다. 되돌리기 → \`git -C "$VAULT_PATH" reset --hard km-reform-pre-<ts>\`(그 뒤에 새로 쓰거나 고친 것도 함께 사라진다)

${SEC_ETA}
- 범위: 파일 수 기준 대략(정확한 단일 수치 금지 — 범위로만 제시)
EOF
echo "저장: $PLAN"
```

## 2. apply <계획서> (사용자 「apply」 명시 시만)

`/km:reform apply <계획서>` — 대화에서 사용자가 "apply" 를 명시했을 때만 실행한다. `<계획서>` 는 §1 로 만든 `_meta/REFORM-PLAN-<ts>.md` 다.

### ① 스냅샷

```bash
[ -d "$VAULT_PATH" ] || { echo "볼트 폴더를 모릅니다 — 이 블록 맨 앞에 VAULT_PATH='<볼트 폴더>' 를 적고 다시 치세요. 아직 아무것도 바꾸지 않았습니다."; exit 1; }
# 토큰이 들어 있을 수 있는 설정 파일은 커밋하라고 이끌지 않는다(자세한 것은 docs/guide.ko.md 한 곳에)
km_tokens() { printf '%s\n' "커밋하면 안 되는 파일(토큰이 들어 있을 수 있음): ${1:-km-config.json .mcp.json}" "그 파일이 있는 폴더의 .gitignore 에 km-config*.json 과 .mcp*.json 을 한 줄씩 적고, 그 .gitignore 는 커밋하세요." "이미 git 에 들어 있는 파일이면 그것만으로는 안 빠집니다 — KM README 의 «자세한 사용 안내» → «토큰 파일 관리»를 보세요."; }
if ! git -C "$VAULT_PATH" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "vault 가 git 이 아닙니다 — git -C \"$VAULT_PATH\" init 을 하고 지금 노트를 커밋한 뒤 apply 를 다시 실행하세요. 스냅샷 없이 apply 는 진행하지 않습니다."
  km_tokens
  exit 1
fi
km_git() { git -C "$VAULT_PATH" -c core.quotepath=off "$@"; }
# 커밋하지 않은 것이 하나라도 있으면 멈춘다(새로 만든 노트도 센다). 빼고 보는 것 = 이 명령이 만든 계획서와 리포트 · Obsidian 이 늘 고쳐 쓰는 창 배치 파일
LEFT="$(km_git status --porcelain --untracked-files=all -- ':/' ':(exclude,glob)_meta/REFORM-*.md' ':(exclude,glob).obsidian/workspace*.json')" || { echo "git 상태를 읽지 못해 멈춥니다 — 아직 아무것도 바꾸지 않았습니다."; exit 1; }
if [ -n "$LEFT" ]; then
  echo "커밋하지 않은 것이 $(printf '%s\n' "$LEFT" | wc -l | tr -d ' ')개 있어 멈춥니다 — 먼저 커밋한 뒤 apply 를 다시 실행해 주세요. 아직 아무것도 바꾸지 않았습니다. (앞 20개)"
  printf '%s\n' "$LEFT" | head -20
  TOKENS="$(printf '%s\n' "$LEFT" | grep -vE '^(D | D) ' | grep -E '(^.. "?|/|-> "?)(km-config|\.mcp)[^/]*\.json"?$' | cut -c4- | tr '\n' ' ')"   # 목록이 20개에서 잘려도 이 파일들은 따로 말한다(git 에서 빼는 중인 것은 말고)
  [ -z "$TOKENS" ] || km_tokens "$TOKENS"
  exit 1
fi
# git 이 고침을 보지 않게 해 둔 파일(assume-unchanged)은 위 목록에 안 나오지만, 되돌리면 커밋한 내용으로 바뀐다. 빼고 보는 것은 위와 같다
HIDDEN="$(km_git ls-files -v -- ':/' ':(exclude,glob)_meta/REFORM-*.md' ':(exclude,glob).obsidian/workspace*.json' | sed -n 's/^h //p')"
if [ -n "$HIDDEN" ]; then
  echo "git 이 고침을 보지 않게 해 둔 파일(assume-unchanged)이 $(printf '%s\n' "$HIDDEN" | wc -l | tr -d ' ')개 있어 멈춥니다 — 그대로 두면 되돌릴 때 고친 것이 사라질 수 있습니다. 아직 아무것도 바꾸지 않았습니다. (앞 20개)"
  printf '%s\n' "$HIDDEN" | sed -n '1,20p'
  echo "볼트 폴더에서 git update-index --no-assume-unchanged -- '<파일>' 로 표시를 풀고, 남은 것이 있으면 커밋한 뒤 apply 를 다시 실행해 주세요."
  TOKENS="$(printf '%s\n' "$HIDDEN" | grep -E '(^"?|/)(km-config|\.mcp)[^/]*\.json"?$' | tr '\n' ' ')"
  [ -z "$TOKENS" ] || km_tokens "$TOKENS"
  exit 1
fi
# 계획서와 리포트를 먼저 커밋해 둔다 — 그래야 되돌릴 때 함께 사라지지 않는다
if [ -n "$(km_git status --porcelain --untracked-files=all -- ':(glob)_meta/REFORM-*.md')" ]; then
  km_git add -- ':(glob)_meta/REFORM-*.md' && km_git commit -q -m "km-reform: 계획서와 리포트" || { echo "계획서를 커밋하지 못해 멈춥니다 — 노트는 아직 바꾸지 않았습니다."; exit 1; }
fi
KM_NOTES="${CLAUDE_PLUGIN_ROOT}/scripts/km_reform_notes.py"
[ -f "$KM_NOTES" ] || KM_NOTES=".claude/scripts/km_reform_notes.py"
[ -f "$KM_NOTES" ] || KM_NOTES="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/km/*/scripts/km_reform_notes.py 2>/dev/null | sort -V | tail -1)"
LEFTOUT="$(python3 -I -B "$KM_NOTES" left-out --vault "$VAULT_PATH")" || { echo "되돌려도 돌아오지 않는 노트가 있는지 확인하지 못해 멈춥니다 — 노트는 아직 바꾸지 않았습니다. (python3 과 km_reform_notes.py 가 있어야 합니다)"; exit 1; }
TS=$(date +%Y%m%d-%H%M%S)
km_git tag "km-reform-pre-$TS" || { echo "태그를 만들지 못해 멈춥니다 — 노트는 아직 바꾸지 않았습니다."; exit 1; }
echo "스냅샷: km-reform-pre-$TS"
echo "정리하는 동안에는 노트를 고치지 마세요 — 되돌리면 그동안 고친 것도 함께 사라집니다."
[ -z "$LEFTOUT" ] || printf '%s\n' "$LEFTOUT"
```

- 멈추면 찍힌 까닭과 목록을 그대로 보여 주고 끝낸다. 대신 커밋하거나 `git stash` 로 치워 두지 않는다 — 무엇을 커밋할지는 사용자가 정한다.
- «커밋하면 안 되는 파일» 줄이 나왔으면 그 아래 두 줄까지 빠짐없이 보여 준다. 토큰이 들어 있는지 보려고 그 파일을 열지 않는다.
- «정리하는 동안에는 노트를 고치지 마세요» 줄은 ② 를 시작하기 전에 그대로 보여 준다.
- «이번 정리에서 뺍니다»가 나왔으면 그 줄과 목록을 보여 주고, ② 의 대상에서 뺀다. 따로 묻지 않는다.
- 뒤 블록의 `TS` 는 여기서 찍힌 `km-reform-pre-` 뒤의 글자다. 셸 변수는 Bash 호출 사이에 안 남으니 그 블록 맨 앞에 `VAULT_PATH=…` 와 `TS=…` 를 다시 적는다.

### ② 엔진

- ① 이 «뺍니다»라고 한 노트는 옮기지도 고치지도 않는다. 20개가 넘으면 그 아래 찍힌 «빼는 노트 전부 보기» 명령으로 목록(볼트 기준 경로)을 뽑아 대상에서 뺀다.
- 옮길 자리에 같은 이름의 노트가 있으면 옮기지 않는다. 덮어쓰면 한쪽이 사라진다. 맥과 윈도우에서는 대소문자만 다른 이름도 같은 파일이다. 어느 길로 옮기든 같다. 안 옮긴 노트의 이름은 `--dry-run` 결과와 리포트에 적어 보여 준다.
- `move`: `${CLAUDE_PLUGIN_ROOT}/skills/km-archive-reorganization.md` Phase R4 "실행 순서"(스크립트 생성 → `--dry-run` → 사용자 승인 → 실행+즉시 커밋 → spot-check)를 그대로 따른다. 소량이면 같은 스킬 "개별 파일 이동(소량, 비배치)" 절의 CLI → MCP → `mv` 폴백 순서를 쓴다.
- `frontmatter`·`links`: `${CLAUDE_PLUGIN_ROOT}/skills/km-batch-python.md` 5단계(스크립트 생성 → `--dry-run` 실행 → 사용자 승인 → 실행+즉시 커밋 → spot-check)를 그대로 따른다.
- 이 커맨드는 이동·수정 로직 자체를 새로 구현하지 않는다 — 위 두 스킬의 기존 절차를 그대로 호출한다.

### ③ km-link-audit 1회

`${CLAUDE_PLUGIN_ROOT}/skills/km-link-audit.md` Phase 1~3(전체 노트 스캔 → 연결 그래프 → 문제점 식별)을 1회 실행해, 이번 적용으로 새로 생긴 고아 노트·깨진 링크·단방향 링크를 파악한다. 결과는 ⑤ 리포트의 "감사 결과"에 옮겨 적는다.

### ③-1 사라진 노트 확인

정리 전 노트가 지금 볼트에 있는지 이름이 아니라 내용으로 센다. 노트마다 «그대로 · 내용이 바뀜 · 글이 사라짐 · 확인하지 못함» 가운데 하나가 된다. 아무것도 바꾸지 않는다. 맨 앞에 `VAULT_PATH=…` 와 `TS=…` 두 값만 적고, 나머지는 고치지 않고 친다.

```bash
[ -d "$VAULT_PATH" ] || { echo "볼트 폴더를 모릅니다 — 이 블록 맨 앞에 VAULT_PATH='<볼트 폴더>' 를 적고 다시 치세요."; exit 1; }
KM_NOTES="${CLAUDE_PLUGIN_ROOT}/scripts/km_reform_notes.py"
[ -f "$KM_NOTES" ] || KM_NOTES=".claude/scripts/km_reform_notes.py"
[ -f "$KM_NOTES" ] || KM_NOTES="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/km/*/scripts/km_reform_notes.py 2>/dev/null | sort -V | tail -1)"
python3 -I -B "$KM_NOTES" count --vault "$VAULT_PATH" --tag "km-reform-pre-${TS}"
case $? in 0|3) ;; *) echo "노트를 세지 못했습니다 — 모두 있다는 뜻이 아닙니다." ;; esac
```

- 찍힌 글을 그대로 보여 주고 ⑤ 리포트에도 옮긴다. «이름 전부 보기» 줄이 나왔으면 그 명령을 쳐서 모두 리포트에 적는다.
- 노트 이름이 찍히면(«글이 사라진 노트» · «확인하지 못한 노트» · «살펴볼 노트») 되돌릴지 묻는다. 정리가 일부러 지우거나 합친 노트면 그렇다고 함께 말한다. 하나만 되찾겠다고 하면 찍힌 명령을 치고, 모두 되돌리겠다고 하면 ⑥ 으로 간다.
- «확인하지 못한 노트»는 사라졌다고도 남아 있다고도 하지 않는다. 정리 전 글을 보자고 하면 `git -C "$VAULT_PATH" show "km-reform-pre-${TS}:./<노트 경로>"` 로 보여 준다.
- «모두 있습니다»는 모든 노트가 글자까지 그대로일 때만 찍힌다. 그 줄이 없으면 모두 있다고 말하지 않고, 찍힌 수를 그대로 말한다. 세지 못했으면 세지 못했다고 말한다.

### ④ 링크 게이트

```bash
[ -d "$VAULT_PATH" ] || { echo "볼트 폴더를 모릅니다 — 이 블록 맨 앞에 VAULT_PATH='<볼트 폴더>' 를 적고 다시 치세요."; exit 2; }
PLUGIN_ROOT="${CLAUDE_PLUGIN_ROOT}"
[ -f "$PLUGIN_ROOT/scripts/km_link_gate.py" ] || PLUGIN_ROOT="$(ls -d "$HOME"/.claude/plugins/cache/*/km/*/scripts/km_link_gate.py 2>/dev/null | sort -V | tail -1 | sed 's#/scripts/km_link_gate.py$##')"   # 바꿔 넣지 않는 하네스만 — 가장 새 판
python3 "$PLUGIN_ROOT/scripts/km_link_gate.py" "$VAULT_PATH"
GATE_EXIT=$?
if [ "$GATE_EXIT" -eq 0 ]; then
  echo "exit 0 = 통과 — 리포트에 PASS 기록"
elif [ "$GATE_EXIT" -eq 1 ]; then
  echo "exit 1 = apply 실패 처리 — 미통과 표를 리포트에 기재하고 ⑥ 롤백을 안내한다"
  python3 "$PLUGIN_ROOT/scripts/km_link_gate.py" "$VAULT_PATH" --json
elif [ "$GATE_EXIT" -eq 2 ]; then
  echo "exit 2 = 측정 불가 — 통과 취급 ❌. 사유를 표시하고 정지한다"
  exit 2
fi
```

### ⑤ 리포트

```bash
[ -d "$VAULT_PATH" ] || { echo "볼트 폴더를 모릅니다 — 이 블록 맨 앞에 VAULT_PATH='<볼트 폴더>' 를 적고 다시 치세요."; exit 1; }
REPORT="${VAULT_PATH}/_meta/REFORM-REPORT-${TS}.md"
# 헤더는 변수로 우회한다(heredoc 안 리터럴 '## ' 가 바깥 절 목차 grep 을 오염시키지 않게).
SEC_CHANGES="## 변경 목록"; SEC_AUDIT="## 감사 결과 (km-link-audit)"; SEC_GATE="## 게이트 결과"
cat > "$REPORT" <<EOF
---
schema_version: km-reform-report-v1
snapshot: km-reform-pre-${TS}
end_commit: $(git -C "$VAULT_PATH" diff --quiet HEAD -- ':/' ':(exclude).obsidian' && git -C "$VAULT_PATH" rev-parse HEAD)
gate_exit: ${GATE_EXIT}
created: $(date +%F)
---

# Reform Report — ${TS}

${SEC_CHANGES}
(② 엔진 실행 로그에서 채운다 — move/frontmatter/links 별 변경 파일 수)

${SEC_AUDIT}
(③ 단계 결과 요약 — 고아 노트·깨진 링크·단방향 링크 · ③-1 이 찍은 글 그대로)

${SEC_GATE}
- exit: ${GATE_EXIT} (0=통과 · 1=apply 실패 처리 · 2=측정 불가 — 통과 취급 ❌)
- 미통과 노트: exit 1 일 때 위 --json 출력의 failed 배열을 표로 옮긴다
EOF
echo "저장: $REPORT"
```

### ⑤-1 GitHub 별 묻기 (한 번만)

apply 가 리포트까지 끝난 **뒤** `${CLAUDE_PLUGIN_ROOT}/skills/km-star-prompt.md` 순서대로 GitHub 별을 예/아니오로 한 번 묻는다 — 전에 답했거나(셋업 포함) 이미 눌렀으면 묻지 않고, **예**일 때만 사용자 gh 로그인으로 누른다. 결과 보고 글 속에 섞지 않는다.

### ⑥ 롤백

먼저 무엇이 사라지는지 보여 준다. 이 블록은 아무것도 바꾸지 않는다. 고치지 않고 친다.

```bash
[ -d "$VAULT_PATH" ] || { echo "볼트 폴더를 모릅니다 — 이 블록 맨 앞에 VAULT_PATH='<볼트 폴더>' 를 적고 다시 치세요."; exit 1; }
km_git() { git -C "$VAULT_PATH" -c core.quotepath=off "$@"; }
TAG="km-reform-pre-${TS}"; REPORT="${VAULT_PATH}/_meta/REFORM-REPORT-${TS}.md"
km_git rev-parse -q --verify "refs/tags/$TAG" >/dev/null || { echo "$TAG 태그가 없습니다 — 되돌리지 않습니다. 있는 태그:"; km_git tag -l 'km-reform-pre-*'; exit 1; }
DONE="$(sed -n 's/^end_commit: //p' "$REPORT" 2>/dev/null)"; km_git merge-base --is-ancestor "${DONE:-없음}" HEAD 2>/dev/null || DONE=""   # 정리가 끝난 커밋(리포트에 적힌 것) — 지금 기록에 없으면 모르는 것으로 본다
set -- ':/' ':(exclude,glob)_meta/REFORM-*.md' ':(exclude).obsidian' ':(exclude).trash' ':(top,exclude,glob)**/.team-os/**' ':(top,exclude,glob)**/.DS_Store'   # 정리가 만든 계획서 · 리포트와 숨은 파일은 세지 않는다
ROOT="$(km_git rev-parse --show-toplevel)" && DURING="$(km_git diff --raw --no-abbrev --no-renames "$TAG" "${DONE:-HEAD}" -- "$@")" && LATER="$(km_git diff -M100% --diff-filter=dr --name-only "${DONE:-HEAD}" -- "$@")" && CHANGED="$(km_git diff -M100% --diff-filter=dr --name-only "$TAG" "${DONE:-HEAD}" -- "$@")" || { echo "무엇이 사라지는지 확인하지 못해 멈춥니다 — 아무것도 바꾸지 않았습니다."; exit 1; }
GONE="$( {
  # 정리하는 동안 새로 생긴 노트 — 내용이나 이름이 같은 옛 노트가 있으면 옮긴 것으로 보고 뺀다
  printf '%s\n' "$DURING" | LC_ALL=C awk -F'\t' '{ split($(1), a, " "); n = $(2); sub(/.*\//, "", n) }
    a[5] == "D" { was[a[3]]; left[n]++ }
    a[5] == "A" { p[++c] = $(2); h[c] = a[4]; m[c] = n; born[n]++ }
    END { for (i = 1; i <= c; i++) if (!(h[i] in was) && born[m[i]] > left[m[i]]) print p[i] }'
  # 그 뒤에 새로 쓰거나 고친 것
  printf '%s\n' "$LATER"
  # 옮기고 빈 옛 자리에 새로 만든 것 — 되돌리면 옛 노트가 덮어쓴다
  km_git diff --cached -z --no-renames --diff-filter=D --name-only "$TAG" -- "$@" | while IFS= read -r -d '' F; do
    [ -f "$ROOT/$F" ] && ! km_git cat-file blob "${TAG}:${F}" | cmp -s - "$ROOT/$F" && printf '%s\n' "$F"
  done
} | LC_ALL=C grep . | LC_ALL=C sort -u)"
CHANGED="$(printf '%s\n' "$GONE" "$GONE" "$CHANGED" | LC_ALL=C sort | LC_ALL=C uniq -u)"   # 정리하는 동안 내용이 바뀐 것(옮기기만 한 것은 안 나온다) — 위에서 이미 센 것은 뺀다
[ -n "$GONE$CHANGED" ] || echo "이 되돌리기로 사라지는 노트: 없음"
[ -z "$GONE" ] || { echo "이 되돌리기로 사라지는 노트 $(printf '%s\n' "$GONE" | wc -l | tr -d ' ')개 — 정리를 시작한 뒤에 새로 만들었거나 고친 것입니다(첨부 파일 포함 · 앞 20개)"; printf '%s\n' "$GONE" | sed -n '1,20p'; }
[ -z "$CHANGED" ] || { echo "정리하는 동안 내용이 바뀐 노트 $(printf '%s\n' "$CHANGED" | wc -l | tr -d ' ')개 — 정리가 고친 것인지 직접 고친 것인지 가리지 못합니다(앞 20개)"; printf '%s\n' "$CHANGED" | sed -n '1,20p'; }
[ -n "$DONE" ] || [ -z "$(km_git log --oneline -1 "$TAG..HEAD")" ] || { echo "정리가 끝난 때를 알 수 없어, 정리한 뒤에 고쳐 커밋한 노트도 «정리하는 동안 내용이 바뀐 노트»로 셉니다. 정리를 시작한 뒤의 커밋(앞 20개)"; km_git log --oneline -20 "$TAG..HEAD"; }
```

- 찍힌 글을 그대로 보여 주고 되돌릴지 묻는다. «없음»일 때도 똑같이 묻는다. 사용자가 되돌리겠다고 할 때만 되돌린다.
- 남기고 싶은 노트가 있다고 하면 먼저 볼트 밖에 복사해 둔다. 정리가 새로 만든 목차 노트도 목록에 나온다 — 그렇다고 말해 준다.
- 커밋하지 않은 새 노트는 되돌려도 그대로 남으므로 세지 않는다. 옮기고 빈 옛 자리에 새로 만든 것은 덮여서 사라지므로 센다.

```bash
[ -d "$VAULT_PATH" ] || { echo "볼트 폴더를 모릅니다 — 이 블록 맨 앞에 VAULT_PATH='<볼트 폴더>' 를 적고 다시 치세요."; exit 1; }
git -C "$VAULT_PATH" reset --hard "km-reform-pre-${TS}"
```

- 되돌리기는 언제나 이 태그 하나다. apply 를 시작하기 바로 전의 모습으로 돌아가고, 계획서는 남는다.
- 이미 push 했으면 원격 저장소에는 그대로 남는다. 그렇다고 알려 준다.
- 전에 만든 다른 태그로 되돌릴 때는, `km-config.json` 을 git 에서 빼기 전의 태그면 그 파일이 옛 내용으로 바뀐다. 먼저 볼트 밖에 사본을 두라고 알려 준다.

롤백했으면 그 뒤에 ⑦ 블록을 1회 더 친다(색인을 되돌린 볼트에 맞춘다).

### ⑦ 로컬 본문 색인 자동 갱신 (apply 끝 1회 · ⑥ 롤백 뒤 1회 · 2.0)

이동·이름·링크가 바뀐 노트가 `/km:search` 의 로컬 본문 색인(SQLite)에 맞게 들어가게 한다. ④ 게이트가 exit 2 로 멈췄으면 치지 않는다. 색인을 만들어 두지 않은 사용자는 아무것도 지어지지 않는다(`skip(missing)`). 있으면 뒤에서 새로 고치고 곧바로 돌아온다 — 뺀 폴더(`/km:index exclude`)는 그대로 뺀다. Obsidian 앱·CLI·모델을 부르지 않는다. 아래 블록을 고치지 않고 친다.

```bash
KM_INDEX="${CLAUDE_PLUGIN_ROOT}/scripts/km_index.py"
[ -f "$KM_INDEX" ] || KM_INDEX=".claude/scripts/km_index.py"
[ -f "$KM_INDEX" ] || KM_INDEX="$(ls -d "$HOME"/.claude/plugins/cache/*/km/*/scripts/km_index.py 2>/dev/null | sort -V | tail -1)"
if [ -f "$KM_INDEX" ]; then python3 -I -B "$KM_INDEX" rebuild --if-exists --background --vault "${VAULT_PATH:-}" --config ./km-config.json; else echo "INDEX_REFRESH=skip(no-script)"; fi
```

보고 끝에 한 줄: `INDEX_REFRESH=started` → «로컬 본문 색인: 뒤에서 새로 고치는 중» · `queued` → «로컬 본문 색인: 이미 고치는 중 — 끝나면 한 번 더» · `skip(missing)` → 적지 않는다 · 그 밖의 `skip(…)`·`error` → 그 줄 그대로. plan · check 는 볼트를 바꾸지 않으므로 치지 않는다.

## 3. check

apply 없이 게이트만 돈다. ④ 명령을 단독으로 실행한다.

```bash
[ -d "$VAULT_PATH" ] || { echo "볼트 폴더를 모릅니다 — 이 블록 맨 앞에 VAULT_PATH='<볼트 폴더>' 를 적고 다시 치세요."; exit 2; }
PLUGIN_ROOT="${CLAUDE_PLUGIN_ROOT}"
[ -f "$PLUGIN_ROOT/scripts/km_link_gate.py" ] || PLUGIN_ROOT="$(ls -d "$HOME"/.claude/plugins/cache/*/km/*/scripts/km_link_gate.py 2>/dev/null | sort -V | tail -1 | sed 's#/scripts/km_link_gate.py$##')"   # 바꿔 넣지 않는 하네스만 — 가장 새 판
python3 "$PLUGIN_ROOT/scripts/km_link_gate.py" "$VAULT_PATH"
```

일부 노트만 검사하고 싶으면 `--notes` 로 쉼표 목록을 준다(지정 시 `--exclude` 는 무시된다):

```bash
[ -d "$VAULT_PATH" ] || { echo "볼트 폴더를 모릅니다 — 이 블록 맨 앞에 VAULT_PATH='<볼트 폴더>' 를 적고 다시 치세요."; exit 2; }
PLUGIN_ROOT="${CLAUDE_PLUGIN_ROOT}"
[ -f "$PLUGIN_ROOT/scripts/km_link_gate.py" ] || PLUGIN_ROOT="$(ls -d "$HOME"/.claude/plugins/cache/*/km/*/scripts/km_link_gate.py 2>/dev/null | sort -V | tail -1 | sed 's#/scripts/km_link_gate.py$##')"   # 바꿔 넣지 않는 하네스만 — 가장 새 판
python3 "$PLUGIN_ROOT/scripts/km_link_gate.py" "$VAULT_PATH" --notes "020-Library/web/x.md,010-Notes/a/note-a1.md"
```

| exit | 의미 |
|---|---|
| exit 0 | 전건 통과 |
| exit 1 | 1건 이상 미통과(FAIL) — 사용자 대면 출력에 note·reason 을 표로 보여준다 |
| exit 2 | 측정 불가(vault 없음·md 0건·검사 대상 0건 등) — 통과 취급 ❌, 사유를 그대로 보여준다 |

## 4. --parallel (기본 ❌)

기본은 순차 처리다. 폴더 단위 병렬은 사용자가 `--parallel` 을 명시했을 때만 켠다 — 대상 폴더별로 나눠 동시에 ② 엔진을 돌리되, ① 스냅샷은 병렬 여부와 무관하게 apply 전체에 1회만 남긴다(폴더별 개별 태그 ❌). 게이트(④)·리포트(⑤)도 전체 적용이 끝난 뒤 한 번만 돈다.

## 5. 범위 밖(YAGNI, 1.3.0)

- 본문 재작성(문장 단위 리라이팅)
- 정규식 자유 치환(사용자 임의 패턴 지정 교체)
- 삭제(파일·폴더 제거)

이 셋은 1.3.0 범위 밖이다. 필요하면 사용자가 별도 스크립트를 직접 작성해 실행한다.

## 제약

- `apply` 는 사용자가 "apply" 를 명시했을 때만 실행한다 — `plan` 결과만으로 자동 승격 ❌.
- 스냅샷(① 단계) 없이 vault 를 변경하지 않는다.
- 사용자 대면 문장은 평이한 한국어로 쓴다 — `MOC`·`wikilink`·`frontmatter` 등 전문어는 첫 등장에 1줄 풀이를 붙인다.
