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
| `/km:search-q` · `/km:search-d` · `/km:search-w` | `/km:search`를 모드만 고정해 불러요 — 빠른(근거 노트 3개까지) · 깊은(8개까지) · 넓은(20개까지) | `/km:search-d 프롬프트 기법 비교` |
| `/km:knowledge-manager` | 링크·PDF·영상을 노트로 만들어 vault 에 저장해요 | `/km:knowledge-manager https://example.com/article` |
| `/km:setup` (= `/km:knowledge-manager-setup`) | 처음 한 번, vault 경로·도구·프로필을 설정해요 | `/km:setup` |
| `/km:interview` | 「내 vault 를 어떻게 짜야 하나」 상담 → 설계 문서 1장 | `/km:interview` |
| `/km:reform` | 폴더 이동·프론트매터·링크를 한꺼번에 손봐요(계획서 먼저) | `/km:reform plan` |
| `/km:bulk` | 폴더째 들어 있는 원본 자료(md·txt·pdf)를 한 번에 노트로 넣어요(계획 표 먼저) | `/km:bulk ~/자료 --plan` |
| `/km:tofugraph` | 검색 엔진(GraphRAG)을 설치·점검·수리해요 | `/km:tofugraph` |
| `/km:index` | 서버 없이 쓰는 로컬 본문 색인(SQLite)을 보고·다시 짓고·뺄 폴더를 정해요(모델 호출 없음) | `/km:index status` |
| `/km:km-update` | 업데이트하는 명령을 알려 줘요. 저장소를 클론해 쓰면 새 버전을 받고 vault 설정을 다시 입혀요 | `/km:km-update` |
| `/km:tiro` | 티로 회의 기록(요약·전사)을 vault 로 가져와요 — 지금 한 번 · 기간·노트 선택 · 시간마다 자동(AI 토큰 소모 없음, 가이드 `docs/tiro-import.md`) | `/km:tiro setup` |

### 명령을 안 쳐도 알맞은 명령을 권해요(자동 추천)
Claude Code에서는 말로 부탁해도 알맞은 `/km:` 명령 **하나**를 Claude에게 권해요. 예: 「볼트에서 여행 계획 노트 전부 보여줘」 → `/km:search-w` · 「이 글 볼트에 저장해줘 <링크>」 → `/km:knowledge-manager` · 「km q 머신러닝」 → `/km:search-q`.
- 권하기만 하고 직접 실행하지 않아요. 볼트·km·내 노트 같은 말이 없으면 권하지 않고, 따옴표·코드 안의 글, 「어떻게 동작해?」 같은 설명 질문, 웹·코드 검색, `5km` 같은 거리, 봇이 쓴 글(`sender_is_bot`)에는 반응하지 않아요.
- 쓰기 명령은 조심해서 권해요: `/km:bulk`는 계획 표까지, `/km:reform`은 계획·점검까지만(적용은 권하지 않음), `/km:setup`·`/km:km-update`는 확인을 받은 뒤에 실행해요.
- 끄기: 환경 변수 `KM_AUTO_ROUTE=off`, 또는 `km-config.json`에 `"routing": {"auto": false}`.
- 낱말 표 = `scripts/km_route_words.json`(한·영) · 판정 = `scripts/km_route_detect.py`(Python 기본 라이브러리만 · 네트워크·볼트 읽기 없음) · 훅 = `hooks/hooks.json`(macOS·Linux·Windows). 훅이 없는 환경(Codex 등 · 플러그인 없이 프로젝트에만 설치한 경우)에서는 각 명령 설명에 적힌 낱말로 고르게 돼요.

## `/km:search` — vault 검색

**언제 쓰나**: 「그거 어디 적어 뒀더라」 싶을 때. 노트 이름을 몰라도 질문으로 찾아요.

**치는 법**
```
/km:search MCP란?
/km:search --deep 프롬프트 엔지니어링 기법 비교
/km:search --quick 옵시디언 단축키
```
모드를 직접 고르고 싶으면 짧은 명령 셋을 쓰세요. 질문 모양과 상관없이 그 모드로만 돌고, 근거 노트를 읽는 수에 상한이 있어요.
```
/km:search-q 옵시디언 단축키              # 빠른 검색(QUICK) · 근거 노트 3개까지
/km:search-d 프롬프트 엔지니어링 기법 비교   # 깊은 검색(DEEP) · 8개까지
/km:search-w 회의 기록 전부 목록            # 넓은 검색(WIDE) · 20개까지
```
세 명령은 `/km:search`를 그 모드로 고정해 부르는 것이라 검색 순서·답 형식은 같아요. `/km:search-d`는 근거가 모자라도 8개에서 멈추고 넓은 검색으로 넘어가지 않아요(`/km:search`는 깊은 검색에서 넓은 검색으로 넘어갈 수 있어요).
읽기 상한 3·8·20은 명령 지침이 Claude에게 주는 지시예요. 도구가 그 수를 넘는 읽기를 막지는 않아요. 모드에 따라 수가 정해지는 것은 검색 서버에 요청하는 후보 수(5·10·20개)뿐이고, 로컬 검색 후보 목록은 모드로 잘리지 않아요.
`km-config.json`의 `search.graphrag: false`도 같아요. 검색 절차는 검색 서버를 건너뛰도록 안내하고, 그 절차의 블록과 규칙 찾기 스크립트는 서버에 묻지 않아요. 하지만 도구로 막는 장치는 아니라서, Claude가 절차를 건너뛰고 설정된 서버 주소로 직접 요청하는 것까지 막지는 않아요(공개 질문 시험 200번 중 1번 있었어요).

플래그가 없으면 질문 모양을 보고 자동으로 고릅니다 — 키워드 1~3개·「~란?」 = QUICK(즉답 3~5줄), 문장형·「비교/방법/차이」 = DEEP(상세 분석 + 연결 맥락). `--no-moc` 을 붙이면 MOC(Map of Content — 목차 노트)를 빼고 낱개 노트만 봅니다. 검색 엔진은 뒤에서 자동으로 골라요: GraphRAG 서버(있으면) → Obsidian CLI → Obsidian MCP → 텍스트 검색 순으로, 앞 단계가 없으면 다음으로 넘어갑니다.

**결과는 어디에**: 채팅 답변에만 나와요. 이 명령은 **읽기 전용**이라 노트를 만들거나 고치지 않습니다. 답변 마지막 줄 `검색: <티어명> …` 이 어느 엔진으로 찾았는지 알려줘요.

**로컬 본문 색인(선택 · 추가 설치 없음)**: 노트 본문과 소제목 절 단위로도 후보를 찾고 싶으면, Python 기본 `sqlite3` FTS5 로 자기 볼트만의 로컬 본문 색인 DB를 만들 수 있어요. 기본 위치가 볼트 바깥 로컬 캐시라서 git 에 올라가지 않습니다(`--db` 로 바꿀 때는 볼트·저장소 바깥을 고르세요). Claude Code 안에서는 `/km:index rebuild` 한 줄로 만들고 새로 고칠 수 있어요(상태 확인은 `/km:index status`, 폴더 빼기는 `/km:index exclude add <폴더>`). 터미널에서 직접 만들 때만 플러그인 설치 기준으로 아래 세 줄을 칩니다(아래 명령은 Bash용입니다. Windows 네이티브 PowerShell에서는 아직 검증하지 않았습니다):
```bash
KM_FTS="$(find "$HOME/.claude/plugins/cache" -name km_fts5_ws.py -path '*knowledge-manager/km/*' 2>/dev/null | sort -V | tail -1)"
[ -f "$KM_FTS" ] || KM_FTS="$(find "$HOME/.claude/plugins/cache" -name km_fts5_ws.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
if [ -f "$KM_FTS" ]; then python3 -I -B "$KM_FTS" build --vault "/path/to/your/vault"; else echo "km_fts5_ws.py 를 찾지 못했습니다 — 터미널에서 claude plugin marketplace update knowledge-manager 와 claude plugin update km@knowledge-manager 를 차례로 실행해 1.8.18 이상을 받은 뒤 다시 치세요"; fi
```
저장소를 클론했다면 `scripts/km_fts5_ws.py` 를 씁니다. `install-to-project.sh` 로 프로젝트에 설치했다면 `.claude/scripts/km_fts5_ws.py` 를 씁니다.
만들어 두면 `/km:search` 가 본문·소제목 후보(`[fts]`)를 검색 후보에 더합니다. 발췌 한 줄(`[fts-snip]`)은 `KM_BODY_FTS_SNIPPET=on` 일 때만 나옵니다. 본문 색인에서 후보가 잡히면(GraphRAG 를 쓰지 않을 때) 답 끝 줄이 `검색: 로컬 본문 색인(FTS5) …` 로 나옵니다. 노트를 더하거나 고친 뒤에는 같은 `build` 명령을 다시 쳐야 새 내용이 반영됩니다. 화면에 보여 줄 때는 `build`·`status` 에 `--format lines` 를 붙이면 JSON 대신 한국어 몇 줄로 나오고, `build --exclude <볼트 기준 폴더>` 로 색인에서 뺄 폴더를 줄 수 있습니다. DB가 없거나 Claude Code 실행 전 셸에 `export KM_BODY_FTS=off` 를 두면 기존 검색 경로로 조용히 넘어갑니다. 자세한 사용법은 [docs/body-fts-search.md](docs/body-fts-search.md) 를 보세요.
`/km:index exclude`로 뺀 폴더 목록은 볼트 안 `km-config.json`의 `search.excludeDirs`에 저장돼요. 색인 캐시를 지워도 남고, 이 파일이 볼트와 함께 옮겨지면 다른 기기·다른 계정에서 열어도 검색이 그 폴더를 계속 빼요. `km-config.json`을 git에서 뺐다면 다른 기기에는 옮겨지지 않으니, 그 기기에서도 한 번 더 빼세요.
- **뺀 폴더는 KM의 검색과 저장에서 빠져요**(색인과 지도에서도요). Claude에게 그 폴더의 파일을 직접 열라고 하면 열려요. 비밀 자료를 지키는 기능이 아니에요.
- 연결 점검과 `/km:reform`은 뺀 폴더도 함께 봐요. 뺀 폴더의 노트 이름이 목록에 나오고, 정리 계획을 승인하면 그 노트도 옮겨지거나 고쳐질 수 있어요. 승인하기 전에 계획에 뺀 폴더가 있는지 확인하세요. 연결 점검이 저장한 보고서도 노트라서 나중에 검색에 나올 수 있고, 거기 적힌 뺀 노트의 이름이 보일 수 있어요.

**지난 대화도 같이 찾기(선택 · 다른 플러그인)**: 노트뿐 아니라 Claude Code와 나눈 지난 대화에서도 찾고 싶으면 [memory-bank](https://github.com/jung-wan-kim/memory-bank) 플러그인을 따로 깔아 두세요. KM에 들어 있지 않고 KM이 대신 깔지도 않지만, 깔려서 켜져 있으면 `/km:search`가 알아서 함께 찾아요(따로 이어 줄 것은 없어요).
```
/plugin marketplace add jung-wan-kim/memory-bank
/plugin install memory-bank@memory-bank-dev
```
깐 뒤 Claude Code를 새로 켜 2~3분 열어 두면 필요한 구성 요소가 깔리고, 그다음에 켤 때 지난 대화가 색인돼요. 답의 «🧠 메모리뱅크» 칸과 마지막 줄 끝의 `+ 메모리뱅크 …`로 확인하세요(`ok` = 찾음 · `준비 중` = 아직 색인 전 · `absent` = 안 깔림 · `꺼짐` = 꺼 둠).
지난 대화 조각이 처음 답에 들어갈 때 이 안내가 한 번 나와요: «지난 대화도 함께 찾습니다. 찾기는 내 PC 안에서 하고, 찾은 조각은 답을 쓸 때 Claude에게 전달됩니다. 메모리뱅크는 대화를 정리할 때도 Claude(Haiku)를 씁니다.» 그 뒤에 끄는 법이 내 컴퓨터의 실제 파일 경로로 붙어요.
- **깔기 전에 알아 둘 것**: memory-bank는 이 컴퓨터에 남은 Claude Code 대화를 모두 읽어 컴퓨터 안에 사본과 색인을 만들어요. 대화에 적은 비밀번호나 열쇠도 그대로 들어가요. 그 가운데 일부는 Claude에게 가요. ① `/km:search`가 찾은 조각(많아야 3건)은 답을 쓸 때 ② 지난 대화에서 뽑아 둔 결정은 글을 보낼 때마다(KM과 상관없이 memory-bank가 스스로 붙여요) ③ 대화 내용은 세션을 켜고 끌 때 정리하느라(Claude Haiku · 사용량을 조금 써요). `/km:index exclude`로 뺀 폴더는 노트 찾기에서만 빠져요. 그 폴더의 글을 이전 대화에서 다뤘으면 지난 대화 조각으로는 나올 수 있어요. 디스크는 1GB쯤 써요(1.10.0 기준).
- **끄기**: 플러그인을 끄거나 지우면 KM도 지난 대화를 읽지 않아요. 플러그인은 켜 둔 채 KM에서만 빼려면 `~/.config/km/km-config.json`(어느 폴더에서나 읽혀요. 한 폴더에서만 빼려면 그 폴더의 `km-config.json`)에 `"search": { "memoryBank": false }`를 적으세요. 그 파일이 없으면 `{ "search": { "memoryBank": false } }` 한 줄로 새로 만들면 돼요(위 ①만 멈춰요. ②와 ③까지 멈추려면 플러그인을 끄세요). 바로 찾지 말고 먼저 물어보게 하려면 `false` 대신 `"ask"`를 적으세요. `true`로 바꾸기 전에는 지난 대화를 부르지 않고 켜는 법만 알려 줘요.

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
받는 입력: 일반 웹 URL · YouTube · Threads/Instagram 포스트 · PDF · 한글(HWP·HWPX) 문서 · Word·Excel·PowerPoint 문서 · Notion 페이지 · 「vault 에 있는 것 종합해줘」. 한글 문서와 PDF 는 [kordoc](https://github.com/chrisryugj/kordoc) 으로 Markdown 변환을 거쳐 정리하고(PDF 는 쪽수·크기와 상관없이 늘 · 따로 묻지 않아요), 표가 복잡한 Excel/Word 문서도 기본 방법으로 잘 안 읽히면 kordoc 을 써요(아래 «한글 문서 변환 — kordoc»). 웹 페이지와 SNS 글은 깔려 있는 브라우저(Aside → ego lite)를 km 이 알아서 골라 열어요. 둘 다 없으면 Claude Code 내장 computer-use(맥에서 켜 둔 경우 · 화면에 떠 있는 페이지를 보기만 해요)나 기본 읽기(WebFetch)로 읽어요 — 브라우저 도구를 따로 설치하라고 하지 않아요. 처음엔 상세 수준·연결 강도 등을 물어보지만, `/km:setup` 인터뷰에서 만든 프로필(`_meta/USER-PROFILE.md`)이 있으면 그 값을 기본으로 잡고 확인만 받아요. 저장 전에 **품질 점검(중복·모순·누락 자동 검사)** 을 통과해야 하고, 관련 노트 링크가 실제로 들어갔는지도 검사합니다.

**결과는 어디에**: vault 안. 내가 쓴 글(원저자 = 본인)은 `Mine/` 아래, 남의 자료는 `Library/` 아래(예: 웹·YouTube 정리 → `Library/Zettelkasten/<주제>/`, 논문 → `Library/Papers/`). 끝나면 「처리 결과 보고」에 노트별 경로가 표로 나오고, 세션 기록이 `_km-log.md` 에 한 줄 남아요.

**자주 하는 실수**: PDF 를 미리 다른 도구로 바꿔서 넣는 것. 그럴 필요가 없어요 — PDF 를 그대로 넣으면 km 이 쪽수·크기와 상관없이 kordoc 으로 Markdown 으로 바꾼 뒤 정리해요(바꿀지 말지 묻지 않아요). kordoc 은 `npx` 로 실행하니 Node.js 가 깔려 있어야 해요. 변환이 실패하면 km 이 그 사실을 알리고 PDF 를 직접 읽어 이어 가요.

**에이전트 도구**: `knowledge-manager` 에이전트는 `tools:` 줄 없이 배포돼요 — 세션이 가진 도구를 그대로 물려받아요. 좁히고 싶으면 설치된 플러그인의 에이전트 파일에 `tools:` 줄을 적으세요. 플러그인을 업데이트하면 에이전트 파일이 새 버전으로 바뀌니, 업데이트한 뒤 다시 적어야 해요.

## `/km:setup` — 처음 설정 (= `/km:knowledge-manager-setup`)

**언제 쓰나**: 설치 직후 한 번. vault 경로를 바꾸고 싶을 때 다시 한 번. 두 이름은 같은 명령이에요(`setup` 이 짧은 별칭).

**치는 법**
```
/km:setup
```
순서대로 물어봐요: ① Obsidian 을 쓰는지 → ② vault 경로(안 쓰면 로컬 폴더 지정) → ③ 도구 연결(Obsidian·Notion 연결은 선택 · 브라우저 도구는 따로 설치하지 않아요) → ④ **프로필 인터뷰** 6가지(무슨 일을 어떻게 하는지 — 옵션 클릭이 아니라 대화로) → ⑤ 설정 파일 `km-config.json` 생성 → ⑥ vault 현관 문서 3종(`000-START-HERE/` 의 START-HERE · VAULT-STRUCTURE · MOC-Map) 생성.

**결과는 어디에**: 프로젝트 폴더에 `km-config.json`, vault 안에 `_meta/USER-PROFILE.md` 와 `000-START-HERE/` 문서 3개.

**자주 하는 실수**: Windows 경로를 역슬래시로 적기. `C:\Users\...` 가 아니라 `C:/Users/...` 예요.

**토큰이 든 파일은 커밋하지 않기**: 노션 토큰을 적은 `km-config.json`과 그 사본(`km-config.backup.*.json`), `.mcp.json`이 그래요. 이 파일이 든 폴더를 git으로 관리한다면 터미널에서 그 폴더로 이동해 이렇게 하세요.
1. `.gitignore`에 `km-config*.json`과 `.mcp*.json`을 한 줄씩 적어요(파일이 없으면 그 이름으로 새로 만들어요). 맥이면 `.DS_Store`도 적어 두세요. 안 적으면 이 파일이 새로 생겼을 때 `/km:reform apply`가 멈춰요.
2. 이미 커밋한 적이 있으면 그것만으로는 계속 커밋돼요. `git rm --cached km-config.json`을 실행하세요. 파일은 그대로 남고 git에서만 빠져요. 사본과 `.mcp.json`도 이름만 바꿔 똑같이 하면 돼요.
3. 고친 `.gitignore`까지 커밋해요. `git add .gitignore`를 실행한 다음 `git commit -m "토큰이 든 파일을 git에서 뺌"`을 실행하세요. 2번에서 뺀 것도 함께 커밋돼요.
4. 원격 저장소에 올린 적이 있으면 옛 커밋에 토큰이 남아 있어요. 노션에서 토큰을 새로 발급하세요.
- 이 폴더를 다른 기기에서도 git으로 받아 쓰면 그 기기에서 3번 커밋을 받을 때(`git pull`) 그 기기의 `km-config.json`과 `.mcp.json`이 지워져요. 받기 전에 그 기기의 두 파일을 바탕화면처럼 볼트 밖에 있는 폴더에 복사해 두고, 받은 뒤 원래 폴더에 되돌려 놓으세요. `km-config.json`이 없으면 뺀 폴더(`/km:index exclude`)의 노트와 꺼 둔 지난 대화(`memoryBank`)가 다시 검색에 나올 수 있어요.
- 그 기기에서 이 파일을 고친 적이 있으면 받기가 멈추고, git이 고친 것을 커밋하라고 말해요. 커밋하지 마세요. 먼저 볼트 밖에 복사해 둔 다음 터미널에서 `git checkout -- km-config.json`을 실행하고(`.mcp.json`을 고쳤으면 그 이름으로) 다시 받으세요. 받은 뒤 복사해 둔 파일을 되돌려 놓으면 돼요.
- 2번을 하기 전에 만든 태그나 커밋으로 되돌리면 `km-config.json`이 옛 내용으로 바뀌고 다시 git에 들어가요. 되돌리기 전에 볼트 밖에 사본을 두세요.
- 뺀 폴더 목록도 이 파일에 있어서 이제 git으로 옮겨지지 않아요. 폴더를 새로 빼면 다른 기기에서도 한 번 더 빼세요.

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
`apply`를 치기 전에 먼저 볼트를 커밋하세요. 커밋하지 않은 것이 있으면 시작하지 않아요.

`plan`(인자 없이 쳐도 같음)은 **계획서만** 만들고 노트는 건드리지 않아요. `move`·`frontmatter`·`links`는 그 유형만 담는 plan 단축이에요. `apply`는 계획서 파일을 인자로 받아요. 커밋하지 않은 것(새로 만든 노트 포함)이 있으면 무엇이 남았는지 알려 주고, 없으면 git 태그(`km-reform-pre-<시각>`)를 남긴 뒤 시작해요. git이 무시하는 노트(`.gitignore`에 적힌 것)는 정리하지 않아요. 옮길 자리에 같은 이름의 노트가 있으면 옮기지 않고 이름을 보여 줘요. 끝나면 정리 전 노트가 모두 있는지 세어 알려 줘요. `check`는 링크가 깨지지 않았는지 보는 게이트예요.

**결과는 어디에**: `_meta/REFORM-PLAN-<시각>.md`(계획서) · `_meta/REFORM-REPORT-<시각>.md`(적용 결과). 되돌리기는 `git -C <vault> reset --hard km-reform-pre-<시각>`(정리를 시작한 뒤에 새로 쓰거나 고친 것도 함께 사라져요). 그러니 정리하는 동안에는 노트를 고치지 마세요. Claude에게 되돌려 달라고 하면 사라지는 노트와 정리하는 동안 내용이 바뀐 노트를 먼저 보여 주고, 그래도 되돌릴지 언제나 물어봐요.

**자주 하는 실수**: vault가 git 저장소가 아니거나 커밋하지 않은 노트가 있으면 `apply`가 멈춰요. 먼저 `git -C <vault> init`을 하고 지금 노트를 커밋하세요. 노션 토큰을 적은 `km-config.json`은 커밋하지 말고 `.gitignore`에 적으세요(방법은 위 `/km:setup`의 «토큰이 든 파일은 커밋하지 않기»).

## `/km:bulk` — 폴더째 일괄 저장 (계획 표 먼저, 넣기는 확인 뒤)

**언제 쓰나**: 한 폴더에 쌓아 둔 원본 자료(`.md` `.txt` `.pdf`)를 노트로 한꺼번에 넣고 싶을 때. 파일마다 서브에이전트(따로 도는 일꾼 에이전트 `bulk-worker`) 하나가 노트 하나를 써요 — 한 번에 최대 4개씩 함께.

**치는 법**
```
/km:bulk ~/자료폴더 --plan
/km:bulk ~/자료폴더
```
`--plan`은 어떤 파일을 넣고 어떤 파일을 왜 건너뛰는지 **표만** 보여 주고 아무것도 쓰지 않아요. `--plan` 없이 치면 같은 표를 보여 준 뒤 «표대로 넣기 · 일부만 · 멈추기»를 한 번 물어보고(고르는 창은 이것 하나 — 정리 방식은 프로필이나 기본값으로 정해 표 아래에 한 줄로 보여 줘요), 고르면 일꾼들이 파일마다 노트를 만들어요(Agent 도구가 없는 환경은 하나씩 차례로). 숨김 파일·링크·빈 파일·20MB 넘는 파일·그 밖의 종류는 건너뛰고 까닭을 적어요. 파일이나 하위 폴더 이름에 `$` · 백틱 · 큰따옴표 · 역슬래시 · 줄바꿈이 든 것도 건너뛰니, 이름을 바꾼 뒤 다시 실행하면 돼요.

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
인자 없이 치면 `doctor`(진단 + 처방) — 처음이면 여기부터 시작하세요. `build`는 인덱스 구축(엔진이 없으면 설치 명령을 보여 주고 실행 여부를 물어요), `heal`은 1회 수리, `auto`는 1시간마다 감시·자가치유하는 데몬을 켜요. `auto`는 `.team-os` 배치에서만 돼요. 설치 스크립트로 설치한 경우에는 아직 쓸 수 없어요(서버가 꺼졌으면 `/km:tofugraph serve`). `guard-set`은 노트를 일부러 줄인 뒤 기준선을 다시 잡을 때만 쓰세요.

**결과는 어디에**: 검색 인덱스와 서버 상태. 노트 파일은 건드리지 않아요. 진단 결과는 채팅에 요약돼요([FAIL]/[WARN] 이면 처방 줄이 같이 나옴).

**자주 하는 실수**: 디스크 부족·OS 업데이트 경고까지 이 도구가 고쳐 주길 기대하기. 그런 건 보고만 하고 자동으로 지우지 않아요.

## `/km:km-update` — 플러그인 업데이트

**언제 쓰나**: 새 버전을 받을 때.
- 마켓에서 설치했으면(위 «설치»대로) 터미널에서 아래 두 줄을 차례로 실행하고 Claude Code를 다시 켜세요. `tofukyung-plugins` 마켓에서 설치했으면 두 줄의 `knowledge-manager` 자리에 `tofukyung-plugins`를 적어요. 이 명령을 치면 맞는 두 줄을 알려 주고, 아무것도 바꾸지 않아요.
  ```
  claude plugin marketplace update knowledge-manager
  claude plugin update km@knowledge-manager
  ```
- 저장소를 클론해 쓰면 이 명령이 vault 경로 설정을 잃지 않고 갱신해요. 아래는 이 경우의 설명이에요.

**치는 법**
```
/km:km-update
```
뒤에서 `bash scripts/km-update.sh` 가 ① 잠긴 설정 파일 해제 → ② 템플릿 복원 → ③ `git pull` → ④ vault 경로 재적용 → ⑤ 다시 잠금 순으로 돌아요.

**결과는 어디에**: 플러그인 폴더 자체가 최신이 되고, `km-config.json` 의 vault 경로가 스킬 파일에 다시 적용돼요.

**자주 하는 실수**: 플러그인 파일을 손으로 고쳐 둔 채 실행하면 「Uncommitted changes detected」로 멈춰요. 변경을 stash 하거나 커밋한 뒤 다시 치세요. vault 경로를 **바꾸려는** 거면 이 명령이 아니라 `/km:setup` 재실행이에요.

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

- **도구 연결 확인**: `claude mcp list` 로 obsidian 서버가 보이는지 확인. Antigravity 는 Agent 패널 → ⋯ → MCP Servers 에서 Refresh.
- **설정 파일 위치**: 플러그인 설정은 프로젝트의 `km-config.json` 이 기준 파일. MCP 등록은 Claude Code CLI = `~/.claude.json`(user 스코프) · Claude Desktop = `%APPDATA%\Claude\claude_desktop_config.json` · Antigravity = `~/.gemini/antigravity/mcp_config.json`.
- **검색이 자꾸 텍스트 검색으로 떨어질 때**: `/km:tofugraph` 로 진단. GraphRAG 서버 주소는 `km-config.json` 의 `linking.semantic_adapter.endpoint`(기본 `http://127.0.0.1:8400`).
- **링크 가중치·MOC 게이트**: `km-config.json` 의 `linking.scheme`(`"v2"` 기본) · `linking.mocGate`(`"auto"` 기본 / `"confirm"` = 후보 1개 확인). 예시는 `km-config.example.json`.

## 한글 문서 변환 — kordoc

km 은 한글(HWP·HWPX) 문서와 PDF 를 Markdown 으로 바꿀 때(PDF 는 쪽수·크기와 상관없이 늘), 그리고 표가 복잡한 Excel/Word 문서가 기본 방법으로 잘 안 읽힐 때 **[kordoc](https://github.com/chrisryugj/kordoc)** 을 써요. km 저장소에는 kordoc 코드를 복사하거나 고쳐 넣지 않았어요. 변환할 때마다 원본 패키지([npm `kordoc`](https://www.npmjs.com/package/kordoc))의 최신판을 확인해 그대로 실행해요(`npx -y kordoc@latest` · 새 판이 나왔을 때만 내려받아요).

- 글자 인식(OCR)도 kordoc 이 맡아요 — 이미지 파일은 OCR 이 자동으로 적용되고, 글자가 안 뽑히는 스캔 PDF 는 km 이 `--ocr-mode on` 을 붙여 한 번 더 돌려요(수식은 `--formula-ocr`). 따로 깔아야 하는 OCR 도구는 없어요.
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
| `/km:search-q` · `/km:search-d` · `/km:search-w` | `/km:search` with the mode fixed — quick (up to 3 evidence notes) · deep (up to 8) · wide (up to 20) | `/km:search-d compare prompt techniques` |
| `/km:knowledge-manager` | Turns a link, PDF, or video into a note and saves it to your vault | `/km:knowledge-manager https://example.com/article` |
| `/km:setup` (= `/km:knowledge-manager-setup`) | One-time setup: vault path, tools, your profile | `/km:setup` |
| `/km:interview` | A consultation on how to structure your vault → one design document | `/km:interview` |
| `/km:reform` | Bulk changes to folders, frontmatter, and links (plan first) | `/km:reform plan` |
| `/km:bulk` | Files a whole folder of source material (md, txt, pdf) as notes in one go (plan table first) | `/km:bulk ~/sources --plan` |
| `/km:tofugraph` | Installs, checks, and repairs the GraphRAG search engine | `/km:tofugraph` |
| `/km:index` | Shows, rebuilds, or excludes folders from the local body index (SQLite) that search uses without a server — no LLM calls | `/km:index status` |
| `/km:km-update` | Tells you the update command. If you use a clone of the repository, pulls the latest version and re-applies your vault settings | `/km:km-update` |
| `/km:tiro` | Imports Tiro meeting records (summary + transcript) into your vault — now, by date range / picked notes, or on a schedule with no LLM calls (guide in Korean: `docs/tiro-import.md`) | `/km:tiro setup` |

### Suggested command without typing it (auto-routing)
In Claude Code, a plain request also gets **one** matching `/km:` command suggested to Claude. For example: "list all my notes on trip planning" → `/km:search-w` · "save this to my vault <link>" → `/km:knowledge-manager` · "km q machine learning" → `/km:search-q`.
- It only suggests; it never runs the command. Without a vault word (vault · km · my notes) it suggests nothing, and it ignores text inside quotes or code, "how does it work?" questions, web or code searches, distances like `5km`, and bot messages (`sender_is_bot`).
- Write commands are suggested carefully: `/km:bulk` up to the plan table, `/km:reform` up to plan/check only (never apply). `/km:setup` and `/km:km-update` run only after you confirm.
- Turn it off with `KM_AUTO_ROUTE=off`, or `"routing": {"auto": false}` in `km-config.json`.
- Word table = `scripts/km_route_words.json` (Korean · English) · detector = `scripts/km_route_detect.py` (Python standard library only · no network, no vault reads) · hook = `hooks/hooks.json` (macOS · Linux · Windows). Where hooks are not available (Codex and others, or a project-only install without the plugin), the trigger words in each command description guide the choice.

## `/km:search` — Search Your Vault

**When to use it**: When you think "I wrote that down somewhere." You don't need the note's title — ask a question.

**How to type it**
```
/km:search What is MCP?
/km:search --deep compare prompt engineering techniques
/km:search --quick obsidian shortcuts
```
To pick the mode yourself, use the three short commands. They run in that mode whatever the question looks like, with a cap on how many evidence notes are read.
```
/km:search-q obsidian shortcuts                  # quick (QUICK) · up to 3 evidence notes
/km:search-d compare prompt engineering techniques # deep (DEEP) · up to 8
/km:search-w list every meeting note             # wide (WIDE) · up to 20
```
Each one calls `/km:search` with the mode fixed, so the search order and answer format are the same. `/km:search-d` stops at 8 notes even when evidence is still missing and does not move up to the wide mode (plain `/km:search` may move from deep to wide).
The 3 · 8 · 20 read limits are instructions the command text gives Claude; no tool blocks a read past that number. The only count fixed by the mode is how many candidates are requested from the search server (5 · 10 · 20); the local candidate list is not cut by mode.
`search.graphrag: false` in `km-config.json` works the same way. The search procedure tells Claude to skip the search server, and the procedure's own blocks and the rule-lookup script do not contact it. It is not a tool-level block, though: if Claude skips the procedure and calls the configured server address directly, nothing stops that request (seen once in 200 public test questions).

With no flag, the command picks a mode from the shape of your question: one to three keywords or a "what is X?" question gets QUICK (a direct answer in 3–5 lines); a full sentence or a "compare / how to / difference" question gets DEEP (a structured analysis plus the surrounding link context). Add `--no-moc` to skip MOC notes (Maps of Content — index notes) and search only atomic notes. The search engine is chosen for you: GraphRAG server (if installed) → Obsidian CLI → Obsidian MCP → plain text search, falling through whenever a stage is missing.

**Where the result goes**: Only into the chat reply. This command is **read-only** — it never creates or edits a note. The last line of the reply, `검색: <tier> …`, tells you which engine answered.

**Local body index (optional · no extra install)**: To let `/km:search` also find candidates by full note body and H2/H3 sections, build a local SQLite FTS5 index of your vault with Python's built-in `sqlite3`. By default the database lives in a local cache folder outside your vault, so it stays out of git (if you pass `--db`, choose a path outside your vault and repository). Inside Claude Code, `/km:index rebuild` builds or refreshes it in one command (`/km:index status` checks it, `/km:index exclude add <folder>` leaves a folder out). To build it directly from a terminal instead, for a plugin install run these three lines (these commands are for Bash; native Windows PowerShell has not been verified yet):
```bash
KM_FTS="$(find "$HOME/.claude/plugins/cache" -name km_fts5_ws.py -path '*knowledge-manager/km/*' 2>/dev/null | sort -V | tail -1)"
[ -f "$KM_FTS" ] || KM_FTS="$(find "$HOME/.claude/plugins/cache" -name km_fts5_ws.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
if [ -f "$KM_FTS" ]; then python3 -I -B "$KM_FTS" build --vault "/path/to/your/vault"; else echo "km_fts5_ws.py not found — run claude plugin marketplace update knowledge-manager, then claude plugin update km@knowledge-manager, to install 1.8.18+ and try again"; fi
```
Cloned repo: use `scripts/km_fts5_ws.py`. Project install (`install-to-project.sh`): use `.claude/scripts/km_fts5_ws.py`.
Once built, `/km:search` adds body and section candidates (`[fts]` lines). One-line excerpts (`[fts-snip]`, snippet body capped at 160 UTF-8 bytes) appear only when `KM_BODY_FTS_SNIPPET=on` is set in the shell environment before starting Claude Code. When GraphRAG is not active and the local index finds hits, the reply footer reports `검색: 로컬 본문 색인(FTS5) …`. Re-run the `build` command after adding or editing notes. For screen demos, add `--format lines` to `build` and `status` for a few readable Korean lines instead of JSON, and use `build --exclude <vault-relative folder>` (repeatable) to keep folders out of the index. With no database, or with `export KM_BODY_FTS=off` set before starting Claude Code, search quietly falls back to the usual engines. Details (Korean): [docs/body-fts-search.md](docs/body-fts-search.md).
Folders left out with `/km:index exclude` are saved in the vault's own `km-config.json` (`search.excludeDirs`). The list is still there after the index cache is deleted, and when this file moves with the vault, those folders stay out of search on another machine or account too. If you keep `km-config.json` out of git, it does not reach your other machine, so leave the folders out there as well.
- **Left-out folders stay out of KM's search and saving** (and out of the index and the maps). If you ask Claude to open a file in such a folder directly, it opens. This is not a way to protect secrets.
- The link audit and `/km:reform` still look at left-out folders. Names of notes in them appear in the lists, and if you approve a plan those notes can be moved or edited too. Check the plan for left-out folders before you approve it. The report the link audit saves is also a note, so it can come up in a later search and show the names of left-out notes written in it.

**Past conversations too (optional · separate plugin)**: To search your past Claude Code conversations as well as your notes, install the [memory-bank](https://github.com/jung-wan-kim/memory-bank) plugin yourself. KM neither contains it nor installs it for you, but once it is installed and turned on, `/km:search` finds and uses it on its own — there is nothing to connect.
```
/plugin marketplace add jung-wan-kim/memory-bank
/plugin install memory-bank@memory-bank-dev
```
After installing, start Claude Code again and leave it open for two or three minutes so its parts can install; your past conversations are indexed the next time you start it. Check the «🧠 메모리뱅크» section of an answer and the end of its last line, `+ 메모리뱅크 …` (`ok` = searched · `준비 중` = not indexed yet · `absent` = not installed · `꺼짐` = turned off).
The first time a piece of a past conversation goes into an answer, you see one note (in Korean) that says: past conversations are searched too; the search runs on your PC and the pieces it finds are passed to Claude when it writes the answer; memory-bank also uses Claude (Haiku) to tidy up conversations. It ends with how to turn this off, naming the actual file on your computer.
- **Before you install it**: memory-bank reads every Claude Code conversation on this computer and keeps a copy and an index of them on the computer. Passwords or keys typed into a conversation are copied as they are. Some of it goes to Claude: (1) the pieces `/km:search` finds (three at most) when an answer is written, (2) decisions taken from past conversations with every message you send (memory-bank adds these by itself, with or without KM), (3) conversations when a session starts or ends, to tidy them up (Claude Haiku, a little of your usage). Folders left out with `/km:index exclude` are left out of note search only: if a conversation once quoted a note from such a folder, that piece can still come up. It takes about 1 GB of disk (as of 1.10.0).
- **Turning it off**: when the plugin is disabled or uninstalled, KM stops reading past conversations too. To keep the plugin but leave it out of KM, put `"search": { "memoryBank": false }` in `~/.config/km/km-config.json` (read from every folder; for one folder only, use the `km-config.json` in that folder). If that file does not exist, create it with this one line: `{ "search": { "memoryBank": false } }`. This stops (1) only; to stop (2) and (3) as well, disable the plugin. To be asked first, write `"ask"` instead of `false`. Until you change it to `true`, past conversations are not searched and KM only tells you how to turn them on.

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
Accepted input: ordinary web URLs · YouTube · Threads/Instagram posts · PDF · Korean word-processor (HWP, HWPX) files · Word, Excel, and PowerPoint documents · Notion pages · "synthesize what's already in my vault". HWP/HWPX files and PDFs are converted to Markdown with [kordoc](https://github.com/chrisryugj/kordoc) first (PDFs always, whatever the page count or file size, without asking); Excel/Word files with complex tables also go through kordoc when the default reader can't handle them well (see "Korean Document Conversion — kordoc" below). Web pages and social posts are opened with whichever browser is installed (Aside → ego lite) — km picks it by itself. With neither, it reads through Claude Code's built-in computer-use (on a Mac where you turned it on; it only looks at a page already on screen) or a plain fetch (WebFetch); it never asks you to install a browser tool. The first time, it asks about detail level and how strongly to link; once the `/km:setup` interview has produced a profile (`_meta/USER-PROFILE.md`), those answers become defaults and you only confirm. Before saving, the draft must pass a **quality check** (automatic detection of duplicates, contradictions, and gaps) and a check that links to related notes were actually written in.

**Where the result goes**: Into your vault. Material you authored yourself goes under `Mine/`; everything else under `Library/` (for example, web and YouTube notes → `Library/Zettelkasten/<topic>/`, papers → `Library/Papers/`). When it finishes, a "processing report" lists every note with its path, and one line is appended to `_km-log.md`.

**Common mistake**: Converting a PDF with another tool before feeding it in. You don't need to — pass the PDF as it is, and km converts it to Markdown with kordoc whatever the page count or file size, then builds the note (it doesn't ask whether to convert). kordoc runs through `npx`, so Node.js must be installed. If the conversion fails, km tells you and carries on by reading the PDF directly.

**Agent tools**: The `knowledge-manager` agent ships without a `tools:` line — it inherits the tools your session has. To narrow them, add a `tools:` line to the agent file in your own install. Updating the plugin replaces the agent file with the new version, so add the line again after each update.

## `/km:setup` — First-Time Setup (= `/km:knowledge-manager-setup`)

**When to use it**: Once, right after installing. Again whenever you want to change the vault path. The two names run the same command (`setup` is the short alias).

**How to type it**
```
/km:setup
```
It asks, in order: ① whether you use Obsidian → ② your vault path (or a local folder if you don't) → ③ tool connections (Obsidian and Notion are optional; no browser tool is installed) → ④ a **profile interview** of six questions about how you work (a conversation, not multiple-choice) → ⑤ generation of the config file `km-config.json` → ⑥ three "front door" documents for the vault (`000-START-HERE/`: START-HERE · VAULT-STRUCTURE · MOC-Map).

**Where the result goes**: `km-config.json` in your project folder; `_meta/USER-PROFILE.md` and the three `000-START-HERE/` documents in your vault.

**Common mistake**: Writing a Windows path with backslashes. Use `C:/Users/...`, not `C:\Users\...`.

**Keep files with tokens out of git**: that means a `km-config.json` that holds your Notion token, its copies (`km-config.backup.*.json`), and `.mcp.json`. If git tracks the folder they are in, go to that folder in a terminal and do this.
1. Add `km-config*.json` and `.mcp*.json` to `.gitignore`, one per line (create the file if there isn't one). On a Mac, add `.DS_Store` too; otherwise a new one can stop `/km:reform apply`.
2. If the file was ever committed, that alone does not stop it from being committed again. Run `git rm --cached km-config.json`. The file stays; git just stops tracking it. Do the same for the copies and `.mcp.json`.
3. Commit, including the changed `.gitignore`: run `git add .gitignore`, then `git commit -m "Keep token files out of git"`. What you removed in step 2 goes into the same commit.
4. If you ever pushed it, the token is still in the old commits. Issue a new token in Notion.
- If you also use this folder on another machine through git, pulling the commit from step 3 on that machine (`git pull`) deletes its `km-config.json` and `.mcp.json`. Before you pull, copy both files on that machine to a folder outside the vault, such as the desktop, and put them back afterwards. Without `km-config.json`, notes in left-out folders (`/km:index exclude`) and past conversations you turned off (`memoryBank`) can show up in searches again.
- If the file was edited on that machine, the pull stops and git tells you to commit your changes. Don't commit them. First copy the file outside the vault, then run `git checkout -- km-config.json` in a terminal (use `.mcp.json` if that is the one you edited) and pull again. Afterwards, put the copy back.
- If you roll back to a tag or commit made before step 2, `km-config.json` goes back to its old content and is tracked again. Keep a copy outside the vault before you roll back.
- The list of left-out folders is in this file, so git no longer carries it. When you leave out another folder, do the same on your other machine.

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
Commit your vault before you type `apply`. It does not start while anything is uncommitted.

`plan` (also the default with no argument) writes **only a plan** and touches no notes. `move`, `frontmatter`, and `links` are shortcuts for a plan limited to that one kind of change. `apply` takes the plan file as its argument. If anything is uncommitted (new notes included) it tells you what is left; otherwise it saves a git tag (`km-reform-pre-<timestamp>`) and begins. It leaves alone the notes git ignores (those listed in `.gitignore`). If a note with the same name is already in the target folder, it does not move the note and shows you the name. When it finishes, it counts whether every note from before is still there and tells you. `check` is the gate that verifies no links were broken.

**Where the result goes**: `_meta/REFORM-PLAN-<timestamp>.md` (the plan) and `_meta/REFORM-REPORT-<timestamp>.md` (what was applied). To roll back: `git -C <vault> reset --hard km-reform-pre-<timestamp>` (anything you wrote or edited after the reform started goes away too). So don't edit notes while a reform is running. If you ask Claude to roll back, it first shows which notes would disappear and which notes changed during the reform, and always asks whether to go ahead.

**Common mistake**: Running `apply` on a vault that isn't a git repository, or with uncommitted notes — it stops. Run `git -C <vault> init` and commit your current notes first. Do not commit a `km-config.json` that holds your Notion token: list it in `.gitignore` (see «Keep files with tokens out of git» under `/km:setup`).

## `/km:bulk` — File a Whole Folder (Plan Table First, Filing After You Confirm)

**When to use it**: When a folder of source material (`.md`, `.txt`, `.pdf`) should become notes in one go. Each file is handed to its own subagent (a separate worker agent, `bulk-worker`) that writes one note — up to 4 at once.

**How to type it**
```
/km:bulk ~/sources --plan
/km:bulk ~/sources
```
`--plan` shows **only a table** — which files would go in and which are skipped, with the reason — and writes nothing. Without `--plan` it shows the same table, asks once "file as listed · only some · stop" (the only question — the note style comes from your profile or the defaults and is shown as one line under the table), and then the workers turn the files into notes (one by one where the Agent tool is unavailable). Hidden files, links, empty files, files over 20 MB and other file types are skipped, each with its reason. Files whose name (or subfolder name) contains `$`, a backtick, a double quote, a backslash or a line break are skipped too — rename them and run the command again.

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
With no argument it runs `doctor` (diagnosis plus a fix for each problem) — start here. `build` constructs the index (if the engine isn't installed, it shows the install command and asks before running it), `heal` is a one-time repair, and `auto` installs a daemon that watches and self-heals every hour. `auto` works only with the `.team-os` layout. It is not available yet when you set the server up with the installer script (if the server is off, run `/km:tofugraph serve`). `guard-set` resets the baseline only after you've deliberately removed notes.

**Where the result goes**: The search index and server state. Note files are never touched. Diagnosis is summarized in chat; any [FAIL] or [WARN] item comes with its fix line.

**Common mistake**: Expecting it to fix low-disk or OS-update warnings too. Those are reported only — nothing is deleted automatically.

## `/km:km-update` — Update the Plugin

**When to use it**: When you want the latest version.
- If you installed from a marketplace (as in "Install" above), run these two lines in a terminal, in order, and restart Claude Code. If you used the `tofukyung-plugins` marketplace, write `tofukyung-plugins` in place of `knowledge-manager` in both lines. This command prints the right two lines for you and changes nothing.
  ```
  claude plugin marketplace update knowledge-manager
  claude plugin update km@knowledge-manager
  ```
- If you use a clone of the repository, this command updates it without losing your vault-path settings. The rest of this section is about that case.

**How to type it**
```
/km:km-update
```
It runs `bash scripts/km-update.sh`, which ① unlocks the protected config files → ② restores the templates → ③ runs `git pull` → ④ re-applies your vault path → ⑤ locks the files again.

**Where the result goes**: The plugin folder itself is updated, and the vault path from `km-config.json` is re-applied to the skill files.

**Common mistake**: Running it while plugin files you edited by hand are still uncommitted — it stops with "Uncommitted changes detected". Stash or commit first, then re-run. If what you want is to **change** the vault path, re-run `/km:setup` instead.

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

- **Check tool connections**: `claude mcp list` should show the obsidian server. In Antigravity: Agent panel → ⋯ → MCP Servers → Refresh.
- **Where the config files live**: Plugin settings are in `km-config.json` in your project — that's the reference file. MCP registrations: Claude Code CLI = `~/.claude.json` (user scope) · Claude Desktop = `%APPDATA%\Claude\claude_desktop_config.json` · Antigravity = `~/.gemini/antigravity/mcp_config.json`.
- **Search keeps falling back to text search**: Run `/km:tofugraph` for a diagnosis. The GraphRAG server address is `linking.semantic_adapter.endpoint` in `km-config.json` (default `http://127.0.0.1:8400`).
- **Link weights and the MOC gate**: In `km-config.json`, `linking.scheme` (`"v2"` by default) and `linking.mocGate` (`"auto"` by default; `"confirm"` proposes one candidate and asks). See `km-config.example.json` for examples.

## Korean Document Conversion — kordoc

km uses **[kordoc](https://github.com/chrisryugj/kordoc)** to turn Korean word-processor files (HWP, HWPX) and PDFs into Markdown (PDFs always, whatever the page count or file size), and also for Excel/Word files with complex tables when the default reader can't handle them well. The km repository does not copy or modify kordoc's code. Each conversion runs the latest version of the original package ([npm `kordoc`](https://www.npmjs.com/package/kordoc)) as-is (`npx -y kordoc@latest` — npx downloads it only when a newer version is out).

- kordoc also does the text recognition (OCR): image files get OCR automatically, and for a scanned PDF with no extractable text km runs it once more with `--ocr-mode on` (`--formula-ocr` for formulas). There is no separate OCR tool to install.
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
