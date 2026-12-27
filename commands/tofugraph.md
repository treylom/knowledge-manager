---
description: GraphRAG 구축·검색·상태·수리 — knowledge-manager 그래프 위에 얹는 검색 엔진 운영 · 이럴 때(한) — km graph / GraphRAG 상태 / 지식 그래프 다시 지어 / 그래프 서버 죽었어 · when (en) — km graph / graphrag status / build graphrag / start graph server
allowed-tools: Bash, Read, AskUserQuestion
---

# /km:tofugraph — GraphRAG 구축·운영·수리 (KM 2.0.0)

knowledge-manager로 그린 그래프(frontmatter + 위키링크) 위에 GraphRAG 검색을 얹고, 그 서버를 관리·수리합니다. 상세 명세: [skills/km-graphrag-ops.md](../skills/km-graphrag-ops.md).

## 사용

플러그인으로 깐 분이 치는 이름입니다. 프로젝트에만 깔았으면 `km:` 을 뺍니다(`/tofugraph`).

```
/km:tofugraph              → 첫 실행이면 5단계 마법사 · 이미 구축했으면 doctor (진단 + 처방)
/km:tofugraph doctor       → 진단 + 처방만
/km:tofugraph build        → 인덱스 구축 (엔진 미설치면 설치 안내) · 끝나면 어느 볼트의 색인인지 색인 안에 적는다. 다른 볼트의 색인이거나 섞였을 수 있으면 앞 색인을 `.before` 로 옮기고 이 볼트의 것을 짓는다(전에 옮겨 둔 이 볼트의 색인이 있으면 거기에 이어서) — `build:` 로 시작하는 줄이 나오면 그대로 전한다(앞 색인을 대신 지우지 않는다). 노트가 3,000장을 넘으면 백그라운드로 돌리고 첫 출력을 바로 본다: «검색 엔진은 1.6.0 입니다 … 먼저 엔진을 올리면»이 나오면 엔진을 먼저 올릴지 사용자에게 묻는다
/km:tofugraph record       → 짓지 않고 그 기록만 적기(2.0.4까지 만든 색인 · 몇 초) — 색인의 노트가 모두 이 볼트에 있고 글이 같은 노트가 반을 넘을 때만 적고, 아니면 까닭과 함께 build 를 하라고 나온다
/km:tofugraph serve        → 검색 서버 (다시) 켜기 · 기록이 없는 색인이면 켜기 전에 record 를 한 번 한다 · 마지막 `serve: port=<포트> api=<주소>` 줄의 주소로 확인한다(8400 이라고 가정하지 않음 · 그 번호를 다른 프로그램이 쓰고 있으면 다음 빈 번호로 켜고, `/km:search` 가 볼 주소를 km-config.json 에 스스로 적는다 — 되묻지 않는다. 다른 프로그램을 끄지 않는다. 사용자가 정해 둔 주소는 그대로 두고 한 줄로 알린다)
/km:tofugraph search <질문> → 검색 1회 (동작 확인)
/km:tofugraph status       → 상태 + 최근 24h 성능 요약
/km:tofugraph heal         → 1회성 수리 (이중 확인 후에만 재시작 · 그 서비스가 다른 번호에서 돌고 있으면 다시 켜지 않고 까닭을 말한다)
/km:tofugraph auto         → 자동 관리 켜기 (1시간마다 감시·자가치유 데몬, 해제: uninstall-daemon · `.team-os` 배치에서만 됨 — 설치 대본으로 깐 경우에는 아직 쓸 수 없으니 권하지 않는다. 서버가 꺼졌으면 serve)
/km:tofugraph guard-set    → 의미 라벨 가드 기준선 재설정 (노트 삭제 등 의도적 감소 후에만)
```

## 알아 둘 것 (사용자에게 그대로 설명할 수 있어야 함)

- **그래프 색인 구축은 모델을 부르지 않습니다.** 노트의 위키링크·태그·머리말로 관계를 만들고 색인을 짓습니다. 구축 때문에 나가는 모델 요금은 0입니다.
- **모델을 쓰는 곳은 심층 검색 하나입니다.** 여러 단계로 찾을 때 보충 질의를 만드는 데 Claude(Haiku)를 부르고, 이때 1차 검색에서 찾은 노트의 발췌 조각과 질문이 전송됩니다. 심층 검색 한 번에 Claude 호출은 최대 2번이고(첫 보충 검색 결과를 보고 한 번 더 물을 수 있음 · 한 번에 보충 검색어는 기본 1개, 서로 다른 두 대상을 나란히 찾을 때만 2개), 호출이 실패하면 다시 부르지 않고 그때까지 찾은 결과로 답합니다. 발췌 조각은 노트 본문 앞부분(노트 하나에 최대 1,199자)이고 첫 번째에 노트 최대 5개, 두 번째에 최대 10개입니다. 단계별 재순위는 Claude 가 아니라 그래프 검색 서버가 하며 이 횟수에 들어가지 않습니다. 그 서버로는 질문 · 보충 질의 · 노트 번호 · 사본 표지(`snapshot_id`)가 가고(검색 요청 최대 5번 · 재순위 요청 최대 8번) 노트 경로와 본문은 가지 않습니다. 그 길은 둘 중에서 사용자가 고릅니다.
  - `subscription-cli` — 이 컴퓨터에 로그인된 Claude Code 를 그대로 씁니다. API 열쇠를 쓰지 않습니다. 구독 한도를 Claude 채팅과 함께 씁니다.
  - `api-sdk` — Anthropic API 열쇠로 부르는 유료 길입니다. 열쇠는 환경 변수에서 SDK 가 직접 읽고, 설정 파일에는 적지 않습니다.
- **검색 서버가 꺼져 있어도 `/km:search` 는 동작합니다.** 로컬 색인(SQLite)과 구조 문서로 찾습니다.
- **뜻 검색·재순위 모델은 사용자가 고릅니다.** `km-config.json` 의 `graphrag.embedModel` · `graphrag.rerankerModel` 에 적으면 `tofugraph.sh build`·`serve` 가 그 모델로 짓고 띄웁니다(환경 변수 `GRAPHRAG_EMBED_MODEL` · `GRAPHRAG_RERANKER_MODEL` 이 있으면 그것이 먼저). 비워 두면 엔진 기본값(`paraphrase-multilingual-MiniLM-L12-v2` · `BAAI/bge-reranker-base`)입니다. 벤치에서 고른 짝은 `BAAI/bge-m3` · `nlpai-lab/KURE-Reranker-nano` 이고, 심층 검색의 단계별 재순위(S2)는 재순위 모델이 `KURE-Reranker-nano` 일 때만 돕니다. 임베딩 모델을 바꾸면 `build` 를 다시 해야 합니다(색인의 벡터가 그 모델로 지어지므로). 모델 파일은 처음 한 번 내려받습니다.

## 첫 실행 마법사 — 5단계 (에이전트용)

인자가 없고, 아래 1단계 진단에서 «심층 검색 보충 질의의 길을 아직 고르지 않았습니다»가 나오면 첫 실행으로 보고 마법사를 진행한다. 이미 골랐으면 `doctor` 로 간다. 단계마다 한 번에 하나만 묻고, 사용자가 «그만»이라고 하면 거기서 멈춘다(그때까지 한 일은 그대로 남는다).

볼트 경로는 `km-config.json` 의 `storage.obsidian.vaultPath` 에서 읽는다. 없으면 `/km:setup` 을 먼저 안내한다.

사용자에게 하는 말은 한국어로 한다(사용자가 다른 언어로 말하면 그 언어로). 대본이 찍은 한글 줄을 다른 언어로 옮겨 읽어 주지 않는다 — 4단계 고지문은 찍힌 글 그대로 보여 준다.

### 1단계 — 환경·볼트 진단

```bash
# 경로 = 아래 첫 줄 그대로(Claude Code 가 ${CLAUDE_PLUGIN_ROOT} 를 이 플러그인 절대 경로로 바꿔 넣는다 · `:-` 꼴은 안 바뀜)
KM_WIZ="${CLAUDE_PLUGIN_ROOT}/scripts/km_tofugraph_wizard.py"
[ -f "$KM_WIZ" ] || KM_WIZ=".claude/scripts/km_tofugraph_wizard.py"   # install-to-project.sh 로 설치한 프로젝트
[ -f "$KM_WIZ" ] || KM_WIZ="$(find "$HOME/.claude/plugins/cache" -path '*/km/*/scripts/km_tofugraph_wizard.py' 2>/dev/null | sed -E 's#^.*/km/([^/]+)/scripts/#\1 &#' | sort -V | tail -1 | sed 's/^[^ ]* //')"
python3 -I -B "$KM_WIZ" diagnose --vault "<볼트 경로>" --config ./km-config.json
```

- `[FAIL]` 이 있으면 `→` 줄의 처방을 그대로 전하고 멈춘다. 고쳐진 뒤 다시 실행하도록 안내한다.
- `[WARN]` · `[INFO]` 는 한 줄씩 쉬운 말로 전하고 계속한다.
- 디스크 여유 경고는 보고만 한다. 이 도구는 파일을 지우거나 정리하지 않는다.

### 2단계 — 연습 볼트로 첫 체험

진단이 «연습 볼트 있음»을 알렸으면, 내 볼트를 건드리기 전에 연습 볼트(`inflearn-wiki`)에서 먼저 한 바퀴 돌아볼지 묻는다. 새 샘플을 만들지 않는다.

- 한다고 하면: 이 뒤 3~5단계를 연습 볼트 경로로 먼저 한 번 돌고, 끝난 뒤 «이제 내 볼트로 할까요?»를 묻는다.
- 연습 볼트가 없거나 건너뛴다고 하면: 내 볼트로 바로 간다.

### 3단계 — 보충 질의의 길 고르기

위 «알아 둘 것»의 두 길을 설명하고 하나를 고르게 한다. 진단에서 Claude Code 를 찾지 못했으면 `api-sdk` 만 고를 수 있다고 알린다. «심층 검색을 안 쓰겠다»고 하면 이 단계와 4단계를 건너뛴다(기본 검색과 그래프 구축은 그대로 된다).

```bash
# 경로 = 아래 첫 줄 그대로(Claude Code 가 ${CLAUDE_PLUGIN_ROOT} 를 이 플러그인 절대 경로로 바꿔 넣는다 · `:-` 꼴은 안 바뀜)
KM_WIZ="${CLAUDE_PLUGIN_ROOT}/scripts/km_tofugraph_wizard.py"
[ -f "$KM_WIZ" ] || KM_WIZ=".claude/scripts/km_tofugraph_wizard.py"   # install-to-project.sh 로 설치한 프로젝트
[ -f "$KM_WIZ" ] || KM_WIZ="$(find "$HOME/.claude/plugins/cache" -path '*/km/*/scripts/km_tofugraph_wizard.py' 2>/dev/null | sed -E 's#^.*/km/([^/]+)/scripts/#\1 &#' | sort -V | tail -1 | sed 's/^[^ ]* //')"
python3 -I -B "$KM_WIZ" backend --config ./km-config.json --set <subscription-cli|api-sdk>
```

- 이 단계나 4단계에서 `CONFIG_NOTE=` 줄이 찍히면 그 글을 사용자에게 한 줄로 전한다.
- 설정 파일에는 길 이름만 적힌다. **열쇠·토큰을 사용자에게 묻지 않고, 대화에 붙여 넣게 하지 않고, 어떤 파일에도 적지 않는다.**
- `api-sdk` 를 골랐는데 열쇠가 없으면: 환경 변수 `ANTHROPIC_API_KEY` 를 사용자가 직접 설정하도록 안내만 한다.
- 구독 길이 실패했을 때 유료 길로 대신 부르지 않는다. 실패는 실패로 알린다.
- 구독 길로 `claude` 를 부를 때 `--bare` 는 쓰지 않는다(구독 로그인 대신 API 열쇠를 보게 되어 요금 길이 바뀔 수 있다). 전송부(`scripts/km_llm_transport.py`)가 이 인자를 거절한다.

### 4단계 — 시작 전 고지와 동의 1회

```bash
# 경로 = 아래 첫 줄 그대로(Claude Code 가 ${CLAUDE_PLUGIN_ROOT} 를 이 플러그인 절대 경로로 바꿔 넣는다 · `:-` 꼴은 안 바뀜)
KM_WIZ="${CLAUDE_PLUGIN_ROOT}/scripts/km_tofugraph_wizard.py"
[ -f "$KM_WIZ" ] || KM_WIZ=".claude/scripts/km_tofugraph_wizard.py"   # install-to-project.sh 로 설치한 프로젝트
[ -f "$KM_WIZ" ] || KM_WIZ="$(find "$HOME/.claude/plugins/cache" -path '*/km/*/scripts/km_tofugraph_wizard.py' 2>/dev/null | sed -E 's#^.*/km/([^/]+)/scripts/#\1 &#' | sort -V | tail -1 | sed 's/^[^ ]* //')"
python3 -I -B "$KM_WIZ" notice --mode <고른 길>
```

출력된 줄을 빠짐없이 사용자에게 보여 주고 «이대로 진행할까요?»를 한 번 묻는다. 끝줄의 `고지문 지문: <값>`은 답을 적을 때 쓴다(사용자에게 읽어 줄 글은 아니다).

```bash
# 경로 = 아래 첫 줄 그대로(Claude Code 가 ${CLAUDE_PLUGIN_ROOT} 를 이 플러그인 절대 경로로 바꿔 넣는다 · `:-` 꼴은 안 바뀜)
KM_WIZ="${CLAUDE_PLUGIN_ROOT}/scripts/km_tofugraph_wizard.py"
[ -f "$KM_WIZ" ] || KM_WIZ=".claude/scripts/km_tofugraph_wizard.py"   # install-to-project.sh 로 설치한 프로젝트
[ -f "$KM_WIZ" ] || KM_WIZ="$(find "$HOME/.claude/plugins/cache" -path '*/km/*/scripts/km_tofugraph_wizard.py' 2>/dev/null | sed -E 's#^.*/km/([^/]+)/scripts/#\1 &#' | sort -V | tail -1 | sed 's/^[^ ]* //')"
# «예»라고 답했을 때만 — 방금 보여 준 고지문의 지문을 그대로 넘긴다
python3 -I -B "$KM_WIZ" consent --config ./km-config.json --agree <고지문 지문>
# «아니오»라고 답했을 때
python3 -I -B "$KM_WIZ" consent --config ./km-config.json --decline
```

- **길을 골랐다는 것은 동의가 아니다.** 심층 검색의 모델 호출은 이 동의 기록이 «예»일 때만 켜진다. 기록이 없거나 «아니오»면 모델을 부르지 않고 기본 검색과 그래프 검색 결과만으로 답한다. 서버에 등록된 노트가 50개 이하인 작은 볼트에서는 «아니오»여도 깊은 검색 · 넓은 검색 때 사용자의 그래프 검색 서버로 재순위 요청이 1번 간다(질문 · 노트 번호 · 사본 표지만 · 모델 호출 0).
- 사용자가 답하기 전에 `--agree` 를 먼저 적지 않는다. 사용자를 대신해 동의하지 않는다.
- 동의는 그때 읽은 고지문과 그때 고른 길에만 통한다. 판이 올라 고지문이 바뀌었거나 3단계에서 길을 바꿨으면 동의가 꺼지니, 고지문을 다시 보여 주고 다시 묻는다. 지금 상태는 `consent --config ./km-config.json` 으로 본다.
- 동의하지 않으면 3단계에서 적은 길은 그대로 두되 심층 검색을 쓰지 않는다고 알리고 5단계(구축)는 계속할지 따로 묻는다.

### 5단계 — 구축 · 상태 · 검색 연결

```bash
# 경로 = 아래 첫 줄 그대로(Claude Code 가 ${CLAUDE_PLUGIN_ROOT} 를 이 플러그인 절대 경로로 바꿔 넣는다 · `:-` 꼴은 안 바뀜)
KM_TG="${CLAUDE_PLUGIN_ROOT}/scripts/graphrag-ops/tofugraph.sh"
[ -f "$KM_TG" ] || KM_TG="./scripts/graphrag-ops/tofugraph.sh"
[ -f "$KM_TG" ] || KM_TG="$(find "$HOME/.claude/plugins/cache" -path '*/km/*/scripts/graphrag-ops/tofugraph.sh' 2>/dev/null | sed -E 's#^.*/km/([^/]+)/scripts/#\1 &#' | sort -V | tail -1 | sed 's/^[^ ]* //')"
bash "$KM_TG" build
bash "$KM_TG" status
```

- `build` 가 엔진 미설치를 보고하면 설치 명령을 사용자에게 보여 주고 **실행 여부를 물어본다**(외부 레포 clone 은 사용자 결정).
- 플러그인 없이 프로젝트에만 설치(`scripts/install-to-project.sh`)한 경우에는 구축 도구(`scripts/graphrag-ops/`)가 실리지 않아 위 두 줄이 «파일 없음»으로 끝난다. 그때는 구축이 플러그인 설치(`/plugin install`)에서만 된다고 알리고, `/km:search` 는 로컬 색인으로 그대로 쓸 수 있다고 한 줄 덧붙인다.
- 구축이 끝나면 상태를 두세 줄로 요약하고, `/km:search <질문>` 을 한 번 해 보도록 권한다.
- 구축을 건너뛰었거나 서버가 꺼져 있어도 `/km:search` 는 로컬 색인과 구조 문서로 동작한다는 것을 한 줄로 알린다.

## 실행 절차 — 동사를 줬을 때 (에이전트용)

1. 인자를 파싱한다. 없으면 위 마법사 판정(첫 실행이면 마법사 · 아니면 `doctor`).
2. `auto`는 `install-daemon`으로, 나머지는 동사 그대로 매핑:
   ```bash
   # 경로 = 아래 첫 줄 그대로(Claude Code 가 ${CLAUDE_PLUGIN_ROOT} 를 이 플러그인 절대 경로로 바꿔 넣는다 · `:-` 꼴은 안 바뀜)
   KM_TG="${CLAUDE_PLUGIN_ROOT}/scripts/graphrag-ops/tofugraph.sh"
   [ -f "$KM_TG" ] || KM_TG="./scripts/graphrag-ops/tofugraph.sh"
   [ -f "$KM_TG" ] || KM_TG="$(find "$HOME/.claude/plugins/cache" -path '*/km/*/scripts/graphrag-ops/tofugraph.sh' 2>/dev/null | sed -E 's#^.*/km/([^/]+)/scripts/#\1 &#' | sort -V | tail -1 | sed 's/^[^ ]* //')"
   bash "$KM_TG" <verb> [args]
   ```
3. 출력을 **사용자 눈높이로 요약**한다 — doctor의 [FAIL]/[WARN] 항목은 처방(fix: 줄)을 그대로 전달하고, 전부 [OK]면 "검색 시스템 정상" 한 줄이면 충분. 리눅스 · WSL 의 `auto` 와 `uninstall-daemon` 이 보여 주는 crontab 줄(«넣을 줄» · «지울 줄» · «비슷한 줄»)은 글자 그대로 전하고, 사용자가 `crontab -e` 로 직접 고치게 한다(대신 고치지 않는다).
4. `build`가 엔진 미설치를 보고하면 설치 명령을 사용자에게 보여주고 **실행 여부를 물어본다** (외부 레포 clone은 사용자 결정).
5. ⚠️ 경계: 디스크 부족·OS 업데이트류 [WARN]은 이 도구가 고치지 않는다 — 사용자에게 보고만 한다(자동 삭제·정리 금지).
