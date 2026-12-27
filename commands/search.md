---
description: vault 통합 검색 — GraphRAG(있으면) → Obsidian CLI 단계 대본(구조 문서·VS·추천 태그·CLI·1단 확장 · 항상 · 서버가 다른 vault 색인이어도 이 vault 를 로컬로) → Obsidian MCP → 텍스트 검색. quick(즉답)/deep(분석) 자동 라우팅
allowedTools: Bash, Read, Glob, Grep, mcp__obsidian__*
---

# /km:search — vault 통합 검색

$ARGUMENTS

> **핵심 설계**: 검색 창구는 이 명령 하나. **① GraphRAG → ② Tier 2 대본 한 줄(`km_cli_stage.py` — 볼트 확인·구조 문서·VS·추천 태그·CLI 검색·1단 확장 · ①의 성공과 무관하게 항상) → ③ Obsidian MCP → ④ 텍스트 검색**(③④ = 폴백). GraphRAG 미설치도 ②~④로 동작.

> **찾는 범위**: vault 문서·개념·관계. 과거 대화·결정 경위는 메모리뱅크(Tier 0). 충돌은 `현재 기준`과 `과거 경위`로 나눠 표시. 한쪽 부재 ≠ 다른쪽 부재.

사용자에게 하는 말은 한국어로 한다(사용자가 다른 언어로 말하면 그 언어로). 대본이 찍은 한글 줄을 다른 언어로 옮겨 읽어 주지 않는다.

> 🚨 **실행 순서 계약 (고정)**: ① Phase -1 로 `VAULT_PATH`·`SEARCH_ENDPOINT` 읽기 + Tier 0 블록(지난 대화·규칙 원본) 1회 → ② **곧바로 Tier 1 curl**(스위치 꺼짐이면 건너뜀) → ③ **Tier 2 대본 한 줄(`km_cli_stage.py` — 볼트 확인·구조 문서·VS·추천 태그·CLI 검색·1단 확장)을 «항상» 1회 «글자 그대로»** — Tier 1 이 `ok` 여도, QUICK 이어도 돈다. `VAULT_MODE=other` 여도 친다 — 같은 볼트인지는 Tier 1 블록이 찍은 `VAULT_MODE=` 값이고, 모델이 경로를 보고 바꾸지 않는다. **③ 대본을 치기 «전»에는 vault 를 Glob·Grep 도구나 rg/grep/find/ls/cat 으로 찾거나 Read 하지 않는다.** 로컬 파일 읽기는 ③ 뒤이고 `VAULT_PATH` 폴더가 있을 때만 — `VAULT_MODE=other` 여도 이 볼트는 로컬로 찾는다(서버가 준 `source_note` 경로를 이 볼트에서 여는 것만 금지). **vault 를 `rg`·`grep`·`find`·Grep 도구로 뒤지는 것은 Tier 2 대본이 `CLI_STATE` 를 찍은 «뒤»에만.** (이 본문이 붙여 둔 블록이 스스로 도는 것 — Tier 0-R `↳ $` 줄의 `rg --files` · Tier 1-S · Phase 2.5-B 역링크 grep — 은 예외로 그대로 돈다. 금지 대상은 모델이 직접 지어 치는 vault 글자 검색이다.) 예외 1 = Tier 0 블록의 규칙 원본 대본 1줄(`km_rules_route.py --auto`) — 같은/다른 vault 판정을 대본이 먼저 하고 `other` 확정이면 로컬 읽기 0.

> 📎 **참조 로드**: `search-references/` (명령 파일 기준 같은 디렉터리; Codex 스킬 기준 `../../../commands/search-references/`). **정상 Tier 1 성공·QUICK 경로 참조 Read = 0.** 아래 성공 계약을 이 엔트리에서 실행한다. 참조는 Tier 2 «확장»(관계·속성·태그·파일명 축 — Obsidian CLI 를 켰을 때만 · 첫 호출은 본문 대본 한 줄로 참조 없이)·Tier 3~4 폴백·DEEP·0건/빈약/lookup exact 0건/부재 단정 때만 조건부 1회 Read — 전부 선로드 ❌. 참조 Read = 규칙 로드(primary read 예산 **미포함**). **증거 노트 Read 기본 = 3** (QUICK 명시·얕은 질의 1-2 · DEEP·요구항목 미충족 ≤5 · 링크 추적 예산은 `phase-2.5-graph.txt`) · **WIDE(많이 읽어야 하는 질문) = 필요한 만큼 ≤20** — 아래 «모드·읽기 예산».

## Phase -1: 설정 읽기

1. `km-config.json` 은 **아래 블록(Bash)으로 읽는다 — 이 명령의 첫 도구 호출이다.** `cat`·Read 로 열지 않는다(적어 둔 토큰이 그대로 화면에 나온다 · 이 블록은 그 자리를 `***` 로 보여 준다). Glob·Grep 도구나 find 로 설정 파일·볼트를 찾지 않는다:
```bash
KM_FILE=./km-config.json; KM_CFG="${CLAUDE_PLUGIN_ROOT}/scripts/km_config.py"; [ -f "$KM_CFG" ] || KM_CFG="./.claude/scripts/km_config.py"; [ -f "$KM_CFG" ] || KM_CFG="./scripts/km_config.py"; [ -f "$KM_CFG" ] || [ -f ./.claude/scripts/km_cli_stage.py ] || KM_CFG="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_config.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
if [ -f "$KM_CFG" ]; then python3 -I -B "$KM_CFG" show "$KM_FILE" || echo "KM_CONFIG=읽지 못함 — python3 이 없거나 대본이 멈춤"; else echo "KM_CONFIG=읽지 못함 — 대본(km_config.py)을 찾지 못함 · km 플러그인을 최신으로 업데이트하거나, 이 폴더에 깐 옛 판을 install-to-project.sh 로 다시 깐 뒤 하세요"; fi
```
   `KM_CONFIG=현재 폴더에 없음` 일 때만 setup이 만든 위치를 본다(같은 블록에서 `KM_FILE=` 만 그 경로로 바꿔 친다). **`KM_CONFIG=읽지 못함` 은 «설정 없음»이 아니다** — 어느 볼트인지도, 어느 폴더를 빼야 하는지도 모르는 것이다. 파일을 다른 방법으로 열거나 볼트를 다른 데서 찾지 않고(아래 2번 ❌), 검색을 멈춘 뒤 그 줄의 까닭과 고치는 법만 답한다. `storage.obsidian.vaultPath` → `VAULT_PATH`; 있으면 확정값이며 Obsidian 재대조·경로 추측 금지.
2. vaultPath가 없을 때만 Obsidian `open:true` 경로를 확인한다. 넓은 find·후보 순회 금지:
```bash
OBSIDIAN_JSON=$(ls -1 \
  "$HOME/Library/Application Support/obsidian/obsidian.json" \
  /mnt/c/Users/*/AppData/Roaming/obsidian/obsidian.json \
  "$APPDATA/obsidian/obsidian.json" 2>/dev/null | head -1)
python3 -c 'import json,sys;d=json.load(open(sys.argv[1]))["vaults"];print("\n".join(v["path"] for v in d.values() if v.get("open")))' "$OBSIDIAN_JSON"
```
WSL 경로는 `wslpath -u`. 파일/열린 항목을 못 찾을 때만 사용자에게 1회 묻는다. 사용자가 적은 경로는 띄어쓰기까지 통째로 옮기고, 정말 있는 폴더인지와 `.obsidian`·최근 수정 md 유무를 확인한다. 둘 다 아니면 사용 전 재확인한다.
3. `obsidianCli.path` → `OBSIDIAN_CLI`(없으면 Tier 2 자동 감지), `obsidianCli.vault` → `OBSIDIAN_VAULT`(없으면 vaultPath basename).
4. endpoint 우선순위 = 설정 → 환경 → 기본값. 미설정도 기본값 탐침. 아래 할당·echo 뒤 Tier 1 실행:
```bash
# CONFIG_ENDPOINT = linking.semantic_adapter.endpoint (없으면 빈 값)
SEARCH_ENDPOINT="${CONFIG_ENDPOINT:-${GRAPHRAG_API_URL:-http://127.0.0.1:8400}}"
echo "SEARCH_ENDPOINT=${SEARCH_ENDPOINT}"
```
5. **폴더별 검색 설정(키가 없으면 지금 동작 그대로)** — `km-config.json` 의 `search` 아래 네 키: `search.graphrag`(기본 켜짐 · JSON `false` 면 Tier 1 을 통째로 건너뛴다 — 이 절차는 서버에 요청하지 않는다 — Tier 1 블록과 규칙 찾기 대본(`km_rules_route.py`)이 이 값을 읽어 서버에 묻지 않고, 깊은 검색 대본에는 서버 주소를 빈 값으로 넘기라고 안내한다. 도구가 막는 장치는 아니어서, 모델이 이 절차를 건너뛰고 설정된 서버 주소로 직접 요청하는 것까지 막지는 않는다 · `GRAPHRAG_STATE=disabled(config)` · 끝 줄 «검색 서버 꺼짐(설정)» · 기계 전체 끔 파일 `~/.claude-state/km-search-graphrag-off` 과 같은 길이고 까닭 표기만 다르다) · `search.memoryBank`(키가 없으면 메모리뱅크 플러그인이 켜져 있을 때만 찾음 · JSON `false` 면 Tier 0 메모리뱅크 조회 0회(이 볼트의 `km-config.json` 가운데 하나라도 `false` 면 꺼짐 — 이 폴더 · 볼트 · `~/.config/km` · 셋업한 폴더 · `true` · `"true"` · `"ask"` · `null` 이 아닌 값(`"false"` · `"off"` 등)은 모두 `false` 로 봄 · 적은 자리가 틀렸거나 파일 꼴이 깨졌어도 꺼짐) · `MB_STATE=disabled(config) mb_hits=0` · 끝 줄 «메모리뱅크 꺼짐(설정)» · JSON `true` 면 플러그인을 꺼 두었어도 깔려 있으면 찾음(이 폴더 · 볼트 · `~/.config/km` 가운데 맨 앞에 있는 파일에 적은 것만) · 글자 `"ask"` 면 사용자가 `true` 로 바꾸기 전에는 조회 0회 · `MB_STATE=ask`) · `search.showOtherVaultIndex`(기본 꺼짐 · 서버 색인이 이 볼트가 아닐 때(`VAULT_MODE=other`) 서버 결과의 노트 이름·본문 요약·연결은 기본으로 숨기고 한 줄만 낸다 — JSON `true` 일 때만 «다른 vault 인덱스 — 서버 본문 기반» 으로 보여 준다). **`search.sameVaultServer`**(2.0.6 · 다른 컴퓨터 · 도커 · 다른 계정에서 도는 검색 서버를 쓸 때만 · 그 서버가 이 볼트를 색인한 것이 맞으면 이 볼트의 노트 폴더가 적힌 파일에 주소를 글자 그대로 적는다 — 이 컴퓨터의 서버는 블록이 스스로 확인하므로 적지 않는다). `graphrag` 는 `true` 와 `null` 이 아닌 값을 모두 끔으로 보고 `showOtherVaultIndex` 는 JSON `true` 만 켬으로 본다. 파일이 없으면 기본값이다. 읽는 자리 = Tier 0 의 지난 대화 대본(`km_memory_bank.py`) · Tier 1 블록 맨 앞의 `km_search_server.py ask`(찾는 볼트의 `km-config.json` 만 본다 — 볼트 맨 위 · 전에 셋업한 자리 · 이 폴더 가운데 그 볼트를 가리키는 파일. 하나라도 `false` 면 끔, 없고 `true` 가 있으면 켬, 말이 없을 때만 볼트를 적지 않은 모든 폴더용 파일(`~/.config/km` 등)을 따른다. 지금 폴더가 다른 볼트면 그 설정은 안 쓴다 · 이 볼트의 설정 파일을 읽지 못하면 묻지 않는다). 덧(2.0): 다른 주소로 다시 보내지 않음 — Tier 1 성공 계약 절.

## Phase 0 — 모드·구조·대상

**Tier 1 curl 이전에는 모드·대상만 결정하고 vault 접근은 금지.** 구조 문서(Phase 0.4)는 Tier 2 대본 안에서 돈다.

## Phase 0: 모드 결정

query = "$ARGUMENTS"

IF query가 비어있으면:
  → "사용법: `/km:search <질문>` or `/km:search --deep <질문>`"
  → "예시: `/km:search MCP란?` | `/km:search --deep 프롬프트 엔지니어링 기법 비교`"
  → 종료

### 플래그 파싱
- `--quick` 또는 `-q` → **QUICK** (플래그 제거 후 나머지가 query)
- `--deep` 또는 `-d` → **DEEP** (플래그 제거 후 나머지가 query)
- `--wide` 또는 `-w` → **WIDE** (플래그 제거 후 나머지가 query · 근거 노트를 필요한 만큼 ≤20 읽는다)
- `--notes N` → **WIDE** + 읽기 상한 N (N 은 1~20 으로 자른다 · 20 넘게 적어도 20)
- `--no-moc` → MOC 제외, 원자 노트 전용
- 플래그 없음 → **AUTO**

### AUTO 라우팅
- WIDE: 답에 노트가 «여럿 따로» 들어가야 하는 질문 — 전수·나열(「전부/모두/빠짐없이/하나도/목록/각각/노트별/몇 개/타임라인/변천」 · 영어는 낱말 단위 all/every/list — install·small 의 일부 ❌) · 요구 항목 6개+ · 따로 짚은 대상 4개+. 묻는 대상이 2~3개뿐이면 「각각·모두」가 있어도 DEEP. 질문이 길다는 것만으로는 WIDE 가 아니다.
- DEEP: 문장형 5단어+, "~하려면/방법/비교/차이/관계/영향", 분석 요청("설명해줘/정리해줘"), 복수 개념("A vs B"), 방법론("어떻게/왜")
- QUICK: 그 외 (키워드 1-3개, 정의형 "~란?", 노트 찾기)

판정 직후 KM_MODE를 QUICK, DEEP 또는 WIDE로 할당하고 실행(AUTO는 최종값 아님 · `KM_NOTES` = `--notes N` 의 N, 없으면 빈 값):
```bash
case "${KM_MODE}" in QUICK) TOP_K=5; READ_CAP=3 ;; WIDE) TOP_K=20; READ_CAP="${KM_NOTES:-20}" ;; *) TOP_K=10; READ_CAP=8 ;; esac
case "$READ_CAP" in ''|*[!0-9]*) READ_CAP=20 ;; esac; [ "$READ_CAP" -gt 20 ] && READ_CAP=20; [ "$READ_CAP" -lt 1 ] && READ_CAP=1
echo "KM_MODE=${KM_MODE} TOP_K=${TOP_K}"
echo "READ_BUDGET=${KM_MODE}(cap ${READ_CAP})"
```
Tier 1 블록 맨 앞에 이 `TOP_K` 를 다시 적는다(셸 변수는 호출 사이에 안 남는다).
검색 시작마다 이전 KM_MODE·VAULT_MODE·KM_HITS를 버린다. 아래 마커는 실제 판정값만 출력한다. Bash 호출이 나뉘면 직전 stdout에서 관측한 값을 다음 호출에 명시적으로 재할당한다(셸 변수 지속 가정 금지). 영수증에는 이 검색에서 출력한 동일값을 넘긴다; 미관측 값은 인자를 생략한다.


## Phase 0.5: MOC 우선 라우팅

검색 결과 중 MOC 성격 노트(frontmatter `type`/`tags`에 MOC 포함, 또는 파일명에 `-MOC`)를 최상위로 고정한다:
0. `000-START-HERE/` 의 3문서가 결과에 있으면 파일명 축으로 MOC 로 «즉시» 분류하고, Phase 0.4 의 `ROUTE_HUBS` 를 📌 최상단 고정 후보에 합류시킨다.
1. 결과를 MOC / 원자 노트로 분류
2. 상위 최대 3개 MOC를 맨 위로 고정 (점수 순)
3. 원자 노트는 그 아래 점수 순
4. 표시: `📌 상위 MOC (N)` 섹션 + `📄 원자 노트 (N)` 섹션 분리 (MOC 0개면 📌 생략)

> Why: 노트가 많아질수록 원자 나열은 찾기 어려움 — MOC(지도 노트)가 허브·진입점 역할.

## Phase 0.6: 대상 고정(target binding) (Tier 0/1 «앞»에서 1회)

Tier 2 의 0-β 분해 JSON 을 **여기서 먼저** 산출한다(스폰 ❌ · 이 스킬을 실행하는 모델 자신이 도구 호출 전에 JSON 1개). 스키마(참조 없이 생성):
```json
{"intent":"nav|content|relation|meta|tag|temporal|mixed","targets":["노트명 후보 ≤3, 확신순"],"keywords":["핵심어 ≤5"],"tags":["태그 ≤3, # 제거"],"props":{"key":"value"},"path_hint":"폴더 힌트 or null","time":{"recent":false,"date":null},"axes":["bl|ln|prop|ctx|tag|full 실행 순서"],"topn":2}
```
여기에 다음 2키를 더한다:
- `target_status`: `resolved`(대상 개체 ≥1 을 질문에서 «근거 있게» 뽑음) · `unspecified`(대상 없는 일반·개념·비교 질문 — 개체를 지어내지 않는다) · `ambiguous`(같은 이름이 2+ 노트·허브에 걸림 — 둘 다 유지하고 라벨).
- `target_provenance`: {대상: `quote|wikilink|tag|proper_noun|alias:<출처 경로>`} — 별칭(한↔영 표기 등)은 **공개 입력에서만** 얻는다: 질문 본문 · 검색 결과 노트의 frontmatter `title`/`aliases` · MOC-Map 허브명. 정답표·문항별 사전 ❌.
- 대상은 «선택 사항»이다: `unspecified` 면 아래 티어를 원문 질의 그대로 진행한다(중단 ❌).
- 이 JSON 은 **답변에 내지 않는다**(강의 화면에 JSON ❌ · 셸 변수 매핑용으로 속으로만 쓴다). 답변 앞머리에는 평문 한 줄만 1회: `찾는 대상: <targets 를 « · » 로 이음 · 비면 «정해진 대상 없음»> · 핵심어: <keywords ≤5> · 질문 종류: <intent 우리말>` (intent 우리말 = nav 노트 찾기 · content 내용 · relation 관계 · meta 속성 · tag 태그 · temporal 시기 · mixed 여러 갈래). `KM_SEARCH_RUN_DIR` 환경변수가 있으면 JSON 은 그대로 그 폴더의 `decomp.json` 에 기록한다(파일 꼴·키 그대로 — 벤치가 읽는다).
- 셸 변수 매핑: TARGET_STATUS ← target_status · TARGETS ← targets 배열을 공백으로 결합 · KEYWORDS_TOP ← keywords 앞 3개를 공백으로 결합(Tier 1 의 T1_QUERY 가 이 세 값을 쓴다).



## Tier 0 — 메모리뱅크 축

Tier 1 «앞에» 같은 질의로 과거 대화·결정 경위를 1회 조회한다(memory.md 축⑥: 과거 경위 = 메모리뱅크 / 현재 정본 = vault). 결과는 vault 결과와 **합치지 않고** 별도 절 `🧠 메모리뱅크 (과거 대화)` 에 ≤3건 병기, 각 줄 라벨 `[mb:의미]` 또는 `[mb:글자]`. 없음·꺼짐·오류·0건이어도 **그대로 계속**(멈춤 ❌ · Tier 1 결과 불변).

메모리뱅크는 KM 과 따로 까는 다른 플러그인이다(없어도 KM 은 그대로 돈다). 어느 설치본을 부를지는 대본이 Claude Code 의 설치 기록과 켜짐 설정으로 정한다 — 껐거나 지운 플러그인의 지난 대화는 읽지 않는다. 메모리뱅크 1.11.0 부터는 낱말과 뜻을 함께 재는 기본 찾기(`--limit 3`)를 한 번 부르고, 그것이 실패했을 때만 글자(`--text`)로 찾는다. 그보다 옛 판은 의미(`--vector --limit 2`)와 글자(`--text --limit 1`)를 따로 부른다. 같은 대화의 같은 줄(`Lines A-B in <jsonl 경로>`)은 한 번만 낸다.

```bash
# 지난 대화 — 대본이 km-config.json 의 search.memoryBank 를 읽고, 켜져 있는 메모리뱅크 플러그인을 이름·마켓·자리와 상관없이 찾아
# 부른다(1.11.0 부터는 --limit 3 한 번 · 옛 판은 의미(--vector --limit 2)와 글자(--text --limit 1)를 1번씩). 찍는 줄 = [mb:…] 블록 ≤3 · MB_STATE · MB_TAIL · 알릴 것이 있으면 MB_NOTE · 안 깔렸거나 꺼 두었으면 MB_STATE 한 줄뿐
KM_MB="${CLAUDE_PLUGIN_ROOT}/scripts/km_memory_bank.py"; [ -f "$KM_MB" ] || KM_MB="./.claude/scripts/km_memory_bank.py"; [ -f "$KM_MB" ] || KM_MB="./scripts/km_memory_bank.py"
[ -f "$KM_MB" ] || KM_MB="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_memory_bank.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
MB_OUT="$([ -f "$KM_MB" ] && python3 -I -B "$KM_MB" --query="${QUERY}" --config ./km-config.json --config "${VAULT_PATH:+${VAULT_PATH}/km-config.json}" --config "$HOME/.config/km/km-config.json" --vault "${VAULT_PATH:-}")"
MB_LINE="$(printf '%s\n' "$MB_OUT" | grep '^MB_STATE=' | tail -1)"; MB_STATE="${MB_LINE#MB_STATE=}"; MB_STATE="${MB_STATE%% *}"; MB_HITS="${MB_LINE##*=}"
if [ -n "$MB_LINE" ]; then printf '%s\n' "$MB_OUT"
elif grep -qs memory-bank "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/plugins/installed_plugins.json"; then MB_STATE=error; MB_HITS=0; echo "MB_STATE=error mb_hits=0"; echo "MB_TAIL=+ 메모리뱅크 오류"; echo "MB_NOTE=지난 대화를 찾는 대본(km_memory_bank.py)이 돌지 않았습니다 — python3 이 깔려 있는지 보고, 있으면 KM 을 새 판으로 올려 보세요."
else MB_STATE=absent; MB_HITS=0
echo "MB_STATE=absent mb_hits=0"; fi
# 규칙 원본 축(Tier 0-R) — 이 블록과 «같은 Bash 호출»에서 그대로 실행(생략·바꿔 쓰기 ❌). 돌릴지는 대본이 정한다:
# GraphRAG 끔 스위치·서버 응답·결과 source_note 의 이 vault 실재를 대본이 직접 본다 → other 확정일 때만 skip 1줄
# 경로 = 아래 줄 그대로(Claude Code 가 ${CLAUDE_PLUGIN_ROOT} 를 이 플러그인 절대 경로로 바꿔 넣는다 · `:-` 꼴은 안 바뀜 · find 는 그 밖 하네스용)
KM_RULES="${CLAUDE_PLUGIN_ROOT}/scripts/km_rules_route.py"
[ -f "$KM_RULES" ] || KM_RULES="$(find "$HOME/.claude/plugins/cache" -path '*/km/*/scripts/km_rules_route.py' 2>/dev/null | sed -E 's#^.*/km/([^/]+)/scripts/#\1 &#' | sort -V | tail -1 | sed 's/^[^ ]* //')"
if [ -f "$KM_RULES" ]; then python3 "$KM_RULES" --auto --config "./km-config.json" --config "${VAULT_PATH}/km-config.json" --vault "${VAULT_PATH:-}" --query "${QUERY}"; else echo "RULES: helper 없음"; fi
```
- `RULES:` 아래 `[rules:index]`·`[rules:rg]` 줄 = repo 루트 규칙 원본 후보(≤5 · vault 노트 아님). 답변에 별도 절 `📐 규칙 원본 (N)` 으로 붙인다(Tier 1~4 결과 아래 · 순위 재배열 ❌).
- **원본 우선 원칙**: 질문이 운영 규칙·절차·봇·스킬·«지금 기준»을 묻고 후보가 1개+ 면, 후보 중 질문과 맞는 원본을 **최소 1개 Read** 해 vault 노트(사본·옛 기록)와 대조한다 — 둘이 다르면 원본이 «현재 기준», vault 노트는 «과거 경위». 읽은 경로는 출처에 그대로 적는다. 읽기 예산은 늘리지 않는다(이 Read 도 그 모드 예산 안 — 기본 3 · WIDE 면 `READ_CAP` 안).
- **끝 결정까지 읽기**: 연 원본은 날짜순 마지막 결정(해제·대체·정정·철회 표지)까지 읽고 그걸 «현재 기준»으로 쓴다 — 후보 아래 `↳ 결정 표지 …` 줄이 «질문과 맞는 절»의 줄 범위와 표지 줄 번호를 준다(그 줄까지 Read 범위에 넣는다 · 앞 문단의 «재개·도입»만 읽고 단정 ❌).
- **노트 찾기 = 대본 줄 먼저**: 원본이 가리키는 노트(`[[…]]`)는 후보 아래 `↳ 가리키는 노트` 줄(대본이 vault 안에서 미리 찾은 경로 · «볼트에 없음» · «규칙 원본»)을 그대로 쓴다 — 레포 루트 `find .`·`grep -r` ❌(수백만 파일 · 시한 초과 실측). 그 줄이 «노트 찾기 못 함»이면 바로 다음 `↳ $` 줄의 명령(`rg --files --hidden -g '<이름>.md' … -- "$VAULT_PATH"` — 이름은 대본이 작은따옴표로 감쌌고 경로는 `VAULT_PATH` 변수)만 `↳ $ ` 를 떼고 고치지 말고 그대로 1회 친다(이름·경로를 손으로 따옴표에 넣어 다시 쓰기 ❌ — 작은따옴표·`$(…)`·백틱이 든 이름이 명령이 된다 · 본문 grep·`vault-lookup.sh` 로 노트 이름 찾기 ❌ — 부하 때 3분+ 실측).
- `RULES: off` = km-config `search.ruleCorpus` 미설정(현행과 동일) · `RULES: v3 skip(vault_mode=other …)` = 다른 vault 색인이라 로컬 0회.
- 출력 규약: `[mb:의미] <프로젝트, 날짜> (<N>% 의미 유사도) — <첫 문장 ≤80자> (<jsonl 경로>:<Lines>)` · `[mb:글자] <프로젝트, 날짜> (글자 그대로 일치 · 점수 없음) — …` ≤3줄(`MB_HITS` = 중복 제거 뒤 블록 수). 글자 검색 블록에는 «% match» 가 없다 — 점수를 지어내지 않는다. 메모리뱅크 히트는 «과거 경위»이지 현재 정본이 아니다 — 사실 주장은 vault 결과(Tier 1~4)가 이기고, 「왜 그렇게 결정했나·전에 어떻게 했나」 질문은 [mb] 가 1순위(memory.md 「주입 ≠ 조회 · 조회가 이김」과 동축).
- 상태(`MB_STATE`): `ok` · `empty`(깔렸지만 색인된 대화가 아직 없음) · `notready`(부품 설치가 덜 끝남) · `timeout` · `error` · `ask`(km-config `search.memoryBank: "ask"` — 사용자가 아직 켜지 않음) · `absent`(안 깔림) · `disabled(plugin)`(플러그인을 꺼 둠) · `disabled(config)`(km-config `search.memoryBank: false`). `MB_NOTE=` 줄이 있으면 `🧠 메모리뱅크` 절에 옮긴다 — **«지난 대화도 함께 찾습니다»로 시작하는 줄은 처음 한 번만 나오는 안내라, 맞는 대화가 없어도 빼거나 줄이지 말고 파일 경로와 끄는 법까지 글자 그대로 옮긴다.** 나머지는 1줄로 옮기되, 그 안의 명령(`npm …` · `node …` · `claude …`)은 사용자가 복사해 치는 것이라 경로까지 글자 그대로 둔다. `empty`·`notready`·`timeout`·`error` 를 «지난 대화 없음»으로 쓰지 않는다. `ask` 는 그 글만 옮기고, 사용자가 켜 달라고 할 때만 그 값을 바꾼다. `absent`·`disabled(…)` 는 절을 내지 않고 끝 줄 칸만 쓴다. 이 셋에서는 설치 폴더를 뒤지거나 메모리뱅크의 CLI·도구를 직접 부르지 않고, 플러그인을 대신 켜지도 않는다(`ask` = 아직 승낙하지 않음 · `disabled` = 사용자가 꺼 둔 것 · `absent` = 대본이 설치 기록을 이미 다 봄).
- 의미 유사도 %는 맞는 정도가 아니다 — 가장 가까운 대화를 늘 내므로 무관한 질문에도 나온다(1.10.0 실측 77~82%). `⚠ 질문 낱말이 거의 없음` 이 붙은 [mb] 블록은 보인 글이 질문과 맞을 때만 옮기고, 맞는 블록이 하나도 없으면 «맞는 지난 대화 없음» 1줄로 쓴다.
- 마커: 답변 마지막 줄 맨 뒤에 `MB_TAIL=` 의 글을 그대로 붙인다(예: `+ 메모리뱅크(ok·2건)` · `+ 메모리뱅크 준비 중(색인 빔)`). `MB_TAIL=` 줄이 없으면(안 깔림·꺼 둠) 끝 줄은 전과 같이 적는다: `absent` = `+ 메모리뱅크(absent·0건)` · `disabled(config)` = `+ 메모리뱅크 꺼짐(설정)` · `disabled(plugin)` = `+ 메모리뱅크 꺼짐(플러그인)`. 부재 단정 발화 전엔 [mb] 0건도 함께 적는다(두 코퍼스는 서로 부재를 증명하지 않는다 · 꺼짐·준비 중이면 그대로 적고 0건이라 하지 않는다).


## 검색 엔진 — Tier 1 → Tier 2(항상 · other 여도 이 볼트 로컬로) → Tier 3~4 폴백 (Tier 0 뒤)

### Tier 1 — GraphRAG 서버 (설치된 경우, 의미 기반 하이브리드 검색)
resolved는 대상+핵심어 ≤7단어, unspecified는 원문.
> 끄는 길 둘 — 둘 다 아래 블록이 서버에 요청하지 않고 Tier 2 로 간다(명령 절차의 안내다 · 모델이 서버 주소로 직접 요청하는 것을 도구가 막지는 않는다): ① 이 볼트의 `km-config.json` 의 `search.graphrag: false` → `GRAPHRAG_STATE=disabled(config)` · 되돌리기 = 그 키 삭제 ② 기계 전체 스위치 파일 `~/.claude-state/km-search-graphrag-off` → `GRAPHRAG_STATE=disabled` · 되돌리기 = 그 파일 삭제. 뒤 절이 `disabled` 를 보는 자리(영수증 · Tier 4 문구)는 `disabled(config)` · `disabled(exclude)` 도 같은 길로 읽는다.
> 어느 폴더를 빼야 하는지 모를 때(2.0.3 · 설정 파일을 읽지 못함 · 목록에 뜻을 알 수 없는 줄 · 어느 볼트인지 모름)도 서버에 묻지 않는다 → `GRAPHRAG_STATE=disabled(exclude)`. 블록이 찍은 `검색 서버에 묻지 않음 — <까닭>` 을 답에 한 줄로 옮기고, 서버에 직접 묻는 명령을 따로 짓지 않는다. 까닭이 «볼트 폴더를 찾지 못함»이면 `VAULT_PATH` 가 이름 중간에서 잘렸는지 먼저 본다 — 폴더 이름에는 띄어쓰기가 흔하고 «회사 볼트»처럼 «볼트»로 끝나기도 한다. 맞는 폴더를 찾으면 그 경로로 설정 읽기부터 다시 하고, 못 찾으면 그 까닭을 전한다.
```bash
# 2.0.6: 묻기 전에 이 볼트의 설정을 본다(읽는 곳 = km_search_server.py) — 끔(on|off|unknown) · 다른 볼트 결과 보이기(0|1) · 물을 주소. 찾는 볼트의 설정만 본다 — 지금 폴더가 다른 볼트면 그 설정은 안 쓴다
KM_SRV="${CLAUDE_PLUGIN_ROOT}/scripts/km_search_server.py"; [ -f "$KM_SRV" ] || KM_SRV="./.claude/scripts/km_search_server.py"; [ -f "$KM_SRV" ] || KM_SRV="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_search_server.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
KM_CFG_LINE="$(python3 -I -B "$KM_SRV" ask --vault "${VAULT_PATH:-}" 2>/dev/null)"
KM_CFG_LINE="${KM_CFG_LINE:-unknown 0 - 검색 서버 설정을 읽는 대본(km_search_server.py)이 없거나 멈춤 — km 을 업데이트하세요}"
KM_CFG_GRAPHRAG="${KM_CFG_LINE%% *}"; KM_REST="${KM_CFG_LINE#* }"; SHOW_OTHER_VAULT="${KM_REST%% *}"; KM_REST="${KM_REST#* }"
[ "${KM_REST%% *}" = - ] || SEARCH_ENDPOINT="${KM_REST%% *}"   # 앞에서 읽은 주소 대신 이 볼트의 주소
# 2.0.3: 색인에서 뺀 폴더(/km:index exclude) — 어느 폴더인지 모르면 서버에 묻지 않고, 알면 그 안의 노트를 서버 결과에서도 뺀다(목록을 읽는 곳 = km_fts5_ws.py drop-excluded)
KM_FTS_PY="${CLAUDE_PLUGIN_ROOT}/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="./.claude/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_fts5_ws.py -path '*km*' 2>/dev/null | sort -V | tail -1)"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY=""
km_keep() { if [ -n "$KM_FTS_PY" ]; then python3 -I -B "$KM_FTS_PY" drop-excluded "$@" --vault "${VAULT_PATH:-}"; else command grep -qis '"excludeDirs"' "${VAULT_PATH:-.}/km-config.json" || cat; fi; }
if [ -n "$KM_FTS_PY" ]; then KM_WHY="$(km_keep --check)" || KM_WHY="${KM_WHY:-뺀 폴더를 확인하지 못함}"; elif command grep -qis '"excludeDirs"' "${VAULT_PATH:-.}/km-config.json"; then KM_WHY="뺀 폴더를 가릴 대본(km_fts5_ws.py)을 찾지 못함 — km 을 업데이트하세요"; else KM_WHY=""; fi
[ "$KM_CFG_GRAPHRAG" != unknown ] || KM_WHY="${KM_WHY:-${KM_REST#* }}"
if [ "$KM_CFG_GRAPHRAG" = off ]; then
GRAPHRAG_STATE="disabled(config)"; TIER1_RC=skip; ENDPOINT_SWITCHED=none
elif [ -e "$HOME/.claude-state/km-search-graphrag-off" ]; then
GRAPHRAG_STATE=disabled; TIER1_RC=skip; ENDPOINT_SWITCHED=none
elif [ -n "$KM_WHY" ]; then
GRAPHRAG_STATE="disabled(exclude)"; TIER1_RC=skip; ENDPOINT_SWITCHED=none; printf '검색 서버에 묻지 않음 — %s\n' "$KM_WHY"
else
T1_QUERY="${QUERY}"
[ "${TARGET_STATUS:-unspecified}" = "resolved" ] && [ -n "${TARGETS:-}" ] && T1_QUERY="${TARGETS} ${KEYWORDS_TOP:-}"
[ -n "${KM_SEARCH_RUN_DIR:-}" ] && printf 'target_status=%s\nquery=%s\n' "${TARGET_STATUS:-unspecified}" "${T1_QUERY}" > "${KM_SEARCH_RUN_DIR}/tier1-query.txt"
QUERY_ENCODED=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "${T1_QUERY}")
gr_fetch() { curl -s -w '\n%{http_code}' --connect-timeout 3 --max-time 60 \
"${1}/api/search?q=${QUERY_ENCODED}&top_k=${TOP_K}&mode=hybrid"; }
_raw="$(gr_fetch "${SEARCH_ENDPOINT}")"; TIER1_RC=$?
TIER1_CODE="${_raw##*$'\n'}"
TIER1_JSON="${_raw%$'\n'*}"
[ "$TIER1_CODE" != "200" ] || TIER1_JSON="$(printf '%s' "$TIER1_JSON" | km_keep --json)"   # 뺀 폴더가 없으면 받은 답 그대로
# 2.0: 되돌아가기 없음 — 정한 주소(설정 · 환경값 · 기본값 가운데 하나) 한 곳에만 1회. 실패하면 아래 상태 그대로 Tier 2 로
ENDPOINT_SWITCHED=none
if   [ $TIER1_RC -eq 0 ] && [ "$TIER1_CODE" = "200" ] && [ -n "$TIER1_JSON" ]; then
GRAPHRAG_STATE=ok
elif [ $TIER1_RC -eq 0 ] && [ -n "$TIER1_CODE" ] && [ "$TIER1_CODE" != "200" ]; then
GRAPHRAG_STATE=misrouted
elif [ $TIER1_RC -eq 7 ]; then GRAPHRAG_STATE=absent
else GRAPHRAG_STATE=unreachable
fi
if [ "$GRAPHRAG_STATE" = "absent" ] && [ -r /proc/net/tcp ] \
&& [ "$(wc -l < /proc/net/tcp)" -le 1 ]; then
GRAPHRAG_STATE=blocked
fi
fi
# 2.0.6: 답을 쓰기 전에 그 서버의 색인이 이 볼트의 것인지 본다 — 아니거나 모르면 결과를 비우고, 맞으면 이 볼트의 파일에서 확인된 것만으로 줄을 새로 짓는다
VAULT_MODE=""
if [ "$GRAPHRAG_STATE" = ok ]; then
KM_WHOSE="$(printf '%s' "$TIER1_JSON" | python3 -I -B "$KM_SRV" whose --vault "${VAULT_PATH:-}" --endpoint "$SEARCH_ENDPOINT" --show-other "$SHOW_OTHER_VAULT")"
case "$KM_WHOSE" in "VAULT_MODE=same "*) VAULT_MODE=same ;; *) VAULT_MODE=other ;; esac
TIER1_JSON="${KM_WHOSE##*$'\n'}"; [ -n "$KM_WHOSE" ] || TIER1_JSON='{"results": []}'
printf '%s\n' "$KM_WHOSE" | grep '^KM_SERVER_NOTE='
else TIER1_JSON=""   # 오류로 받은 글은 쓰지 않는다
fi
echo "GRAPHRAG_STATE=${GRAPHRAG_STATE} endpoint=${SEARCH_ENDPOINT} rc=${TIER1_RC}"
echo "VAULT_MODE=${VAULT_MODE}"
echo "ENDPOINT_SWITCHED=${ENDPOINT_SWITCHED:-none}"
echo "SHOW_OTHER_VAULT=${SHOW_OTHER_VAULT:-0}"
```
- `GRAPHRAG_STATE=ok` → 이 블록이 남긴 결과(`TIER1_JSON`)만 사용. 그 외 Tier 2+ **`GRAPHRAG_STATE` 유지**. ok 여도 Tier 2 대본 한 줄은 돈다(`VAULT_MODE=other` 여도 친다).
- **`VAULT_MODE=` 는 이 블록이 정한다(2.0.6 · `km_search_server.py whose`)** — `source_note` 경로가 이 볼트에 있는지로 짐작하지 않는다(README.md · 날짜 노트 같은 이름은 어느 볼트에나 있다). 블록은 그 서버가 열어 둔 색인에 적힌 기록(`/km:tofugraph build` 가 남긴다)을 본다. `same` = 이 볼트의 색인이고, 줄은 이 볼트의 파일에서 확인된 노트 경로 · 이름 · 점수만 남았다(설명 글은 없다 — 내용은 노트를 열어 읽는다). `other` = 다른 볼트의 색인이거나 확인하지 못했다 — 결과는 이미 비었다. `KM_SERVER_NOTE=` 줄이 있으면 그 글을 답에 한 줄로 옮긴다. 빈 값 = 서버의 답이 없음.
Tier 1 결과 파싱 직후 results 배열 길이를 출력한다. 오류/미파싱은 0건이 아니므로 마커를 내지 않는다:
```bash
unset KM_HITS
if [ "$GRAPHRAG_STATE" = "ok" ]; then
KM_HITS=$(printf '%s' "$TIER1_JSON" | python3 -c 'import json,sys; r=json.load(sys.stdin)["results"]; assert isinstance(r,list); print(len(r))') && echo "KM_HITS=${KM_HITS}"
# TIER1_TOP = source_note 상위 2개의 .md 뺀 이름(«이름1|이름2») — Tier 2 대본 1단 확장의 기본 노트(그 호출 맨 앞에 이 값을 다시 적는다)
TIER1_TOP="$(printf '%s' "$TIER1_JSON" | python3 -I -c 'import json,sys,os
try: r=json.load(sys.stdin)["results"]
except Exception: r=[]
ns=[]
for x in (r if isinstance(r,list) else []):
    s=(x.get("source_note") or "") if isinstance(x,dict) else ""
    n=os.path.splitext(os.path.basename(s))[0] if s.endswith(".md") else ""
    if n and "|" not in n and n not in ns: ns.append(n)
    if len(ns)>=2: break
print("|".join(ns))')"
echo "TIER1_TOP=${TIER1_TOP}"
# TIER1_PATHS = source_note 상위 3개의 볼트 상대 경로(«경로1|경로2|경로3») — Tier 2 대본이 `same` 을 한 번 더 확인하는 재료(6.2판 · 그 호출 맨 앞에 이 값을 다시 적는다)
TIER1_PATHS="$(printf '%s' "$TIER1_JSON" | python3 -I -c 'import json,sys
try: r=json.load(sys.stdin)["results"]
except Exception: r=[]
ps=[]
for x in (r if isinstance(r,list) else []):
    s=(x.get("source_note") or "") if isinstance(x,dict) else ""
    s=s.strip() if isinstance(s,str) else ""
    if s and "|" not in s and "\n" not in s and s not in ps: ps.append(s)
    if len(ps)>=3: break
print("|".join(ps))')"
echo "TIER1_PATHS=${TIER1_PATHS}"
fi
```

#### Tier 1 성공 계약 — 참조 없이 실행
- 결과별 `target_hit=title|path|body|none`은 별칭 일치 위치의 관측값이며 관련성 정답이 아니다. 이름 일치만으로 채택하지 않는다.
- 표시명=`entity`; `source_note`는 있을 때만 vault 상대 경로. 빈 `description`은 근거가 아니다. 같은 볼트인지는 Tier 1 블록이 이미 `VAULT_MODE=` 로 찍었다 — 경로 하나가 이 볼트에 있는지 보고 다시 정하지 않는다.
- 이후 모든 절이 이 값을 따른다(단 Tier 2 대본이 `VAULT_MODE_CHECK=… → VAULT_MODE=other` 를 찍으면 그 값으로 내려 따른다). 다른 vault 탐색·Obsidian 설정 대조 금지(Phase -1의 vaultPath 미설정 판정만 별개). `same`+source_note면 로컬 Read 허용.
- **`other` 의 뜻** = «서버가 색인한 것이 이 볼트가 아니거나, 이 볼트의 것인지 확인하지 못했다»일 뿐이다. `VAULT_PATH` 는 이 사용자의 실제 로컬 볼트이므로: ① 서버 결과는 이 볼트 것이 아니니 **기본으로 화면에 내지 않는다** — 노트 이름·본문 요약·연결·`[target]` 보강 전부 빼고 답변에 `KM_SERVER_NOTE=` 의 글 한 줄만 옮긴다(숨긴 까닭과 다시 나오게 하는 법이 그 안에 있다). ② **이 볼트는 로컬로 정상 검색한다** — Tier 2 대본(구조 문서·Obsidian CLI·로컬 본문 색인·1단 확장)·Tier 3~4 폴백·원문 Read·Phase 2.5 가 `VAULT_PATH` 를 대상으로 `same` 때와 똑같이 돈다. ③ 서버가 준 `source_note` 경로를 이 볼트에서 열거나 경로 변환하는 일만 계속 금지(다른 볼트 경로다). ④ `SHOW_OTHER_VAULT=1`(Tier 1 블록이 찍은 값) 일 때만 서버 결과를 «다른 vault 인덱스 — 서버 본문 기반» 으로 따로 보여 주고, 그 원문은 아래 caller 의 other 갈래(`/api/note`)로만 받는다. ⑤ `VAULT_PATH` 가 비었거나 그 폴더가 없을 때만 예전처럼 로컬 0회(찾을 로컬 볼트가 없다). Tier 2 대본이 `VAULT_MODE_CHECK … → VAULT_MODE=other` 로 내린 경우도 같다.
- 원문 식별은 `entity`가 아닌 검색 결과의 `source_note`로 한다. 아래 caller에 실제 결과의 경로·표시명을 전달한다. same은 해당 vault 내부의 정확 경로만 읽고 API를 호출하지 않는다. other는 `SHOW_OTHER_VAULT=1` 일 때만 이 caller 를 부르고(기본 숨김이면 서버 결과 원문을 받지 않는다 · 이 볼트 로컬 노트 원문은 Tier 2~4 경로를 Read), 로컬 접근 없이 기존 이름 기반 API를 한 번 사용하되, 반환 `note_path`와 기대 `source_note`의 NFC 상대경로가 정확히 일치하기 전에는 본문을 출력·채택하지 않는다. basename 일치나 임의 접두어 제거는 금지한다.
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/km_note_caller.sh" \
  "$VAULT_MODE" "${VAULT_PATH:-}" "$SOURCE_NOTE" "$ENTITY" "$SEARCH_ENDPOINT"
```
- caller는 경로 없음·절대경로·부모탈출·symlink·다른 경로·잘못된 JSON·HTTP 실패를 `unmeasured`/exit 3으로 돌려주며, 원문 확보 0건 성공으로 바꾸지 않는다. 해당 본문은 인용/확보 건수에 포함하지 않고 `원문 미확보 — 식별 불확실/서버 메타데이터 기반`으로 남긴다. 이름 변경 재시도 0, 다른 후보는 원래 읽기로 한 건수 안에서 계속한다. connect 3초/전체 15초·max_chars 2500은 유지한다.
- other 답변 말미 = Tier 2 대본이 찍은 끝 줄 그대로 — 기본(숨김)은 `검색: 이 볼트 로컬 검색(<로컬 티어>) · 연결된 서버는 이 볼트의 색인으로 확인되지 않아 숨김 · 로컬 …`(Obsidian CLI 를 켰으면 `· CLI …`), `SHOW_OTHER_VAULT=1` 이면 `검색: 이 볼트 로컬 검색(<로컬 티어>) + GraphRAG 서버 (다른 vault 인덱스 — 서버 본문 기반) · 로컬 …`(`VAULT_PATH` 가 없어 로컬을 못 돌렸으면 `검색: GraphRAG 서버 (다른 vault 인덱스 — 서버 본문 기반)` 또는 숨김 한 줄). 이 볼트를 서버 색인에 넣는 법은 `KM_SERVER_NOTE=` 의 글로만 알리고(프로젝트에만 깔았으면 `km:` 을 뺀다), «구축할까요?» 같은 질문으로 띄우지 않는다. 이 caller가 빌드를 실행하지 않는다.
- 지도에 실제로 나온 링크를 따라 원문을 확보할 때만 위키링크 이름 풀기(`km_wikilink_resolver.py`)를 쓴다. LINK_TARGET_NAME은 검증된 지도 단편에서 읽은 위키링크 대상 이름이며 미리 알고 있는 경로를 대신 넣지 않는다. same에서만 vault 파일목록을 만들고 후보가 유일할 때 정규 경로를 위 원문 찾기 검사(`km_note_caller.sh`)로 넘긴다. 여러 후보는 같은 줄의 backtick으로 감싼 vault-root 상대 폴더 힌트로만 좁힌다. 뿌리 없는 부분 폴더 힌트는 추측하지 않는다. /가 든 링크는 vault 뿌리·지도 기준 경로가 안 맞을 때만 폴더 경계 기준 끝맞춤을 허용하며 여전히 후보 1개만 채택한다. 스캔 오류/정규화 충돌/모호함은 미확보, other는 로컬 탐색 0이다.
```bash
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/km_wikilink_resolver.py" \
  --mode "$VAULT_MODE" --root "${VAULT_PATH:-}" \
  --map-source "$SOURCE_NOTE" --target-name "$LINK_TARGET_NAME"
```
- 이름 풀기 결과는 단편 SHA·frontmatter 포함 여부·링크 위치·같은 줄 힌트·전체목록 SHA/오류·해소 전후 후보를 돌려준다. 유일성은 그 시점의 비원자적 정규 md 파일목록 관측에 한정하며, 새 파일이 이후 생기지 않는다는 보장은 하지 않는다. 본문 2500자 예산과 경로 일치 검사는 유지한다.
- 서버 주소(설정 → 환경값 `GRAPHRAG_API_URL` → 기본값 가운데 하나)에는 1회만 보낸다 — 답이 없어도 다른 주소(기본 127.0.0.1:8400 포함)로 다시 보내지 않는다(2.0). `ENDPOINT_SWITCHED` 는 늘 `none`(영수증 호환 줄). 경로 접두어는 vault 식별자가 아니다.
- `--max-time 60`: 냉시작 지연 때문에 connect-timeout만으로 부족하다. 조정 시 관측 정상 시간보다 넉넉히 잡는다. `/health` 200으로 검색 정상을 판단하지 않는다.
- 서버 미기동/미설치면 조용히 Tier 2; `/km:tofugraph`로 구축하면 자동 사용. 질의는 3~7단어 권장(문장도 허용); 빈손이어도 동일 질의 재시도 금지. 별칭·한/영 등 표현을 1회 바꾸고 다음 티어로 간다.

#### Phase 0.4: 구조 문서 축 (000-START-HERE)

**이 축은 Tier 2 대본(`km_cli_stage.py`) 안에서 돈다** — 그래프가 켜졌든(ok)·꺼졌든(disabled)·실패했든 Tier 1 다음에 항상 1회(`VAULT_MODE=other` 여도). 대본이 `STRUCT_DOCS` + MOC-Map 경로 점수(`km_search_guard.py route` 함수 그대로)를 돌려 `ROUTE_SCAN`·`ROUTE_HUB_COUNT`·`ROUTE_AMBIGUOUS`·`ROUTE_HUBS`·`MAP_RESULT` 를 찍는다. `MOC-Map` 전체는 로컬 메타데이터로 스캔하되 선택 허브의 원문 근거만 합계 ≤130줄 읽는다. `other` 여도 `VAULT_PATH` 폴더가 있으면 이 볼트 구조 문서로 그대로 돈다 — `VAULT_PATH` 가 비었거나 폴더가 없을 때만 로컬 접근 0(대본이 `STRUCT_STATE=skip(other)` 만 찍는다).

- `STRUCT_DOCS` 가 3 미만이면 답변에 「구조 문서 없음(<빠진 것>) — `/km:setup` 재실행으로 생성」 1줄을 적고 **그대로 계속 진행**한다(멈춤 ❌).

##### Phase 0.4-D: 지도 하강 — 글자 점수가 애매할 때만
Tier 2 대본이 찍은 `ROUTE_AMBIGUOUS=1`(= `MAP_RESULT` 의 `ambiguous` true 또는 Phase 0.6 `target_status=ambiguous`)이면, 글자 점수로 고른 `ROUTE_HUBS` 를 그대로 쓰지 않고 **이 스킬을 실행하는 모델이** 지도에 적힌 허브 한 줄 설명을 읽고 골라 내려간다. `ambiguity` 값 = `no_match`(키워드가 걸린 허브 0) · `partial_match`(모든 키워드를 가진 허브 없음) · `tie_at_cut`(3번째와 4번째 허브 점수가 같아 줄 순서로 잘림). 둘 다 아니면 이 절은 1줄 마커만 내고 건너뛴다(현행 그대로). 로컬 지도 접근 0회는 `VAULT_PATH` 가 비었거나 폴더가 없을 때뿐이다(`other` 여도 이 볼트 지도는 연다).
```bash
# Tier 2 대본이 찍은 ROUTE_AMBIGUOUS·QUERY_KEYWORDS 를 다시 넣는다(셸 변수는 호출 사이에 안 남음)
STRUCT_DIR="${VAULT_PATH}/000-START-HERE"; ROUTE_AMBIGUOUS="${ROUTE_AMBIGUOUS:-0}"; QUERY_KEYWORDS="${QUERY_KEYWORDS:-${KEYWORDS_TOP:-}}"
[ "${TARGET_STATUS:-}" = "ambiguous" ] && ROUTE_AMBIGUOUS=1
echo "ROUTE_AMBIGUOUS=${ROUTE_AMBIGUOUS}"
if [ "$ROUTE_AMBIGUOUS" = 1 ] && [ -n "${VAULT_PATH:-}" ] && [ -d "${VAULT_PATH}" ]; then
  python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/km_search_guard.py" \
    menu --map "$STRUCT_DIR/MOC-Map.md" --keywords "$QUERY_KEYWORDS"
fi
```
- **1단 · 메뉴**: 출력 `items`(글자가 하나라도 걸린 허브 ≤60 · 점수순 · 제목·폴더·한 줄 설명·vault 경로 `note`)와 `folders`(최상위 폴더별 허브 수)를 읽고, 질문 «원문»에 맞는 허브를 순위대로 ≤5 고른다(앞 3 = 📌 고정 후보 · 나머지 = 후보). 맞는 게 없으면(빈 목록 포함) 폴더 하나를 2단으로 연다.
- **2단 · 폴더(선택)**: `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/km_search_guard.py" menu --map "$STRUCT_DIR/MOC-Map.md" --folder "<폴더>"` — 그 폴더 아래 허브(들어오는 링크 많은 순 ≤60)와 `subfolders`. 고르는 규칙은 1단과 같다.
- **3단 · 허브 안(선택)**: 질문이 허브 «아래» 특정 노트를 찾는 것이면 고른 허브 1개의 `note` 로 `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/km_search_guard.py" outlinks --root "$VAULT_PATH" --hub "<note>"` — 그 허브 노트에 적힌 링크 ≤40(링크가 놓인 줄 글 포함 · 본문 2,500자 예산과 별개로 링크 목록만)에서 노트를 고른다. 열기는 원문 찾기와 같은 «심볼릭 링크를 따라가지 않는 열기» · vault 밖 경로 = `unmeasured`.
- **예산·규칙**: 하강 단계 합계 ≤3(메뉴 1 + 폴더 ≤1 + 허브 안 ≤1) · 목록 밖 이름 지어내기 ❌. 고른 허브는 `ROUTE_HUBS` 를 대신하고(📌 고정 후보 · `[descent]` 라벨), 3단에서 고른 노트(허브와 섞어 최종 ≤5)는 `[descent:note]` 라벨로 Tier 1 결과 **아래**에 덧붙인다(Tier 1 순위 재배열 ❌ · 채택은 본문 근거로).
- **폴백**: 메뉴 `unmeasured`·고를 것 없음·단계 실패 = 글자 점수 `ROUTE_HUBS` 그대로(현행 경로).
- 마커 1줄: `ROUTE_DESCENT=used(<단계 수>)` 또는 `ROUTE_DESCENT=skipped(clear|no-vault|fallback)`. 마지막 티어 줄의 `허브 <k>` = 최종 허브 수.

#### Tier 1-S — 신선도 보강 (서버 무변경 · Tier 1 결과 불변)
Tier 1 이 `GRAPHRAG_STATE=ok` 로 끝난 «직후» 1회. 색인 뒤에 생기거나 고친 노트를 «없다»로 읽지 않게 하는 보강이다(폴백 아님 · CLI 를 켰을 때만 CLI 로 찾고, 끔이면 색인 나이 경고와 `FRESH:` 1줄뿐).
```bash
STALE_MIN="${KM_SEARCH_STALE_MIN:-40}"   # 증분 색인 주기(30분)+빌드 여유
# 맨 앞 줄에 Tier 1 블록이 찍은 GRAPHRAG_STATE · VAULT_MODE · endpoint(= SEARCH_ENDPOINT) 와 QUERY · VAULT_PATH 를 다시 적는다 — 서버의 답이 있고 이 볼트의 것일 때만 묻는다
[ "${GRAPHRAG_STATE:-}" = ok ] && [ "${VAULT_MODE:-}" = same ] && T1_OURS=1 || T1_OURS=0
FIN=$([ "$T1_OURS" = 0 ] || curl -s --connect-timeout 3 --max-time 3 "${SEARCH_ENDPOINT}/health" | python3 -c 'import sys,json
try: print(json.load(sys.stdin)["index_update"].get("finished_at") or "")
except Exception: print("")')
AGE_MIN=$(python3 -c 'import sys,datetime
f=sys.argv[1]
if not f: print(99999); sys.exit()
t=datetime.datetime.fromisoformat(f); print(int((datetime.datetime.now(t.tzinfo)-t).total_seconds()//60))' "$FIN")
RECENT=0; printf '%s' "${QUERY}" | grep -qE "오늘|어제|최근|이번 주|방금|$(date +%Y-%m-%d)|$(date -v-1d +%Y-%m-%d 2>/dev/null || date -d yesterday +%Y-%m-%d)" && RECENT=1
FRESH_CLI="${OBSIDIAN_CLI:-/Applications/Obsidian.app/Contents/MacOS/obsidian-cli}"
case "${KM_OBSIDIAN_CLI:-off}" in [Oo][Nn]|1|[Tt]rue|[Yy]es) KM_OCLI=on ;; *) KM_OCLI=off ;; esac   # 7판(2.0): Obsidian CLI 는 켰을 때만
if [ "$T1_OURS" = 1 ] && [ "$AGE_MIN" -gt "$STALE_MIN" ]; then
  echo "⚠ 색인 나이 ${AGE_MIN}분(finished_at ${FIN:-없음}) — 그 이후 생성·수정된 노트는 Tier 1 결과에 없음"
fi
# CLI 질의 이스케이프 — Obsidian 검색은 `낱말:`·`14:26` 꼴을 연산자로 읽는다
KM_CLI_Q="${CLAUDE_PLUGIN_ROOT}/scripts/km_cli_query.py"  # 맨 꼴만 치환됨(`:-` 꼴 ❌ · Tier 0 KM_RULES 줄과 같은 이유)
[ -f "$KM_CLI_Q" ] || KM_CLI_Q="$(find "$HOME/.claude/plugins/cache" -path '*/km/*/scripts/km_cli_query.py' 2>/dev/null | sed -E 's#^.*/km/([^/]+)/scripts/#\1 &#' | sort -V | tail -1 | sed 's/^[^ ]* //')"
cliq() { if [ -f "$KM_CLI_Q" ]; then python3 "$KM_CLI_Q" "${1}"; else printf '%s' "${1}" | sed -E 's/([^[:space:]"]):([[:space:])]|$)/\1\2/g'; fi; }
FRESH_JSON=""
if [ "$T1_OURS" = 1 ] && { [ "$AGE_MIN" -gt "$STALE_MIN" ] || [ "$RECENT" = 1 ]; } && [ "$KM_OCLI" = on ] && [ -x "$FRESH_CLI" ]; then
  # 질의 = Phase 0.6 키워드 앞 2개(CLI 는 낱말 전부 일치) · 비면 원문
  FRESH_Q="$(printf '%s' "${KEYWORDS_TOP:-}" | awk '{print $(1), $(2)}' | sed 's/ *$//')"; [ -n "$FRESH_Q" ] || FRESH_Q="${QUERY}"
  FRESH_RAW="$(perl -e 'alarm shift; exec @ARGV' "${KM_CLI_TIMEOUT:-20}" "$FRESH_CLI" ${OBSIDIAN_VAULT:+vault="${OBSIDIAN_VAULT}"} search query="$(cliq "${FRESH_Q}")" format=json limit=20 2>/dev/null)"
  # JSON 배열 1건+ 일 때만 보강으로 인정(오류 문자열·「No matches found.」 도 비어 있지 않아 예전엔 yes 로 찍혔다)
  FRESH_JSON="$(printf '%s' "$FRESH_RAW" | python3 -c 'import sys,json
try:
    r=json.load(sys.stdin); print(json.dumps(r, ensure_ascii=False) if isinstance(r,list) and r else "")
except Exception: print("")')"
  [ -z "$FRESH_JSON" ] && [ -n "$FRESH_RAW" ] && echo "FRESH_CLI_OUT=$(printf '%s' "$FRESH_RAW" | head -1 | cut -c1-80)"
  # 2.0.3: 색인에서 뺀 폴더(/km:index exclude) 안 노트는 이 보강에서도 뺀다
  KM_FTS_PY="${CLAUDE_PLUGIN_ROOT}/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="./.claude/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_fts5_ws.py -path '*km*' 2>/dev/null | sort -V | tail -1)"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY=""
  km_keep() { if [ -n "$KM_FTS_PY" ]; then python3 -I -B "$KM_FTS_PY" drop-excluded "$@" --vault "${VAULT_PATH}"; else command grep -qis '"excludeDirs"' "${VAULT_PATH}/km-config.json" || cat; fi; }
  [ -z "$FRESH_JSON" ] || FRESH_JSON="$(printf '%s' "$FRESH_JSON" | km_keep --json)"
fi
echo "FRESH: age=${AGE_MIN}m recent=${RECENT} supplement=$([ -n "${FRESH_JSON:-}" ] && echo yes || echo no)"
```
- `FRESH_JSON` 이 있으면 Tier 1 결과에 없는 경로 상위 5개를 `[fresh:cli]` 라벨로 Tier 1 결과 **아래**에 덧붙인다(순위 재배열 ❌). 없으면 출력은 `FRESH:` 1줄뿐.
- Tier 1 top5 중 `source_note` 결손 3+ → `⚠ source_note 결손 N/5` 1줄 병기.

#### Tier 1-T — 대상 보강 (Tier 1 결과 불변 · 1회)
  - 조건: `target_status=resolved` 이고 Tier 1 top10 의 target_hit 가 전부 `none` 이면 **보강 질의 1회**
  - 동작: `q = <targets> + <keywords 앞 3>`(Tier 1 질의와 같은 대상 고정 — 핵심어만 앞 3개로 축소) 로 아래 블록을 1회 쳐 Tier 1 결과에 «없는» 경로만 `[target]` 라벨로 Tier 1 결과 **아래**에 덧붙인다(순위 재배열 ❌ · 서버에 묻는 명령을 따로 짓지 않는다 — 뺀 폴더를 가리는 줄이 이 블록에 들어 있다). 추가로 대상이 (a) MOC-Map `ROUTE_HUBS` 의 허브면 그 허브의 outlink ≤15(`km_search_guard.py outlinks`) (b) vault 폴더명과 일치하면 그 폴더 하위 md ≤15(`EXCLUDE_DIRS=` 줄의 폴더는 빼고) 를 `[target:hub]`/`[target:folder]` 라벨로 덧붙인다. 보강으로 들어온 후보는 «후보» 일 뿐 채택은 본문 근거로 판단한다.
  - 기록: `KM_SEARCH_RUN_DIR` 가 있으면 그 폴더의 `target-boost.json` 에도 기록: {targets, tier1_target_hit_n, requery, added:[{path,label}]}.
```bash
# 맨 앞 줄에 Tier 1 블록이 찍은 GRAPHRAG_STATE · VAULT_MODE · endpoint(= SEARCH_ENDPOINT) 와 VAULT_PATH · TOP_K · BOOST_Q(= <targets> + <keywords 앞 3>)를 적는다 — 서버의 답이 없었거나 이 볼트의 것이 아니면, 대본을 못 찾거나 뺀 폴더를 모르면 묻지 않는다
KM_SRV="${CLAUDE_PLUGIN_ROOT}/scripts/km_search_server.py"; [ -f "$KM_SRV" ] || KM_SRV="./.claude/scripts/km_search_server.py"; [ -f "$KM_SRV" ] || KM_SRV="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_search_server.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
KM_FTS_PY="${CLAUDE_PLUGIN_ROOT}/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="./.claude/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_fts5_ws.py -path '*km*' 2>/dev/null | sort -V | tail -1)"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY=""
if [ "${GRAPHRAG_STATE:-}" = ok ] && [ "${VAULT_MODE:-}" = same ] && [ -n "$KM_FTS_PY" ] && python3 -I -B "$KM_FTS_PY" drop-excluded --check --vault "${VAULT_PATH:-}"; then
  curl -s --connect-timeout 3 --max-time 60 -G --data-urlencode "q=${BOOST_Q}" -d "top_k=${TOP_K:-10}" -d mode=hybrid "${SEARCH_ENDPOINT}/api/search" | python3 -I -B "$KM_FTS_PY" drop-excluded --json --vault "${VAULT_PATH:-}" | python3 -I -B "$KM_SRV" whose --known same --plain --vault "${VAULT_PATH:-}"
fi
```

#### Tier 1-R — (옮김) 규칙 원본 축은 Tier 0 블록에서 이미 돈다
규칙 원본 후보(`RULES:` 줄)는 Tier 0 블록의 `km_rules_route.py --auto` 가 Tier 1 성공·실패와 무관하게 1회 낸다 — 여기서 다시 돌리지 않는다(쓰는 법 = Tier 0 «원본 우선 원칙» · 정답표·문항별 사전 ❌ · 후보는 규칙·스킬·공용 정본과 루트 AGENTS.md·CLAUDE.md 에서만).

**other 보호:** Tier 1-S의 로컬 CLI 보강 및 Tier 1-T의 보강(재질의·로컬 hub/folder)은 «서버 결과를 보강하는» 절이라 `VAULT_MODE=same`일 때만 실행한다. `other`에서 이 볼트 로컬 검색은 Tier 2 대본이 한다(서버 결과는 기본 숨김 · `SHOW_OTHER_VAULT=1` 이어도 서버 쪽은 서버 질의·서버 body만). 규칙 원본 축(Tier 0-R)의 로컬 읽기는 대본이 `other` 를 확정하면 0회다(`RULES: v3 skip(vault_mode=other …)` 1줄).

### Tier 2 — Obsidian CLI 단계 대본 한 줄 (항상 1회 · 같은 볼트인지는 Tier 1 이 찍은 값대로)
**도는 때**: `VAULT_MODE=` 를 찍은 «바로 다음» Bash 호출 = 아래 블록이다. Tier 1 이 `ok` 여도, QUICK 이어도, 그래프가 꺼졌거나(`disabled`)·실패해 `VAULT_MODE` 가 비었어도 같은 블록을 1회 친다(비면 빈 값 그대로 넘긴다). `VAULT_MODE=other` 여도 친다 — `VAULT_PATH` 폴더가 있으면 이 볼트를 로컬로 단계를 다 돈다(서버가 준 `TIER1_TOP` 이름은 1단 확장에 안 쓴다 — `EXT_DROP=…` 1줄). 대본은 `same` 을 받았을 때만 `TIER1_PATHS`(Tier 1 결과 경로 상위 3건)를 볼트에서 보고, 하나도 없으면 `other` 로 내린다 — 경로가 있다는 까닭으로 `other` 를 `same` 으로 올리지 않는다(2.0.6). `VAULT_PATH` 가 비었거나 폴더가 없을 때만 `STRUCT_STATE=skip(other)` + `KM_STAGES` 만 찍는다(로컬 읽기·CLI 0).
**그대로 친다**: 아래 3줄을 «글자 그대로» 한 Bash 호출로 친다 — 줄이기·다시 쓰기·단계를 손으로 나눠 치기 ❌. 볼트 확인 · 구조 문서 3개 + MOC-Map 경로 점수(Phase 0.4) · VAULT-STRUCTURE 폴더 줄 · 추천 태그 · 글자 검색 · 1단 확장(속성·역링크·링크·태그·type)은 전부 대본(`scripts/km_cli_stage.py`) 안에서 돈다. vault 를 `rg`·`grep`·`find`·Grep 도구로 뒤지기 «전에» 친다 — 참조 파일을 먼저 읽을 필요 없다.
**넣을 값**: 셸 변수는 호출 사이에 안 남는다 — 블록 «맨 앞 줄»에 직전 출력에서 관측한 값을 다시 적는다(예: `VAULT_PATH="…"; OBSIDIAN_VAULT="…"; VAULT_MODE="same"; GRAPHRAG_STATE="…"; SHOW_OTHER_VAULT="…"; KEYWORDS_TOP="…"; QUERY="…"; TARGET_STATUS="…"; TIER1_TOP="…"; TIER1_PATHS="…"` — 관측 안 된 값은 빈 값 · `TIER1_TOP`·`TIER1_PATHS`·`SHOW_OTHER_VAULT` = Tier 1 블록이 찍은 줄 그대로 · `TAG_PICK`·`EXT_NOTES` 는 보통 비운다). 아래 3줄 자체는 고치지 않는다.
```bash
KM_STAGE="${CLAUDE_PLUGIN_ROOT}/scripts/km_cli_stage.py"; [ -f "$KM_STAGE" ] || KM_STAGE="./.claude/scripts/km_cli_stage.py"
[ -f "$KM_STAGE" ] || KM_STAGE="$(find "$HOME/.claude/plugins/cache" -name km_cli_stage.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
if [ -f "$KM_STAGE" ]; then python3 -I -B "$KM_STAGE" --vault-path "${VAULT_PATH:-}" --vault-name "${OBSIDIAN_VAULT:-}" --cli "${OBSIDIAN_CLI:-}" --vault-mode "${VAULT_MODE:-}" --keywords "${KEYWORDS_TOP:-}" --query "${QUERY:-}" --target-status "${TARGET_STATUS:-}" --tier1-top "${TIER1_TOP:-}" --tier1-paths "${TIER1_PATHS:-}" --tag-map "${KM_TAG_MAP:-}" --graphrag-state "${GRAPHRAG_STATE:-}" --tag-pick "${TAG_PICK:-}" --ext-notes "${EXT_NOTES:-}" --show-other "${SHOW_OTHER_VAULT:-}"; else echo "KM_STAGE=대본 없음 — search-references/tier2-cli.txt 를 Read 해 그 블록으로 간다"; fi
```
- **7판(2.0) · Obsidian CLI 기본 끔**: 대본은 기본으로 Obsidian CLI 를 부르지 않는다 — 볼트 확인은 폴더·`.obsidian`, 글자 검색은 로컬 본문 색인(없으면 디스크 글자 검색), 추천 태그 검색·1단 확장은 마크다운을 직접 읽는다(결과 줄 꼴은 같다 · CLI 수 칸 `calls`·`c_*`·`cli_try`·`retry`·`ext_calls` = 0 · `KM_STAGES … src=local`). Obsidian CLI 는 환경값 `KM_OBSIDIAN_CLI=on` 일 때만 쓴다(`src=cli` · 그때 CLI 호출마다 시한 `KM_CLI_TIMEOUT` 20초 · 합계 ≤14 · 볼트 인자 맨 앞 · 앞머리 볼트 확인이 막혀도 계속 · Tier 1-S 신선도 보강·Phase 2.5-B 역링크의 CLI 도 같은 값을 본다). `본문 색인 없음 — /km:index rebuild …` 줄이 찍히면 그 안내 1줄을 답에 옮긴다.
- **읽는 법**: 대본이 찍은 결과 줄(`[vs]`·`[tag-rec:#t]`·`[fts]`·`[fts-snip]`·`[cli]`·`[prop]`·`[bl]`·`[ln]`·`[tag:#t]`·`[type:<v>]`·`[status:<v>]`)은 Tier 1 결과가 있으면 그 «아래»에 덧붙인다(Tier 1 순위 재배열 ❌ · 채택은 노트 본문 근거로 · 역링크 많은 노트 = 허브 후보). `[vs]` 줄의 폴더는 `[cli]` 경로 추리기·path_hint 에 쓴다. 마지막 줄은 늘 `KM_STAGES …`(어느 단계가 돌았고 무엇을 냈는지 · 실제 CLI 명령 종류별 수 `c_*` · 실행마다 새로 뽑는 `run=`) — 영수증 블록에 그 줄을 다시 넣는다. 표지 줄(`CLI_STATE=`·`FTS_STATE=`·`TAG_REC_STATE=`·`EXT_STATE=` 등) 끝의 `run=` 은 대본이 찍었다는 표지다 — 표지를 손으로 찍지 않는다(`echo "TAG_REC_STATE=…"` ❌ · 단계를 안 돌린 표지 = 형식 위반).
- **로컬 본문 색인(선택 · FTS5)**: 사용자가 자기 볼트의 로컬 본문 DB를 미리 만들어 둔 경우(플러그인 설치본은 `~/.claude/plugins/cache` 안 `km_fts5_ws.py`, 프로젝트 설치본은 `.claude/scripts/km_fts5_ws.py` 로 `build --vault "$VAULT_PATH"` · 노트 추가·수정 뒤 다시 실행), 대본이 자동으로 `[fts]` 후보(상위 10건 조회·최대 8건 표시, 넘친 수는 `… 외 N건`)를 출력한다(발췌 `[fts-snip]` 은 기본 끔 · `KM_BODY_FTS_SNIPPET=on` 일 때 출력 · `VAULT_PATH` 가 없으면 로컬 0회 · `VAULT_MODE=other` 여도 이 볼트 DB 는 조회 · `KM_BODY_FTS=off` 또는 DB 미생성·손상 시 `FTS_STATE=off|absent|error(…)` 로 조용히 기존 경로 폴백 · 안내 `docs/body-fts-search.md`).
- `VAULT_MODE_CHECK=<same|other>(k/n) model=<값> → VAULT_MODE=<값>` = 대본이 `TIER1_PATHS` 앞 n건 가운데 볼트에 있는 k건을 본 뒤의 값 — `same` 을 받고 k 가 0 이면 `other` 로 내린 것이고, `other` 는 k 가 있어도 그대로다. 이후 절(원문 읽기·Phase 2.5·영수증·끝 줄)은 이 값을 따른다. 값이 `other` 면 Tier 1 의 «`other` 의 뜻»(서버 결과 기본 숨김 · 이 볼트 로컬 검색은 정상)을 따른다. 이 줄 없이 `KM_STAGES … vmode=model(<값>)` 이면 경로를 못 받아 모델 값을 그대로 썼다는 뜻이다.
- `CLI_VAULT=<경로> (local)` = 기본(CLI 없이 폴더를 직접 본 값 · `(local:no-.obsidian)` = 그 폴더에 `.obsidian` 없음) · `CLI_VAULT=<경로> (front|active)` = CLI 가 실제로 본 볼트(`KM_OBSIDIAN_CLI=on`) · `CLI_VAULT=active (not-found:<이름>)` = 그 이름의 볼트가 없어 이번 실행만 이름을 뺐다(다시 칠 때 `OBSIDIAN_VAULT=""`) · `CLI_VAULT=unknown (…)` = 확인 명령이 막혔다(중계 403·시한 등) — 대본은 이름 그대로 계속 간다. `⚠ CLI 볼트 ≠ VAULT_PATH` 가 찍히면 답에 그 1줄을 적는다.
- **색인에서 뺀 폴더(2.0.3)**: 목록 = 볼트 `km-config.json` 의 `search.excludeDirs` ∪ 색인에 적힌 목록(색인이 없어도 지켜짐). Tier 2 대본이 `EXCLUDE_DIRS=<폴더>/ · …` 줄을 찍으면 그 폴더와 그 아래 노트는 이 검색에서 쓰지 않는다 — 대본·붙여 둔 블록은 이미 뺐고, 모델이 직접 치는 Grep·Read·`rg`·Obsidian CLI·Obsidian MCP 결과에 그 폴더 경로가 나와도 읽지 않고 근거로 쓰지 않는다(노트 글에 적힌 링크 이름만 보이는 것은 그 노트 글이다 · 경로로 풀어 열지 않는다). 폴더 이름은 대소문자·한글 꼴이 달라도 같은 폴더다. 그 줄이 `EXCLUDE_DIRS=알 수 없음 …` 이면 어느 폴더를 빼야 하는지 몰라(설정 파일을 읽지 못함 · 목록에 뜻을 알 수 없는 줄이 있음 · 어느 볼트인지 모름) 대본이 이 볼트의 노트를 하나도 내지 않은 것이다 — 답에 그 줄의 까닭과 고치는 법을 한 줄로 적고, Tier 3·4 와 직접 치는 찾기로 볼트를 뒤지지 않는다.
- **최근 수정 노트 보강(2.0 · CLI 0)**: 대본이 로컬 본문 색인을 지은 «뒤»에 고친 노트(색인이 없으면 최근 24시간) 가운데 핵심어 앞 2개(비면 원문)가 모두 든 노트를 새것부터 ≤5줄 `[fresh:local] <경로> (수정 …)` 으로 찍는다 — 위 결과(Tier 1 경로·`[fts]`·`[cli]`)에 이미 있는 경로는 빠져 있다. Tier 1-S 의 CLI 보강과 같은 자리(결과 «아래» · 순위 재배열 ❌ · 후보일 뿐 채택은 본문 근거로). 표지 `FRESH_STATE=ok|empty|partial(<까닭>)|skip(no-vault|no-query|cli-on) … since=index|index-mtime|24h` — 이 볼트를 로컬로 찾는 단계라 `VAULT_MODE=other` 여도 돈다(2.0.6) · `partial` = 훑기 상한(건수·시간)에 걸려 일부만 봄. «최근에 쓴 …» 같은 물음에서 이 줄이 비면 «색인 뒤 고친 노트 중 걸린 것 없음»이지 «없다»의 근거가 아니다.
- **한계 — 크기와 수정 시각이 그대로인 고침**: 1단 확장(역링크·링크·태그·머리말 속성)은 색인을 지을 때 적어 둔 노트별 값을 쓰고, 크기나 수정 시각이 달라진 노트만 다시 읽는다. 둘 다 그대로 둔 채 내용만 바뀐 노트(일부 동기화 도구·수정 시각을 되돌리는 편집)는 다음 색인 짓기(`/km:index rebuild`) 전까지 옛 값으로 보인다. 그런 고침이 의심되면 색인을 다시 짓는다.
- `STRUCT_DOCS=<D>/3` 가 3 미만이면 「구조 문서 없음(<빠진 것>) — `/km:setup` 재실행으로 생성」 1줄 · `ROUTE_HUBS` = 📌 후보 · `ROUTE_AMBIGUOUS=1` → Phase 0.4-D(지도 하강 블록).
- **`CLI_STATE=ok` 면 Tier 4 글자 검색(`rg`·`grep`·Grep 도구) ❌** — 근거가 모자라면 대본이 이미 낸 `[prop]`·`[bl]`·`[ln]`·`[tag:#t]`·`[type:…]`·`[tag-rec:#t]` 줄을 먼저 쓰고 → 그래도 모자라면 `GREP_REASON=<까닭 1줄>` 을 먼저 찍고 grep 한다. `[cli]` 경로에서 질문과 맞는 노트를 골라 원문을 읽는다(그 모드 읽기 예산 안 — 기본 3 · WIDE ≤20 · CLI 는 관련도 순위가 약하니 경로·제목으로 추린다).
- `CLI_STATE=empty` → `KEYWORDS_TOP` 만 바꿔(동의어·영/한 표기) 같은 블록을 1회 더. 그래도 0건이면 Tier 3 → Tier 4. `CLI_STATE=absent|error` → Tier 3 → Tier 4(그 상태를 끝 줄에 적는다).
- `→ 애매함(…)` 줄이 찍히면 첫 회는 1위 태그 1개만 찾은 것이다 — `[tag-menu:<갈래>]` 메뉴에서 물음에 맞는 태그 ≤2 를 골라(이미 찾은 태그 말고 · 목록 밖 이름 ❌) **맨 앞 값 줄에 `TAG_PICK="#a #b"` 만 더 적어** 같은 블록을 1회 더 친다(3줄은 그대로 · 대본이 추천 태그 단계만 돈다 · 볼트 확인 1 + 태그 검색 ≤2). `TAG_REC_STATE=absent` = TAG-Map 없음 — 지도 찾는 순서 = 환경값 `KM_TAG_MAP` → `--tag-map` → `VAULT_PATH/000-START-HERE/TAG-Map.md`(대본이 직접 본다 · 검색 중에 `tags counts` 를 부르지 않는다).
- `EXT_STATE=done|partial(…)|skip(no-cli|no-vault|no-notes)` · `EXT_SRC=tier1|cli|model` — 1단 확장 노트 = `TIER1_TOP` → 비면 `[cli]` 경로 상위 2(핵심어가 제목에 든 것 먼저). 같은 노트로 이 축 CLI 를 블록 밖에서 다시 부르지 않는다 — Phase 2.5-B 는 같은 노트면 `[bl] <노트> — 역링크 N건` 의 N 을 그대로 쓴다.
- **끝 줄**: 대본이 찍은 `끝 줄(그대로 베껴 쓰기): 검색: …` 줄의 `검색:` 부터 끝까지를 답변 마지막 줄로 그대로 쓰고, 맨 뒤에 Tier 0 이 찍은 `MB_TAIL=` 의 글을 붙인다(그 줄이 없으면 Tier 0 «마커»대로 · 제약 §«사용 티어 명시»). 바꾸는 것은 둘뿐 — Tier 3 MCP 로 답했으면 티어명, Phase 2.5-B 를 다른 노트로 돌렸으면 `backlinks` 수(그 블록의 `BACKLINKS_N`). 대본이 `+ 그래프 확장(…)` 을 안 붙였는데 DEEP 이면 2.5-B 의 `BACKLINKS_N` 으로 붙인다. TAG_PICK 으로 다시 쳤으면 `태그 추천(…)` 칸은 그 회의 `TAG_REC_STATE`.
- 대본이 `KM_STAGES` 줄을 못 찍었으면(`KM_STAGE=대본 없음`) `search-references/tier2-cli.txt` 를 Read 해 그 절차로 간다.
- 관계(역링크·정방향 링크)·속성·태그·파일명을 «묻는» 질문(0-β intent = relation·meta·tag·nav)이거나 DEEP 이고 **`KM_OBSIDIAN_CLI=on` 일 때만**, 위 1단 확장에 더해 `search-references/tier2-struct-prelude.txt` → `tier2-cli.txt` 를 Read 해 그 intent 의 축 명령(본문 언급 폴백 `[mention]`·파일명 축 `[name]`·`[k:v]` 속성 검색·`tags counts`)을 쓴다. 끔(기본)이면 두 참조를 Read 하지 않는다 — 그 축 명령은 Obsidian CLI 라 치지 않고, 대본이 이미 낸 1단 확장 줄(속성·역링크·링크·태그·type)과 원문 Read 로 답한다. 규칙 원본 후보는 Tier 0 에서 이미 나왔으니 다시 돌리지 않는다.

#### Tier 2-D — 기어 1·2 이음 (2.0.2 · 모든 모드 · Tier 2 대본 뒤 1회 · QUICK 은 로컬 순위 + 기어 2 덧붙임)
스위치(`--quick`·`--deep`)가 없어도 — 모드가 QUICK·DEEP·WIDE 무엇이든 — Tier 2 대본을 칠 때 맨 앞 값 줄에 `export KM_LOCAL_RANK_JSON=on;` 을 더해 친다(3줄은 그대로) — 대본이 `KM_STAGES` 바로 앞에 `LOCAL_RANK_JSON=…`(로컬 순위 · 사람이 읽는 줄)과 `LOCAL_RANK_B64=…`(같은 순위를 base64 로 · 셸로 넘기는 줄) 두 줄을 더 찍는다. 그 «바로 다음» Bash 호출로 아래 블록을 1회 친다. 맨 앞 값 줄에 직전 출력에서 본 값을 다시 적는다: `LOCAL_RANK_B64` = 그 줄의 `=` 뒤 글자 그대로(영문자·숫자·`+`·`/`·`=` 뿐 · `LOCAL_RANK_JSON` 줄의 경로는 블록에 옮겨 적지 않는다 — 노트 이름의 따옴표·`$(…)` 가 명령으로 읽힐 수 있다) · `API` = Tier 1 이 `GRAPHRAG_STATE=ok` 로 끝났을 때만 `SEARCH_ENDPOINT` 값, 그 밖(꺼짐 `disabled`·`disabled(config)`·실패)은 빈 값 · `KM_MODE` = 위 «모드» 절에서 정한 값(QUICK·DEEP·WIDE). 아래 5줄은 고치지 않는다.
```bash
QUERY="…"; VAULT_PATH="…"; VAULT_MODE="…"; LOCAL_RANK_B64="…"; API=""; KM_MODE="…"
KM_DEEP="${CLAUDE_PLUGIN_ROOT}/scripts/km_deep.py"
[ -f "$KM_DEEP" ] || KM_DEEP=".claude/scripts/km_deep.py"
[ -f "$KM_DEEP" ] || KM_DEEP="$(find "$HOME/.claude/plugins/cache" -name km_deep.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
if [ -f "$KM_DEEP" ]; then python3 -I -B "$KM_DEEP" --question "${QUERY:-}" --vault-path "${VAULT_PATH:-}" --vault-mode "${VAULT_MODE:-}" --local-rank-b64 "${LOCAL_RANK_B64:-}" --api "${API:-}" --mode "${KM_MODE:-}" --config ./km-config.json --config "${VAULT_PATH:-.}/km-config.json"; else echo "KM_DEEP=대본 없음 — 건너뜀"; fi
```
- 대본이 로컬 순위와 그래프 서버 순위를 합쳐(보충 검색이 돌았거나, 모델이 STOP 했거나, 작은 볼트면 아래 규칙 · 그 밖은 같은 가중 1 대 1) `DEEP_RANK_JSON=…`(합친 순위) 한 줄과 `KM_DEEP …` 표지 한 줄을 찍는다. 원문 읽기(모드 예산 그대로)는 `DEEP_RANK_JSON` 앞에서부터 고른다 — 이미 읽은 노트는 건너뛴다. `KM_DEEP` 줄은 영수증에 그대로 옮긴다. 끝 줄(`검색: …`) 형식은 바꾸지 않는다.
- 모드별(자동 선택과 모델 호출 동의는 따로다): ① QUICK(단순 질문) = 서버 검색 한 번 · 로컬 순위는 그대로 두고 기어 2 에서만 나온 노트를 뒤에 덧붙임(`fused=append` · 결합 비율을 실측으로 정하기 전 기본) · `s2=skip(quick)` · 모델 호출 0 ② DEEP·WIDE(복합 질문) = 동의·사본 표지·발췌가 다 맞을 때만 고정 2단계 보충 검색(S2)과 단계별 재순위, 그 뒤 재순위한 서버 순위 앞 5장 + 그 5장에 없는 로컬 상위 2장(서버가 더 뒤에서 찾았어도) + 서버 나머지 + 로컬 나머지(`fused=top5g_top2l` · 2.0.3 · 보충 라운드가 0이어도 모델이 «STOP» 한 줄로 «근거가 충분하거나 새 단서가 없다»고 분명히 답했으면 서버 순위는 km 이 재순위를 따로 요청하지 않은 첫 검색 순서 그대로 두고 같은 규칙으로 합침 · 모델 답이 꼴 틀림·이전 질의 반복이었거나 보충 검색에 새 노트가 0이었으면 2.0.2 와 같은 1 대 1) ③ 동의 없음 = 모드와 상관없이 모델 호출 0 · 1 대 1 결합까지(`s2=skip(consent:…)` · 단 서버 등록 노트 50 이하 작은 볼트는 동의와 상관없이 검색 서버 재순위 1번 뒤 로컬 먼저 — 모델 호출·발췌 0 · 2.0.3) ④ 서버 꺼짐·실패(`API` 빈 값) = 로컬 순위 그대로(`fused=local-only s2=skip(no-api)`).
- `KM_DEEP … fused=local-only` = 서버 주소가 없거나(`skip(no-api)`) 다른 볼트(`skip(other-vault)`)라 로컬 순위 그대로 · `fused=graph-only` = 로컬 순위가 비어 서버 순위를 그대로 씀(2.0.3 · 2.0.2 는 이때 빈 순위를 냄) · `s2=skip(quick)` = QUICK 이라 보충 질의를 하지 않음(로컬 순위 뒤에 서버 순위의 새 노트만 덧붙임 · `fused=append`) · `s2=skip(small-vault)` = 서버가 그 사본 세대에 등록한 노트가 50 이하라(`snapshot_note_count` · 서버가 이 수를 안 주면 작은 볼트로 보지 않음) 보충 질의 없이 첫 후보 재순위 한 번 뒤 로컬 순위 먼저 + 서버에서만 나온 노트 뒤(`fused=lfirst` · 2.0.3) · `s2=skip(consent:…)` = `/km:tofugraph` 4단계 동의 기록이 없거나 바뀌어 보충 질의(모델 호출)를 하지 않음 · `s2=skip(no-snapshot)` = 서버 응답에 사본 표지(`snapshot_id`·`note_id`)가 없어 보충 질의를 하지 않음(지금 서버) · `s2=ran(hops=N)` = 보충 검색 N번(한 라운드에 검색어 기본 1개 · 서로 다른 두 대상을 나란히 찾을 때만 2개 · 그래서 두 라운드면 최대 4) (`s2=ran(hops=0)` 은 보충 검색 0번 — 위 «STOP» 이면 `fused=top5g_top2l`, 아니면 `fused=yes`) · `stopped(…)` = 중간에 멈추고(첫 보충 질의를 보내다 난 오류·한도·예외 = `stopped(generate-error)` · 1 대 1 · 둘째 질의에서 나면 따로 적히지 않고 `ran(hops=N)` 으로만 남음) 그때까지 순위로 합침(앞 라운드 재순위가 성공했으면 `top5g_top2l` · 아니면 1 대 1). `calls=` 는 서버 검색·모델 호출·재순위 요청 수(실측).
- 이 블록은 질문 글을 그래프 서버(설정한 주소)로 보낸다 — 동의가 있고 조건이 다 맞을 때만 노트 본문 앞부분이 보충 질의를 만들기 위해 `/km:tofugraph` 에서 고른 길로 Claude 에 간다(`/km:tofugraph` 고지문 그대로). 대본 안에 기본 서버 주소는 없다.

### Tier 3 — Obsidian MCP
Tier 2 실패 시 `search-references/tier3-mcp.txt` Read 후 MCP 검색. Tier 2 대본이 `EXCLUDE_DIRS=` 줄을 찍은 볼트면 건너뛴다(MCP 는 뺀 폴더를 모른다).

### Tier 4 — 텍스트 검색
Tier 3 불가 시 `search-references/tier4-text.txt` Read. `GRAPHRAG_STATE`별 폴백 문구 필수.

### 모드·읽기 예산
- **primary evidence reads 기본 = 3** (명시 `--quick`/얕은 질의 1-2 · DEEP·requirements 미충족 ≤5 · 링크 포함 DEEP 총 ≤8 · **WIDE 총 ≤20**).
- top_k: QUICK 5 / DEEP 10 / WIDE 20. QUICK 정상 성공은 아래 인라인 형식을 사용한다. DEEP·WIDE일 때만 `search-references/modes-output.txt` Read(요구항목 커버리지·읽기 중단 규칙 포함).
- **WIDE(넓게 읽기)** — 노트 10~20개가 답에 따로 들어가야 하는 질문용. 기본값이 아니다: 얕은 질문은 QUICK·DEEP 그대로.
  - 들어오는 길 = `--wide`·`--notes N` 깃발 · AUTO 의 WIDE 조건 · **DEEP 에서 승격**: DEEP 총 8 을 다 읽었는데 근거 없는 요구 항목이 남았고, 안 읽은 후보(Tier 1 결과·`[cli]`·링크) 가운데 target_hit ≠ none 이거나 읽은 노트가 링크로 가리키는 것이 있으면 WIDE 로 올린다 — `READ_BUDGET=WIDE(cap 20) promoted:<까닭 1줄>` 을 찍는다.
  - WIDE 읽는 차례 = 후보를 Tier 1 순위 → 허브(📌) → `[cli]`·`[bl]`·`[ln]` 순으로 줄 세우고, **4개씩 묶어 한 응답에서 Read 를 동시에 부른다**(한 번에 하나씩 ❌ — 시간이 노트 수에 비례해 늘어난다). 묶음마다 요구 항목 커버리지를 다시 본다.
  - 멈춤 = ① 요구 항목이 다 근거를 얻고 남은 후보가 중복·비관련 ② 두 묶음 연속으로 새 근거 0(`notes_pending_skipped` 에 까닭) ③ `READ_CAP` 도달. **WIDE 총 20 초과 ❌**(링크 추적·규칙 원본 Read 포함 · 참조 파일 Read 는 셈 밖).
  - WIDE 본문 예산 = 앞 5개는 Read 그대로, **6번째부터는 노트당 본문 2,500자**(`km_note_caller.sh` — same 이면 로컬 2,500자 · other 면 이 볼트 로컬 노트(Tier 2~4 경로)는 로컬 2,500자이고 서버 결과 원문은 `SHOW_OTHER_VAULT=1` 일 때만 `/api/note` 2,500자, 기존 Tier 1 원문 계약과 같은 값). caller 출력의 `"truncated": true` = 뒤가 잘렸다는 표지 — 그 노트가 근거 없는 요구 항목과 맞는데 앞 2,500자에 답이 없으면(제목·목차·링크 줄로 판단) 그 절을 `offset`/`limit` 로 한 번 더 읽는다(같은 노트 1건으로 센다). 20개 × 2,500자 ≈ 5만 자가 본문 쪽 상한이다.
  - `echo "READ_BUDGET=${KM_MODE}(cap ${READ_CAP}) reads=<읽은 근거 노트 수>"` 1줄은 근거 노트 읽기를 모두 마친 뒤 맨 마지막에 한 번만 찍는다 — 읽기 전이나 읽는 중간에는 찍지 않는다(벤치·영수증 사후 계수용 · 숫자를 지어내지 않는다).

### 성공 근거·QUICK 출력 — 참조 없이 실행
### A. frontmatter 구조 신호 (읽는 모든 노트 공통)
노트를 Read 하면 본문 전에 frontmatter 를 먼저 해석한다:
- `aliases:` → **재질의 사전**: 1차 검색이 0건·빈약하면 별칭(영/한 표기 변형)으로 1회 재검색.
- `tags:` · `type:` → MOC/허브 판정(Phase 0.5 입력) + 답변의 분류 근거.
- `related:` · `parent:` · 본문 `[[링크]]` → 추가 Read 후보. **MOC·허브로 «올라가는» 링크 우선**(주변 노트→정본 허브 도달이 목적 — 2026-07-13 벤치: 에이전트 검색은 주변 노트엔 도달하나 **허브에 못 가는 게 주 실패 모드**. Phase 0.5 입구 라우팅과는 다른 실패층: 0.5 = 처음부터 허브로, 여기 = 주변에 떨어졌을 때 위로 복귀). 개수는 아래 «링크 추적 예산» 안에서.

## QUICK 모드 — 즉답 (3-5줄)

상위 노트 원문 확보(primary reads 기본 3, QUICK 예외 1-2) → frontmatter + 핵심 섹션 추출. 원문 = Tier 1 이면 원문 확보 계약을 따른다(`VAULT_MODE=same`=로컬 Read · `other`=서버 결과는 기본 숨김이라 원문을 받지 않고, `SHOW_OTHER_VAULT=1` 일 때만 `/api/note` 의 `body` · 서버 `source_note` 경로의 로컬 접근 ❌). Tier 2~4 로 검색한 경우 = 로컬 Read(`other` 여도 이 볼트 노트는 로컬 Read).

```
**답변:**
[3~5줄 직접 답변. 노트 내용 기반.]

📌 **상위 MOC** (N)
1. **[[MOC 제목]]** — [범위·역할 한 줄] (`경로`)

📄 **원자 노트** (N)
1. **[노트 제목]** — [핵심 한 줄] (`경로`)
```

### Phase 2.5 — 조건부 로드
- `VAULT_PATH` 가 비었거나 그 폴더가 없을 때만 전체 생략(로컬 접근 0회). `VAULT_MODE=other` 여도 이 볼트에서 고른 노트(Tier 2~4 결과)로는 그대로 돈다 — 서버 결과 `source_note` 로는 돌리지 않는다.
- DEEP·WIDE(그리고 QUICK top hit 빈약)은 아래 **B 블록을 본문에서 바로 실행**한다 — 참조 Read 없이. DEEP 이면 생략 ❌(`other` 여도 이 볼트 노트로 · 예외 = `VAULT_PATH` 없음).
- 검색 0건, lookup 제목 exact 0건, 또는 부재 문장을 쓸 경우에만 `search-references/phase-2.5-graph.txt` Read 후 C 계약을 반드시 실행한다(A 는 위 인라인 그대로). 부재 3단 실행 및 lookup exact 0건 의무 줄 생략 금지.
- 정상 QUICK은 frontmatter 인라인 A만 적용(참조 Read = 0). 링크 추가 Read ≤1, 총 ≤3. DEEP 추가 ≤3·총 ≤8, 허브로 올라가는 링크 우선. WIDE 는 링크 추가도 총 ≤20 안에서(따로 칸 없음). 기본 primary=3은 참조 Read와 별도.

### B. backlinks 1-hop (DEEP·WIDE 필수 · QUICK 은 top hit 이 얇을 때)
top 1~2 노트에 대해 **backlink(그 노트를 가리키는 노트)** 와 **outlink(그 노트가 가리키는 노트)** 를 실측한다. **DEEP 이면(`same` · Tier 1 실패 뒤 로컬 검색 · 6.4판부터 `other` 의 이 볼트 로컬 검색도) 이 블록은 생략할 수 없다**(1.8.5 · 참조 파일 Read 없이 본문에서 실행 · 예외 = `VAULT_PATH` 없음 · `other` 면 top 노트 = 이 볼트에서 고른 노트, 서버 `source_note` ❌):
```bash
# 집행 계약: DEEP·WIDE 모드에서 top 1~2 노트에 반드시 실행. backlinks = Obsidian CLI `backlinks` (JSON 목록)를 먼저 쓰고,
# CLI 가 없거나·목록이 아니거나(「No backlinks found」 포함) 실패하면 아래 grep 근사가 동작한다 — BL_SRC=cli|grep (CLI 단계 수리 3판 2026-11-11).
# Tier 2 «1단 확장»이 같은 노트를 이미 돌렸으면 그 «역링크 N건» 을 그대로 쓴다(중복 호출 ❌).
# 변수 규약: NOTE_PATH = VAULT_PATH 기준 상대경로(절대경로는 vault 안일 때만 · 현재 폴더 같은 이름으로 대체 ❌).
# fail-closed: vault·노트를 먼저 확인하고 backlink·outlink 를 따로 재며 각 grep rc 를 본다(0 = 있음 · 1 = 0개 · 2+ = 오류).
# 어느 하나라도 오류(없는 vault·vault 밖/없는/읽기 불가 노트·읽기 불가 하위 폴더로 모집단 불완전) = failed:<사유> · BACKLINKS_N 빈 값 · 블록 rc 1.
# vault 는 실제 경로(cd -P)로 훑는다 — 심볼릭 링크 vault 를 grep -r 이 안 내려가 0 으로 세던 문제.
# 줄바꿈 든 경로는 받지 않는다($(…) 가 끝 줄바꿈을 지워 옆 폴더가 vault 로 풀리고 grep -F 가 줄마다 패턴으로 나눔).
# 훑기 = `command grep` — 하네스가 grep 을 셸 함수(무시 파일 존중 등)로 덮어도 실제 grep 으로 센다.
# 노트 = 마지막 칸까지 푼다(심볼릭 링크면 readlink 로 따라감 · 최대 8번) → 푼 실제 폴더가 vault 안일 때만 받는다.
# 읽기 = 그 실제 폴더로 들어가(cd -P · 현재 폴더 = 확인한 그 폴더) pwd -P 재확인 뒤 perl O_NOFOLLOW 로 «한 번» 연 그 파일 바이트만
#   (vault 밖 대상 = failed:no-note · 확인 뒤 바꿔치기 = 열기 실패 · 읽기 불가 = failed:unreadable-note · 그 밖 = failed:outlink-scan).
GRAPH_EXPANSION=""; BACKLINKS_N=""; OUTLINKS_N=""; BL_RC=skip; OL_RC=skip; NT_RC=skip; NOTE_FILE=""; NOTE_REAL=""; IN_VAULT=no; BL_SRC=skip
NL_IN_VAULT=$(printf '%s' "${VAULT_PATH}" | wc -l | tr -d ' '); NL_IN_NOTE=$(printf '%s' "${NOTE_PATH}" | wc -l | tr -d ' ')
VAULT_REAL="$(CDPATH= cd -P -- "${VAULT_PATH:-/nonexistent-vault}" 2>/dev/null && pwd -P)"
STEM="${NOTE_PATH##*/}"; STEM="${STEM%.md}"
case "${NOTE_PATH}" in /*) NOTE_FILE="${NOTE_PATH}" ;; ?*) NOTE_FILE="${VAULT_REAL}/${NOTE_PATH}" ;; esac
NOTE_REAL="${NOTE_FILE}"; NOTE_HOPS=0
while [ -n "$NOTE_REAL" ] && [ -L "$NOTE_REAL" ] && [ "$NOTE_HOPS" -lt 8 ]; do
  NOTE_LINK="$(readlink -- "$NOTE_REAL")"; NOTE_HOPS=$((NOTE_HOPS + 1))
  case "$NOTE_LINK" in /*) NOTE_REAL="$NOTE_LINK" ;; ?*) NOTE_REAL="${NOTE_REAL%/*}/${NOTE_LINK}" ;; *) NOTE_REAL="" ;; esac
done
NOTE_BASE="${NOTE_REAL##*/}"
NOTE_DIR_REAL="$(CDPATH= cd -P -- "${NOTE_REAL%/*}/" 2>/dev/null && pwd -P)"
[ -n "$VAULT_REAL" ] && [ -n "$NOTE_DIR_REAL" ] && [ -n "$NOTE_BASE" ] && [ ! -L "$NOTE_REAL" ] && case "${NOTE_DIR_REAL%/}/" in "${VAULT_REAL%/}"/*) IN_VAULT=yes ;; esac
if [ -z "${NOTE_PATH}" ]; then GRAPH_EXPANSION="skipped:no-top-note"
elif [ -z "${VAULT_PATH}" ] || [ "$NL_IN_VAULT" != 0 ] || [ -z "$VAULT_REAL" ] || [ ! -r "$VAULT_REAL" ]; then GRAPH_EXPANSION="failed:no-vault"
elif [ -z "$STEM" ] || [ "$NL_IN_NOTE" != 0 ] || [ "$IN_VAULT" != yes ] || [ ! -f "$NOTE_REAL" ]; then GRAPH_EXPANSION="failed:no-note"
elif [ ! -r "$NOTE_REAL" ]; then GRAPH_EXPANSION="failed:unreadable-note"
else
  BL_SRC=grep; BL_CLI_BIN="${OBSIDIAN_CLI:-/Applications/Obsidian.app/Contents/MacOS/obsidian-cli}"
  case "${KM_OBSIDIAN_CLI:-off}" in [Oo][Nn]|1|[Tt]rue|[Yy]es) KM_OCLI=on ;; *) KM_OCLI=off ;; esac   # 7판(2.0): Obsidian CLI 는 켰을 때만
  if [ "$KM_OCLI" = on ] && [ -x "$BL_CLI_BIN" ]; then
    BL_CLI_LIST="$(perl -e 'alarm shift; exec @ARGV' "${KM_CLI_TIMEOUT:-20}" "$BL_CLI_BIN" ${OBSIDIAN_VAULT:+vault="${OBSIDIAN_VAULT}"} backlinks file="$STEM" format=json 2>/dev/null | python3 -c 'import sys,json
try:
    r=json.load(sys.stdin); assert isinstance(r,list) and r
    print("\n".join((x.get("file") or "") if isinstance(x,dict) else str(x) for x in r))
except Exception: sys.exit(3)')"
    if [ $? = 0 ] && [ -n "$BL_CLI_LIST" ]; then BL_SRC=cli; BL_LIST="$BL_CLI_LIST"; BL_RC=0; fi
  fi
  if [ "$BL_SRC" = grep ]; then BL_LIST="$(command grep -rl -D skip --include="*.md" -F "[[${STEM}" "${VAULT_REAL}")"; BL_RC=$?; fi
  # 2.0.3: 색인에서 뺀 폴더(/km:index exclude) 안 노트는 역링크에서도, 이 노트가 가리키는 링크 이름에서도 뺀다 — 목록을 읽는 곳 = km_fts5_ws.py drop-excluded
  KM_FTS_PY="${CLAUDE_PLUGIN_ROOT}/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="./.claude/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_fts5_ws.py -path '*km*' 2>/dev/null | sort -V | tail -1)"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY=""
  km_keep() { if [ -n "$KM_FTS_PY" ]; then python3 -I -B "$KM_FTS_PY" drop-excluded "$@" --vault "$VAULT_REAL"; else command grep -qis '"excludeDirs"' "$VAULT_REAL/km-config.json" || cat; fi; }
  if [ "$BL_RC" -le 1 ] 2>/dev/null; then BL_LIST="$(printf '%s\n' "$BL_LIST" | km_keep | command grep .)"; [ -n "$BL_LIST" ] && BL_RC=0 || BL_RC=1; fi
  NOTE_TXT="$(CDPATH= cd -P -- "$NOTE_DIR_REAL" 2>/dev/null || exit 3; case "$(pwd -P)/" in ("${VAULT_REAL%/}"/*) ;; (*) exit 3 ;; esac
    command perl -MFcntl -e 'sysopen(my $f, $ARGV[0], O_RDONLY | O_NOFOLLOW | O_NONBLOCK) or exit($!{EACCES} ? 5 : 4); -f $f or exit 4; binmode $f; binmode STDOUT; local $/; my $b = <$f>; defined $b or exit 6; print $b' -- "./${NOTE_BASE}")"; NT_RC=$?
  if [ "$BL_RC" -gt 1 ]; then GRAPH_EXPANSION="failed:backlink-scan"
  elif [ "$NT_RC" = 4 ]; then GRAPH_EXPANSION="failed:no-note"
  elif [ "$NT_RC" = 5 ]; then GRAPH_EXPANSION="failed:unreadable-note"
  elif [ "$NT_RC" != 0 ]; then GRAPH_EXPANSION="failed:outlink-scan"
  else
    OL_RAW="$(printf '%s\n' "$NOTE_TXT" | command grep -a -o '\[\[[^]|#]*')"; OL_RC=$?
    [ "$OL_RC" != 0 ] || OL_RAW="$(printf '%s\n' "$OL_RAW" | sed 's/$/]]/' | km_keep --map | sed 's/]]$//')"
  fi
  if [ -n "$GRAPH_EXPANSION" ]; then :
  elif [ "$OL_RC" -gt 1 ]; then GRAPH_EXPANSION="failed:outlink-scan"
  else
    # 계수 = 목록을 자르기(head) «전» 전체 수 · 0 도 그대로 0 으로 적는다
    OL_LIST="$(printf '%s\n' "$OL_RAW" | sed 's/^\[\[//' | command grep . | sort -u)"
    BACKLINKS_N=$(printf '%s\n' "$BL_LIST" | command grep -c . || true)
    OUTLINKS_N=$(printf '%s\n' "$OL_LIST" | command grep -c . || true)
    printf '%s\n' "$BL_LIST" | command grep . | head -10
    printf '%s\n' "$OL_LIST" | command grep . | head -15
    GRAPH_EXPANSION=done
  fi
fi
echo "GRAPH_EXPANSION=${GRAPH_EXPANSION} BACKLINKS_N=${BACKLINKS_N} OUTLINKS_N=${OUTLINKS_N} BL_RC=${BL_RC} OL_RC=${OL_RC} BL_SRC=${BL_SRC}"
case "$GRAPH_EXPANSION" in failed:*) false ;; esac
```
- `GRAPH_EXPANSION` 닫힌 값 = `done` · `skipped:no-top-note` · `failed:no-vault|no-note|unreadable-note|backlink-scan|outlink-scan`(`no-note` = 없음 · vault 밖 · vault 밖을 가리키는 노트 링크 · 링크 고리 · 확인 뒤 바꿔치기(열기 거절) · 줄바꿈 든 경로 · `outlink-scan` = 노트를 읽지 못함). `failed:*` 이면 블록 rc 1 이고 `BACKLINKS_N` 은 빈 값이다 — 답변 마지막 줄은 `그래프 확장(실패: <사유>)` 로 쓰고 숫자를 지어내지 않는다(`backlinks 0` ❌).
- backlinks 가 많은 노트 = 허브 → 답변 진입점으로 우선한다.
- backlinks/outlinks 중 질문과 겹치는 노트 1~2개를 추가 Read → 답변의 "🔗 연결 맥락"에 반영.
- **`BACKLINKS_N`(backlink grep 결과 파일 수 · 실측 정수) 이 답변 마지막 줄 `그래프 확장(backlinks N)` 의 N 이다** (top 2 노트를 돌렸으면 두 값의 합 · 제약 §"사용 티어 명시" 형식 고정과 1:1). 블록이 찍은 `GRAPH_EXPANSION`·`BACKLINKS_N` 은 영수증 블록에 다시 할당해 넘긴다(Bash 호출이 나뉘면 셸 변수가 이어지지 않는다).

## 제약

- **읽기 전용**: 노트 생성/수정 금지
- **hallucination 금지**: 반드시 실제 노트 내용 기반. 노트에 없는 내용은 "vault에 관련 자료가 없습니다" 명시 (Tier 1 에서는 `/api/note` 의 `body` 와 `source_note` 경로의 원문이 '실제 노트 내용'이다 — `other` 면 그 노트는 다른 볼트 것이라 `SHOW_OTHER_VAULT=1` 일 때만 다른 볼트 출처로 밝혀 쓴다 — 둘 다 그 vault 노트에서 나온다. 로컬 원문 Read 는 경로가 실재할 때의 보강이지, Read 실패가 답변을 막는 게이트가 아니다)
- **까닭을 지어 잇지 않는다**: 노트가 따로 적은 두 사실은 «~인 이유 · 까닭 · 근거 · ~라서 · ~ 때문에»로 잇지 않고 따로 적는다. 소제목도 같다(«값을 올린 이유» ❌ → «지난달 재료값» ⭕). 노트가 까닭을 적었으면 그대로 옮긴다. 두 노트를 이어 본 생각은 «노트에 직접 적혀 있지는 않음»을 붙인다.
- **출처 필수**: 실제 읽은 노트 경로 표기
- **사용 티어 명시 (형식 고정 · 5판 2026-11-11 · 벤치가 이 줄을 grep 한다)**: 답변 마지막 줄은 정확히 이 형식으로 쓴다 — `검색: <티어명> · <로컬|CLI> <상태>(N건) + 구조 문서(<D>/3 참조 · 허브 <k> · VS <n>줄) + 태그 추천(<TAG_REC_STATE>) + 그래프 확장(backlinks N) + 메모리뱅크(…)`. 메모리뱅크 칸 = Tier 0 이 찍은 `MB_TAIL=` 의 글 그대로(그 줄이 없으면 Tier 0 «마커»대로) · 나머지 값 = Tier 2 대본이 찍은 `끝 줄(그대로 베껴 쓰기): 검색: …` 줄 그대로(고치는 자리 = Tier 2 «끝 줄» 줄): 글자 검색 칸 이름 = 기본(대본이 볼트 파일을 직접 읽음) `로컬` · Obsidian CLI 를 실제로 불렀을 때(`KM_OBSIDIAN_CLI=on`)만 `CLI`(2.0) · 상태·N = `CLI_STATE`·`cli_hits`(표지 이름은 그대로) · k = `ROUTE_HUB_COUNT`(Phase 0.4-D 하강을 했으면 최종 허브 수) · backlinks N = Phase 2.5-B 의 `BACKLINKS_N`(실측 정수 · 0 이면 0, 생략·"1-hop" 같은 서술 대체 ❌ · top 2 를 돌렸으면 합). 예: `검색: GraphRAG 서버 · 로컬 ok(12건) + 구조 문서(3/3 참조 · 허브 2 · VS 3줄) + 태그 추천(used(2)) + 그래프 확장(backlinks 7) + 메모리뱅크(ok·2건)` · `검색: Obsidian CLI · CLI empty(0건) + 구조 문서(3/3 참조 · 허브 1 · VS 0줄) + 태그 추천(absent) + 메모리뱅크(absent·0건)`(QUICK — 2.5-B 안 돎). Tier 1 이 `ok` 가 아닌데 « · 로컬 …»(또는 « · CLI …») 칸 없이 «텍스트 검색»만 적으면 형식 위반이다. **DEEP 이고 `VAULT_MODE` 가 `other` 가 아니면 `+ 그래프 확장(backlinks N)` 생략 ❌** — `other` 여도 `VAULT_PATH` 가 있으면 같은 규칙이다. 생략은 QUICK(2.5-B 를 안 돌린 경우)와 `VAULT_PATH` 가 없을 때만. `other` · 검색 서버 꺼짐(설정) · 메모리뱅크 꺼짐(설정) 때의 티어명도 대본 끝 줄 그대로(`VAULT_PATH` 가 없어 대본이 못 돈 `other` 의 꼴 = Tier 1 성공 계약 «other 답변 말미» 줄).
- **질문/스킬/에이전트 스폰 금지**: 직접 검색만 수행 — 예외 1 = 0-β 분해(`--decomp=sub` 시 헤드리스 haiku 1회, 도구 0·질문 0), 그 외 스폰 ❌
- 상태 메시지 없이 바로 결과 출력 · Read 실패 시 다음 노트로
- QUICK: 5줄 이내(`🧠 메모리뱅크` 절과 처음 한 번 나오는 안내는 세지 않음) + 출처 1-2개 / DEEP: 제한 없음 + 출처 3-5개 / WIDE: 제한 없음 + 실제로 근거로 쓴 노트 전부(읽고 안 쓴 노트는 `notes_pending_skipped`)


## 부재·단정 확인 절차
부재·단정 발화 전에 실제 검색 증거 또는 `search checked: <top-hit-or-no-hit> | query="…"` 마커를 붙인다. top-hit/no-hit와 query는 실측값으로 대체하며 placeholder 금지. "볼트에 없다" 단정 전에는 `VAULT_MODE=same`·`other`(`VAULT_PATH` 폴더가 있을 때) 또는 Tier 1 실패·꺼짐 뒤 `bash .claude/scripts/vault-lookup.sh "${KEYWORD}"`를 vault 루트에서 1회 실행한다(3단 재질의와 별도). helper 부재·오류·실행 불가(`VL_UNAVAILABLE=1` · `VL_HITS=skip|timeout`)면 그 마커를 답변에 옮기지 않고 평문 한 줄 «이 볼트 전체를 다시 확인하지는 못했습니다» 로 적은 뒤 확인된 범위만 답하며 볼트 전체 부재로 단정하지 않는다(부재 단정을 하려는 답일 때만 · 아래 영수증 절 «답변에 옮기지 않는 줄»). `other` 이면서 `VAULT_PATH` 가 비었거나 폴더가 없을 때만 helper 실행 금지(찾을 로컬 볼트가 없다); 그때는 다른 서버 인덱스의 검색 결과 한계만 말하고 사용자의 vault 전체 부재를 주장하지 않는다. no-hit도 실측 `search checked:` 마커와 영수증을 남긴다. 영수증 블록이 찍는 `VL_HITS`를 부재 단정 근거에 인용하되, 이는 helper 출력의 비어 있지 않은 줄 수(노트 히트 수 아님)이며 `skip`·`timeout`(영수증 블록의 vault-lookup 20초 시한 · `KM_VL_TIMEOUT`)·`VL_UNAVAILABLE=1`·helper 부재의 0은 부재 증거가 아니다; 이 1회는 영수증 블록에서 수행하며 별도 선행 호출은 하지 않는다.

## 완료 전 게이트 — 모든 분기 공통
정상 성공 / 오류 폴백 / 낮은결과·부재 / 다른 vault / DEEP 모두: 실제 읽은 근거·제약·조건부 보강·의무 마커·아래 영수증을 확인 후 답한다. 영수증 수행 관측을 다른 봇의 시간 구간 기록으로 대체하지 않는다. 결과 0건도 영수증을 남긴다. 정상 성공에서 참조 없이 답한 것이 품질 통과를 뜻하지 않는다.
운영 단계 목표 ≤6: ①설정+모드+대상+Tier1 ②정합+memory+구조 ③원문(모드 예산 — 기본 3 · WIDE ≤20) ④신선도/대상 보강 ⑤해당 조건의 확장/폴백/DEEP ⑥영수증+필수 마커. 단계는 관측치로 측정하고, 목표 때문에 조건별 계약·근거 읽기를 생략하지 않는다. 독립 셸 검사는 가능한 같은 Bash 호출에 묶되 Phase -1→Tier1 및 정합 이전 로컬 접근 금지 유지.

## 영수증 — 실행 기록 (착수 게이트 입력)

답변을 출력하기 «직전» 1회 실행한다. 이 영수증이 없으면 착수 게이트(`.claude/hooks/km-onboarding-gate.py`, PreToolUse)가 이 세션의 `100-project/`·`deck-state/` 첫 쓰기와 02-progress 「착수」 기록을 막는다 — 안 쓰면 못 시작한다.

```bash
# helper만 폴백한다. 측정 명령 본문은 이 사본 그대로이며 설치본 캐시 탐색은 하지 않는다.
if [ "${VAULT_MODE:-}" = other ] && { [ -z "${VAULT_PATH:-}" ] || [ ! -d "${VAULT_PATH}" ]; }; then VL_HITS=skip; elif [ "${VAULT_MODE:-}" = same ] || [ "${VAULT_MODE:-}" = other ] || [[ "${GRAPHRAG_STATE%%[(]*}" =~ ^(absent|unreachable|blocked|misrouted|disabled)$ ]]; then VL_HITS=$(set -o pipefail; (set -f; set -- $(printf '%s' "${KEYWORDS_TOP:-$QUERY}"); VL_GIT="$(git rev-parse --show-toplevel 2>/dev/null)"; cd "${VAULT_PATH:?vaultPath required}" || exit 1; VL_H=.claude/scripts/vault-lookup.sh; [ -f "$VL_H" ] || VL_H="${VL_GIT:+$VL_GIT/.claude/scripts/vault-lookup.sh}"; [ -n "$VL_H" ] && [ -f "$VL_H" ] && perl -MPOSIX -e '$t=shift;$|=1;$p=fork;if(!$p){setpgid(0,0);exec @ARGV}eval{setpgid($p,$p)};$SIG{ALRM}=sub{kill("TERM",-$p);sleep 1;kill("KILL",-$p);print "__VL_TIMEOUT__\n";exit 142};alarm $t;waitpid($p,0);exit($?&127?128+($?&127):$?>>8)' "${KM_VL_TIMEOUT:-20}" bash "$VL_H" "$@") 2>/dev/null | command grep -c .); VL_RC=$?; if [ "$VL_RC" = 142 ]; then VL_HITS=timeout; echo "VL_UNAVAILABLE=1 — 부재 단정 금지 (vault-lookup ${KM_VL_TIMEOUT:-20}초 시한)"; elif [ "$VL_RC" != 0 ]; then VL_HITS=${VL_HITS:-0}; echo "VL_UNAVAILABLE=1 — 부재 단정 금지"; fi; else VL_HITS=skip; fi; echo "VL_HITS=${VL_HITS}"
# 맨 꼴 ${CLAUDE_PLUGIN_ROOT} 만 Claude Code 가 절대 경로로 바꿔 넣는다(`:-`·$ 꼴 ❌ · Tier 0 KM_RULES 줄과 같은 이유) · 안 바뀐 하네스 = 빈 값 → 아래 폴백
RCPT=""
if [ -f "${CLAUDE_PLUGIN_ROOT}/scripts/km-search-receipt.py" ]; then
  RCPT="${CLAUDE_PLUGIN_ROOT}/scripts/km-search-receipt.py"
else
  # 볼트(없으면 지금 폴더)의 git 뿌리에 둔 helper — 개인 경로를 박지 않는다(vault-lookup 의 VL_GIT 와 같은 방식)
  for RCPT_GIT in "$(git -C "${VAULT_PATH:-.}" rev-parse --show-toplevel 2>/dev/null)" "$(git rev-parse --show-toplevel 2>/dev/null)"; do
    if [ -n "$RCPT_GIT" ] && [ -f "$RCPT_GIT/.claude/scripts/km-search-receipt.py" ]; then RCPT="$RCPT_GIT/.claude/scripts/km-search-receipt.py"; break; fi
  done
fi
MARKER_ARGS=(); RCPT_TAG=""
[ -n "${KM_MODE:-}" ] && MARKER_ARGS+=(--km-mode "$KM_MODE")
# vault_mode 미관측(Tier 1 실패 등) = `unknown` 으로 넘긴다 — 빼면 helper 가 DEEP 미완을 못 가린다(same|other|unknown 만 받음)
[ -n "${KM_MODE:-}" ] && MARKER_ARGS+=(--vault-mode "${VAULT_MODE:-unknown}")
[ -n "${KM_HITS:-}" ] && MARKER_ARGS+=(--km-hits "$KM_HITS")
GRAPH_ARGS=()
if [ "${KM_MODE:-}" = DEEP ] || [ "${KM_MODE:-}" = WIDE ]; then
  [ -n "${GRAPH_EXPANSION:-}" ] && GRAPH_ARGS+=(--graph-expansion "$GRAPH_EXPANSION")
  [ -n "${BACKLINKS_N:-}" ] && GRAPH_ARGS+=(--backlinks "$BACKLINKS_N")
fi
# 6판: Tier 2 대본 마지막 줄 KM_STAGES(…) 를 다시 넣는다 — 받는 helper 만(모르는 인자 = argparse 오류로 영수증 자체가 깨짐)
STAGES_ARGS=()
if [ -f "$RCPT" ] && [ -n "${KM_STAGES:-}" ]; then
  if python3 "$RCPT" --help 2>/dev/null | grep -q -- '--stages'; then STAGES_ARGS=("--stages=$KM_STAGES"); else echo "KM_RECEIPT_STAGES_FIELD=unsupported"; fi
fi
if [ -f "$RCPT" ]; then
  # 구형 vault helper는 신규 인자를 받지 않는다. 기존 영수증은 남기고 미지원은 표시한다.
  if ! python3 "$RCPT" --help 2>/dev/null | grep -q -- '--km-mode'; then
    MARKER_ARGS=(); RCPT_TAG=",rcpt:repo-legacy"
    echo "KM_RECEIPT_MARKER_FIELDS=unsupported"
    echo "RECEIPT_FALLBACK=repo-legacy (helper 구판 · 신규 3칸 미기록)"
  fi
  # 그래프 칸(1.8.5)도 같은 방식: 받는 helper 가 두 인자를 모르면 넘기지 않는다(모르는 인자 = argparse 오류로 영수증 자체가 깨짐).
  if [ ${#GRAPH_ARGS[@]} -gt 0 ]; then
    RCPT_HELP="$(python3 "$RCPT" --help 2>/dev/null)"
    if printf '%s\n' "$RCPT_HELP" | grep -q -- '--graph-expansion' && printf '%s\n' "$RCPT_HELP" | grep -q -- '--backlinks'; then
      MARKER_ARGS+=("${GRAPH_ARGS[@]}")
    else
      echo "KM_RECEIPT_GRAPH_FIELDS=unsupported"
    fi
  fi
  python3 "$RCPT" --session-id "${CLAUDE_CODE_SESSION_ID:-${CODEX_COMPANION_SESSION_ID:-unknown}}" \
    --query "${QUERY}" --tiers-tried "mb:${MB_STATE:-skip},t1:${GRAPHRAG_STATE:-skip},t2:${CLI_STATE:-skip}${RCPT_TAG}" \
    --top-hit "<상위 1건 source_note 경로 또는 no-hit>" --n-hits <Tier 1~4 히트 수 정수> "${MARKER_ARGS[@]}" "${STAGES_ARGS[@]}"
else
  echo "영수증 생략: helper 파일 없음"
fi
```
- 단계 칸: Tier 2 대본이 찍은 마지막 줄(`KM_STAGES vault=… calls=… timeouts=… c_vault=… … mode=… run=…`)을 `KM_STAGES="<그 줄 그대로>"` 로 다시 적어 넘긴다 — helper `--help` 에 `--stages` 가 있으면 jsonl 에 `stages` 칸(칸=값 사전)으로 남고, 없으면 `KM_RECEIPT_STAGES_FIELD=unsupported` 1줄만 찍는다(영수증 기록은 그대로). 대본을 안 쳤으면 비워 둔다(`other` 여도 대본은 친다 — `VAULT_PATH` 가 없으면 `STRUCT_STATE=skip(other)` 와 함께 `KM_STAGES` 를 찍는다).
- `VL_HITS`는 stdout 전용이며 신·구형 helper 모두 인자로 전달하지 않는다(저장 필드 미지원). 실행 전 이번 검색의 `VAULT_PATH`·`VAULT_MODE`·`GRAPHRAG_STATE`·`KEYWORDS_TOP`·`QUERY`를 관측값으로 재할당하며 미관측 상태는 skip, `other`는 `VAULT_PATH` 폴더가 없을 때만 skip이다(있으면 `same` 처럼 1회 · `GRAPHRAG_STATE=disabled(config)` 는 `disabled` 와 같이 1회).
- 마커 필드 `km_mode`·`vault_mode`·`km_hits`는 stdout과 동일; 미관측은 null — 단 `vault_mode` 는 `KM_MODE` 가 있으면 미관측 = `unknown` 으로 넘긴다(`KM_MODE` 도 없으면 안 넘김). 구형 vault helper 폴백은 기존 스키마만 기록하므로 신규 3필드는 없고 `KM_RECEIPT_MARKER_FIELDS=unsupported`로 표시한다. helper 가 구판(`--km-mode` 모름)이면 영수증 `tiers_tried` 끝에 `rcpt:repo-legacy` 꼬리표가 붙어 사후 계수로 구판 비율이 보인다(`src` 는 그대로 — 착수 게이트가 `src=manual` 만 센다). 플러그인은 helper 를 싣지 않는다 — 착수 게이트(vault 훅)와 짝인 vault 사본(`.claude/scripts/km-search-receipt.py`) 하나가 정본이고 그쪽으로 가는 것이 보통 길이다. 플러그인 자리(`${CLAUDE_PLUGIN_ROOT}/scripts/…`) 확인 줄은 그 자리에 helper 를 둔 설치본과의 호환용. `km_hits`는 Tier 1 반환 건수, 기존 `n_hits`는 Tier 1~4 최종 건수다.
- 그래프 칸(1.8.5): DEEP·WIDE 이면 Phase 2.5-B 가 찍은 `GRAPH_EXPANSION`(`done` · 못 돌렸으면 `skipped:<사유>` · 오류면 `failed:<사유>` — 이때 `BACKLINKS_N` 은 빈 값이라 `--backlinks` 를 넘기지 않는다)·`BACKLINKS_N` 을 재할당해 `--graph-expansion`·`--backlinks` 로 넘긴다. helper `--help` 에 두 인자가 없으면 넘기지 않고(`--vault-mode` 는 위 마커 칸으로 함께 간다) `KM_RECEIPT_GRAPH_FIELDS=unsupported` 1줄만 찍는다(영수증 기록은 그대로).
- **답변에 옮기지 않는 줄(수강생 화면 기준)**: `영수증 생략: helper 파일 없음` · `KM_RECEIPT_*=unsupported` · `RECEIPT_FALLBACK=…` · `VL_UNAVAILABLE=1 …` · `VL_HITS=skip|timeout` 은 Bash 출력에 남는 실행 기록일 뿐 — 답변(«한계» 칸 포함)에 옮겨 적지 않는다. 도우미 대본(영수증·부재 확인)이 없는 환경은 정상이다. 답변의 한계에는 수강생이 뜻을 아는 것만 평문으로 남긴다(예: «검색 서버 꺼짐(설정)» · «원문 미확보 — 서버 메타데이터 기반»). 부재 단정을 하려는 답에서 부재 확인을 못 했으면 평문 한 줄 «이 볼트 전체를 다시 확인하지는 못했습니다» 만 적는다.
- 영수증 = `~/.claude-state/km-search-receipts.jsonl` 1행(ts·session_id·bot·query·tiers_tried·top_hit·n_hits). no-hit 도 영수증이다(검색을 «했다»는 기록이지 «찾았다»는 기록이 아니다).
- 스킬을 거치지 않고 curl 만 던진 검색은 영수증이 없다 — 그건 게이트가 의도한 대로 막는다.

### 결과 없음
```
vault에서 "{query}" 관련 자료를 찾지 못했습니다.
(재질의 3단: ①"<축약어>" 0건 ②"<변형어>" 0건 ③[[언급]] 0건 — Phase 2.5-C 증빙 형식)
/knowledge-manager로 자료를 수집해보세요.
찾던 노트가 결과에 없으면 /km:reform find 로 까닭을 볼 수 있어요
```
- 마지막 줄(`/km:reform find`)은 이 «결과 없음» 글과, 사용자가 «있는 노트인데 안 나온다»고 할 때만 쓴다. 찾던 것이 나온 답에는 붙이지 않는다.

