---
description: 폴더째 원본 자료 일괄 저장 — 계획 표 먼저 보여 주고, 확인하면 파일마다 한 건 저장 절차로 노트 생성 · 끝에 구조 문서(폴더 트리·목차 표) 갱신 + 넣은 것·건너뛴 것·실패 요약
allowedTools: Read, Write, Bash, Glob, Grep, Skill, AskUserQuestion, mcp__obsidian__*, mcp__notion__*, mcp__playwright__*, mcp__hyperbrowser__*, WebFetch
---

# /km:bulk — 폴더째 일괄 저장 (계획 표 → 확인 → 파일마다 노트)

$ARGUMENTS

> **절차 인용 계약**: 이 명령은 노트 만드는 절차를 새로 구현하지 않는다. 파일 하나를 노트로 만드는 일은 전부 `commands/knowledge-manager.md`(`/km:knowledge-manager`)의 Mode I 한 건 처리(STEP 0~6)에 맡긴다. 여기서 하는 일은 «폴더 안 파일 목록 만들기 → 계획 표 보여 주기 → 그 절차를 파일마다 차례로 부르기 → 구조 문서 갱신(setup 의 블록 그대로) → 요약» 순서를 배선하는 것뿐이다.
> 원본 폴더의 파일은 **읽기만** 하고 고치지 않는다. 노트는 한 건 처리가 정한 vault 저장 경로에만 생긴다.

## 0. 문법

```
/km:bulk <원본폴더> [--plan]
```

- `<원본폴더>` = 노트로 넣을 자료가 든 폴더(하위 폴더까지 훑는다). 공백이 있으면 따옴표로 감싸 받은 그대로 쓴다. WSL 에서 윈도우 폴더는 `/mnt/c/...` 꼴로 적는다.
- `--plan` = 계획 표까지만 보여 주고 멈춘다(노트·파일 쓰기 0).
- 폴더 인자가 없으면 추측하지 말고 «어느 폴더의 자료를 넣을까요?» 를 한 번 묻는다.
- `VAULT_PATH`(노트가 들어갈 볼트)는 이 명령이 인자로 받지 않는다. `commands/search.md` Phase -1 과 같은 규칙으로 정한다 — **지금 작업 폴더의 `km-config.json`**(`storage.obsidian.vaultPath`) → 없으면 Obsidian 이 열어 둔 볼트(`obsidian.json` 의 `"open": true`) → 그래도 없으면 사용자에게 1회 질문(추측 ❌). 연습 볼트에 넣으려면 연습용 `km-config.json` 이 있는 폴더에서 Claude Code 를 켜야 한다.

## 1. 목록 만들기 (쓰기 0)

정해진 부분이라 대본이 한다. 파일 안쪽은 읽지 않고 이름·크기·종류만 본다. 출력은 사람이 읽는 표가 기본이다 — 화면에 JSON 을 보이지 않는다(`--json` 은 다른 도구가 읽을 때만).

```bash
KM_BULK="${CLAUDE_PLUGIN_ROOT}/scripts/km_bulk_plan.py"
[ -f "$KM_BULK" ] || KM_BULK=".claude/scripts/km_bulk_plan.py"   # install-to-project.sh 로 설치한 프로젝트
python3 -I -B "$KM_BULK" "<원본폴더>"
```

| exit | 의미 |
|---|---|
| exit 0 | 넣을 파일 1건 이상 — 아래 §2 로 간다 |
| exit 1 | 넣을 파일 0건 — 표(건너뛴 까닭)를 보여 주고 멈춘다 |
| exit 2 | 측정 불가(폴더 없음·폴더 아님) — 사유를 그대로 보여 주고 멈춘다. 통과 취급 ❌ |

지원 종류는 `.md` `.markdown` `.txt` `.pdf` 다. 숨김 파일·폴더, 심볼릭 링크, 빈 파일, 20MB 넘는 파일, 그 밖의 종류(이미지·docx 등)는 «건너뜀» 으로 표에 까닭과 함께 나온다.

## 2. 계획 표 보여 주기 → 확인

대본이 낸 표를 **그대로** 사용자에게 보여 주고 한 줄로 요약한다(넣을 N건 · 건너뛸 M건). 표 바로 아래에 **«노트가 들어갈 볼트: `VAULT_PATH`»** 를 한 줄로 적어 어느 볼트가 대상인지 확인받는다(실제 볼트가 아닌지 눈으로 보게). `--plan` 이 있으면 여기서 끝낸다.

`--plan` 이 없으면 고르는 창(`AskUserQuestion`)으로 한 번 확인한다(질문 글에 볼트 경로를 함께 적는다):

- **표대로 넣기** — §3 으로
- **일부만** — 사용자가 번호를 말하면 그 번호의 «넣기» 줄만 §3 으로
- **멈추기** — 아무것도 쓰지 않고 끝낸다

고르는 창(`AskUserQuestion`)을 쓸 수 없는 환경에서는 같은 세 가지를 글로 묻고 답을 기다린다.

넣기가 하는 일은 새 노트를 만드는 것만이 아니다. 아래도 함께 일어날 수 있으니 확인할 때 미리 알린다.

- 관련된 기존 노트 끝에 «관련 노트» 줄을 붙일 수 있다(기존 노트가 고쳐진다).
- 저장 폴더에 목차 노트(MOC — 한 폴더·주제의 노트를 모아 링크로 잇는 노트)가 없으면 `<폴더이름>-MOC.md` 를 새로 만든다.
- 끝나면 구조 문서(`000-START-HERE/` 의 `VAULT-STRUCTURE.md` · `MOC-Map.md` · `START-HERE.md`)의 폴더 트리와 목차 표를 새 상태로 고친다(원래 파일은 `.bak-` 로 남긴다).
- 기록 파일 `_km-log.md` 를 만든다(구조 문서가 정한 기록 폴더에 · 없으면 `Research/`).

## 3. 파일마다 한 건 저장

«넣기» 줄을 표 순서대로 **한 파일씩 순차**로 처리한다(병렬 ❌).

1. 파일 하나 = `km:knowledge-manager` 를 Skill 도구로 불러 그 파일의 절대 경로 1개를 입력으로 넘긴다. Skill 도구가 없는 환경이면 `commands/knowledge-manager.md`(프로젝트 설치는 `.claude/commands/knowledge-manager.md`)를 Read 로 열어 Mode I STEP 0~6 을 그 파일 1개를 입력으로 그대로 따른다. 절차를 이 파일에 베껴 쓰지 않는다.
2. 한 건 처리의 STEP 1 선호도 질문은 **첫 파일에서 한 번만** 하고, 이후 파일에는 같은 답을 쓴다(파일마다 다시 묻지 않는다).
3. 한 건 처리의 증분 처리(STEP 2)가 «이미 들어간 원본» 으로 판정한 파일은 다시 만들지 않고 «건너뜀(이미 있음)» 으로 센다.
4. 파일 하나가 실패하면 그 파일만 «실패» 와 한 줄 까닭으로 적고 **다음 파일로 간다**(전체 중단 ❌).
5. 한 파일이 끝날 때마다 `[번호/전체] 파일 → 만든 노트 경로` 한 줄을 보여 준다.

## 4. 구조 문서 갱신 → 요약 + 색인 안내

### 4-0. 구조 문서 갱신 (요약 전 1회)

넣은 것이 1건 이상이고 볼트에 `000-START-HERE/VAULT-STRUCTURE.md` 가 있으면, 요약 전에 구조 문서를 새 상태로 한 번 고친다. 절차는 새로 쓰지 않는다 — `commands/knowledge-manager-setup.md`(프로젝트 설치는 `.claude/commands/knowledge-manager-setup.md`) Phase 5.5 의 ①②③ 세 블록을 그대로 쓴다.

- 넣어 주는 값: `VAULT_PATH` = §0 에서 정한 볼트 · `PLUGIN_ROOT` = `${CLAUDE_PLUGIN_ROOT}`.
- 세 블록은 변수를 이어 쓰므로 **Bash 한 번에** ①②③ 순서로 이어 붙여 실행하고, ③ 앞에 `export KM_STRUCT_OVERWRITE=1` 을 둔다(§2 에서 미리 알렸으므로 다시 묻지 않는다 — 바뀐 문서는 원래 파일을 `.bak-` 로 남기고 갱신된다).
- 같은 Bash 끝에 `echo "STRUCT_FOLDERS=$(printf '%s\n' "$TREE" | grep -vc '^\.$') STRUCT_MOCS=$MOC_COUNT"` 한 줄을 붙여, 요약의 폴더 수·목차 노트 수로 쓴다(지어내지 않는다).
- 실행 전에 `${CLAUDE_PLUGIN_ROOT}/templates/start-here/` 가 있는지 먼저 본다 — 없으면(프로젝트 설치는 템플릿을 복사하지 않는다) 블록을 돌리지 않는다. 템플릿 없이 돌리면 ③ 이 실패해도 끝의 «✅ 만들었어요» 줄이 찍히므로 그 줄을 갱신 근거로 쓰지 않는다.
- 건너뛰는 경우: 넣은 것 0건 · 구조 문서 없음(`/km:setup` 을 먼저 안내) · 템플릿 폴더 없음. 그때는 요약 줄에 «구조 문서 갱신: 건너뜀 — 까닭» 을 적는다.

### 4-1. 요약

모두 끝나면 아래 모양으로 보고한다. 숫자는 §3 에서 센 값이고, 마지막 줄의 두 값은 4-0 이 찍은 `STRUCT_FOLDERS` · `STRUCT_MOCS` 다(건너뛰었으면 «구조 문서 갱신: 건너뜀 — 까닭»).

```
넣은 것 N건 · 건너뛴 것 M건 · 실패 K건
- 넣음: 원본 파일 → 노트 경로
- 건너뜀: 파일 — 까닭 (§1 표에서 건너뛴 것 + 이미 있음)
- 실패: 파일 — 까닭
구조 문서 갱신: 폴더 {STRUCT_FOLDERS} · 목차 노트 {STRUCT_MOCS}
```

그리고 마지막에 한 줄만 안내한다 — 로컬 본문 색인(`docs/body-fts-search.md`)을 쓰고 있다면 노트를 더한 뒤 같은 build 를 다시 쳐야 새 노트가 검색된다. 자동으로 돌리지 않는다. 처음 색인을 지을 때 `--exclude` 를 썼는지에 따라 아래 두 줄 중 맞는 쪽을 보여 준다.

제외 없이 지은 볼트:

```bash
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/km_fts5_ws.py" build --vault "$VAULT_PATH" --format lines
```

`--exclude` 로 폴더를 빼고 지은 볼트(앞서 `--exclude` 로 지었다면 같은 값을 붙인다 — 빼먹으면 뺀 폴더가 다시 색인에 들어간다):

```bash
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/km_fts5_ws.py" build --vault "$VAULT_PATH" --exclude 90-정답 --format lines
```

## 제약

- 원본 폴더의 파일을 고치거나 옮기거나 지우지 않는다 — 읽기 전용.
- 사용자 확인(§2) 없이 노트를 만들지 않는다.
- 노트를 만드는 절차(추출·분류·저장 경로·링크·검사)는 `/km:knowledge-manager` 것을 그대로 쓴다 — 이 명령에서 바꾸거나 건너뛰지 않는다.
- 사용자 대면 문장은 평이한 한국어로 쓴다 — `MOC`·`frontmatter` 등 전문어는 첫 등장에 1줄 풀이를 붙인다.
