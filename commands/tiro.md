---
description: 티로(Tiro) 회의 기록을 볼트로 가져오기 — 처음 세팅 · 지금 한 번 가져오기 · 기간/노트 골라 가져오기 · 상태 보기 (가져오기는 LLM 없이 도는 코드)
allowed-tools: Bash, Read, AskUserQuestion
---

# /km:tiro — 티로 회의 기록 가져오기

$ARGUMENTS

> 이 명령은 티로(tiro.ooo) API 로 회의 기록(요약 + 전사)을 읽어 볼트 폴더에 마크다운 파일로 저장합니다.
> 실제 가져오기는 `scripts/km_tiro.py`(파이썬 표준 라이브러리만 · LLM 호출 0)가 합니다. 이 문서는 사용자의 선택을 받아 그 코드를 부르는 순서입니다.
> 자세한 가이드: `docs/tiro-import.md`

## 꼭 지킬 것 (키)

- **티로 API 키를 대화창에서 받지 않는다.** 키를 물어보지 말고, 명령 인자·파일 쓰기·Bash 명령 글자에 키를 넣지 않는다. 키는 사용자가 **자기 터미널에서 직접** 넣는다(아래 «키 넣기»).
- 사용자가 실수로 대화에 키를 붙여 넣으면: 그 키를 다시 옮겨 적지 말고, «대화 기록에 남았으니 티로 API 키 화면에서 지우고 새로 발급하시라»고 안내한다.
- 출력에 키가 보이면(정상이라면 절대 안 보임) 그 줄을 옮기지 않는다.

## 0. 실행 파일 찾기

모든 Bash 블록은 아래 한 줄로 시작한다(블록마다 셸이 새로 뜨므로 매번 다시 찾는다). 찾는 순서 = 플러그인 폴더 → 프로젝트 설치본 → 세팅 때 만든 사본 → 플러그인 캐시.

```bash
T="${CLAUDE_PLUGIN_ROOT}/scripts/km_tiro.py"; [ -f "$T" ] || T="./.claude/scripts/km_tiro.py"; [ -f "$T" ] || T="$HOME/.km-tiro/bin/km_tiro.py"; [ -f "$T" ] || T="$(find "$HOME/.claude/plugins/cache" -name km_tiro.py -path '*km*' 2>/dev/null | sort -V | tail -1)"; echo "km_tiro: $T"
```

`python3` 이 없으면(윈도 등) `python` 또는 `py -3` 으로 바꿔 부른다. 파이썬 3.9 이상이 필요하다.

## 1. 무엇을 할지 고르기

`$ARGUMENTS` 첫 낱말로 고른다.

| 첫 낱말 | 할 일 |
|---|---|
| `setup` | 2. 처음 세팅 |
| `now` | 3. 지금 한 번 가져오기 |
| `pick` | 4. 기간·노트 골라 가져오기 |
| `status` | 5. 상태 보기 |
| (없음) | 5 의 상태를 먼저 보여 준 뒤, AskUserQuestion 으로 «처음 세팅 / 지금 가져오기 / 골라 가져오기 / 상태만 보기» 중 고르게 한다. 상태가 «설정 없음»이면 «처음 세팅»을 먼저 권한다. |

## 2. 처음 세팅 (`/km:tiro setup`)

### 2-1. 티로 API 키 발급 안내 (사용자가 브라우저에서)

아래를 그대로 안내한다.

```
1) https://platform.tiro.ooo/me/api-keys 에 로그인
2) [API Key 만들기] → 계정 API Key
   - 권한(scope)은 읽기만 고르는 것을 권합니다: note:read, note_summary:read
   - 워크스페이스를 고르면 그 워크스페이스만, 안 고르면 내가 볼 수 있는 전부
3) 점(.) 앞뒤를 모두 포함한 전체 키를 복사 (창을 닫으면 다시 못 봅니다)
   ※ 이 키를 이 대화창에 붙여 넣지 마세요. 다음 단계에서 본인 터미널에 넣습니다.
```

API·MCP·CLI 는 티로 모든 요금제에 추가 비용 없이 들어 있다(티로 공식 안내). 단, 무료 사용량을 넘긴 노트는 전사가 가려진 채로 오기 때문에 이 도구는 그 노트를 저장하지 않는다.

### 2-2. 설정 고르기 (AskUserQuestion 한 번에 최대 4문항)

1. **볼트 경로** — `./km-config.json` 이 있으면 `storage.obsidian.vaultPath` 값을 기본으로 제안한다(`Read` 로 확인). 없으면 사용자에게 묻는다.
2. **저장 폴더**(볼트 안 상대 경로) — 기본 `Tiro`. 예: `Meetings/Tiro`
3. **키 두는 자리**
   - `file` (권장) — 키를 권한 600 파일(`~/.km-tiro/tiro.key`)에 둔다. 나중에 «시간마다 자동»을 쓰려면 이쪽이어야 한다(예약 실행은 셸 환경변수를 못 읽음).
   - `env` — 셸 설정 파일에 `TIRO_API_KEY` 환경변수로 둔다. 수동으로만 쓸 때.
4. **가리기** — 켜기(기본) / 끄기. 켜면 기본으로 8갈래(API 키 꼴·비밀번호 뒤 값·주민번호·카드·계좌·전화·메일·긴 숫자열)를 `[가림:…]` 으로 바꾼다. 일부만 원하면 multiSelect 로 갈래를 고르게 한다.

추가로 물을 것(두 번째 AskUserQuestion, 기본값이면 건너뛰어도 됨): 참석자 이름(`count` 기본 = 인원 수만 · 전사 화자는 «화자 1·2…» / `names` = 참석자 명단과 티로에서 붙인 화자 이름까지 / `off` = 참석자 줄 없음 · 화자는 «화자 1·2…») · 전사 넣기(`on` 기본 / `off`) · 처음 가져올 기간(기본 7일).

### 2-3. 설정 저장

고른 값으로 실행한다(값은 사용자가 고른 것으로 바꿔 넣는다. 키는 여기 넣지 않는다).

```bash
T="${CLAUDE_PLUGIN_ROOT}/scripts/km_tiro.py"; [ -f "$T" ] || T="./.claude/scripts/km_tiro.py"; [ -f "$T" ] || T="$HOME/.km-tiro/bin/km_tiro.py"; [ -f "$T" ] || T="$(find "$HOME/.claude/plugins/cache" -name km_tiro.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
python3 -I -B "$T" setup --vault "<볼트 경로>" --folder "Tiro" --key-source file --redact on --redact-rules key,password,rrn,card,account,phone,email,longnum --participants count --transcript on --default-days 7
```

설정은 `~/.km-tiro/config.json`(비밀 아님)에 저장되고, 실행 파일 사본이 `~/.km-tiro/bin/km_tiro.py` 에 생긴다(플러그인이 업데이트돼도 이 자리는 그대로).

### 2-4. 키 넣기 (사용자가 본인 터미널에서)

- `file` 을 골랐으면 이렇게 안내한다(입력이 화면에 안 보이는 숨김 입력):

```
터미널 앱을 따로 열고 아래 한 줄을 실행한 뒤, 복사한 키를 붙여 넣고 Enter:
  python3 ~/.km-tiro/bin/km_tiro.py set-key
```

- `env` 를 골랐으면: «셸 설정 파일(zsh 는 `~/.zshrc`, bash 는 `~/.bashrc`)에 `export TIRO_API_KEY="키 전체"` 한 줄을 직접 넣고, Claude Code 를 다시 켜 주세요»라고 안내한다. 윈도는 «시스템 환경 변수 편집 → 사용자 변수 → 새로 만들기(TIRO_API_KEY)».

사용자가 «넣었다»고 하면 다음으로 간다.

### 2-5. 키 확인

```bash
T="${CLAUDE_PLUGIN_ROOT}/scripts/km_tiro.py"; [ -f "$T" ] || T="./.claude/scripts/km_tiro.py"; [ -f "$T" ] || T="$HOME/.km-tiro/bin/km_tiro.py"; [ -f "$T" ] || T="$(find "$HOME/.claude/plugins/cache" -name km_tiro.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
python3 -I -B "$T" check
```

- `워크스페이스 1 개` → 끝. «지금 가져오기(`/km:tiro now`)나 골라 가져오기(`/km:tiro pick`)를 해 보세요»로 마무리.
- 2 개 이상 → `python3 -I -B "$T" workspaces` 로 목록을 보여 주고 AskUserQuestion 으로 하나(또는 «전부»)를 고르게 한 뒤 `setup --workspace <guid>` 또는 `setup --workspace all` 을 실행한다.
- 오류는 아래 «6. 오류가 날 때»를 따른다.

## 3. 지금 한 번 가져오기 (`/km:tiro now`)

지난번 가져온 뒤 새로 생긴 회의를 가져온다. 처음이면 최근 7일(세팅 때 정한 기간).

```bash
T="${CLAUDE_PLUGIN_ROOT}/scripts/km_tiro.py"; [ -f "$T" ] || T="./.claude/scripts/km_tiro.py"; [ -f "$T" ] || T="$HOME/.km-tiro/bin/km_tiro.py"; [ -f "$T" ] || T="$(find "$HOME/.claude/plugins/cache" -name km_tiro.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
python3 -I -B "$T" sync
```

결과 한 줄(저장 · 다시 저장 · 이미 있음 · 기다림 · 잠김 · 손댄 파일 보존 · 실패)을 그대로 보여 주고 뜻을 풀어 준다.

- **기다림** = 녹음 중이거나 요약이 아직 안 나온 회의. 다음 가져오기 때 다시 본다.
- **잠김** = 무료 사용량을 넘겨 전사가 가려진 회의. 저장하지 않는다(가짜 글이 볼트에 들어가는 것을 막음).
- **손댄 파일 보존** = 사용자가 고쳤거나 옮기거나 지운 파일이라, 티로 쪽이 바뀌어도 덮어쓰거나 다시 만들지 않았다.
- «지금 한 번»은 지난번 기준 시각에서 24시간만 되짚어 본다. 그보다 오래된 회의가 티로에서 바뀐 것을 다시 받으려면 `pull --note <guid>` 를 쓴다.

## 4. 기간·노트 골라 가져오기 (`/km:tiro pick`)

AskUserQuestion 으로 방식을 고르게 한다: «최근 며칠» / «날짜 범위» / «목록에서 고르기». 고른 방식의 명령 한 줄을 아래 찾기 줄 바로 다음 줄에 붙여 한 Bash 블록으로 실행한다.

```bash
T="${CLAUDE_PLUGIN_ROOT}/scripts/km_tiro.py"; [ -f "$T" ] || T="./.claude/scripts/km_tiro.py"; [ -f "$T" ] || T="$HOME/.km-tiro/bin/km_tiro.py"; [ -f "$T" ] || T="$(find "$HOME/.claude/plugins/cache" -name km_tiro.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
```

- 최근 며칠: `python3 -I -B "$T" pull --days <N>`
- 날짜 범위: `python3 -I -B "$T" pull --from YYYY-MM-DD --to YYYY-MM-DD` (`--to` 날짜는 그날 끝까지 포함)
- 목록에서 고르기:
  1. `python3 -I -B "$T" list --days 30` 로 번호 목록(날짜 · 길이 · 제목 · 가져옴 여부 · guid)을 보여 준다.
  2. 사용자가 번호를 말하면 그 줄 끝의 guid 로 `python3 -I -B "$T" pull --note <guid> --note <guid>` 를 실행한다.

먼저 무엇이 저장될지 보고 싶다고 하면 같은 명령에 `--dry-run` 을 붙인다(파일을 쓰지 않음). 골라 가져오기는 «지난번 기준 시각»을 바꾸지 않으므로 `now` 와 섞어 써도 된다.

모든 Bash 블록은 0 절의 찾기 줄로 시작한다(Bash 호출마다 따로 실행되므로 `$T` 가 이어지지 않는다).

## 5. 상태 보기 (`/km:tiro status`)

```bash
T="${CLAUDE_PLUGIN_ROOT}/scripts/km_tiro.py"; [ -f "$T" ] || T="./.claude/scripts/km_tiro.py"; [ -f "$T" ] || T="$HOME/.km-tiro/bin/km_tiro.py"; [ -f "$T" ] || T="$(find "$HOME/.claude/plugins/cache" -name km_tiro.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
python3 -I -B "$T" status
```

저장 폴더 · 키 자리(있음/없음만 · 값은 안 보임) · 마지막 실행 · 연속 실패 · 가져온/잠긴/기다리는 노트 수를 보여 준다.

## 6. 오류가 날 때 (종료 코드)

| 코드 | 뜻 | 안내 |
|---|---|---|
| 1 | 일부 건너뜀(잠김·손댄 파일·못 찾음) | 결과 줄의 안내를 보여 준다 |
| 2 | 설정이나 키가 없음·키 꼴 틀림·워크스페이스 여럿 | 2 절(세팅)이나 2-4(키 넣기)로 |
| 3 | 키 거절(401)·권한 없음(403) | 키 전체(점 앞뒤)를 다시 넣거나, 키 권한에 note:read 가 있는지 확인 |
| 4 | 네트워크·티로 서버·요청 한도(분당 600회) | 잠시 뒤 다시. 계속되면 `status` 의 연속 실패 수 확인 |

## 7. 가져온 뒤 — 지식 노트로 정리하기

이 명령은 회의 기록을 «그대로» 저장만 한다(LLM 정리 없음). 핵심·결정·할 일을 뽑은 지식 노트로 만들고 싶으면, 사용자가 고른 파일을 `/km:knowledge-manager` 에 넘기라고 안내한다. 예:

```
/km:knowledge-manager <볼트>/Tiro/2026-12-03-주간-회의-abcd1234.md
```

자동으로 정리까지 돌리지는 않는다(사용자가 고른 회의만 정리).

## 8. 키 없이 쓰는 다른 길 (안내만)

API 키 없이 대화 중에 티로 노트를 읽고 싶으면, 티로 공식 MCP 커넥터를 쓸 수 있다: Claude 앱 «커넥터»(데스크톱 앱에서는 «플러그인»)에서 Tiro 를 연결(주소 `https://mcp.tiro.ooo/mcp`). 공식 안내: https://docs.tiro.ooo/ko/guide/start/ai-connect/claude — 이 길은 대화 안에서 읽는 것이라 볼트에 파일이 쌓이지 않는다.
