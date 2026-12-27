---
name: km-search
description: vault 통합 검색 — GraphRAG(있으면) → Obsidian CLI → (Obsidian MCP) → 텍스트 검색 4단계 자동 폴백. quick(즉답)/deep(분석) 자동 라우팅
---

# km-search — vault 통합 검색

사용자가 vault 검색을 요청하면(예: "vault에서 X 찾아줘", "km search X", "--deep X") 이 스킬의 절차를 따른다. **query = 사용자의 질문 본문**(아래 플래그 제거 후).

> **핵심 설계**: 검색 창구는 이 스킬 하나입니다. 뒤에서 어떤 검색 엔진이 도는지는 자동으로 결정됩니다 —
> **① GraphRAG 서버(설치돼 있으면) → ② Obsidian CLI → ③ Obsidian MCP(연결된 경우) → ④ 텍스트 검색** 순서로,
> 앞 단계가 없거나 실패하면 자동으로 다음 단계로 넘어갑니다. GraphRAG를 아직 설치하지 않았어도
> 이 스킬은 그대로 동작합니다(②~④가 받아줍니다). 나중에 GraphRAG 스택을 얹으면 **같은 절차가 자동으로 ①을 쓰기 시작합니다.**

> **찾는 범위**: 이 명령은 **vault 안의 문서·개념·문서 사이 관계**를 찾습니다. 반면 *과거 대화에서 무슨 말이 오갔는지·어떤 결정이 왜 내려졌는지*는 성격이 다른 질문이라, 대화 기록을 따로 보관·검색하는 도구가 있다면 그쪽이 먼저입니다.
> 둘 다 봐야 하는 질문이라면 **지금 기준·현재 상태는 문서 쪽**, **원래 발언·결정 경위는 대화 기록 쪽**을 우선하세요. 두 결과가 어긋나면 감추지 말고 `현재 기준`과 `과거 경위`로 나눠 적는 편이 낫습니다.
> 그리고 **한쪽에서 안 나왔다고 다른 쪽에도 없다고 단정하지 마세요** — 서로 다른 코퍼스입니다.

> 🚨 **실행 순서 계약 (고정 — 첫 행동을 여기서 정한다)**: ① Phase -1 로 설정 2개(`VAULT_PATH`·`SEARCH_ENDPOINT`)를 읽고 Tier 0 블록(지난 대화·규칙 원본)을 1회 친다 → ② **곧바로 Tier 1 서버 검색 curl 을 실행한다(스위치 꺼짐이면 Tier 2).** 이 ①② 보다 먼저 vault 파일을 검색·나열·읽기(rg / grep / find / ls / Read) ❌ — 검색의 1차 수단은 서버이고, 로컬 파일은 Tier 1 의 원문 확보 계약(`VAULT_MODE=same`)이 허용할 때 또는 Tier 1 이 실패로 판정된 뒤(Tier 2~4)에만 연다. "vault 를 확인해보겠다"며 로컬부터 뒤지는 첫 행동 = 이 계약 위반이다.

## Phase -1: 설정 읽기

1. `km-config.json` 은 아래 블록으로 읽는다. `KM_CONFIG=현재 폴더에 없음` 일 때만 플러그인 설치 시 setup이 만든 위치를 본다(같은 블록에서 `KM_FILE=` 만 그 경로로 바꿔 친다). `cat` 이나 파일 읽기 도구로 열지 않는다 — 적어 둔 토큰이 그대로 화면에 나온다(이 블록은 그 자리를 `***` 로 보여 준다). **`KM_CONFIG=읽지 못함` 은 «설정 없음»이 아니다** — 어느 볼트인지도, 어느 폴더를 빼야 하는지도 모르는 것이다. 파일을 다른 방법으로 열거나 볼트를 다른 데서 찾지 않고(아래 2번 ❌), 검색을 멈춘 뒤 그 줄의 까닭과 고치는 법만 답한다.
   ```bash
   KM_FILE=./km-config.json; KM_CFG="${CLAUDE_PLUGIN_ROOT}/scripts/km_config.py"; [ -f "$KM_CFG" ] || KM_CFG="./.claude/scripts/km_config.py"; [ -f "$KM_CFG" ] || KM_CFG="./scripts/km_config.py"; [ -f "$KM_CFG" ] || [ -f ./.claude/scripts/km_cli_stage.py ] || KM_CFG="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_config.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
   if [ -f "$KM_CFG" ]; then python3 -I -B "$KM_CFG" show "$KM_FILE" || echo "KM_CONFIG=읽지 못함 — python3 이 없거나 대본이 멈춤"; else echo "KM_CONFIG=읽지 못함 — 대본(km_config.py)을 찾지 못함 · km 플러그인을 최신으로 업데이트하거나, 이 폴더에 깐 옛 판을 install-to-project.sh 로 다시 깐 뒤 하세요"; fi
   ```
2. `storage.obsidian.vaultPath` → `VAULT_PATH`. 없으면 사용자에게 vault 경로를 1회 묻고 진행.
   - **추측 금지**: 설정이 없을 때 그럴듯한 경로를 스스로 골라 검색하면 **낡은 사본에서 답하고도 출처가 붙어 있어** 사용자가 오류를 알아챌 수 없다(실측 사례: 백업 사본 17,923개 md 를 라이브 vault 로 착각). 반드시 묻는다.
   - **"진짜 쓰는 vault" 판정은 추측·후보 순회가 아니라 Obsidian 자기 설정으로 한다** (⚠️ km-config 에 `vaultPath` 가 이미 있으면 아래 판정을 실행하지 않는다 — 그 값이 정답) — `obsidian.json` 에서 `"open": true` 인 항목이 사용자가 실제로 열어 두는 vault 다. 백업 사본·형제 폴더도 `.obsidian` 을 갖고 있어서 그것만으론 안 갈린다.
     ```bash
     # 경로를 직접 짚는다 — 넓은 find 로 훑지 말 것(/mnt/c/Users 전수 탐색은 느리고 빈손으로 끝난다).
     OBSIDIAN_JSON=$(ls -1 \
       "$HOME/Library/Application Support/obsidian/obsidian.json" \
       /mnt/c/Users/*/AppData/Roaming/obsidian/obsidian.json \
       "$APPDATA/obsidian/obsidian.json" 2>/dev/null | head -1)
     python3 -c 'import json,sys;d=json.load(open(sys.argv[1]))["vaults"];print("\n".join(v["path"] for v in d.values() if v.get("open")))' "$OBSIDIAN_JSON"
     ```
     WSL 에서는 이 값이 윈도우 경로(`C:\Users\...`)로 나온다 — `wslpath -u` 로 바꿔 쓴다.
     이 파일이나 `"open": true` 항목을 못 찾았을 때만 사용자에게 묻는다.
   - 사용자가 준 경로도 한 번 검증한다 — `.obsidian` 폴더 존재, 최근 수정된 md 유무. 둘 다 아니면 그 경로를 쓰기 전에 다시 확인한다.
3. `obsidianCli.path` → `OBSIDIAN_CLI` (비어 있으면 아래 Tier 2의 자동 감지 사용).
   `obsidianCli.vault` → `OBSIDIAN_VAULT` (비어 있으면 `storage.obsidian.vaultPath` 의 basename)
4. `SEARCH_ENDPOINT` = `linking.semantic_adapter.endpoint` → 환경변수 `GRAPHRAG_API_URL` → 기본값 `http://127.0.0.1:8400` 순. **미설정이어도 기본값을 탐침한다** — 로컬에 서버가 없으면 즉시 연결 거부로 끝나 지연이 거의 없고(`--connect-timeout 3`은 상한일 뿐), 덕분에 나중에 `/km:tofugraph build`로 스택을 얹으면 설정 변경 없이 같은 절차가 자동으로 Tier 1을 쓰기 시작한다.

   ```bash
   # 필수 실행(집행 계약): endpoint 는 반드시 아래 셸 할당으로 결정하고, echo 로 확인한 뒤 Tier 1 을 호출한다.
   # CONFIG_ENDPOINT = km-config.json 의 linking.semantic_adapter.endpoint 값 (없으면 빈 값 유지)
   SEARCH_ENDPOINT="${CONFIG_ENDPOINT:-${GRAPHRAG_API_URL:-http://127.0.0.1:8400}}"
   echo "SEARCH_ENDPOINT=${SEARCH_ENDPOINT}"
   ```
5. **폴더별 검색 설정(6.4판 · 2026-12-13 · 키가 없으면 지금 동작 그대로 · 정본 = commands/search.md Phase -1 5번)** — `km-config.json` 의 `search.graphrag`(기본 켜짐 · JSON `false` 면 Tier 1 을 통째로 건너뜀 — 이 절차는 서버에 요청하지 않는다 — Tier 1 블록과 규칙 찾기 대본(`km_rules_route.py`)이 이 값을 읽어 서버에 묻지 않고, 깊은 검색 대본에는 서버 주소를 빈 값으로 넘기라고 안내한다. 도구가 막는 장치는 아니어서, 모델이 이 절차를 건너뛰고 설정된 서버 주소로 직접 요청하는 것까지 막지는 않는다 · `GRAPHRAG_STATE=disabled(config)` · 끝 줄 «검색 서버 꺼짐(설정)») · `search.memoryBank`(키가 없으면 메모리뱅크 플러그인이 켜져 있을 때만 찾음 · JSON `false` 면 Tier 0 메모리뱅크 조회 0회(이 볼트의 `km-config.json` 가운데 하나라도 `false` 면 꺼짐 — 이 폴더 · 볼트 · `~/.config/km` · 셋업한 폴더 · `true` · `"true"` · `"ask"` · `null` 이 아닌 값(`"false"` · `"off"` 등)은 모두 `false` 로 봄 · 적은 자리가 틀렸거나 파일 꼴이 깨졌어도 꺼짐) · `MB_STATE=disabled(config) mb_hits=0` · 끝 줄 «메모리뱅크 꺼짐(설정)» · JSON `true` 면 플러그인을 꺼 두었어도 깔려 있으면 찾음(이 폴더 · 볼트 · `~/.config/km` 가운데 맨 앞에 있는 파일에 적은 것만) · 글자 `"ask"` 면 사용자가 `true` 로 바꾸기 전에는 조회 0회 · `MB_STATE=ask`) · `search.showOtherVaultIndex`(기본 꺼짐 · 서버 색인이 이 볼트가 아닐 때(`VAULT_MODE=other`) 서버 결과는 숨기고 한 줄만 · JSON `true` 일 때만 «다른 vault 인덱스 — 서버 본문 기반» 으로 보임). **`search.sameVaultServer`**(2.0.6 · 다른 컴퓨터 · 도커 · 다른 계정에서 도는 검색 서버를 쓸 때만 · 그 서버가 이 볼트를 색인한 것이 맞으면 이 볼트의 노트 폴더가 적힌 파일에 주소를 글자 그대로 적는다 — 이 컴퓨터의 서버는 블록이 스스로 확인하므로 적지 않는다). `graphrag` 는 `true` 와 `null` 이 아닌 값을 모두 끔으로 보고 `showOtherVaultIndex` 는 JSON `true` 만 켬으로 본다. 파일 없음 = 기본값. 읽는 자리 = Tier 0 의 지난 대화 대본(`km_memory_bank.py`) · Tier 1 블록 맨 앞의 `km_search_server.py ask`(찾는 볼트의 `km-config.json` 만 본다 — 볼트 맨 위 · 전에 셋업한 자리 · 이 폴더 가운데 그 볼트를 가리키는 파일. 하나라도 `false` 면 끔, 없고 `true` 가 있으면 켬, 말이 없을 때만 볼트를 적지 않은 모든 폴더용 파일(`~/.config/km` 등)을 따른다. 지금 폴더가 다른 볼트면 그 설정은 안 쓴다 · 이 볼트의 설정 파일을 읽지 못하면 묻지 않는다). 덧(2.0): 서버 주소는 정해진 한 곳에만 보낸다 — 답하지 않아도 다른 주소(기본 127.0.0.1:8400 포함)로 다시 보내지 않는다.

## Phase 0: 모드 결정

IF query가 비어있으면:
  → "사용법: `km-search <질문>` 또는 `km-search --deep <질문>`"
  → "예시: `km-search MCP란?` | `km-search --deep 프롬프트 엔지니어링 기법 비교`"
  → 종료

### 플래그 파싱
- `--quick` 또는 `-q` → **QUICK** (플래그 제거 후 나머지가 query)
- `--deep` 또는 `-d` → **DEEP** (플래그 제거 후 나머지가 query)
- `--wide`·`-w` 또는 `--notes N` → **WIDE** (근거 노트를 필요한 만큼 ≤20 · N 은 1~20 으로 자름 · 정본 = commands/search.md «모드·읽기 예산»)
- `--no-moc` → MOC 제외, 원자 노트 전용
- 플래그 없음 → **AUTO**

### AUTO 라우팅
- DEEP: 문장형 5단어+, "~하려면/방법/비교/차이/관계/영향", 분석 요청("설명해줘/정리해줘"), 복수 개념("A vs B"), 방법론("어떻게/왜")
- QUICK: 그 외 (키워드 1-3개, 정의형 "~란?", 노트 찾기)

## Phase 0.5: MOC 우선 라우팅

검색 결과 중 MOC 성격 노트(frontmatter `type`/`tags`에 MOC 포함, 또는 파일명에 `-MOC`)를 최상위로 고정한다:
0. `000-START-HERE/` 의 3문서가 결과에 있으면 파일명 축으로 MOC 로 «즉시» 분류하고, Phase 0.4 의 `ROUTE_HUBS` 를 📌 최상단 고정 후보에 합류시킨다.
1. 결과를 MOC / 원자 노트로 분류
2. 상위 최대 3개 MOC를 맨 위로 고정 (점수 순)
3. 원자 노트는 그 아래 점수 순
4. 표시: `📌 상위 MOC (N)` 섹션 + `📄 원자 노트 (N)` 섹션 분리 (MOC 0개면 📌 생략)

> Why: 노트가 많아질수록 원자 나열은 찾기 어려움 — MOC(지도 노트)가 허브·진입점 역할.

## Phase 0.6: 대상 고정(target binding) (1.8.1 · Tier 0/1 «앞»에서 1회)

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

## Tier 0 — 메모리뱅크 축 (v1.8.0 · 2026-09-14)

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
```
- 출력 규약: `[mb:의미] <프로젝트, 날짜> (<N>% 의미 유사도) — <첫 문장 ≤80자> (<jsonl 경로>:<Lines>)` · `[mb:글자] <프로젝트, 날짜> (글자 그대로 일치 · 점수 없음) — …` ≤3줄(`MB_HITS` = 중복 제거 뒤 블록 수). 글자 검색 블록에는 «% match» 가 없다 — 점수를 지어내지 않는다. 메모리뱅크 히트는 «과거 경위»이지 현재 정본이 아니다 — 사실 주장은 vault 결과(Tier 1~4)가 이기고, 「왜 그렇게 결정했나·전에 어떻게 했나」 질문은 [mb] 가 1순위(memory.md 「주입 ≠ 조회 · 조회가 이김」과 동축).
- 상태(`MB_STATE`): `ok` · `empty`(깔렸지만 색인된 대화가 아직 없음) · `notready`(부품 설치가 덜 끝남) · `timeout` · `error` · `ask`(km-config `search.memoryBank: "ask"` — 사용자가 아직 켜지 않음) · `absent`(안 깔림) · `disabled(plugin)`(플러그인을 꺼 둠) · `disabled(config)`(km-config `search.memoryBank: false`). `MB_NOTE=` 줄이 있으면 `🧠 메모리뱅크` 절에 옮긴다 — **«지난 대화도 함께 찾습니다»로 시작하는 줄은 처음 한 번만 나오는 안내라, 맞는 대화가 없어도 빼거나 줄이지 말고 파일 경로와 끄는 법까지 글자 그대로 옮긴다.** 나머지는 1줄로 옮기되, 그 안의 명령(`npm …` · `node …` · `claude …`)은 사용자가 복사해 치는 것이라 경로까지 글자 그대로 둔다. `empty`·`notready`·`timeout`·`error` 를 «지난 대화 없음»으로 쓰지 않는다. `ask` 는 그 글만 옮기고, 사용자가 켜 달라고 할 때만 그 값을 바꾼다. `absent`·`disabled(…)` 는 절을 내지 않고 끝 줄 칸만 쓴다. 이 셋에서는 설치 폴더를 뒤지거나 메모리뱅크의 CLI·도구를 직접 부르지 않고, 플러그인을 대신 켜지도 않는다(`ask` = 아직 승낙하지 않음 · `disabled` = 사용자가 꺼 둔 것 · `absent` = 대본이 설치 기록을 이미 다 봄).
- 의미 유사도 %는 맞는 정도가 아니다 — 가장 가까운 대화를 늘 내므로 무관한 질문에도 나온다(1.10.0 실측 77~82%). `⚠ 질문 낱말이 거의 없음` 이 붙은 [mb] 블록은 보인 글이 질문과 맞을 때만 옮기고, 맞는 블록이 하나도 없으면 «맞는 지난 대화 없음» 1줄로 쓴다.
- 마커: 답변 마지막 줄 맨 뒤에 `MB_TAIL=` 의 글을 그대로 붙인다(예: `+ 메모리뱅크(ok·2건)` · `+ 메모리뱅크 준비 중(색인 빔)`). `MB_TAIL=` 줄이 없으면(안 깔림·꺼 둠) 끝 줄은 전과 같이 적는다: `absent` = `+ 메모리뱅크(absent·0건)` · `disabled(config)` = `+ 메모리뱅크 꺼짐(설정)` · `disabled(plugin)` = `+ 메모리뱅크 꺼짐(플러그인)`. 부재 단정 발화 전엔 [mb] 0건도 함께 적는다(두 코퍼스는 서로 부재를 증명하지 않는다 · 꺼짐·준비 중이면 그대로 적고 0건이라 하지 않는다).

## 검색 엔진 — 4단계 자동 폴백 (Tier 0 뒤에 실행)

> **로컬 본문 색인(선택 · FTS5)**: 아래 Tier 2 단계 대본(`km_cli_stage.py`)이 만들어 둔 로컬 본문 색인을 읽어 `[fts]` 후보를 함께 씁니다(Claude Code 의 `/km:search` 와 같음). 만들어 둔 로컬 DB(`docs/body-fts-search.md` 참고)는 터미널에서 `python3 -I -B <km_fts5_ws.py 경로> query --vault "<볼트경로>" --q "<질문>" --format lines`(경로 찾기는 `docs/body-fts-search.md` §1)로 직접 조회할 수도 있습니다(발췌 `[fts-snip]` 은 기본 끔 · DB 없음 또는 `KM_BODY_FTS=off` 면 기존 경로로 폴백).

### Tier 1 — GraphRAG 서버 (설치된 경우, 의미 기반 하이브리드 검색)
> 끄는 길 둘 — 둘 다 아래 블록이 서버에 요청하지 않고 Tier 2 로 간다(명령 절차의 안내다 · 모델이 서버 주소로 직접 요청하는 것을 도구가 막지는 않는다): ① 이 볼트의 `km-config.json` 의 `search.graphrag: false`(6.4판) → `GRAPHRAG_STATE=disabled(config)` · 되돌리기 = 그 키 삭제 ② 기계 전체 스위치 파일 `~/.claude-state/km-search-graphrag-off` → `GRAPHRAG_STATE=disabled` · 되돌리기 = 그 파일 삭제. 뒤 절이 `disabled` 를 보는 자리(영수증 · Tier 4 문구)는 `disabled(config)` · `disabled(exclude)` 도 같은 길로 읽는다.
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
# 1.8.1: target_status=resolved 이면 질의 = 대상 + 핵심어(≤7단어) · unspecified 면 원문 질의 그대로 · KM_SEARCH_RUN_DIR 가 있으면 tier1-query.txt 에 기록
T1_QUERY="${QUERY}"
[ "${TARGET_STATUS:-unspecified}" = "resolved" ] && [ -n "${TARGETS:-}" ] && T1_QUERY="${TARGETS} ${KEYWORDS_TOP:-}"
[ -n "${KM_SEARCH_RUN_DIR:-}" ] && printf 'target_status=%s\nquery=%s\n' "${TARGET_STATUS:-unspecified}" "${T1_QUERY}" > "${KM_SEARCH_RUN_DIR}/tier1-query.txt"
QUERY_ENCODED=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "${T1_QUERY}")

# --max-time 필수: 서버가 "죽은 게 아니라 막힌" 상태면 연결은 성공하므로
# --connect-timeout 은 걸리지 않는다(무한 대기). 실측 근거는 아래 주석 참조.
gr_fetch() { curl -s -w '\n%{http_code}' --connect-timeout 3 --max-time 60 \
  "${1}/api/search?q=${QUERY_ENCODED}&top_k=${TOP_K}&mode=hybrid"; }

_raw="$(gr_fetch "${SEARCH_ENDPOINT}")"; TIER1_RC=$?
TIER1_CODE="${_raw##*$'\n'}"   # 마지막 줄 = http_code
TIER1_JSON="${_raw%$'\n'*}"    # 그 앞 전체 = 본문
[ "$TIER1_CODE" != "200" ] || TIER1_JSON="$(printf '%s' "$TIER1_JSON" | km_keep --json)"   # 뺀 폴더가 없으면 받은 답 그대로

# 2.0: 되돌아가기 없음 — 정한 주소(설정 · 환경값 · 기본값 가운데 하나) 한 곳에만 1회. 실패하면 아래 상태 그대로 Tier 2 로.
ENDPOINT_SWITCHED=none

# 폴백 문구를 가르기 위한 상태 판정 — curl exit code 가 병명을 가른다.
#   7  = 연결 거부  → 서버가 없다      (absent)
#   28 = 시한 초과  → 서버는 있는데 막혔다 (unreachable)
# v1.1 (2026-09-01): HTTP 상태코드 축 추가. 404 는 curl exit=0 이고 본문도
# 비어있지 않아(`{"detail":"Not Found"}`) 구 판정식에서 «ok» 로 분류됐고, 이후 파싱에서
# results 부재 → 「no-hit」으로 둔갑했다(폴백조차 안 탐). 경로 오류를 misrouted 로 가른다.
if   [ $TIER1_RC -eq 0 ] && [ "$TIER1_CODE" = "200" ] && [ -n "$TIER1_JSON" ]; then
  GRAPHRAG_STATE=ok
elif [ $TIER1_RC -eq 0 ] && [ -n "$TIER1_CODE" ] && [ "$TIER1_CODE" != "200" ]; then
  GRAPHRAG_STATE=misrouted
elif [ $TIER1_RC -eq 7 ];                          then GRAPHRAG_STATE=absent
else                                                    GRAPHRAG_STATE=unreachable
fi

# 네 번째 상태: 이 세션 자체의 네트워크가 막힌 경우(에이전트 샌드박스 등).
# 겉모습이 rc=7(연결 거부)이라 "서버 없음"과 구별되지 않는다 — 여기서 갈라 주지 않으면
# 서버가 멀쩡히 돌고 있는데 사용자에게 "미설치"라고 답하게 된다(2026-07-27 실측).
# 판별: 격리된 네트워크 네임스페이스는 /proc/net/tcp 가 헤더뿐이다(호스트=94줄 · 샌드박스=1줄 실측).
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
- **target_hit 라벨(1.8.1)**: 결과 각 건에 `target_hit=title|path|body|none`(대상 별칭이 어디서 맞았는지) 을 붙인다. 이것은 **관측 신호**이지 관련성의 정답이 아니다 — 이름만 맞는 문서를 우선 채택하지 않는다.
- **원문 확보 계약 (Tier 1 전용 — 멈춤 금지)**: 검색 응답에 노트 경로 필드는 따로 없다 — 표시명은 `entity`, `source_note` 는 채워져 있을 때만 vault 상대 경로다(`description` 은 비어 있을 수 있으니 근거로 지목하지 말 것). **같은 볼트인지는 위 블록이 이미 `VAULT_MODE=` 로 찍었고, 이후 모든 절이 그 값을 따른다.** 어느 단계에서도 그 밖의 다른 vault 를 뒤지거나 Obsidian 설정(obsidian.json)과의 대조를 시도하지 말 것 — 무한 "대조 중" 멈춤의 원인이다. (Phase -1 의 obsidian.json vault 판정은 별개 — 그건 VAULT_PATH 가 설정에 없을 때의 설정 단계 1회다.)
  0. **`VAULT_MODE` 의 뜻** (블록이 정한다 — 경로 하나가 이 볼트에 있는지 보고 다시 정하지 않는다):
     - **`VAULT_MODE=same`** = 서버의 색인이 이 vault 의 것. 로컬 Read 허용
     - **`VAULT_MODE=other`** = 서버가 다른 vault 를 인덱싱 중이거나(예: 강의용 샘플 인덱스, 다른 폴더에서 build 한 인덱스) 이 vault 의 것인지 확인하지 못함. **6.4판(2026-12-13) — `other` 는 «서버 결과를 이 볼트 것으로 쓰지 않는다»일 뿐이다:** ⓐ 서버 결과는 **기본으로 화면에 내지 않는다**(노트 이름·본문 요약·연결 전부 빼고 `KM_SERVER_NOTE=` 의 글 한 줄만 옮긴다). ⓑ **이 볼트(`VAULT_PATH`)는 로컬로 정상 검색한다** — Phase 0.4 구조 문서·Tier 2 CLI·Tier 3~4·원문 Read·Phase 2.5 가 `same` 때와 똑같이 돈다. ⓒ 서버가 준 `source_note` 경로를 이 볼트에서 열거나 경로 변환(wslpath 등)하는 일만 금지. ⓓ `SHOW_OTHER_VAULT=1`(Tier 1 블록이 찍은 값) 일 때만 서버 결과를 따로 보이고 그 원문은 `/api/note` 로만 받는다. ⓔ `VAULT_PATH` 가 비었거나 그 폴더가 없을 때만 예전처럼 로컬 파일 접근·vault 탐색 0회.
  1. (`same` 전용) `source_note` 가 있으면 `${VAULT_PATH}/{source_note}` 를 Read 한다 (기존 경로).
  2. (양 모드 공통) 원문이 필요하면 `curl -s "${SEARCH_ENDPOINT}/api/note?name=<entity>&max_chars=2500" --connect-timeout 3 --max-time 15 | km_keep --json` 로 조회한다(`max_chars` 는 100~20000 · `km_keep` = 위 Tier 1 블록의 `KM_FTS_PY=` 줄과 `km_keep()` 줄을 그대로 앞에 다시 적은 것 · 답이 비면 색인에서 뺀 폴더의 노트이거나 받지 못한 것이라 쓰지 않는다) → 응답 = `note_path`(vault 상대 경로) + `body`(원문). **`other` 모드에서는 `SHOW_OTHER_VAULT=1` 일 때만 이 조회를 하고, 그 `body` 는 다른 볼트 출처로 밝혀 인용한다**(`body` 는 그 vault 노트의 실제 본문이다 · 기본(숨김)이면 서버 원문을 받지 않고 이 볼트 로컬 결과로 답한다). 답변 말미 티어 표기(other) = 기본 `검색: 이 볼트 로컬 검색(<Tier 2~4 티어명>) · 연결된 서버는 이 볼트의 색인으로 확인되지 않아 숨김 + 구조 문서(…)…` · `SHOW_OTHER_VAULT=1` 이면 `검색: 이 볼트 로컬 검색(<티어명>) + GraphRAG 서버 (다른 vault 인덱스 — 서버 본문 기반) + …` · `VAULT_PATH` 가 없어 로컬을 못 돌렸으면 `검색: GraphRAG 서버 (다른 vault 인덱스 — 서버 본문 기반)` 또는 숨김 한 줄. 이 vault 를 서버 색인에 넣는 법은 `KM_SERVER_NOTE=` 의 글로만 알리고 «구축할까요?» 같은 질문으로 띄우지 않는다.
  3. `/api/note` 가 실패하면(404 `note not indexed` — 엔티티는 그래프에 있으나 인덱싱된 원문이 없는 경우. 이름을 바꿔 재시도하지 말 것) → `entity`·`source_note`·점수만으로 답하되, 답변에 "원문 미확보 — 서버 메타데이터 기반" 한계를 명시한다.
- **2.0: 서버를 바꿔 타지 않는다** — 정한 주소가 답하지 않으면 다른 주소(기본 127.0.0.1:8400 포함)로 다시 보내지 않고 Tier 2 로 간다. `ENDPOINT_SWITCHED` 는 늘 `none`(줄은 영수증 호환으로 남김). 경로 앞부분이 vault 이름이라고 가정하지 않는다.
- **`--max-time 60` 의 근거(2026-09-13 갱신 — 스왑 냉시작 25~61s 실측 2026-09-13: RAM 16GB 포화로 서버 RSS 0.01GB 까지 밀린 뒤 첫 검색이 20s 를 넘겨 「unreachable」 오라벨 · 구 20s 근거 = 2026-07-27 실측)**: 정상 응답이 7.5초 걸린 경우가 있었고, 같은 서버가 30초를 넘겨 시한 초과한 경우도 있었다. 5초·3초로 잡으면 **멀쩡한 서버를 "없음"으로 만든다**. 환경별로 다르면 이 값을 조정하되, 관측된 정상 응답 시간보다 넉넉히 크게 잡는다.
- **`/health` 200 을 서버 정상의 근거로 쓰지 말 것** — `/health` 는 200 인데 `/api/search` 만 막히는 형태가 실제로 관측된다. 판정은 위처럼 **검색 경로 자체**로 한다.
- 서버 미기동/미설치 → 조용히 Tier 2로. (같은 플러그인의 `/km:tofugraph` 명령으로 GraphRAG 스택을 구축하면 이 티어가 자동으로 살아난다.)
- **질의 형식(참고)**: 의미 기반 검색이라 문장을 통째로 넣어도 받지만, **3~7단어 키워드형**이 무난하다. 빈손이어도 **같은 질의를 그대로 다시 던지지 말 것** — 결과가 바뀌지 않는다. 표현을 한 번 바꿔 보고(별칭·영/한 표기 변형 포함), 그래도 안 나오면 다음 티어로 넘어가는 편이 빠르다.

#### Phase 0.4: 구조 문서 축 (000-START-HERE)

셋업이 만든 3문서(`START-HERE`·`VAULT-STRUCTURE`·`MOC-Map`)는 **어느 티어든 본 검색 전에 먼저 참조**한다 — 있으면 아래 블록이 `MOC-Map` 앞 130줄로 질문을 허브에 매핑한 뒤 검색에 들어간다. `MOC-Map` 의 줄을 직접 봐야 하면 Read 대신 블록 안의 `head -130 … | km_keep --map` 으로 본다(전에 만든 지도에는 그 뒤에 뺀 폴더의 노트 이름이 남아 있을 수 있다).
입력 변수는 `VAULT_PATH` 와 `QUERY_KEYWORDS`(핵심 키워드 1~3개, 공백 구분) 둘이고, 아래 블록은 그대로 실행할 수 있다.

```bash
STRUCT_DIR="${VAULT_PATH}/000-START-HERE"; STRUCT_DOCS=0; STRUCT_MISSING=""
for f in START-HERE VAULT-STRUCTURE MOC-Map; do
  if [ -f "$STRUCT_DIR/$f.md" ]; then STRUCT_DOCS=$((STRUCT_DOCS+1)); else STRUCT_MISSING="$STRUCT_MISSING $f"; fi
done
echo "STRUCT_DOCS=${STRUCT_DOCS}/3 missing=[${STRUCT_MISSING# }]"
# 허브 매핑: MOC-Map 앞 130줄의 표 행에서 질의 키워드와 겹치는 [[허브]] ≤3 · 2.0.3: 색인에서 뺀 폴더(/km:index exclude)의 이름이 적힌 줄은 뺀다
KM_FTS_PY="${CLAUDE_PLUGIN_ROOT}/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="./.claude/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_fts5_ws.py -path '*km*' 2>/dev/null | sort -V | tail -1)"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY=""
km_keep() { if [ -n "$KM_FTS_PY" ]; then python3 -I -B "$KM_FTS_PY" drop-excluded "$@" --vault "${VAULT_PATH}"; else command grep -qis '"excludeDirs"' "${VAULT_PATH}/km-config.json" || cat; fi; }
ROUTE_HUBS=""
if [ -f "$STRUCT_DIR/MOC-Map.md" ]; then
  MAP_ROWS="$(head -130 "$STRUCT_DIR/MOC-Map.md" | km_keep --map)"
  for kw in $QUERY_KEYWORDS; do
    ROUTE_HUBS="$ROUTE_HUBS $(printf '%s\n' "$MAP_ROWS" | grep -i -- "$kw" | grep -o '\[\[[^]|#]*' | sed 's/^\[\[//')"
  done
  ROUTE_HUBS="$(echo $ROUTE_HUBS | tr ' ' '\n' | awk 'NF' | sort -u | head -3 | tr '\n' ' ')"
fi
ROUTE_HUB_COUNT=$(echo $ROUTE_HUBS | wc -w | tr -d ' ')
echo "ROUTE_HUBS=[${ROUTE_HUBS% }] count=${ROUTE_HUB_COUNT}"
```

- `STRUCT_DOCS` 가 3 미만이면 답변에 「구조 문서 없음(<빠진 것>) — Claude Code 의 `/km:setup`(Phase 5.5)으로 생성. Codex 의 `km-setup` 스킬과 `install-to-project.sh` 는 이 문서를 만들지 않음」 1줄을 적고 **그대로 계속 진행**한다(멈춤 ❌).

#### Tier 1-S — 신선도 보강 (v1.5.1 · P2 · 서버 무변경 · Tier 1 결과 불변)
Tier 1 이 `GRAPHRAG_STATE=ok` 로 끝난 «직후» 1회 실행한다. 색인 세대 밖(최근 생성·수정) 노트를 «부재»로 읽지 않기 위한 완충 — Tier 1 결과에 없는 최근 노트를 Tier 2 명령으로 «보강»한다(폴백 아님).
```bash
STALE_MIN="${KM_SEARCH_STALE_MIN:-40}"   # 증분 색인 주기(30분)+빌드 여유. 운영 우회 키와 공유 ❌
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
if [ "$T1_OURS" = 1 ] && { [ "$AGE_MIN" -gt "$STALE_MIN" ] || [ "$RECENT" = 1 ]; } && [ "$KM_OCLI" = on ] && [ -x "$FRESH_CLI" ]; then
  FRESH_JSON="$("$FRESH_CLI" search query="${QUERY}" format=json limit=20 2>/dev/null)"
  # 2.0.3: 색인에서 뺀 폴더(/km:index exclude) 안 노트는 이 보강에서도 뺀다
  KM_FTS_PY="${CLAUDE_PLUGIN_ROOT}/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="./.claude/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_fts5_ws.py -path '*km*' 2>/dev/null | sort -V | tail -1)"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY=""
  km_keep() { if [ -n "$KM_FTS_PY" ]; then python3 -I -B "$KM_FTS_PY" drop-excluded "$@" --vault "${VAULT_PATH}"; else command grep -qis '"excludeDirs"' "${VAULT_PATH}/km-config.json" || cat; fi; }
  [ -z "$FRESH_JSON" ] || FRESH_JSON="$(printf '%s' "$FRESH_JSON" | km_keep --json)"
fi
echo "FRESH: age=${AGE_MIN}m recent=${RECENT} supplement=$([ -n "${FRESH_JSON:-}" ] && echo yes || echo no)"
```
- `FRESH_JSON` 이 있으면 Tier 1 결과에 «없는» 경로만 골라 상위 5개를 `[fresh:cli]` 라벨로 Tier 1 결과 **아래**에 덧붙인다(Tier 1 순위 재배열 ❌). 두 조건 다 거짓이면 출력은 `FRESH:` 1줄뿐 = 현행과 동일.
- Tier 1 top5 중 `source_note` 결손 3+ → `⚠ source_note 결손 N/5` 1줄 병기.

#### Tier 1-T — 대상 보강 (1.8.1 · Tier 1 결과 불변 · 1회)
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

> **이 사본에서 파일 자리**: 아래 블록의 `${CLAUDE_PLUGIN_ROOT}` 가 글자 그대로 남아 있으면(이 파일을 Read 로 읽은 하네스) 그 자리를 이 플러그인 폴더(이 파일 경로에서 `.agent/` 앞까지)로 바꿔 친다 — 못 바꾸면 블록이 `~/.claude/plugins/cache` · `~/.codex/plugins` 아래에서 대본을 찾는다. 참조 파일 `search-references/…` = 이 플러그인 폴더의 `commands/search-references/`(이 파일 기준 `../../../commands/search-references/`).

### Tier 2 — Obsidian CLI 단계 대본 한 줄 (항상 1회 · 같은 볼트인지는 Tier 1 이 찍은 값대로)
**도는 때**: `VAULT_MODE=` 를 찍은 «바로 다음» Bash 호출 = 아래 블록이다. Tier 1 이 `ok` 여도, QUICK 이어도, 그래프가 꺼졌거나(`disabled`)·실패해 `VAULT_MODE` 가 비었어도 같은 블록을 1회 친다(비면 빈 값 그대로 넘긴다). `VAULT_MODE=other` 여도 친다 — `VAULT_PATH` 폴더가 있으면 이 볼트를 로컬로 단계를 다 돈다(서버가 준 `TIER1_TOP` 이름은 1단 확장에 안 쓴다 — `EXT_DROP=…` 1줄). 대본은 `same` 을 받았을 때만 `TIER1_PATHS`(Tier 1 결과 경로 상위 3건)를 볼트에서 보고, 하나도 없으면 `other` 로 내린다 — 경로가 있다는 까닭으로 `other` 를 `same` 으로 올리지 않는다(2.0.6). `VAULT_PATH` 가 비었거나 폴더가 없을 때만 `STRUCT_STATE=skip(other)` + `KM_STAGES` 만 찍는다(로컬 읽기·CLI 0).
**그대로 친다**: 아래 3줄을 «글자 그대로» 한 Bash 호출로 친다 — 줄이기·다시 쓰기·단계를 손으로 나눠 치기 ❌. 볼트 확인 · 구조 문서 3개 + MOC-Map 경로 점수(Phase 0.4) · VAULT-STRUCTURE 폴더 줄 · 추천 태그 · 글자 검색 · 1단 확장(속성·역링크·링크·태그·type)은 전부 대본(`scripts/km_cli_stage.py`) 안에서 돈다. vault 를 `rg`·`grep`·`find`·Grep 도구로 뒤지기 «전에» 친다 — 참조 파일을 먼저 읽을 필요 없다.
**넣을 값**: 셸 변수는 호출 사이에 안 남는다 — 블록 «맨 앞 줄»에 직전 출력에서 관측한 값을 다시 적는다(예: `VAULT_PATH="…"; OBSIDIAN_VAULT="…"; VAULT_MODE="same"; GRAPHRAG_STATE="…"; SHOW_OTHER_VAULT="…"; KEYWORDS_TOP="…"; QUERY="…"; TARGET_STATUS="…"; TIER1_TOP="…"; TIER1_PATHS="…"` — 관측 안 된 값은 빈 값 · `TIER1_TOP`·`TIER1_PATHS`·`SHOW_OTHER_VAULT` = Tier 1 블록이 찍은 줄 그대로 · `TAG_PICK`·`EXT_NOTES` 는 보통 비운다). 아래 3줄 자체는 고치지 않는다.
```bash
KM_STAGE="${CLAUDE_PLUGIN_ROOT}/scripts/km_cli_stage.py"; [ -f "$KM_STAGE" ] || KM_STAGE="./.claude/scripts/km_cli_stage.py"
[ -f "$KM_STAGE" ] || KM_STAGE="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_cli_stage.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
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
[ -f "$KM_DEEP" ] || KM_DEEP="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_deep.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
if [ -f "$KM_DEEP" ]; then python3 -I -B "$KM_DEEP" --question "${QUERY:-}" --vault-path "${VAULT_PATH:-}" --vault-mode "${VAULT_MODE:-}" --local-rank-b64 "${LOCAL_RANK_B64:-}" --api "${API:-}" --mode "${KM_MODE:-}" --config ./km-config.json --config "${VAULT_PATH:-.}/km-config.json"; else echo "KM_DEEP=대본 없음 — 건너뜀"; fi
```
- 대본이 로컬 순위와 그래프 서버 순위를 합쳐(보충 검색이 돌았거나, 모델이 STOP 했거나, 작은 볼트면 아래 규칙 · 그 밖은 같은 가중 1 대 1) `DEEP_RANK_JSON=…`(합친 순위) 한 줄과 `KM_DEEP …` 표지 한 줄을 찍는다. 원문 읽기(모드 예산 그대로)는 `DEEP_RANK_JSON` 앞에서부터 고른다 — 이미 읽은 노트는 건너뛴다. `KM_DEEP` 줄은 영수증에 그대로 옮긴다. 끝 줄(`검색: …`) 형식은 바꾸지 않는다.
- 모드별(자동 선택과 모델 호출 동의는 따로다): ① QUICK(단순 질문) = 서버 검색 한 번 · 로컬 순위는 그대로 두고 기어 2 에서만 나온 노트를 뒤에 덧붙임(`fused=append` · 결합 비율을 실측으로 정하기 전 기본) · `s2=skip(quick)` · 모델 호출 0 ② DEEP·WIDE(복합 질문) = 동의·사본 표지·발췌가 다 맞을 때만 고정 2단계 보충 검색(S2)과 단계별 재순위, 그 뒤 재순위한 서버 순위 앞 5장 + 그 5장에 없는 로컬 상위 2장(서버가 더 뒤에서 찾았어도) + 서버 나머지 + 로컬 나머지(`fused=top5g_top2l` · 2.0.3 · 보충 라운드가 0이어도 모델이 «STOP» 한 줄로 «근거가 충분하거나 새 단서가 없다»고 분명히 답했으면 서버 순위는 km 이 재순위를 따로 요청하지 않은 첫 검색 순서 그대로 두고 같은 규칙으로 합침 · 모델 답이 꼴 틀림·이전 질의 반복이었거나 보충 검색에 새 노트가 0이었으면 2.0.2 와 같은 1 대 1) ③ 동의 없음 = 모드와 상관없이 모델 호출 0 · 1 대 1 결합까지(`s2=skip(consent:…)` · 단 서버 등록 노트 50 이하 작은 볼트는 동의와 상관없이 검색 서버 재순위 1번 뒤 로컬 먼저 — 모델 호출·발췌 0 · 2.0.3) ④ 서버 꺼짐·실패(`API` 빈 값) = 로컬 순위 그대로(`fused=local-only s2=skip(no-api)`).
- `KM_DEEP … fused=local-only` = 서버 주소가 없거나(`skip(no-api)`) 다른 볼트(`skip(other-vault)`)라 로컬 순위 그대로 · `fused=graph-only` = 로컬 순위가 비어 서버 순위를 그대로 씀(2.0.3 · 2.0.2 는 이때 빈 순위를 냄) · `s2=skip(quick)` = QUICK 이라 보충 질의를 하지 않음(로컬 순위 뒤에 서버 순위의 새 노트만 덧붙임 · `fused=append`) · `s2=skip(small-vault)` = 서버가 그 사본 세대에 등록한 노트가 50 이하라(`snapshot_note_count` · 서버가 이 수를 안 주면 작은 볼트로 보지 않음) 보충 질의 없이 첫 후보 재순위 한 번 뒤 로컬 순위 먼저 + 서버에서만 나온 노트 뒤(`fused=lfirst` · 2.0.3) · `s2=skip(consent:…)` = `/km:tofugraph` 4단계 동의 기록이 없거나 바뀌어 보충 질의(모델 호출)를 하지 않음 · `s2=skip(no-snapshot)` = 서버 응답에 사본 표지(`snapshot_id`·`note_id`)가 없어 보충 질의를 하지 않음(지금 서버) · `s2=ran(hops=N)` = 보충 검색 N번(한 라운드에 검색어 기본 1개 · 서로 다른 두 대상을 나란히 찾을 때만 2개 · 그래서 두 라운드면 최대 4) (`s2=ran(hops=0)` 은 보충 검색 0번 — 위 «STOP» 이면 `fused=top5g_top2l`, 아니면 `fused=yes`) · `stopped(…)` = 중간에 멈추고(첫 보충 질의를 보내다 난 오류·한도·예외 = `stopped(generate-error)` · 1 대 1 · 둘째 질의에서 나면 따로 적히지 않고 `ran(hops=N)` 으로만 남음) 그때까지 순위로 합침(앞 라운드 재순위가 성공했으면 `top5g_top2l` · 아니면 1 대 1). `calls=` 는 서버 검색·모델 호출·재순위 요청 수(실측).
- 이 블록은 질문 글을 그래프 서버(설정한 주소)로 보낸다 — 동의가 있고 조건이 다 맞을 때만 노트 본문 앞부분이 보충 질의를 만들기 위해 `/km:tofugraph` 에서 고른 길로 Claude 에 간다(`/km:tofugraph` 고지문 그대로). 대본 안에 기본 서버 주소는 없다.

### Tier 3 — Obsidian MCP (연결된 경우)
연결된 Obsidian MCP의 검색 도구를 사용한다(서버 구현마다 도구명이 다르다 — 예: `simple_search`, `obsidian_simple_search`). MCP 서버 미연결 → Tier 4로. Obsidian MCP 는 색인에서 뺀 폴더를 모른다 — Tier 2 대본이 `EXCLUDE_DIRS=` 줄을 찍은 볼트에서는 이 티어를 건너뛰고 Tier 4(뺀 폴더를 거르는 글자 검색)로 간다.
- Codex CLI 등 Obsidian MCP를 붙이지 않은 환경에서는 이 티어가 보통 비어 있다 — 그대로 Tier 4로 넘어가면 된다(폴백 설계상 정상 경로).

### Tier 4 — 텍스트 검색 (비상 폴백, 항상 가능)
```bash
KM_FTS_PY="${CLAUDE_PLUGIN_ROOT}/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="./.claude/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_fts5_ws.py -path '*km*' 2>/dev/null | sort -V | tail -1)"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY=""  # 색인에서 뺀 폴더 거르개(2.0.3)
km_keep() { if [ -n "$KM_FTS_PY" ]; then python3 -I -B "$KM_FTS_PY" drop-excluded "$@" --vault "${VAULT_PATH}"; else command grep -qis '"excludeDirs"' "${VAULT_PATH}/km-config.json" || cat; fi; }
grep -rln "${QUERY}" "${STRUCT_DIR}" --include="*.md" 2>/dev/null | km_keep  # 3문서 우선
grep -rn "${QUERY}" "${VAULT_PATH}" --include="*.md" -l | km_keep | head -20
```
- 문장형 질의는 통짜로 넣지 말고 **핵심 키워드 1~2개를 추출해** 검색한다(통짜 문장은 0히트).
- 이 티어를 쓴 경우 답변에 **왜 여기까지 내려왔는지**를 명시한다. 문구는 `GRAPHRAG_STATE` 로 가른다:
  - `misrouted` → **"GraphRAG 서버는 응답했으나 검색 경로가 HTTP `${TIER1_CODE}` 를 반환했습니다(엔드포인트 경로 불일치 가능) — 텍스트 검색으로 대체했습니다. 서버 부재가 아니므로 «자료 없음»으로 읽지 마십시오"**
  - `absent` → **"의미 검색 엔진 미설치로 텍스트 검색 결과입니다"**
  - `unreachable` → **"GraphRAG 서버(`${SEARCH_ENDPOINT}`)가 응답하지 않아 텍스트 검색으로 대체했습니다 — 결과가 평소보다 부정확할 수 있습니다"**
  - `blocked` → **"이 세션은 네트워크가 막혀 있어 GraphRAG 서버에 접속할 수 없습니다 — 서버 문제가 아닙니다. 에이전트 실행 시 네트워크를 허용하면(codex: `-c sandbox_workspace_write.network_access=true`) 의미 검색이 살아납니다"**
  - `disabled` → **"검색 수리 스위치(`~/.claude-state/km-search-graphrag-off`)로 GraphRAG 를 일부러 꺼 둔 상태라 텍스트 검색으로 찾았습니다 — 서버 장애가 아닙니다. 되돌리기 = 그 파일 삭제"**
  - `disabled(exclude)` → **"색인에서 뺀 폴더가 어느 것인지 알 수 없어 검색 서버에 묻지 않았습니다 — <블록이 찍은 까닭>"**. 이때는 이 티어의 텍스트 검색도 하지 않는다
  - `disabled(config)` → **"이 볼트의 km-config.json 에서 검색 서버를 꺼 두어(`search.graphrag: false`) 이 볼트만 텍스트 검색으로 찾았습니다 — 서버 장애가 아닙니다. 되돌리기 = 그 키 삭제"**
  - ⚠️ 엔진이 **설치돼 있는데 응답만 없는** 경우에 "미설치"라고 쓰면 사용자는 원인을 영영 못 찾는다. 두 경우는 처방이 다르다(설치 vs 서버 점검).

### 모드별 파라미터
- **QUICK**: top_k=5, 노트 읽기 1-2개
- **DEEP**: top_k=10, 노트 읽기 3-5개
- **WIDE**: top_k=20, 노트 읽기 필요한 만큼 ≤20(4개씩 묶어 읽기 · 6번째부터 노트당 2,500자) — 순위가 아니라 «읽을 후보 수»를 늘리는 것이라 아래 top_k 주의와 다르다

> 💡 **top_k 를 더 올리고 싶을 때** — 후보 수를 늘리면 결과가 좋아질 것 같지만, 실제로는 반대로 가는 경우가 많습니다. 풀이 커지면 원래 상위에 있던 정답이 뒤로 밀립니다. **품질을 올리는 지렛대는 후보 수가 아니라 순위**라서, DEEP 의 심화는 top_k 보다 Phase 2.5(frontmatter·backlinks 그래프 확장) 쪽이 담당합니다.
> 올려야 할 때는 하나뿐입니다 — **"정말 없는지" 확인할 때.** 상위 결과만으로 부재를 단정할 수 없으면 경계 확인용으로 넓히고, 그 결과는 상위 근거와 **분리해서** 표기하세요.

> 💡 **찾은 결과를 쓸 때** — 검색기를 좋게 만들어도 답이 같은 폭으로 좋아지지는 않습니다. 정답 문서가 결과에 들어와 있는데도 안 쓰이는 일이 흔합니다.
> - **답에 근거로 쓸 문서는 실제로 열어 읽으세요.** 제목과 미리보기만 보고 "있다 / 없다 / 원인은 이것"을 단정하지 마세요. 위 `노트 읽기` 개수가 그 최소선입니다. (그냥 둘러보는 중이라면 해당 없습니다.)
> - **상위 몇 건이 같은 주장만 반복하면**, 기존 폴백 단계 안에서 다른 성격의 근거가 나올 때까지 다음 결과를 더 여세요.
> - **근거는 앞쪽에.** 결과를 다음 단계로 넘길 때 결론이 실제로 기대는 문서를 앞에 `문서 — 근거 한 줄 — 왜 관련되는지 한 줄` 로 묶고 보조 자료는 뒤로 보내세요. 같은 근거를 본문·부록·요약에 반복해 넣을 필요는 없습니다.
> - **여러 건을 넘길 때는 관계를 한 줄로.** 세 건 이상을 다른 도구나 에이전트에 넘긴다면 `A=원인 · B=재현 · C=해결` 처럼 문서 사이 관계를 한 줄 적어 주세요. 검색 결과를 통째로 직렬화해 넘기는 것보다 받는 쪽이 훨씬 잘 씁니다.

## Phase 2.5: 그래프 확장 — frontmatter·backlinks (DEEP 필수 · 0건/빈약 시 의무)

검색 엔진은 "어느 노트인가"까지만 안다. vault 의 진짜 구조 신호는 노트 안에 있다 — **frontmatter(태그·별칭·관련)와 wikilink 그래프(backlinks)를 활용**해야 검색이 똑똑해진다.

> ⚠️ **6.4판(2026-12-13): `VAULT_PATH` 가 비었거나 그 폴더가 없을 때만 본 Phase 전체를 생략한다.** Tier 1 `VAULT_MODE=other`(서버가 다른 vault 를 인덱싱 중이거나 이 vault 의 것인지 확인하지 못함)는 «서버 결과를 이 볼트 것으로 쓰지 않는다»일 뿐이라, 이 볼트에서 고른 노트(Tier 2~4 결과)로는 frontmatter·backlinks 를 그대로 잰다. 서버 결과의 `source_note` 경로로는 돌리지 않는다(다른 볼트 경로).

### A. frontmatter 구조 신호 (읽는 모든 노트 공통)
노트를 Read 하면 본문 전에 frontmatter 를 먼저 해석한다:
- `aliases:` → **재질의 사전**: 1차 검색이 0건·빈약하면 별칭(영/한 표기 변형)으로 1회 재검색.
- `tags:` · `type:` → MOC/허브 판정(Phase 0.5 입력) + 답변의 분류 근거.
- `related:` · `parent:` · 본문 `[[링크]]` → 추가 Read 후보(질문과 키워드가 겹치는 것 1~2개).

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

### C. 부재 발화 전 3단 재질의 (특히 Codex 등 도구가 얇은 환경)
**트리거 (상태 기반 — 부재 문장을 쓸 계획이 있든 없든 무관)**: 다음 중 하나면 **답변을 쓰기 전에** 아래 3단을 실행한다.
- ⓐ 검색 전체가 0건.
- ⓑ **질의가 특정 노트·제목·자료를 지목하는 lookup 형인데, 그 제목과 일치하는 파일이 결과에 0건인 상태** — 관련 MOC·유사 노트를 찾았어도, 부재 문장을 생략하고 관련 내용만 답할 생각이어도 트리거된다. **트리거는 문장이 아니라 "exact 0건 상태"다** (부재 문구를 안 쓰는 우회 = 계약 위반).
- ⓒ 그 외 "없다/확인되지 않았다"를 답변에 쓰려는 모든 경우.

어느 쪽이든 3단을 **각각 독립 실행**한 뒤에만 답변을 작성할 수 있다.

① **축약 재질의 (실행)** — 핵심 키워드 1~2개로 줄여 현재 티어를 1회 재실행.
② **별칭·표기 변형 재질의 (실행)** — 읽은 노트 frontmatter `aliases` + 영↔한 표기 변형으로 1회 재실행.
③ **wikilink 언급 탐색 (실행)**:
```bash
KM_FTS_PY="${CLAUDE_PLUGIN_ROOT}/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="./.claude/scripts/km_fts5_ws.py"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY="$(find "$HOME/.claude/plugins/cache" "$HOME/.codex/plugins" -name km_fts5_ws.py -path '*km*' 2>/dev/null | sort -V | tail -1)"; command grep -qs -- --check "$KM_FTS_PY" || KM_FTS_PY=""  # 색인에서 뺀 폴더 거르개(2.0.3)
km_keep() { if [ -n "$KM_FTS_PY" ]; then python3 -I -B "$KM_FTS_PY" drop-excluded "$@" --vault "${VAULT_PATH}"; else command grep -qis '"excludeDirs"' "${VAULT_PATH}/km-config.json" || cat; fi; }
grep -rln --include="*.md" -F "[[${KEYWORD}" "${VAULT_PATH}" | km_keep | head -10
```
(노트 *제목*에는 없어도 다른 노트들이 `[[링크]]`로 언급하는 경우를 잡는다.)
- **③이 히트하면 "없음"이 아니다** — "직접 노트는 없고 `[[링크]]` 언급으로 존재(N개 노트)"를 답하고 언급 노트를 출처로 제시한다.
- **부재 발화 형식 고정 (증빙 동반 의무)**: `…관련 자료 없음 (재질의 3단: ①"<축약어>" 0건 ②"<변형어>" 0건 ③[[언급]] 0건)` — 3단 증빙이 없는 부재 발화는 계약 위반이다.
- **ⓑ lookup 질의 답변 말미 의무 줄 (형식 고정 — 관련 MOC 로 답한 경우에도 생략 ❌)**: `지목 자료: "<대상>" — exact 0건 · 재질의: ①"<축약어>" <n1>건 ②"<변형어>" <n2>건 ③[[언급]] <n3>건`. n3 > 0 이면 언급 노트를 출처 목록에 올린다. 이 줄이 없는 lookup 답변은 미완이다.

## QUICK 모드 — 즉답 (3-5줄)

상위 1-2개 노트의 원문 확보 → frontmatter + 핵심 섹션 추출. 원문 = Tier 1 이면 원문 확보 계약을 따른다(`VAULT_MODE=same`=로컬 Read · `other`=서버 결과는 기본 숨김이라 원문을 받지 않고, `SHOW_OTHER_VAULT=1` 일 때만 `/api/note` 의 `body` · 서버 `source_note` 경로의 로컬 접근 ❌). Tier 2~4 로 검색한 경우 = 로컬 Read(`other` 여도 이 볼트 노트는 로컬 Read · 6.4판).

```
**답변:**
[3~5줄 직접 답변. 노트 내용 기반.]

📌 **상위 MOC** (N)
1. **[[MOC 제목]]** — [범위·역할 한 줄] (`경로`)

📄 **원자 노트** (N)
1. **[노트 제목]** — [핵심 한 줄] (`경로`)
```

## DEEP 모드 — 상세 분석

**읽기 중단 규칙(1.8.1)** — 선택한 노트를 읽는 동안:
  - 조건: ① 선택 노트 중 «미독»이 남았고 (요구 항목 중 근거 없는 항목이 있거나 · 미독 노트의 target_hit ≠ none 이거나 · 미해결 충돌이 있으면)
  - 동작: → 「충분」으로 멈추지 않고 남은 링크 추적 예산(DEEP 추가 Read ≤3 · v1.7.1)에서 계속 읽는다 · DEEP 총 8 을 다 써도 근거 없는 요구 항목과 맞는 미독 후보가 남으면 WIDE 로 승격해 총 ≤20 까지 4개씩 묶어 읽는다(`--wide`·`--notes N` 깃발로도 들어감 · 6번째부터 노트당 본문 2,500자) ② 모든 요구 항목이 근거를 얻었고 남은 미독 노트가 중복·비관련이면 사유를 적고 멈출 수 있다(`notes_pending_skipped: [{path, reason}]`) · 코드/모델의 「충분」 판정과 채점자의 판정은 다른 것이다.
  - 기록: ③ 예산 소진 시 남은 요구 항목·미독 노트를 그대로 기록한다.

**요구 항목 커버리지(1.8.1)** — 질문에 요구 항목(requirements)이 주어졌으면 답 끝에 표를 붙인다: `| id | 근거(노트 경로 · 조각/줄) | 답의 대응 구간(≤120자) | 충족/부분/미충족 · 사유 |` — 요구 id 전부 · 없는 조각·노트 인용 ❌ · **조건절(「…없이」「…만」「requires no …」 등 진위를 바꾸는 전제·예외·한계)은 생략하지 말고 인용에 포함** · 「찾지 못했다」는 항목은 검색 범위(티어·질의·건수)와 결과를 함께 적는다. 표의 「충족」은 자기 신고이며 채점이 아니다.


```
## {질문 요약}

{답변 본문. 구조화된 분석.}

### 📌 상위 MOC (진입점)
1. [[MOC1]] — {범위·역할 1줄} (`경로`)

### 📄 원자 노트 (출처)
1. [[노트1]] — {핵심 정보 1줄} (`경로`)

### 🔗 연결 맥락 (Phase 2.5)
- [[허브노트]] ← backlinks {N}개 · 따라간 링크: [[관련1]], [[관련2]] (그래프 신호 없으면 섹션 생략)

### ✅ 요구 항목 커버리지 (requirements 가 있을 때)
| id | 근거 | 답 구간 | 판정 · 사유 |
```

## 제약

- **읽기 전용**: 노트 생성/수정 금지
- **hallucination 금지**: 반드시 실제 노트 내용 기반. 노트에 없는 내용은 "vault에 관련 자료가 없습니다" 명시 (Tier 1 에서는 `/api/note` 의 `body` 와 `source_note` 경로의 원문이 '실제 노트 내용'이다 — 둘 다 그 vault 노트에서 나온다. 로컬 원문 Read 는 경로가 실재할 때의 보강이지, Read 실패가 답변을 막는 게이트가 아니다)
- **까닭을 지어 잇지 않는다**: 노트가 따로 적은 두 사실은 «~인 이유 · 까닭 · 근거 · ~라서 · ~ 때문에»로 잇지 않고 따로 적는다. 소제목도 같다(«값을 올린 이유» ❌ → «지난달 재료값» ⭕). 노트가 까닭을 적었으면 그대로 옮긴다. 두 노트를 이어 본 생각은 «노트에 직접 적혀 있지는 않음»을 붙인다.
- **출처 필수 (볼트 병기)**: 실제 읽은 노트 경로 표기. **답변 말미에 「📍 볼트: {검색한 볼트 루트(절대 경로 또는 프로젝트 폴더명)}」 1줄 의무** — 출처의 `경로` 는 그 볼트 기준 상대 경로다. 사용자는 이 줄로 자료가 «어떤 볼트의 어디에» 있는지 즉시 안다. 이 줄이 없는 답변 = 미완이다.
- **사용 티어 명시 (형식 고정 · 5판 2026-11-11 · 벤치가 이 줄을 grep 한다)**: 답변 마지막 줄은 정확히 이 형식으로 쓴다 — `검색: <티어명> · <로컬|CLI> <상태>(N건) + 구조 문서(<D>/3 참조 · 허브 <k> · VS <n>줄) + 태그 추천(<TAG_REC_STATE>) + 그래프 확장(backlinks N) + 메모리뱅크(…)`. 메모리뱅크 칸 = Tier 0 이 찍은 `MB_TAIL=` 의 글 그대로(그 줄이 없으면 Tier 0 «마커»대로) · 나머지 값 = Tier 2 대본이 찍은 `끝 줄(그대로 베껴 쓰기): 검색: …` 줄 그대로(고치는 자리 = Tier 2 «끝 줄» 줄): 글자 검색 칸 이름 = 기본(대본이 볼트 파일을 직접 읽음) `로컬` · Obsidian CLI 를 실제로 불렀을 때(`KM_OBSIDIAN_CLI=on`)만 `CLI`(2.0) · 상태·N = `CLI_STATE`·`cli_hits`(표지 이름은 그대로) · k = `ROUTE_HUB_COUNT`(Phase 0.4-D 하강을 했으면 최종 허브 수) · backlinks N = Phase 2.5-B 의 `BACKLINKS_N`(실측 정수 · 0 이면 0, 생략·"1-hop" 같은 서술 대체 ❌ · top 2 를 돌렸으면 합). 예: `검색: GraphRAG 서버 · 로컬 ok(12건) + 구조 문서(3/3 참조 · 허브 2 · VS 3줄) + 태그 추천(used(2)) + 그래프 확장(backlinks 7) + 메모리뱅크(ok·2건)` · `검색: Obsidian CLI · CLI empty(0건) + 구조 문서(3/3 참조 · 허브 1 · VS 0줄) + 태그 추천(absent) + 메모리뱅크(absent·0건)`(QUICK — 2.5-B 안 돎). Tier 1 이 `ok` 가 아닌데 « · 로컬 …»(또는 « · CLI …») 칸 없이 «텍스트 검색»만 적으면 형식 위반이다. **DEEP 이고 `VAULT_MODE` 가 `other` 가 아니면 `+ 그래프 확장(backlinks N)` 생략 ❌** — `other` 여도 `VAULT_PATH` 가 있으면 같은 규칙이다. 생략은 QUICK(2.5-B 를 안 돌린 경우)와 `VAULT_PATH` 가 없을 때만. `other` · 검색 서버 꺼짐(설정) · 메모리뱅크 꺼짐(설정) 때의 티어명도 대본 끝 줄 그대로(`VAULT_PATH` 가 없어 대본이 못 돈 `other` 의 꼴 = Tier 1 성공 계약 «other 답변 말미» 줄).
- **질문/스킬/에이전트 스폰 금지**: 직접 검색만 수행 — 예외 1 = 0-β 분해(`--decomp=sub` 시 헤드리스 haiku 1회, 도구 0·질문 0), 그 외 스폰 ❌
- 상태 메시지 없이 바로 결과 출력 · Read 실패 시 다음 노트로
- QUICK: 5줄 이내(`🧠 메모리뱅크` 절과 처음 한 번 나오는 안내는 세지 않음) + 출처 1-2개 / DEEP: 제한 없음 + 출처 3-5개 / WIDE: 제한 없음 + 출처 = 실제로 근거로 쓴 노트 전부(≤20)

## 영수증 — 실행 기록 (v1.8.0 · 착수 게이트 입력)

답변을 출력하기 «직전» 1회 실행한다. 이 영수증이 없으면 착수 게이트(`.claude/hooks/km-onboarding-gate.py`, PreToolUse)가 이 세션의 `100-project/`·`deck-state/` 첫 쓰기와 02-progress 「착수」 기록을 막는다 — 안 쓰면 못 시작한다.

```bash
# 플러그인 사본 먼저(Claude Code 가 그 변수를 채운 경우) · 없으면 볼트·지금 폴더의 git 뿌리
RCPT=""
if [ -f "${CLAUDE_PLUGIN_ROOT}/scripts/km-search-receipt.py" ]; then
  RCPT="${CLAUDE_PLUGIN_ROOT}/scripts/km-search-receipt.py"
else
  # 볼트(없으면 지금 폴더)의 git 뿌리에 둔 helper — 개인 경로를 박지 않는다(vault-lookup 의 VL_GIT 와 같은 방식)
  for RCPT_GIT in "$(git -C "${VAULT_PATH:-.}" rev-parse --show-toplevel 2>/dev/null)" "$(git rev-parse --show-toplevel 2>/dev/null)"; do
    if [ -n "$RCPT_GIT" ] && [ -f "$RCPT_GIT/.claude/scripts/km-search-receipt.py" ]; then RCPT="$RCPT_GIT/.claude/scripts/km-search-receipt.py"; break; fi
  done
fi
GRAPH_ARGS=()
if [ "${KM_MODE:-}" = DEEP ]; then
  # DEEP 이면 모드·vault 판정을 늘 넘기고 그래프 칸은 그 묶음에 붙인다(helper 가 교차 검증 · 미관측 vault = unknown ·
  # 그래프 칸이 없으면 helper 가 «미완» 으로 적는다)
  GRAPH_ARGS+=(--km-mode DEEP --vault-mode "${VAULT_MODE:-unknown}")
  [ -n "${GRAPH_EXPANSION:-}" ] && GRAPH_ARGS+=(--graph-expansion "$GRAPH_EXPANSION")
  [ -n "${BACKLINKS_N:-}" ] && GRAPH_ARGS+=(--backlinks "$BACKLINKS_N")
fi
# Tier 2 대본 마지막 줄 KM_STAGES(…) 를 다시 넣는다 — 받는 helper 만(모르는 인자 = argparse 오류로 영수증 자체가 깨짐)
STAGES_ARGS=()
if [ -f "$RCPT" ] && [ -n "${KM_STAGES:-}" ]; then
  if python3 "$RCPT" --help 2>/dev/null | grep -q -- '--stages'; then STAGES_ARGS=("--stages=$KM_STAGES"); else echo "KM_RECEIPT_STAGES_FIELD=unsupported"; fi
fi
if [ -f "$RCPT" ]; then
  # 그래프 칸(1.8.5): 받는 helper 가 네 인자를 다 알 때만 넘긴다(모르는 인자 = argparse 오류로 영수증 자체가 깨짐).
  if [ ${#GRAPH_ARGS[@]} -gt 0 ]; then
    RCPT_HELP="$(python3 "$RCPT" --help 2>/dev/null)"
    if ! { printf '%s\n' "$RCPT_HELP" | grep -q -- '--graph-expansion' && printf '%s\n' "$RCPT_HELP" | grep -q -- '--backlinks' && printf '%s\n' "$RCPT_HELP" | grep -q -- '--km-mode' && printf '%s\n' "$RCPT_HELP" | grep -q -- '--vault-mode'; }; then
      GRAPH_ARGS=()
      echo "KM_RECEIPT_GRAPH_FIELDS=unsupported"
    fi
  fi
  python3 "$RCPT" --session-id "${CLAUDE_CODE_SESSION_ID:-${CODEX_COMPANION_SESSION_ID:-unknown}}" \
    --query "${QUERY}" --tiers-tried "mb:${MB_STATE:-skip},t1:${GRAPHRAG_STATE:-skip},t2:${CLI_STATE:-skip}" \
    --top-hit "<상위 1건 source_note 경로 또는 no-hit>" --n-hits <Tier 1~4 히트 수 정수> "${GRAPH_ARGS[@]}" "${STAGES_ARGS[@]}"
fi
```
- 그래프 칸(1.8.5): `KM_MODE`(이번 판정 QUICK|DEEP) 가 DEEP 이면 Phase 2.5-B 가 찍은 `GRAPH_EXPANSION`(`done` · 못 돌렸으면 `skipped:<사유>` · 오류면 `failed:<사유>` — 이때 `BACKLINKS_N` 은 빈 값이라 `--backlinks` 를 넘기지 않는다)·`BACKLINKS_N` 을 재할당해 `--km-mode DEEP`·`--vault-mode <VAULT_MODE, 미관측 = unknown>`·`--graph-expansion`·`--backlinks` 로 한 묶음으로 넘긴다(그래프 칸이 비어도 DEEP 이면 앞의 두 인자는 넘김 → helper 가 «미완» 기록). helper `--help` 에 네 인자가 다 있지 않으면 넘기지 않고 `KM_RECEIPT_GRAPH_FIELDS=unsupported` 1줄만 찍는다(영수증 기록은 그대로).
- **답변에 옮기지 않는 줄(수강생 화면 기준)**: `영수증 생략: helper 파일 없음` · `KM_RECEIPT_*=unsupported` · `RECEIPT_FALLBACK=…` · `VL_UNAVAILABLE=1 …` · `VL_HITS=skip|timeout` 은 Bash 출력에 남는 실행 기록일 뿐 — 답변(«한계» 칸 포함)에 옮겨 적지 않는다. 도우미 대본(영수증·부재 확인)이 없는 환경은 정상이다. 답변의 한계에는 수강생이 뜻을 아는 것만 평문으로 남긴다(예: «검색 서버 꺼짐(설정)» · «원문 미확보 — 서버 메타데이터 기반»). 부재 단정을 하려는 답에서 부재 확인을 못 했으면 평문 한 줄 «이 볼트 전체를 다시 확인하지는 못했습니다» 만 적는다.
- 영수증 = `~/.claude-state/km-search-receipts.jsonl` 1행(ts·session_id·bot·query·tiers_tried·top_hit·n_hits). no-hit 도 영수증이다(검색을 «했다»는 기록이지 «찾았다»는 기록이 아니다).
- 스킬을 거치지 않고 curl 만 던진 검색은 영수증이 없다 — 그건 게이트가 의도한 대로 막는다.

### 결과 없음
```
vault에서 "{query}" 관련 자료를 찾지 못했습니다.
(재질의 3단: ①"<축약어>" 0건 ②"<변형어>" 0건 ③[[언급]] 0건 — Phase 2.5-C 증빙 형식)
knowledge-manager로 자료를 수집해보세요.
찾던 노트가 결과에 없으면 /km:reform find 로 까닭을 볼 수 있어요
```
- 마지막 줄(`/km:reform find`)은 이 «결과 없음» 글과, 사용자가 «있는 노트인데 안 나온다»고 할 때만 쓴다. 찾던 것이 나온 답에는 붙이지 않는다.
