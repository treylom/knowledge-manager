# Knowledge Manager

> 📖 **[English documentation is available at the bottom of this page.](#-english-documentation)**

읽은 글·영상·PDF를 **Obsidian 노트로 정리해 주고, 나중에 그 노트를 찾아 주는** Claude Code 플러그인이에요. 링크 하나를 건네면 요약·태그·관련 노트 연결까지 마친 노트가 vault(볼트 — Obsidian 이 노트를 모아 두는 폴더)에 저장되고, 궁금할 땐 `/km:search` 한 줄로 되찾습니다.

## 설치

Claude Code 안에서 아래 세 줄을 순서대로 치면 끝이에요.

```
/plugin marketplace add treylom/knowledge-manager
/plugin install km@knowledge-manager
/km:setup
```

세 번째 줄 `/km:setup` 이 vault 경로·도구 설치·「당신은 어떤 사람인가」 인터뷰를 차례로 물어봐요. **vault 경로를 모르면**: Obsidian 앱 → 좌측 하단 ⚙️(설정) → 「파일 및 링크」 → 상단 「Vault 경로」를 복사하세요. Windows 는 역슬래시(`\`) 대신 슬래시(`/`)로 적습니다(`C:/Users/...`).

> 플러그인 없이 저장소를 클론해 쓰는 방법(`bash scripts/install-to-project.sh /your/project`)도 있어요. 그 경우 명령 이름에서 `km:` 접두어를 빼고 칩니다(예: `/knowledge-manager`).

## 명령어 한눈에 보기

| 명령 | 이걸 치면 이렇게 돼요 | 예시 |
|---|---|---|
| `/km:search` | vault 에서 질문에 맞는 노트를 찾아 답과 출처를 보여줘요 | `/km:search MCP란?` |
| `/km:knowledge-manager` | 링크·PDF·영상을 노트로 만들어 vault 에 저장해요 | `/km:knowledge-manager https://example.com/article` |
| `/km:setup` (= `/km:knowledge-manager-setup`) | 처음 한 번, vault 경로·도구·프로필을 설정해요 | `/km:setup` |
| `/km:interview` | 「내 vault 를 어떻게 짜야 하나」 상담 → 설계 문서 1장 | `/km:interview` |
| `/km:reform` | 폴더 이동·프론트매터·링크를 한꺼번에 손봐요(계획서 먼저) | `/km:reform plan` |
| `/km:bulk` | 폴더째 들어 있는 원본 자료(md·txt·pdf)를 한 번에 노트로 넣어요(계획 표 먼저) | `/km:bulk ~/자료 --plan` |
| `/km:tofugraph` | 검색 엔진(GraphRAG)을 설치·점검·수리해요 | `/km:tofugraph` |
| `/km:km-update` | 플러그인을 최신으로 받고 vault 설정을 다시 입혀요 | `/km:km-update` |
| `/km:tiro` | 티로 회의 기록(요약·전사)을 vault 로 가져와요 — 지금 한 번 · 기간·노트 선택 · 시간마다 자동(AI 토큰 소모 없음, 가이드 `docs/tiro-import.md`) | `/km:tiro setup` |
| `/km:knowledge-manager-at` | 위 정리 작업을 에이전트 9명이 나눠서 해요(tmux 필요) | `/km:knowledge-manager-at https://youtube.com/watch?v=XXX` |

## `/km:search` — vault 검색

**언제 쓰나**: 「그거 어디 적어 뒀더라」 싶을 때. 노트 이름을 몰라도 질문으로 찾아요.

**치는 법**
```
/km:search MCP란?
/km:search --deep 프롬프트 엔지니어링 기법 비교
/km:search --quick 옵시디언 단축키
```
플래그가 없으면 질문 모양을 보고 자동으로 고릅니다 — 키워드 1~3개·「~란?」 = QUICK(즉답 3~5줄), 문장형·「비교/방법/차이」 = DEEP(상세 분석 + 연결 맥락). `--no-moc` 을 붙이면 MOC(Map of Content — 목차 노트)를 빼고 낱개 노트만 봅니다. 검색 엔진은 뒤에서 자동으로 골라요: GraphRAG 서버(있으면) → Obsidian CLI → Obsidian MCP → 텍스트 검색 순으로, 앞 단계가 없으면 다음으로 넘어갑니다.

**결과는 어디에**: 채팅 답변에만 나와요. 이 명령은 **읽기 전용**이라 노트를 만들거나 고치지 않습니다. 답변 마지막 줄 `검색: <티어명> …` 이 어느 엔진으로 찾았는지 알려줘요.

**로컬 본문 색인(선택 · 추가 설치 없음)**: 노트 본문과 소제목 절 단위로도 후보를 찾고 싶으면, Python 기본 `sqlite3` FTS5 로 자기 볼트만의 로컬 본문 색인 DB를 만들 수 있어요. 기본 위치가 볼트 바깥 로컬 캐시라서 git 에 올라가지 않습니다(`--db` 로 바꿀 때는 볼트·저장소 바깥을 고르세요). 플러그인으로 설치했다면 터미널에서 아래 세 줄을 칩니다(아래 명령은 Bash용입니다. Windows 네이티브 PowerShell에서는 아직 검증하지 않았습니다):
```bash
KM_FTS="$(find "$HOME/.claude/plugins/cache" -name km_fts5_ws.py -path '*knowledge-manager/km/*' 2>/dev/null | sort -V | tail -1)"
[ -f "$KM_FTS" ] || KM_FTS="$(find "$HOME/.claude/plugins/cache" -name km_fts5_ws.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
if [ -f "$KM_FTS" ]; then python3 -I -B "$KM_FTS" build --vault "/path/to/your/vault"; else echo "km_fts5_ws.py 를 찾지 못했습니다 — /km:km-update 로 1.8.18 이상을 받은 뒤 다시 치세요"; fi
```
저장소를 클론했다면 `scripts/km_fts5_ws.py` 를 씁니다. `install-to-project.sh` 로 프로젝트에 설치했다면 `.claude/scripts/km_fts5_ws.py` 를 씁니다.
만들어 두면 `/km:search` 가 본문·소제목 후보(`[fts]`)를 검색 후보에 더합니다. 발췌 한 줄(`[fts-snip]`)은 `KM_BODY_FTS_SNIPPET=on` 일 때만 나옵니다. 본문 색인에서 후보가 잡히면(GraphRAG 를 쓰지 않을 때) 답 끝 줄이 `검색: 로컬 본문 색인(FTS5) …` 로 나옵니다. 노트를 더하거나 고친 뒤에는 같은 `build` 명령을 다시 쳐야 새 내용이 반영됩니다. 화면에 보여 줄 때는 `build`·`status` 에 `--format lines` 를 붙이면 JSON 대신 한국어 몇 줄로 나오고, `build --exclude <볼트 기준 폴더>` 로 색인에서 뺄 폴더를 줄 수 있습니다. DB가 없거나 Claude Code 실행 전 셸에 `export KM_BODY_FTS=off` 를 두면 기존 검색 경로로 조용히 넘어갑니다. 자세한 사용법은 [docs/body-fts-search.md](docs/body-fts-search.md) 를 보세요.

**자주 하는 실수**: 질문 없이 `/km:search` 만 치면 사용법만 나와요. 「vault 에서 찾지 못했습니다」가 뜨면 그 자료가 아직 없다는 뜻 — `/km:knowledge-manager` 로 먼저 넣으세요.

## `/km:knowledge-manager` — 자료를 노트로 정리

**언제 쓰나**: 읽을 만한 링크·PDF·영상을 만났을 때. 요약하고, 태그 달고, 관련 노트와 연결한 노트를 만들어 줘요.

**치는 법**
```
/km:knowledge-manager https://example.com/article
/km:knowledge-manager /path/to/document.pdf
/km:knowledge-manager https://threads.net/@user/post/123
/km:knowledge-manager https://youtube.com/watch?v=XXX
```
받는 입력: 일반 웹 URL · YouTube · Threads/Instagram 포스트 · PDF · 한글(HWP·HWPX) 문서 · Word·Excel·PowerPoint 문서 · Notion 페이지 · 「vault 에 있는 것 종합해줘」. 한글 문서는 [kordoc](https://github.com/chrisryugj/kordoc) 으로 Markdown 변환을 거쳐 정리하고, 한국어 PDF·표가 복잡한 Excel/Word 문서도 기본 방법으로 잘 안 읽히면 kordoc 을 써요(아래 «한글 문서 변환 — kordoc»). 처음엔 상세 수준·연결 강도 등을 물어보지만, `/km:setup` 인터뷰에서 만든 프로필(`_meta/USER-PROFILE.md`)이 있으면 그 값을 기본으로 잡고 확인만 받아요. 저장 전에 **품질 점검(중복·모순·누락 자동 검사)** 을 통과해야 하고, 관련 노트 링크가 실제로 들어갔는지도 검사합니다.

**결과는 어디에**: vault 안. 내가 쓴 글(원저자 = 본인)은 `Mine/` 아래, 남의 자료는 `Library/` 아래(예: 웹·YouTube 정리 → `Library/Zettelkasten/<주제>/`, 논문 → `Library/Papers/`). 끝나면 「처리 결과 보고」에 노트별 경로가 표로 나오고, 세션 기록이 `_km-log.md` 에 한 줄 남아요.

**자주 하는 실수**: 큰 PDF 를 바로 넣으면 「Prompt is too long」이 떠요. 그땐 터미널에서 PDF → Markdown 변환기 `marker_single` 로 페이지를 나눠 바꾼 뒤 넣으세요. 처음 한 번은 `pip install marker-pdf` 로 깔아요. 예: `marker_single "파일.pdf" --page_range "0-19" --output_format markdown --output_dir ./km-temp`(첫 페이지가 0). 결과는 `./km-temp/<파일명>/<파일명>.md` 에 생기고, 그 파일을 `/km:knowledge-manager ./km-temp/<파일명>/<파일명>.md` 처럼 넣으면 노트가 돼요. 페이지 범위는 도구가 정해 주지 않으니 직접 정해요. 경로에 한글이 있어 PDF 읽기가 실패할 때나 글자가 안 뽑힐 때도 같은 방법을 써요.

## `/km:setup` — 처음 설정 (= `/km:knowledge-manager-setup`)

**언제 쓰나**: 설치 직후 한 번. vault 경로를 바꾸고 싶을 때 다시 한 번. 두 이름은 같은 명령이에요(`setup` 이 짧은 별칭).

**치는 법**
```
/km:setup
```
순서대로 물어봐요: ① Obsidian 을 쓰는지 → ② vault 경로(안 쓰면 로컬 폴더 지정) → ③ 도구 설치(Playwright 는 필수, Obsidian·Notion 연결은 선택) → ④ **프로필 인터뷰** 6가지(무슨 일을 어떻게 하는지 — 옵션 클릭이 아니라 대화로) → ⑤ 설정 파일 `km-config.json` 생성 → ⑥ vault 현관 문서 3종(`000-START-HERE/` 의 START-HERE · VAULT-STRUCTURE · MOC-Map) 생성.

**결과는 어디에**: 프로젝트 폴더에 `km-config.json`, vault 안에 `_meta/USER-PROFILE.md` 와 `000-START-HERE/` 문서 3개.

**자주 하는 실수**: Windows 경로를 역슬래시로 적기. `C:\Users\...` 가 아니라 `C:/Users/...` 예요.

## `/km:interview` — 지식관리 설계 상담

**언제 쓰나**: 「폴더를 어떻게 나누지, MOC 는 뭘로 잡지」가 막막할 때. 15분 안에 대화로 설계안을 뽑아요.

**치는 법**
```
/km:interview
```
앵커 질문 5개를 하나씩 던지고 답마다 한 번 더 되물어요(옵션 클릭 없음). 중간에 끊겨도 그때까지 답을 `completeness: partial` 로 저장해 둡니다.

**결과는 어디에**: vault 의 `_meta/KM-DESIGN.md` **한 파일뿐**. 이미 있으면 `.bak-<시각>` 으로 백업하고 새로 써요.

**자주 하는 실수**: 이 명령이 노트나 폴더를 옮겨 줄 거라 기대하기. 옮기는 건 하지 않아요 — 설계안 §G 를 실제로 적용하려면 다음 절 `/km:reform plan` 을 치세요.

## `/km:reform` — 대량 변형 (계획서 먼저, 적용은 따로)

**언제 쓰나**: 노트 수백 개의 폴더·프론트매터(frontmatter — 노트 맨 위 메타데이터)·링크를 한꺼번에 손봐야 할 때.

**치는 법**
```
/km:reform plan
/km:reform apply _meta/REFORM-PLAN-<시각>.md
/km:reform check
```
`plan`(인자 없이 쳐도 같음)은 **계획서만** 만들고 노트는 건드리지 않아요. `move`·`frontmatter`·`links` 는 그 유형만 담는 plan 단축이에요. `apply` 는 계획서 파일을 인자로 받고, 실행 전에 git 스냅샷(`km-reform-pre-<시각>` 태그, 미커밋 변경이 있으면 stash)을 자동으로 남깁니다. `check` 는 링크가 깨지지 않았는지 보는 게이트예요.

**결과는 어디에**: `_meta/REFORM-PLAN-<시각>.md`(계획서) · `_meta/REFORM-REPORT-<시각>.md`(적용 결과). 되돌리기는 `git -C <vault> reset --hard km-reform-pre-<시각>`.

**자주 하는 실수**: vault 가 git 저장소가 아니면 `apply` 가 멈춰요(스냅샷 없이는 진행 안 함). 먼저 `git -C <vault> init` 을 하세요.

## `/km:bulk` — 폴더째 일괄 저장 (계획 표 먼저, 넣기는 확인 뒤)

**언제 쓰나**: 한 폴더에 쌓아 둔 원본 자료(`.md` `.txt` `.pdf`)를 노트로 한꺼번에 넣고 싶을 때. 파일마다 서브에이전트(따로 도는 일꾼 에이전트 `bulk-worker`) 하나가 노트 하나를 써요 — 한 번에 최대 4개씩 함께.

**치는 법**
```
/km:bulk ~/자료폴더 --plan
/km:bulk ~/자료폴더
```
`--plan` 은 어떤 파일을 넣고 어떤 파일을 왜 건너뛰는지 **표만** 보여 주고 아무것도 쓰지 않아요. `--plan` 없이 치면 같은 표를 보여 준 뒤 «표대로 넣기 · 일부만 · 멈추기» 를 한 번 물어보고(고르는 창은 이것 하나 — 정리 방식은 프로필이나 기본값으로 정해 표 아래에 한 줄로 보여 줘요), 고르면 일꾼들이 파일마다 노트를 만들어요(Agent 도구가 없는 환경은 하나씩 차례로). 숨김 파일·링크·빈 파일·20MB 넘는 파일·그 밖의 종류는 건너뛰고 까닭을 적어요.

**결과는 어디에**: 노트는 계획 표에 파일마다 적힌 저장 폴더에 생기고(폴더는 파일 이름·첫 제목 줄·본문 앞부분의 낱말로 대본이 정해요 — 같은 자료면 늘 같은 폴더 · 노트 파일 이름은 원본 파일 이름 그대로 · 이미 넣은 원본은 «이미 있음» 으로 건너뜀), 폴더의 목차 노트에 링크 줄이 붙어요. 끝에 «넣은 것 · 건너뛴 것 · 실패» 와 «일꾼 N개에 맡김 · 위임 확인» 요약이 나오고, 로컬 본문 색인을 쓰고 있다면 `km_fts5_ws.py build` 를 다시 치라는 한 줄이 붙어요. 원본 폴더의 파일은 읽기만 해요. 일꾼 영수증 같은 실행 기록은 볼트 밖 임시 폴더에 남아요.

**자주 하는 실수**: 노트를 더한 뒤 색인을 다시 만들지 않기 — `docs/body-fts-search.md` 의 build 를 다시 쳐야 새 노트가 검색돼요.

## `/km:tofugraph` — 검색 엔진(GraphRAG) 운영

**언제 쓰나**: `/km:search` 를 더 똑똑하게 만들고 싶을 때. GraphRAG(노트 사이 연결까지 보는 검색 서버)를 설치·점검·수리해요. 없어도 `/km:search` 는 다음 단계 엔진으로 동작합니다.

**치는 법**
```
/km:tofugraph
/km:tofugraph build
/km:tofugraph search <질문>
/km:tofugraph status
/km:tofugraph heal
/km:tofugraph auto
```
인자 없이 치면 `doctor`(진단 + 처방) — 처음이면 여기부터. `build` 는 인덱스 구축(엔진이 없으면 설치 명령을 보여주고 실행 여부를 물어요), `heal` 은 1회 수리, `auto` 는 1시간마다 감시·자가치유하는 데몬을 켭니다. `guard-set` 은 노트를 일부러 줄인 뒤 기준선을 다시 잡을 때만.

**결과는 어디에**: 검색 인덱스와 서버 상태. 노트 파일은 건드리지 않아요. 진단 결과는 채팅에 요약돼요([FAIL]/[WARN] 이면 처방 줄이 같이 나옴).

**자주 하는 실수**: 디스크 부족·OS 업데이트 경고까지 이 도구가 고쳐 주길 기대하기. 그런 건 보고만 하고 자동으로 지우지 않아요.

## `/km:km-update` — 플러그인 업데이트

**언제 쓰나**: 저장소를 클론해 쓰는 사용자가 새 버전을 받을 때. vault 경로 설정을 잃지 않고 갱신해요.

**치는 법**
```
/km:km-update
```
뒤에서 `bash scripts/km-update.sh` 가 ① 잠긴 설정 파일 해제 → ② 템플릿 복원 → ③ `git pull` → ④ vault 경로 재적용 → ⑤ 다시 잠금 순으로 돌아요.

**결과는 어디에**: 플러그인 폴더 자체가 최신이 되고, `km-config.json` 의 vault 경로가 스킬 파일에 다시 적용돼요.

**자주 하는 실수**: 플러그인 파일을 손으로 고쳐 둔 채 실행하면 「Uncommitted changes detected」로 멈춰요. 변경을 stash 하거나 커밋한 뒤 다시 치세요. vault 경로를 **바꾸려는** 거면 이 명령이 아니라 `/km:setup` 재실행이에요.

## `/km:knowledge-manager-at` — 에이전트 팀으로 정리

**언제 쓰나**: `/km:knowledge-manager` 와 같은 일을 더 큰 자료·더 많은 교차 검증으로 하고 싶을 때. Category Lead·RALPH·DA 등 9명이 병렬로 나눠 해요.

**치는 법**
```
/km:knowledge-manager-at https://youtube.com/watch?v=XXX
```
입력 유형·질문·저장 규칙은 `/km:knowledge-manager` 와 같아요. 다만 **tmux 와 `.team-os/` 하네스가 있는 프로젝트**에서만 팀이 뜹니다.

**결과는 어디에**: 노트는 `/km:knowledge-manager` 와 같은 자리(`Mine/`·`Library/`). 팀 작업 기록은 프로젝트의 `.team-os/artifacts/TEAM_PLAN.md`·`TEAM_PROGRESS.md`·`TEAM_FINDINGS.md`.

**자주 하는 실수**: tmux 없는 환경에서 치기. 그땐 「Agent Teams 는 tmux 가 필요합니다」 안내가 나오니 `/km:knowledge-manager` 를 쓰세요.

**에이전트 도구**: 에이전트 두 개(`knowledge-manager` · `knowledge-manager-at`)는 `tools:` 줄 없이 배포돼요 — 세션이 가진 도구를 그대로 물려받아요. 좁히고 싶으면 설치된 플러그인의 에이전트 파일에 `tools:` 줄을 적으세요. 플러그인을 업데이트하면 에이전트 파일이 새 버전으로 바뀌니, 업데이트한 뒤 다시 적어야 해요.

## 저장 방식

Obsidian 을 쓰면 vault 안에, 안 쓰면 `/km:setup` 에서 정한 로컬 폴더(`km-notes/`)에 Obsidian 호환 Markdown 으로 저장돼요. 뼈대는 같아요.

```
Your-Vault/
├── 000-START-HERE/     ← /km:setup 이 만드는 현관 문서 3종
├── _meta/              ← USER-PROFILE · KM-DESIGN · REFORM-PLAN/REPORT
├── Mine/               ← 내가 쓴 글
└── Library/            ← 남의 자료 (Zettelkasten · Papers · Clippings …)
```

## 문제 해결

- **도구 연결 확인**: `claude mcp list` 로 playwright·obsidian 서버가 보이는지 확인. Antigravity 는 Agent 패널 → ⋯ → MCP Servers 에서 Refresh.
- **설정 파일 위치**: 플러그인 설정은 프로젝트의 `km-config.json` 이 기준 파일. MCP 등록은 Claude Code CLI = `~/.claude.json`(user 스코프) · Claude Desktop = `%APPDATA%\Claude\claude_desktop_config.json` · Antigravity = `~/.gemini/antigravity/mcp_config.json`.
- **검색이 자꾸 텍스트 검색으로 떨어질 때**: `/km:tofugraph` 로 진단. GraphRAG 서버 주소는 `km-config.json` 의 `linking.semantic_adapter.endpoint`(기본 `http://127.0.0.1:8400`).
- **링크 가중치·MOC 게이트**: `km-config.json` 의 `linking.scheme`(`"v2"` 기본) · `linking.mocGate`(`"auto"` 기본 / `"confirm"` = 후보 1개 확인). 예시는 `km-config.example.json`.

## 한글 문서 변환 — kordoc

km 은 한글(HWP·HWPX) 문서를 Markdown 으로 바꿀 때, 그리고 한국어 PDF·표가 복잡한 Excel/Word 문서가 기본 방법으로 잘 안 읽힐 때 **[kordoc](https://github.com/chrisryugj/kordoc)** 을 써요. km 저장소에는 kordoc 코드를 복사하거나 고쳐 넣지 않았어요. 변환할 때마다 원본 패키지([npm `kordoc`](https://www.npmjs.com/package/kordoc))의 최신판을 확인해 그대로 실행해요(`npx -y kordoc@latest` · 새 판이 나왔을 때만 내려받아요).

- 만든 사람: 딴짓하는 류주임 — Threads [@chris_gomdori](https://www.threads.com/@chris_gomdori) · GitHub [@chrisryugj](https://github.com/chrisryugj)
- 원본 저장소: [github.com/chrisryugj/kordoc](https://github.com/chrisryugj/kordoc) · 라이선스 MIT
- kordoc 은 km 없이 따로 쓸 수도 있어요(CLI · MCP 서버 · Claude Code 플러그인 — 자세한 건 [원본 README](https://github.com/chrisryugj/kordoc#readme)).
- 변환 결과가 이상하면 같은 파일을 `npx -y kordoc@latest <파일> -d <폴더>` 로 직접 바꿔 보세요. 거기서도 같으면 [kordoc 저장소 이슈](https://github.com/chrisryugj/kordoc/issues)로, km 에서만 그러면 아래 «피드백» 양식으로 알려 주세요.

## 피드백

써 보고 안 된 점이나 바라는 점이 있으면 **[킷 사용 피드백](https://github.com/treylom/knowledge-manager/issues/new?template=kit-feedback.yml)** 양식으로 이슈를 열어 주세요(GitHub 계정 필요 · 이메일·실명 불필요). 받아들인 피드백은 고친 PR·커밋에 그 이슈 번호를 출처로 적고 CHANGELOG 항목 끝에도 `(피드백 #N)` 으로 남깁니다. 전체 흐름은 [CONTRIBUTING.md](CONTRIBUTING.md) 에 있습니다.

## 기여 · 라이선스 · 링크

기여는 Fork → 브랜치 → 커밋 → Pull Request. MIT License — 자유롭게 사용·수정·배포하세요.

- [Claude Code](https://code.claude.com) · [Claude Code Plugins](https://claude.com/blog/claude-code-plugins)
- [MCP Protocol](https://modelcontextprotocol.io) · [Obsidian](https://obsidian.md)
- [Antigravity MCP 설정 가이드](https://composio.dev/blog/howto-mcp-antigravity)

---

# 🇺🇸 English Documentation

# Knowledge Manager

A Claude Code plugin that **turns what you read and watch into Obsidian notes, and finds those notes again later.** Hand it a link and you get back a note with a summary, tags, and links to related notes, saved in your vault (the folder where Obsidian keeps your notes). When you need it back, one line — `/km:search` — finds it.

## Install

Type these three lines inside Claude Code, in order.

```
/plugin marketplace add treylom/knowledge-manager
/plugin install km@knowledge-manager
/km:setup
```

The third line, `/km:setup`, walks you through the vault path, tool installation, and a short "how do you work?" interview. **Don't know your vault path?** Open Obsidian → ⚙️ (Settings, bottom left) → "Files and links" → copy the "Vault path" shown at the top. On Windows, write forward slashes (`/`) instead of backslashes (`\`): `C:/Users/...`.

> You can also clone the repository and install without the plugin system (`bash scripts/install-to-project.sh /your/project`). In that case, drop the `km:` prefix from every command name (for example, `/knowledge-manager`).

## Commands at a Glance

| Command | What happens when you type it | Example |
|---|---|---|
| `/km:search` | Finds notes in your vault that answer a question, with sources | `/km:search What is MCP?` |
| `/km:knowledge-manager` | Turns a link, PDF, or video into a note and saves it to your vault | `/km:knowledge-manager https://example.com/article` |
| `/km:setup` (= `/km:knowledge-manager-setup`) | One-time setup: vault path, tools, your profile | `/km:setup` |
| `/km:interview` | A consultation on how to structure your vault → one design document | `/km:interview` |
| `/km:reform` | Bulk changes to folders, frontmatter, and links (plan first) | `/km:reform plan` |
| `/km:bulk` | Files a whole folder of source material (md, txt, pdf) as notes in one go (plan table first) | `/km:bulk ~/sources --plan` |
| `/km:tofugraph` | Installs, checks, and repairs the GraphRAG search engine | `/km:tofugraph` |
| `/km:km-update` | Pulls the latest plugin version and re-applies your vault settings | `/km:km-update` |
| `/km:tiro` | Imports Tiro meeting records (summary + transcript) into your vault — now, by date range / picked notes, or on a schedule with no LLM calls (guide in Korean: `docs/tiro-import.md`) | `/km:tiro setup` |
| `/km:knowledge-manager-at` | The same note-making job, split across a team of 9 agents (needs tmux) | `/km:knowledge-manager-at https://youtube.com/watch?v=XXX` |

## `/km:search` — Search Your Vault

**When to use it**: When you think "I wrote that down somewhere." You don't need the note's title — ask a question.

**How to type it**
```
/km:search What is MCP?
/km:search --deep compare prompt engineering techniques
/km:search --quick obsidian shortcuts
```
With no flag, the command picks a mode from the shape of your question: one to three keywords or a "what is X?" question gets QUICK (a direct answer in 3–5 lines); a full sentence or a "compare / how to / difference" question gets DEEP (a structured analysis plus the surrounding link context). Add `--no-moc` to skip MOC notes (Maps of Content — index notes) and search only atomic notes. The search engine is chosen for you: GraphRAG server (if installed) → Obsidian CLI → Obsidian MCP → plain text search, falling through whenever a stage is missing.

**Where the result goes**: Only into the chat reply. This command is **read-only** — it never creates or edits a note. The last line of the reply, `검색: <tier> …`, tells you which engine answered.

**Local body index (optional · no extra install)**: To let `/km:search` also find candidates by full note body and H2/H3 sections, build a local SQLite FTS5 index of your vault with Python's built-in `sqlite3`. By default the database lives in a local cache folder outside your vault, so it stays out of git (if you pass `--db`, choose a path outside your vault and repository). For a plugin install, run these three lines in your terminal (these commands are for Bash; native Windows PowerShell has not been verified yet):
```bash
KM_FTS="$(find "$HOME/.claude/plugins/cache" -name km_fts5_ws.py -path '*knowledge-manager/km/*' 2>/dev/null | sort -V | tail -1)"
[ -f "$KM_FTS" ] || KM_FTS="$(find "$HOME/.claude/plugins/cache" -name km_fts5_ws.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
if [ -f "$KM_FTS" ]; then python3 -I -B "$KM_FTS" build --vault "/path/to/your/vault"; else echo "km_fts5_ws.py not found — run /km:km-update to install 1.8.18+ and try again"; fi
```
Cloned repo: use `scripts/km_fts5_ws.py`. Project install (`install-to-project.sh`): use `.claude/scripts/km_fts5_ws.py`.
Once built, `/km:search` adds body and section candidates (`[fts]` lines). One-line excerpts (`[fts-snip]`, snippet body capped at 160 UTF-8 bytes) appear only when `KM_BODY_FTS_SNIPPET=on` is set in the shell environment before starting Claude Code. When GraphRAG is not active and the local index finds hits, the reply footer reports `검색: 로컬 본문 색인(FTS5) …`. Re-run the `build` command after adding or editing notes. For screen demos, add `--format lines` to `build` and `status` for a few readable Korean lines instead of JSON, and use `build --exclude <vault-relative folder>` (repeatable) to keep folders out of the index. With no database, or with `export KM_BODY_FTS=off` set before starting Claude Code, search quietly falls back to the usual engines. Details (Korean): [docs/body-fts-search.md](docs/body-fts-search.md).

**Common mistake**: Typing `/km:search` with no question only prints the usage line. If you see "no related material in the vault", the material isn't there yet — add it first with `/km:knowledge-manager`.

## `/km:knowledge-manager` — Turn Material into Notes

**When to use it**: Whenever you meet a link, PDF, or video worth keeping. It summarizes, tags, links to related notes, and saves.

**How to type it**
```
/km:knowledge-manager https://example.com/article
/km:knowledge-manager /path/to/document.pdf
/km:knowledge-manager https://threads.net/@user/post/123
/km:knowledge-manager https://youtube.com/watch?v=XXX
```
Accepted input: ordinary web URLs · YouTube · Threads/Instagram posts · PDF · Korean word-processor (HWP, HWPX) files · Word, Excel, and PowerPoint documents · Notion pages · "synthesize what's already in my vault". HWP/HWPX files are converted to Markdown with [kordoc](https://github.com/chrisryugj/kordoc) first; Korean PDFs and Excel/Word files with complex tables also go through kordoc when the default reader can't handle them well (see "Korean Document Conversion — kordoc" below). The first time, it asks about detail level and how strongly to link; once the `/km:setup` interview has produced a profile (`_meta/USER-PROFILE.md`), those answers become defaults and you only confirm. Before saving, the draft must pass a **quality check** (automatic detection of duplicates, contradictions, and gaps) and a check that links to related notes were actually written in.

**Where the result goes**: Into your vault. Material you authored yourself goes under `Mine/`; everything else under `Library/` (for example, web and YouTube notes → `Library/Zettelkasten/<topic>/`, papers → `Library/Papers/`). When it finishes, a "processing report" lists every note with its path, and one line is appended to `_km-log.md`.

**Common mistake**: Feeding in a large PDF directly, which fails with "Prompt is too long". Convert it in page ranges first with `marker_single`, a PDF-to-Markdown converter you run in a terminal (install it once with `pip install marker-pdf`) — e.g. `marker_single "file.pdf" --page_range "0-19" --output_format markdown --output_dir ./km-temp` (pages are numbered from 0). The result lands at `./km-temp/<filename>/<filename>.md`; then pass that file to `/km:knowledge-manager`. The tool won't pick a page range for you — you choose it. Use the same route when a non-ASCII file path makes reading fail or text extraction comes back empty.

## `/km:setup` — First-Time Setup (= `/km:knowledge-manager-setup`)

**When to use it**: Once, right after installing. Again whenever you want to change the vault path. The two names run the same command (`setup` is the short alias).

**How to type it**
```
/km:setup
```
It asks, in order: ① whether you use Obsidian → ② your vault path (or a local folder if you don't) → ③ tool installation (Playwright is required; Obsidian and Notion connections are optional) → ④ a **profile interview** of six questions about how you work (a conversation, not multiple-choice) → ⑤ generation of the config file `km-config.json` → ⑥ three "front door" documents for the vault (`000-START-HERE/`: START-HERE · VAULT-STRUCTURE · MOC-Map).

**Where the result goes**: `km-config.json` in your project folder; `_meta/USER-PROFILE.md` and the three `000-START-HERE/` documents in your vault.

**Common mistake**: Writing a Windows path with backslashes. Use `C:/Users/...`, not `C:\Users\...`.

## `/km:interview` — Vault Design Consultation

**When to use it**: When you're stuck on "how should I split folders, what should my MOCs be?" A 15-minute conversation produces a design.

**How to type it**
```
/km:interview
```
It asks five anchor questions one at a time and follows up once on each answer (no option clicking). If you stop partway, what you've answered so far is saved with `completeness: partial`.

**Where the result goes**: A **single file**, `_meta/KM-DESIGN.md` in your vault. If one already exists, it's backed up as `.bak-<timestamp>` before being rewritten.

**Common mistake**: Expecting this command to move notes or folders. It doesn't — to apply the design's §G, run `/km:reform plan` (next section).

## `/km:reform` — Bulk Changes (Plan First, Apply Separately)

**When to use it**: When hundreds of notes need their folders, frontmatter (the metadata block at the top of a note), or links changed at once.

**How to type it**
```
/km:reform plan
/km:reform apply _meta/REFORM-PLAN-<timestamp>.md
/km:reform check
```
`plan` (also the default with no argument) writes **only a plan** and touches no notes. `move`, `frontmatter`, and `links` are shortcuts for a plan limited to that one kind of change. `apply` takes the plan file as its argument and, before doing anything, saves a git snapshot (a `km-reform-pre-<timestamp>` tag, or a stash if there are uncommitted changes). `check` is the gate that verifies no links were broken.

**Where the result goes**: `_meta/REFORM-PLAN-<timestamp>.md` (the plan) and `_meta/REFORM-REPORT-<timestamp>.md` (what was applied). To roll back: `git -C <vault> reset --hard km-reform-pre-<timestamp>`.

**Common mistake**: Running `apply` on a vault that isn't a git repository — it stops, because it won't proceed without a snapshot. Run `git -C <vault> init` first.

## `/km:bulk` — File a Whole Folder (Plan Table First, Filing After You Confirm)

**When to use it**: When a folder of source material (`.md`, `.txt`, `.pdf`) should become notes in one go. Each file is handed to its own subagent (a separate worker agent, `bulk-worker`) that writes one note — up to 4 at once.

**How to type it**
```
/km:bulk ~/sources --plan
/km:bulk ~/sources
```
`--plan` shows **only a table** — which files would go in and which are skipped, with the reason — and writes nothing. Without `--plan` it shows the same table, asks once "file as listed · only some · stop" (the only question — the note style comes from your profile or the defaults and is shown as one line under the table), and then the workers turn the files into notes (one by one where the Agent tool is unavailable). Hidden files, links, empty files, files over 20 MB and other file types are skipped, each with its reason.

**Where the result goes**: Notes land in the save folder listed for each file in the plan table (a script picks it from words in the file name, first heading and opening text — the same material always lands in the same folder; the note file is named after the source file; sources already filed show as "already there" and are skipped), and each folder's index note (MOC) gets a link line. At the end you get an "added · skipped · failed" summary with a "handed to N workers · delegation check" line, plus one line reminding you to re-run `km_fts5_ws.py build` if you use the local body index. Files in the source folder are only read. Run records such as worker receipts stay in a temp folder outside the vault.

**Common mistake**: Forgetting to rebuild the index after adding notes — run the build from `docs/body-fts-search.md` again so the new notes show up in search.

## `/km:tofugraph` — Run the GraphRAG Search Engine

**When to use it**: When you want `/km:search` to be smarter. GraphRAG is a search server that also follows the links between notes; this command installs, checks, and repairs it. Without it, `/km:search` still works through the next engine in line.

**How to type it**
```
/km:tofugraph
/km:tofugraph build
/km:tofugraph search <question>
/km:tofugraph status
/km:tofugraph heal
/km:tofugraph auto
```
With no argument it runs `doctor` (diagnosis plus a fix for each problem) — start here. `build` constructs the index (if the engine isn't installed, it shows the install command and asks before running it), `heal` is a one-time repair, and `auto` installs a daemon that watches and self-heals every hour. `guard-set` resets the baseline only after you've deliberately removed notes.

**Where the result goes**: The search index and server state. Note files are never touched. Diagnosis is summarized in chat; any [FAIL] or [WARN] item comes with its fix line.

**Common mistake**: Expecting it to fix low-disk or OS-update warnings too. Those are reported only — nothing is deleted automatically.

## `/km:km-update` — Update the Plugin

**When to use it**: When you installed by cloning the repository and want the latest version without losing your vault-path settings.

**How to type it**
```
/km:km-update
```
It runs `bash scripts/km-update.sh`, which ① unlocks the protected config files → ② restores the templates → ③ runs `git pull` → ④ re-applies your vault path → ⑤ locks the files again.

**Where the result goes**: The plugin folder itself is updated, and the vault path from `km-config.json` is re-applied to the skill files.

**Common mistake**: Running it while plugin files you edited by hand are still uncommitted — it stops with "Uncommitted changes detected". Stash or commit first, then re-run. If what you want is to **change** the vault path, re-run `/km:setup` instead.

## `/km:knowledge-manager-at` — Note-Making with an Agent Team

**When to use it**: For the same job as `/km:knowledge-manager` on bigger material, or when you want more cross-checking. Nine agents (Category Lead, RALPH, DA, and others) split the work in parallel.

**How to type it**
```
/km:knowledge-manager-at https://youtube.com/watch?v=XXX
```
Input types, questions, and save rules are identical to `/km:knowledge-manager`. The team only starts in a project that has **tmux and the `.team-os/` harness**.

**Where the result goes**: Notes land in the same places as `/km:knowledge-manager` (`Mine/`, `Library/`). The team's working records go to `.team-os/artifacts/TEAM_PLAN.md`, `TEAM_PROGRESS.md`, and `TEAM_FINDINGS.md` in your project.

**Common mistake**: Running it without tmux. You'll see "Agent Teams requires tmux" — use `/km:knowledge-manager` instead.

**Agent tools**: The two agents (`knowledge-manager` and `knowledge-manager-at`) ship without a `tools:` line — they inherit the tools your session has. To narrow them, add a `tools:` line to the agent file in your own install. Updating the plugin replaces the agent files with the new version, so add the line again after each update.

## How Notes Are Stored

With Obsidian, notes go into your vault; without it, into the local folder you chose in `/km:setup` (`km-notes/`), as Obsidian-compatible Markdown. The skeleton is the same either way.

```
Your-Vault/
├── 000-START-HERE/     ← the three front-door documents from /km:setup
├── _meta/              ← USER-PROFILE · KM-DESIGN · REFORM-PLAN/REPORT
├── Mine/               ← things you wrote
└── Library/            ← everyone else's material (Zettelkasten · Papers · Clippings …)
```

## Troubleshooting

- **Check tool connections**: `claude mcp list` should show the playwright and obsidian servers. In Antigravity: Agent panel → ⋯ → MCP Servers → Refresh.
- **Where the config files live**: Plugin settings are in `km-config.json` in your project — that's the reference file. MCP registrations: Claude Code CLI = `~/.claude.json` (user scope) · Claude Desktop = `%APPDATA%\Claude\claude_desktop_config.json` · Antigravity = `~/.gemini/antigravity/mcp_config.json`.
- **Search keeps falling back to text search**: Run `/km:tofugraph` for a diagnosis. The GraphRAG server address is `linking.semantic_adapter.endpoint` in `km-config.json` (default `http://127.0.0.1:8400`).
- **Link weights and the MOC gate**: In `km-config.json`, `linking.scheme` (`"v2"` by default) and `linking.mocGate` (`"auto"` by default; `"confirm"` proposes one candidate and asks). See `km-config.example.json` for examples.

## Korean Document Conversion — kordoc

km uses **[kordoc](https://github.com/chrisryugj/kordoc)** to turn Korean word-processor files (HWP, HWPX) into Markdown, and also for Korean PDFs and Excel/Word files with complex tables when the default reader can't handle them well. The km repository does not copy or modify kordoc's code. Each conversion runs the latest version of the original package ([npm `kordoc`](https://www.npmjs.com/package/kordoc)) as-is (`npx -y kordoc@latest` — npx downloads it only when a newer version is out).

- Author: 딴짓하는 류주임 — Threads [@chris_gomdori](https://www.threads.com/@chris_gomdori) · GitHub [@chrisryugj](https://github.com/chrisryugj)
- Original repository: [github.com/chrisryugj/kordoc](https://github.com/chrisryugj/kordoc) · MIT License
- You can also use kordoc on its own, without km (CLI · MCP server · Claude Code plugin — see [its README](https://github.com/chrisryugj/kordoc#readme)).
- If a conversion looks wrong, try the same file directly with `npx -y kordoc@latest <file> -d <folder>`. If it looks the same there, please report it to [kordoc's issues](https://github.com/chrisryugj/kordoc/issues); if it only happens in km, use the Feedback form below.

## Feedback

Something did not work, or you wished it did something else? Open an issue with the **[Kit feedback](https://github.com/treylom/knowledge-manager/issues/new?template=kit-feedback.yml)** form (a GitHub account is needed; no email or real name). When we accept a piece of feedback, the pull request or commit that makes the change names that issue number as its source, and the CHANGELOG entry ends with `(피드백 #N)`. The full flow is in [CONTRIBUTING.md](CONTRIBUTING.md).

## Contributing · License · Links

Contributions: fork → branch → commit → pull request. MIT License — use, modify, and redistribute freely.

- [Claude Code](https://code.claude.com) · [Claude Code Plugins](https://claude.com/blog/claude-code-plugins)
- [MCP Protocol](https://modelcontextprotocol.io) · [Obsidian](https://obsidian.md)
- [Antigravity MCP setup guide](https://composio.dev/blog/howto-mcp-antigravity)
