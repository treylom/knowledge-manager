---
description: 대량 변형 — plan(dry-run) 기본, apply 명시 시 이동·프론트매터·링크 일괄 + git 스냅샷·롤백 · check = 링크 게이트 · find = 찾던 노트가 검색에 안 나올 때 까닭을 짚고 별칭·목차·링크를 권해 허락 뒤 고침 · 이럴 때(한) — km reform / 볼트 폴더 재편 / 노트 일괄 이동 / 깨진 링크 점검 / 그 노트가 검색에 안 나와 · when (en) — km reform / reorganize vault / bulk move notes / audit broken links / my note does not show up in search
allowedTools: Read, Write, Bash, Glob, Grep, AskUserQuestion
---

# /km:reform — 대량 변형 (plan/apply/check) · 못 찾은 노트 돕기 (find)

$ARGUMENTS

> **엔진 인용 계약**: 이 커맨드는 이동·frontmatter·링크 수정 로직을 새로 구현하지 않는다. `apply` ② 단계는 `${CLAUDE_PLUGIN_ROOT}/skills/km-archive-reorganization.md`(이동 — Mode R)와 `${CLAUDE_PLUGIN_ROOT}/skills/km-batch-python.md`(frontmatter·links)의 기존 절차를 그대로 따른다. 여기서 하는 일은 그 절차를 순서대로 호출하고, 실행 전후로 스냅샷·감사·게이트를 배선하는 것뿐이다.

## 0. 문법

```
/km:reform <plan|apply|move|frontmatter|links|check> [경로|계획서]
/km:reform find <안 나온 노트> [찾을 때 쓴 질문]
```

- **인자 없음 = `plan`**(vault 전체를 대상으로 계획서만 만든다).
- **«그 노트가 검색에 안 나와요», «찾던 노트가 없대요» = `find`** — §3-1 만 한다. 노트 한두 장에 한 줄을 더하는 일이라 계획서 · 커밋 · 태그가 필요 없다.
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
- apply 는 커밋하지 않은 것이 없을 때만 시작하고, 시작하기 전에 태그와 기록을 남긴다. 되돌리기 → Claude 에게 «정리한 것 되돌려 줘»라고 말한다. 정리가 바꾼 노트만 되돌리고, 그 뒤에 새로 쓰거나 고친 노트는 그대로 둔다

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
  [ -d "$VAULT_PATH/.km-kept/reform" ] && echo "앞서 정리하거나 되돌린 것이면, KM 은 커밋하지 않으니 직접 커밋해 주세요."
  TOKENS="$(printf '%s\n' "$LEFT" | grep -vE '^(D | D) ' | grep -E '(^.. "?|/|-> "?)(km-config|\.mcp)[^/]*\.json"?$' | cut -c4- | tr '\n' ' ')"   # 목록이 20개에서 잘려도 이 파일들은 따로 말한다(git 에서 빼는 중인 것은 말고)
  [ -z "$TOKENS" ] || km_tokens "$TOKENS"
  exit 1
fi
# git 이 고침을 보지 않게 해 둔 파일(assume-unchanged)은 위 목록에 안 나온다. 빼고 보는 것은 위와 같다
HIDDEN="$(km_git ls-files -v -- ':/' ':(exclude,glob)_meta/REFORM-*.md' ':(exclude,glob).obsidian/workspace*.json' | sed -n 's/^h //p')"
if [ -n "$HIDDEN" ]; then
  echo "git 이 고침을 보지 않게 해 둔 파일(assume-unchanged)이 $(printf '%s\n' "$HIDDEN" | wc -l | tr -d ' ')개 있어 멈춥니다 — 무엇이 바뀌었는지 git 으로 알 수 없습니다. 아직 아무것도 바꾸지 않았습니다. (앞 20개)"
  printf '%s\n' "$HIDDEN" | sed -n '1,20p'
  echo "볼트 폴더에서 git update-index --no-assume-unchanged -- '<파일>' 로 표시를 풀고, 남은 것이 있으면 커밋한 뒤 apply 를 다시 실행해 주세요."
  TOKENS="$(printf '%s\n' "$HIDDEN" | grep -E '(^"?|/)(km-config|\.mcp)[^/]*\.json"?$' | tr '\n' ' ')"
  [ -z "$TOKENS" ] || km_tokens "$TOKENS"
  exit 1
fi
KM_NOTES="${CLAUDE_PLUGIN_ROOT}/scripts/km_reform_notes.py"
[ -f "$KM_NOTES" ] || KM_NOTES=".claude/scripts/km_reform_notes.py"
[ -f "$KM_NOTES" ] || KM_NOTES="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/km/*/scripts/km_reform_notes.py 2>/dev/null | sort -V | tail -1)"
LEFTOUT="$(python3 -I -B "$KM_NOTES" left-out --vault "$VAULT_PATH")" || { echo "정리에서 뺄 노트를 확인하지 못해 멈춥니다 — 노트는 아직 바꾸지 않았습니다. (python3 과 km_reform_notes.py 가 있어야 합니다)"; exit 1; }
KM_RUN="${CLAUDE_PLUGIN_ROOT}/scripts/km_reform_run.py"
[ -f "$KM_RUN" ] || KM_RUN=".claude/scripts/km_reform_run.py"
[ -f "$KM_RUN" ] || KM_RUN="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/km/*/scripts/km_reform_run.py 2>/dev/null | sort -V | tail -1)"
python3 -I -B "$KM_RUN" ready --vault "$VAULT_PATH" ${NO_UNDO:+--yes} || { [ $? -eq 3 ] || echo "되돌릴 때 쓸 기록을 만들지 못해 멈춥니다 — 노트는 아직 바꾸지 않았습니다."; exit 1; }
TS=$(date +%Y%m%d-%H%M%S)
km_git tag "km-reform-pre-$TS" || { echo "태그를 만들지 못해 멈춥니다 — 노트는 아직 바꾸지 않았습니다."; exit 1; }
python3 -I -B "$KM_RUN" begin --vault "$VAULT_PATH" --ts "$TS" || { km_git tag -d "km-reform-pre-$TS" >/dev/null 2>&1; echo "되돌릴 때 쓸 기록을 만들지 못해 멈춥니다 — 노트는 아직 바꾸지 않았습니다."; exit 1; }
echo "스냅샷: km-reform-pre-$TS"
echo "정리하는 동안에는 노트를 고치지 마세요 — 정리와 겹쳐 고친 노트는 되돌리기에서 빠집니다."
[ -z "$LEFTOUT" ] || printf '%s\n' "$LEFTOUT"
```

- 멈추면 찍힌 까닭과 목록을 그대로 보여 주고 끝낸다. 대신 커밋하거나 `git stash` 로 치워 두지 않는다 — 무엇을 커밋할지는 사용자가 정한다.
- «커밋하면 안 되는 파일» 줄이 나왔으면 그 아래 두 줄까지 빠짐없이 보여 준다. 토큰이 들어 있는지 보려고 그 파일을 열지 않는다.
- «이 폴더에서는 KM 이 되돌리지 못합니다»가 나오면 그 줄을 그대로 보여 주고, 그래도 정리할지 `AskUserQuestion` 으로 묻는다. 정리하겠다고 할 때만 이 블록 맨 앞에 `NO_UNDO=1` 을 적고 다시 친다. 묻지 않고 적지 않는다.
- «바꾼 뒤에 앞 파일에 저장된 글이 있습니다»가 나오면(이 블록 · «바뀐 자리 보기» · 되돌리기) 그 자리를 그대로 알리고, 노트와 견주어 합칠지 묻는다. 그 파일을 지우지 않는다.
- 계획서와 리포트(`_meta/REFORM-*.md`)는 KM 이 커밋하지 않는다. 커밋할지는 사용자가 정한다. 남아 있어도 다음 정리를 막지 않는다.
- «정리하는 동안에는 노트를 고치지 마세요» 줄은 ② 를 시작하기 전에 그대로 보여 준다.
- «이번 정리에서 뺍니다»가 나왔으면 그 줄과 목록을 보여 주고, ② 의 대상에서 뺀다. 따로 묻지 않는다.
- 뒤 블록의 `TS` 는 여기서 찍힌 `km-reform-pre-` 뒤의 글자다. 셸 변수는 Bash 호출 사이에 안 남으니 그 블록 맨 앞에 `VAULT_PATH=…` 와 `TS=…` 를 다시 적는다.

### ② 엔진

- ① 이 «뺍니다»라고 한 노트는 옮기지도 고치지도 않는다. 20개가 넘으면 그 아래 찍힌 «빼는 노트 전부 보기» 명령으로 목록(볼트 기준 경로)을 뽑아 대상에서 뺀다.
- 옮길 자리에 같은 이름의 노트가 있으면 옮기지 않는다. 덮어쓰면 한쪽이 사라진다. 맥과 윈도우에서는 대소문자만 다른 이름도 같은 파일이다. 어느 길로 옮기든 같다. 안 옮긴 노트의 이름은 `--dry-run` 결과와 리포트에 적어 보여 준다.
- `move`: `${CLAUDE_PLUGIN_ROOT}/skills/km-archive-reorganization.md` Phase R4 "실행 순서"(스크립트 생성 → `--dry-run` → 사용자 승인 → 실행 → spot-check)를 그대로 따른다. 소량이어도 Obsidian CLI 나 MCP 로 옮기지 않고 `km_swap.py move … --reform <때>` 로 옮긴다(기록에 남아야 되돌릴 수 있다). 다 옮긴 뒤 아래 «링크 고치기» 블록을 친다.
- `frontmatter`·`links`: `${CLAUDE_PLUGIN_ROOT}/skills/km-batch-python.md` 5단계(스크립트 생성 → `--dry-run` 실행 → 사용자 승인 → 실행 → spot-check)를 그대로 따른다.
- 스크립트는 노트를 두 스킬의 본보기대로 `km_swap` 으로만 고치고 옮긴다. `open(…, "w")` · `shutil.move` · `os.replace` 로 노트를 덮지 않는다 — Obsidian 에 열려 있는 노트에 저장한 글이 사라질 수 있다. 고치기 전 파일은 볼트의 숨은 폴더 `.km-kept` 에 남는다. «고치지 않음» · «그대로 둠»이라고 나온 노트는 다른 방법으로 덮지 않고 이름을 리포트에 적는다.
- **정리의 번호를 넘긴다**: 스크립트를 칠 때마다 `--reform <때>`(① 에서 찍힌 `km-reform-pre-` 뒤의 글자)를 붙인다. 그 번호로 바꾼 것만 기록에 남고, 되돌리기는 기록에 있는 것만 되돌린다. `mv` · 파일 쓰기 도구 · Obsidian CLI · MCP 로 바꾼 노트는 되돌릴 수 없으니 쓰지 않는다. 사용자가 다른 창에서 부탁한 일에는 이 번호를 쓰지 않는다.
- 이 커맨드는 이동·수정 로직 자체를 새로 구현하지 않는다 — 위 두 스킬의 기존 절차를 그대로 호출한다.

**링크 고치기**(노트를 옮겼을 때만 · 옮기기를 모두 마친 뒤 1회): 노트의 글에서 옮긴 노트 하나만 가리키던 링크(`[[가/옮긴 노트]]` · `[글](../가/옮긴%20노트.md)` · 이름을 바꿨으면 `[[옛 이름]]`도)와 캔버스(`.canvas`)의 파일 카드를 새 자리로 고친다. 이름만 적은 링크(`[[옮긴 노트]]`)는 옮겨도 그대로 이어진다. PDF 같은 첨부 · 이름이 같은 노트가 여럿인 링크 · 코드와 주석 안의 예 · 머리말(프론트매터) · 어느 것인지 모르는 링크는 글자 그대로 두고 자리와 까닭을 찍는다. 맨 앞에 `VAULT_PATH=…` 와 `TS=…` 만 적고, 먼저 `DRY=--dry-run` 을 더해 쳐서 고칠 노트를 보여 준 뒤, 그 줄을 빼고 친다. 끝 코드는 0 = 남긴 것 없음 · 3 = 남긴 것이 있음 · 1 = 못 함이다. 3 이면 «그대로 둔 링크» · «KM 이 고치지 못하는 파일»(`.base` · 북마크 등) · «안 고친 노트»를 그대로 보여 주고 ⑤ 리포트에도 옮긴다(20개가 넘으면 `ALL=--all` 을 더해 다시 쳐서 모두) — 말하지 않으면 끊긴 줄을 사용자가 모른다. 대신 고치지 않는다. 고쳐 달라고 하면 하나씩 보여 주고 묻는다.

```bash
[ -d "$VAULT_PATH" ] || { echo "볼트 폴더를 모릅니다 — 이 블록 맨 앞에 VAULT_PATH='<볼트 폴더>' 를 적고 다시 치세요."; exit 1; }
KM_RUN="${CLAUDE_PLUGIN_ROOT}/scripts/km_reform_run.py"
[ -f "$KM_RUN" ] || KM_RUN=".claude/scripts/km_reform_run.py"
[ -f "$KM_RUN" ] || KM_RUN="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/km/*/scripts/km_reform_run.py 2>/dev/null | sort -V | tail -1)"
python3 -I -B "$KM_RUN" relink --vault "$VAULT_PATH" --ts "$TS" ${DRY:+--dry-run} ${ALL:+--all}
```

**바뀐 자리 보기**(② 를 모두 마친 뒤 1회): 정리가 바꾼 자리를 모두 찍는다. 아무것도 바꾸지 않는다. 맨 앞에 `VAULT_PATH=…` 와 `TS=…` 만 적고 친다.

```bash
[ -d "$VAULT_PATH" ] || { echo "볼트 폴더를 모릅니다 — 이 블록 맨 앞에 VAULT_PATH='<볼트 폴더>' 를 적고 다시 치세요."; exit 1; }
KM_RUN="${CLAUDE_PLUGIN_ROOT}/scripts/km_reform_run.py"
[ -f "$KM_RUN" ] || KM_RUN=".claude/scripts/km_reform_run.py"
[ -f "$KM_RUN" ] || KM_RUN="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/km/*/scripts/km_reform_run.py 2>/dev/null | sort -V | tail -1)"
python3 -I -B "$KM_RUN" changed --vault "$VAULT_PATH" --ts "$TS" --all
```

- **KM 은 커밋하지 않는다**: 정리하는 동안에도, 끝난 뒤에도, 되돌린 뒤에도 git 의 스테이지와 커밋을 건드리지 않는다. 그 볼트에는 사용자가 다른 창에서 쓰는 노트와 올려 둔 글이 함께 있어, 대신 커밋하면 그것까지 담길 수 있다. 되돌리기는 기록과 태그만 쓰므로 커밋하지 않아도, 도중에 사용자가 커밋해도 된다.
- 찍힌 목록과 «커밋은 직접 하세요» 줄을 그대로 보여 주고 ⑤ 리포트의 «변경 목록»에도 옮긴다.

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
gate_exit: ${GATE_EXIT}
created: $(date +%F)
---

# Reform Report — ${TS}

${SEC_CHANGES}
(② 의 «바뀐 자리 보기»가 찍은 글 그대로 · move/frontmatter/links 별 변경 파일 수)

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

되돌리는 것은 이 정리가 바꿨다고 기록에 있는 노트뿐이다. 볼트의 다른 파일과 git 기록은 되감지 않는다. `git reset --hard` 나 `git checkout` 으로 되돌리지 않는다 — 정리 뒤에 쓴 글이 말없이 사라진다.

먼저 무엇을 되돌리는지 보여 준다. 이 블록은 노트를 바꾸지 않는다. 맨 앞에 `VAULT_PATH=…` 와 `TS=…` 만 적고 친다.

```bash
[ -d "$VAULT_PATH" ] || { echo "볼트 폴더를 모릅니다 — 이 블록 맨 앞에 VAULT_PATH='<볼트 폴더>' 를 적고 다시 치세요."; exit 1; }
KM_RUN="${CLAUDE_PLUGIN_ROOT}/scripts/km_reform_run.py"
[ -f "$KM_RUN" ] || KM_RUN=".claude/scripts/km_reform_run.py"
[ -f "$KM_RUN" ] || KM_RUN="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/km/*/scripts/km_reform_run.py 2>/dev/null | sort -V | tail -1)"
python3 -I -B "$KM_RUN" show --vault "$VAULT_PATH" --ts "$TS"
```

- 찍힌 글을 그대로 보여 주고 되돌릴지 묻는다. 사용자가 되돌리겠다고 할 때만 되돌린다.
- «그대로 둘 노트»는 정리한 뒤에 고쳤거나, 정리하는 동안 다른 창에서도 고쳤거나, 옛 자리에 새 노트가 생긴 것이다. 되돌리지 않는다. 앞 글을 보고 싶다고 하면 찍힌 «하나만 보기» 명령으로 보여 주고, 어느 글을 쓸지는 사용자가 정한다.
- «정리의 기록에 없어 손대지 않는 변경»은 정리가 바꾼 것인지 사용자가 바꾼 것인지 모른다. 이름만 보여 주고 손대지 않는다.
- «기록이 없어 KM 이 되돌리지 않습니다»가 나오면(이 기능이 생기기 전에 한 정리) 거기서 끝낸다. 하나씩 보는 명령만 알려 준다.
- `지문:` 줄이 없으면 되돌릴 것이 없는 것이다.

맨 앞에 `VAULT_PATH=…` 와 `TS=…`, 그리고 보여 준 글의 끝에 찍힌 지문을 `MARK=…` 로 적고 친다. 되돌리겠다는 답은 그때 보여 준 목록에 대한 것이라, 그 뒤에 목록의 노트가 하나라도 달라졌으면 아무것도 되돌리지 않는다.

```bash
[ -d "$VAULT_PATH" ] || { echo "볼트 폴더를 모릅니다 — 이 블록 맨 앞에 VAULT_PATH='<볼트 폴더>' 를 적고 다시 치세요."; exit 1; }
KM_RUN="${CLAUDE_PLUGIN_ROOT}/scripts/km_reform_run.py"
[ -f "$KM_RUN" ] || KM_RUN=".claude/scripts/km_reform_run.py"
[ -f "$KM_RUN" ] || KM_RUN="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/km/*/scripts/km_reform_run.py 2>/dev/null | sort -V | tail -1)"
python3 -I -B "$KM_RUN" undo --vault "$VAULT_PATH" --ts "$TS" --yes "${MARK:-}"
```

- «달라져 아무것도 되돌리지 않았습니다»가 나오면 앞 블록을 다시 쳐서 보여 주고 다시 묻는다. 묻지 않고 새 지문을 넣지 않는다.
- 도중에 꺼졌으면 같은 지문으로 다시 친다. 이미 되돌린 것은 건너뛰고 나머지를 잇는다.
- «되돌리지 못한 노트»는 이름과 까닭을 그대로 말한다. 다른 방법으로 덮지 않는다.
- 되돌리기도 노트만 되돌리고 커밋하지 않는다. 찍힌 «커밋은 직접 하세요» 줄과 목록을 그대로 보여 준다. 정리한 것을 커밋해 두었으면 되돌린 것도 커밋해야 다음 `apply` 가 시작한다. 정리가 새로 만든 노트와 정리가 고친 글은 지우지 않고 볼트의 숨은 폴더 `.km-kept` 에 남긴다.
- 이미 push 했으면 원격 저장소에는 정리한 모습이 그대로 있다. 그렇다고 알려 준다.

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

## 3-1. find — 찾던 노트가 안 나올 때

찾던 노트가 왜 안 나왔는지 보고, 고칠 것을 글자까지 보여 주고, 사용자가 고른 것만 고친 뒤 같은 질문으로 다시 찾는다. **허락을 받기 전에는 노트에 한 글자도 쓰지 않는다.**

### ① 준비

```bash
KM_DIR="${CLAUDE_PLUGIN_ROOT}/scripts"
[ -f "$KM_DIR/km_note_find.py" ] || KM_DIR="$PWD/.claude/scripts"
[ -f "$KM_DIR/km_note_find.py" ] || KM_DIR="$(dirname "$(ls -d "$HOME"/.claude/plugins/cache/*/km/*/scripts/km_note_find.py 2>/dev/null | sort -V | tail -1)")"
[ -f "$KM_DIR/km_note_find.py" ] || KM_DIR=없음
KM_SAVE="$(mktemp -d "${TMPDIR:-/tmp}/km-save.XXXXXX")"; KM_SAVE="$(cygpath -m "$KM_SAVE" 2>/dev/null || printf %s "$KM_SAVE")"
echo "KM_DIR=$KM_DIR"; echo "KM_SAVE=$KM_SAVE"
```

찍힌 두 값과 볼트의 절대 경로를 아래 명령의 `<KM_DIR>` · `<KM_SAVE>` · `<VAULT_PATH>` 자리에 글자 그대로 넣는다. `KM_DIR=없음` 이면 «km 플러그인을 최신으로 업데이트한 뒤 다시 실행해 주세요» 한 줄만 적고 멈춘다.

질문과 노트 이름은 명령에 적지 않는다. **파일 쓰기 도구(Write)** 로 한 줄씩 적는다: 찾을 때 쓴 질문 → `<KM_SAVE>/ask.txt` · 안 나온 노트의 이름이나 볼트 기준 경로 → `<KM_SAVE>/note.txt`. 질문은 이 대화에서 방금 찾은 것이면 그대로 쓴다. 둘 가운데 모르는 것이 있으면 한 번만 묻는다. 노트의 이름을 모르겠다고 하면 기억나는 낱말로 `/km:search` 를 돌려 후보를 보여 주고 고르게 한다.

### ② 보기 (읽기만)

```bash
python3 -I -B "<KM_DIR>/km_note_find.py" look --vault "<VAULT_PATH>" --ask "<KM_SAVE>/ask.txt" --note "<KM_SAVE>/note.txt"
```

`FIND=` 값대로 한다. 별칭을 권하는 것은 `low` 일 때뿐이다.

| FIND | 뜻 | 할 일 |
|---|---|---|
| `ok` | 앞 5개 안에 있다(`FIND_RANK`) | 고칠 것이 없다. «이 질문으로 찾으면 N번째에 나옵니다»라고 말한다. 답이 틀렸다는 뜻이었으면 그 노트를 열어 보고, 맨 앞 세 줄에 요지를 적기 · 옛 판과 새 판을 제목이나 머리말로 구분하기 · 원문과 대조하기 가운데 맞는 것을 말로 권한다 |
| `low` | 앞 5개 안에 없다 | ③ 으로 |
| `which` | 그런 이름이 여럿이다 | `FIND_NOTE` 줄들을 보여 주고 고르게 한 뒤, 고른 경로를 note.txt 에 적고 ② 를 다시 친다 |
| `missing` | 볼트에 그 노트가 없다 | 지금 보는 볼트가 `FIND_VAULT` 라고 말하고, 다른 볼트에 있는지 · 숨은 폴더(이름이 `.` 으로 시작)에 있는지 묻는다. 볼트가 다르면 `/km:setup` 으로 바꾼다 |
| `hidden` | `/km:index exclude` 로 뺀 폴더(`FIND_FOLDER`)에 있다 | 빼 둔 폴더라서 안 나온 것이라고 말한다. 다시 넣겠다고 하면 `/km:index exclude remove '<폴더>'` 를 알려 준다. 노트는 고치지 않는다 |
| `unknown` | 어느 폴더를 뺐는지 읽지 못한다 | `FIND_WHY` 를 그대로 보여 주고 멈춘다 |
| `stale` | 색인이 그 노트보다 낡았다 | 아래 색인 다시 짓기를 치고 ② 를 한 번 더 친다(노트는 바뀌지 않으므로 묻지 않는다). 두 번째도 `stale` 이면 색인이 그 파일을 읽지 못하는 것이라고 말하고 멈춘다 |
| `no-index` | 로컬 본문 색인이 없다 | 색인이 없으면 순위를 볼 수 없다. 만들지 한 번 묻고(모델 호출 없음 · 볼트 밖 캐시 폴더에 생김), 좋다고 하면 아래 줄을 치고 ② 를 다시 친다 |
| `other-index` | 색인이 다른 볼트의 것이거나, 어느 볼트의 것인지 적혀 있지 않다 | `FIND_WHY` 를 그대로 보여 주고 멈춘다 |
| `unread` | 색인이 읽지 않는 링크 파일이다 | 그렇다고 말하고, 실제 노트를 볼트 안에 두라고 권한다 |
| `no-words` | 질문에 찾을 낱말이 없다 | 낱말이 든 질문을 받아 다시 친다 |

색인 다시 짓기: `python3 -I -B "<KM_DIR>/km_index.py" rebuild --vault "<VAULT_PATH>"`

### ③ 권하기 (한 번 묻기)

먼저 까닭을 두 줄 안으로 말한다: 지금 순위(`FIND_RANK`)와 대신 나온 노트(`FIND_TOP`), 질문의 낱말 가운데 그 노트에 아예 없는 것(`FIND_LACKS`)과 본문에만 있는 것(`FIND_BODY_ONLY`).

그다음 `AskUserQuestion` 으로 한 번 묻는다(여러 개 고르기). 나온 줄만 고를 것으로 만들고, 무엇이 어디에 들어가는지 글자까지 적는다. 맨 끝에 «고치지 않음»을 둔다.

- **별칭**(`FIND_ALIAS` 가 있을 때 · 앞에 둔다): 노트 맨 위 머리말에 `aliases` 한 줄. `FIND_ALIAS` 는 노트 이름에 없는 질문 낱말을 이은 것이니, 사람이 그 노트를 부를 만한 짧은 말(2~5낱말)로 다듬는다. 노트의 내용과 맞는 말만 쓰고, 질문의 낱말을 넣으려고 노트에 없는 뜻을 보태지 않는다. `회의`, `정리`처럼 여러 노트에 맞는 말 하나만 쓰지 않는다.
- **목차 노트**(`FIND_MOC` 가 있을 때): 그 목차 노트에 `FIND_LINE` 한 줄.
- **관련 노트의 링크**(`FIND_LINK` 가 있을 때): 그 노트의 «관련 노트» 자리에 `FIND_LINE` 한 줄. 두 노트의 내용이 정말 이어지는지 먼저 읽어 보고, 아니면 빼고 묻는다.

거절하거나 답이 없으면 ④ 를 치지 않고 «고치지 않았습니다» 한 줄로 끝낸다. 물을 수 없는 실행이면 권할 것만 적고 끝낸다. `/km:reform find` 를 친 것이나 «찾아 줘»라는 말은 고쳐도 된다는 허락이 아니다. 권할 줄이 하나도 안 나왔으면 비슷한 노트가 많아 밀린 것이라고 말하고, 질문에 넣으면 좋을 낱말(그 노트에만 있는 말)을 알려 준다.

### ④ 고치기 (고른 것만)

고른 것만 한 줄씩 Write 로 적는다: 별칭 → `alias.txt` · 목차 노트 경로(`FIND_MOC`) → `moc.txt` · 관련 노트 경로(`FIND_LINK`) → `link.txt`(모두 `<KM_SAVE>` 안). 고르지 않은 것은 명령에서 그 칸을 뺀다.

```bash
python3 -I -B "<KM_DIR>/km_note_find.py" fix --vault "<VAULT_PATH>" --ask "<KM_SAVE>/ask.txt" --note "<KM_SAVE>/note.txt" --alias "<KM_SAVE>/alias.txt" --moc "<KM_SAVE>/moc.txt" --link "<KM_SAVE>/link.txt"
```

대본이 고치기 전 사본을 볼트 밖에 남기고, 고치고, 색인을 다시 짓고, 같은 질문으로 다시 찾는다. 노트를 Edit 로 직접 고치지 않는다.

- `FIX=done` → 고친 노트(`FIX_CHANGED`)와 순위가 어떻게 달라졌는지(`FIX_RANK`)를 말하고 앞 5개(`FIX_TOP`)를 보여 준다. 여전히 5위 밖이면 그렇다고 말하고, 다른 별칭으로 해 볼지 되돌릴지 묻는다(두 번까지).
- `FIX_KEPT` 는 고치기 전 노트다. 지우지 않고 볼트의 숨은 폴더 `.km-kept` 에 남긴다(고치는 동안 열어 둔 창에서 늦게 저장한 글도 거기 들어간다). 자리를 한 줄로 알린다. `FIX=no` 와 함께 나오면 고치는 사이에 저장하신 글이니, 노트와 견주어 합칠지 묻는다.
- `FIX_LATE` 가 있으면(② 에서도 나온다) 앞서 남긴 파일에 그 뒤로 저장된 글이 있다는 뜻이다. 자리를 그대로 알리고, 노트와 견주어 합칠지 묻는다. 그 폴더의 파일을 지우지 않는다.
- `FIX_PUSHED` 가 있으면 «별칭 때문에 이 노트가 뒤로 밀렸습니다»라고 줄을 그대로 보여 주고, 되돌리고 더 좁은 별칭을 쓸지 묻는다.
- `FIX_INDEX=none` 이면 색인이 없어 순위를 재지 못했다고 말한다. `못 지음` 이면 노트는 고쳤지만 검색에는 아직 안 들어갔다고 까닭과 함께 말한다.
- `FIX=no` → 아무것도 고치지 않았다. 까닭을 그대로 말한다. `FIX_LINE`(노트 · 넣을 줄)이 함께 나오면 이 디스크나 컴퓨터(윈도우 · WSL 에서 쓰는 `/mnt/c` 의 볼트 · exFAT 같은 외장 디스크)에서는 KM 이 있는 노트를 고치지 않는 것이다. 줄을 그대로 보여 주고 직접 넣어 달라고 하며, Edit 로 대신 고치지 않는다. `FIX_LEFT` 는 되돌리지 못한 노트이니 그 이름을 꼭 말한다. `FIX=same` → 이미 그렇게 되어 있다.
- 끝에 «되돌리려면 말씀해 주세요» 한 줄을 붙인다. 되돌려 달라고 하면 찍힌 `FIX_UNDO` 폴더로 친다(색인도 다시 짓는다). `UNDO_KEPT` 는 그 뒤에 사용자가 고친 노트라 그대로 둔 것이다.

```bash
python3 -I -B "<KM_DIR>/km_note_find.py" undo --at "<FIX_UNDO>"
```

검색 서버(GraphRAG)를 함께 쓰는 볼트면 서버의 색인은 따로다. 고친 것이 서버 결과에도 들어가려면 `/km:tofugraph` 로 서버 색인을 새로 고쳐야 한다고 한 줄로 알린다.

## 4. --parallel (기본 ❌)

기본은 순차 처리다. 폴더 단위 병렬은 사용자가 `--parallel` 을 명시했을 때만 켠다 — 대상 폴더별로 나눠 동시에 ② 엔진을 돌리되, ① 스냅샷은 병렬 여부와 무관하게 apply 전체에 1회만 남긴다(폴더별 개별 태그 ❌). 게이트(④)·리포트(⑤)도 전체 적용이 끝난 뒤 한 번만 돈다.

## 5. 범위 밖(YAGNI, 1.3.0)

- 본문 재작성(문장 단위 리라이팅)
- 정규식 자유 치환(사용자 임의 패턴 지정 교체)
- 삭제(파일·폴더 제거)

이 셋은 1.3.0 범위 밖이다. 필요하면 사용자가 별도 스크립트를 직접 작성해 실행한다.

## 제약

- `apply` 는 사용자가 "apply" 를 명시했을 때만 실행한다 — `plan` 결과만으로 자동 승격 ❌.
- 스냅샷(① 단계) 없이 vault 를 변경하지 않는다. `find` 는 스냅샷 대신 고칠 노트의 사본을 남기고, 사용자가 고른 것만 고친다.
- 사용자 대면 문장은 평이한 한국어로 쓴다 — `MOC`·`wikilink`·`frontmatter` 등 전문어는 첫 등장에 1줄 풀이를 붙인다.
