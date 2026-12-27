# Knowledge Manager 자세한 안내 (한국어)

> [← README로 돌아가기](../README.md) · [변경 기록](../CHANGELOG.md)

이 문서는 Knowledge Manager(KM)의 모든 명령어와 옵션, 안전 수칙, 문제 해결 방법을 자세히 정리한 안내서예요. 일반 사용자용 안내가 앞에 있고, 저장소 클론·CLI·설정 키 등 **개발자용 안내**는 뒤쪽 절에 따로 묶어 두었어요.

---

## 목차

- [설치와 업데이트](#설치와-업데이트)
- [명령을 안 쳐도 알맞은 명령을 권해요(자동 추천)](#명령을-안-쳐도-알맞은-명령을-권해요자동-추천)
- [`/km:search` — vault 검색](#kmsearch--vault-검색)
- [`/km:knowledge-manager` — 자료를 노트로 정리](#kmknowledge-manager--자료를-노트로-정리)
- [`/km:setup` — 처음 설정](#kmsetup--처음-설정)
- [`/km:interview` — 지식관리 설계 상담](#kminterview--지식관리-설계-상담)
- [`/km:reform` — 대량 변형 (계획서 먼저, 적용은 따로)](#kmreform--대량-변형-계획서-먼저-적용은-따로)
- [`/km:bulk` — 폴더째 일괄 저장 (계획 표 먼저, 넣기는 확인 뒤)](#kmbulk--폴더째-일괄-저장-계획-표-먼저-넣기는-확인-뒤)
- [`/km:tofugraph` — 검색 엔진(GraphRAG) 운영](#kmtofugraph--검색-엔진graphrag-운영)
- [`/km:km-update` — 플러그인 업데이트](#kmkm-update--플러그인-업데이트)
- [저장 방식](#저장-방식)
- [한글 문서 변환 — kordoc](#한글-문서-변환--kordoc)
- [문제 해결](#문제-해결)
- [개발자용 안내](#개발자용-안내)

---

## 설치와 업데이트

Claude Code 안에서 아래 세 줄을 순서대로 치면 끝이에요.

```text
/plugin marketplace add treylom/tofukyung-plugins
/plugin install km@tofukyung-plugins
/km:setup
```

세 번째 줄 `/km:setup`이 vault 경로·도구 설치·「당신은 어떤 사람인가」 인터뷰를 차례로 물어봐요. **vault 경로를 모르면**: Obsidian 앱 → 좌측 하단 ⚙️(설정) → 「파일 및 링크」 → 상단 「Vault 경로」를 복사하세요. Windows는 역슬래시(`\`) 대신 슬래시(`/`)로 적어요(`C:/Users/...`).

플러그인을 새 버전으로 올릴 때는 터미널에서 아래 두 줄을 차례로 실행하고 Claude Code를 다시 켜세요. 전에 `km@knowledge-manager`로 설치했으면 두 줄의 `tofukyung-plugins` 자리에 `knowledge-manager`를 적어요.

```bash
claude plugin marketplace update tofukyung-plugins
claude plugin update km@tofukyung-plugins
```

**자동 업데이트를 켜 두면** 이 두 줄을 직접 치지 않아도 돼요. `/plugin` → **Marketplaces** → **tofukyung-plugins** → **Turn on auto-update**를 고르세요. 같은 마켓에서 설치한 다른 플러그인도 함께 업데이트돼요.

### 옛 마켓에서 옮기기

전에 `/plugin install km@knowledge-manager`로 설치했으면 옮기지 않아도 돼요. 그 마켓에서도 새 버전을 계속 받아요. 다른 플러그인과 한곳에서 관리하고 싶을 때만 옮기세요. Claude Code를 끄고 터미널에서 아래 세 줄을 차례로 실행한 뒤 다시 켜면 돼요.

```bash
claude plugin uninstall km@knowledge-manager
claude plugin marketplace add treylom/tofukyung-plugins
claude plugin install km@tofukyung-plugins
```

- 노트, 셋업한 설정, 검색 색인은 플러그인 폴더 밖에 있어서 그대로예요. `/km:setup`을 다시 하지 않아도 돼요.
- 첫 줄을 빼먹지 마세요. 두 마켓의 KM을 함께 켜 두면 새로 설치한 것이 아니라 옛 마켓의 KM이 쓰일 수 있어요. 이미 둘 다 설치했으면 첫 줄만 실행하세요.
- 자동 업데이트는 마켓마다 따로 켜요. 전에 켜 두었어도 옮긴 뒤 위의 방법으로 한 번 더 켜세요. 옛 마켓에서 이미 답했으면 `/km:km-update`가 다시 묻지 않아요.

---

## 명령을 안 쳐도 알맞은 명령을 권해요(자동 추천)

Claude Code에서는 말로 부탁해도 알맞은 `/km:` 명령 **하나**를 Claude에게 권해요. 예: 「볼트에서 여행 계획 노트 전부 보여줘」 → `/km:search-w` · 「이 글 볼트에 저장해줘 <링크>」 → `/km:knowledge-manager` · 「km q 머신러닝」 → `/km:search-q`.

- 권하기만 하고 직접 실행하지 않아요. 볼트·km·내 노트 같은 말이 없으면 권하지 않고, 따옴표·코드 안의 글, 「어떻게 동작해?」 같은 설명 질문, 웹·코드 검색, `5km` 같은 거리, 봇이 쓴 글(`sender_is_bot`)에는 반응하지 않아요.
- 쓰기 명령은 조심해서 권해요: `/km:bulk`는 계획 표까지, `/km:reform`은 계획·점검까지만(적용은 권하지 않음 · 노트가 검색에 안 나올 때는 `find`를 권하고, 노트는 고르신 뒤에만 고침), `/km:setup`·`/km:km-update`는 확인을 받은 뒤에 실행해요.
- 끄기: 환경 변수 `KM_AUTO_ROUTE=off`, 또는 `km-config.json`에 `"routing": {"auto": false}`.
- 볼트·내 노트 같은 말이 없는 질문에도 노트를 먼저 찾게 하려면 `/km:setup search-first on`을 한 번 하세요(처음에는 꺼짐 · 켜기 권장 · 끄기는 `off`).
- 훅이 없는 환경(Codex 등 · 플러그인 없이 프로젝트에만 설치한 경우)에서는 각 명령 설명에 적힌 낱말로 고르게 돼요. (내부 훅·스크립트 구성은 아래 [개발자용 안내](#자동-추천-훅-구조)를 보세요.)

---

## `/km:search` — vault 검색

**언제 쓰나**: 「그거 어디 적어 뒀더라」 싶을 때. 노트 이름을 몰라도 질문으로 찾아요.

**치는 법**
```text
/km:search MCP란?
/km:search --deep 프롬프트 엔지니어링 기법 비교
/km:search --quick 옵시디언 단축키
```

모드를 직접 고르고 싶으면 짧은 명령 셋을 쓰세요. 질문 모양과 상관없이 그 모드로만 돌고, 근거 노트를 읽는 수에 상한이 있어요.

```text
/km:search-q 옵시디언 단축키              # 빠른 검색(QUICK) · 근거 노트 3개까지
/km:search-d 프롬프트 엔지니어링 기법 비교   # 깊은 검색(DEEP) · 8개까지
/km:search-w 회의 기록 전부 목록            # 넓은 검색(WIDE) · 20개까지
```

세 명령은 `/km:search`를 그 모드로 고정해 부르는 것이라 검색 순서·답 형식은 같아요. `/km:search-d`는 근거가 모자라도 8개에서 멈추고 넓은 검색으로 넘어가지 않아요(`/km:search`는 깊은 검색에서 넓은 검색으로 넘어갈 수 있어요).

읽기 상한 3·8·20은 명령 지침이 Claude에게 주는 지시예요. 도구가 그 수를 넘는 읽기를 막지는 않아요. 모드에 따라 수가 정해지는 것은 검색 서버에 요청하는 후보 수(5·10·20개)뿐이고, 로컬 검색 후보 목록은 모드로 잘리지 않아요.

`km-config.json`의 `search.graphrag: false`도 같아요. 셋업한 폴더, 볼트의 맨 위 폴더, `~/.config/km` 어디에 적어도 되고, 어느 폴더에서 검색해도 꺼 둔 것을 알아봐요. 다만 볼트의 맨 위 폴더가 아닌 곳에 적었는데 볼트 폴더의 이름을 바꾸거나 옮기면 알아보지 못해요. 그때는 그 설정 파일이 있는 폴더에서 `/km:setup`을 다시 하세요. 설정에는 볼트의 하위 폴더를 적어 두고 찾을 때 볼트 전체를 지정해도 알아보지 못해요. 볼트가 둘 이상이면 찾는 볼트의 설정만 따라요. 검색 절차는 검색 서버를 건너뛰도록 안내하고, 그 절차의 블록과 규칙 찾기 스크립트는 서버에 묻지 않아요. 하지만 도구로 막는 장치는 아니라서, Claude가 절차를 건너뛰고 설정된 서버 주소로 직접 요청하는 것까지 막지는 않아요(공개 질문 시험 200번 중 1번 있었어요).

플래그가 없으면 질문 모양을 보고 자동으로 고릅니다 — 키워드 1~3개·「~란?」 = QUICK(즉답 3~5줄), 문장형·「비교/방법/차이」 = DEEP(상세 분석 + 연결 맥락). `--no-moc`을 붙이면 MOC(Map of Content — 목차 노트)를 빼고 낱개 노트만 봐요. 검색 엔진은 뒤에서 자동으로 골라요: GraphRAG 서버(있으면) → Obsidian CLI → Obsidian MCP → 텍스트 검색 순으로, 앞 단계가 없으면 다음으로 넘어가요.

**결과는 어디에**: 채팅 답변에만 나와요. 이 명령은 **읽기 전용**이라 노트를 만들거나 고치지 않아요. 답변 마지막 줄 `검색: <티어명> …`이 어느 엔진으로 찾았는지 알려 줘요.

### 뺀 폴더 (`/km:index exclude`)

`/km:index exclude`로 뺀 폴더 목록은 볼트 안 `km-config.json`의 `search.excludeDirs`에 저장돼요. 색인 캐시를 지워도 남고, 이 파일이 볼트와 함께 옮겨지면 다른 기기·다른 계정에서 열어도 검색이 그 폴더를 계속 빼요. `km-config.json`을 git에서 뺐다면 다른 기기에는 옮겨지지 않으니, 그 기기에서도 한 번 더 빼세요.

- **뺀 폴더는 KM의 검색과 저장에서 빠져요**(색인과 지도에서도요). Claude에게 그 폴더의 파일을 직접 열라고 하면 열려요. 비밀 자료를 지키는 기능이 아니에요.
- 연결 점검과 `/km:reform`은 뺀 폴더도 함께 봐요. 뺀 폴더의 노트 이름이 목록에 나오고, 정리 계획을 승인하면 그 노트도 옮겨지거나 고쳐질 수 있어요. 승인하기 전에 계획에 뺀 폴더가 있는지 확인하세요. 연결 점검이 저장한 보고서도 노트라서 나중에 검색에 나올 수 있고, 거기 적힌 뺀 노트의 이름이 보일 수 있어요.

### 지난 대화도 같이 찾기(선택 · 다른 플러그인)

노트뿐 아니라 Claude Code와 나눈 지난 대화에서도 찾고 싶으면 [memory-bank](https://github.com/jung-wan-kim/memory-bank) 플러그인을 따로 깔아 두세요. KM에 들어 있지 않고 KM이 대신 깔지도 않지만, 깔려서 켜져 있으면 `/km:search`가 알아서 함께 찾아요(따로 이어 줄 것은 없어요).

```text
/plugin marketplace add jung-wan-kim/memory-bank
/plugin install memory-bank@memory-bank-dev
```

깐 뒤 Claude Code를 새로 켜고 `/km:search`로 아무 질문이나 해 보세요. 답의 마지막 줄 끝에 나오는 `+ 메모리뱅크 …`가 지금 상태예요(`ok` = 찾음 · `글자 찾기만` = 뜻으로 찾는 모델을 받지 못해 글자로만 찾음 · `준비 중` = 아직 준비가 덜 됨 · `absent` = 안 깔림 · `꺼짐` = 꺼 둠). `준비 중(부품 없음)`이면 답의 «🧠 메모리뱅크» 칸에 `npm --prefix`로 시작하는 한 줄이 함께 나와요. 그 줄을 복사해 터미널에서 한 번 실행하고, 끝나면 Claude Code를 다시 켜세요. 지난 대화는 그때부터 색인돼요. 다시 켠 뒤에도 `부품 없음`이 나오면, 그때 답에 새로 나온 한 줄을 한 번 더 실행하세요. `준비 중(부품 까는 중)`이면 메모리뱅크가 설치하는 중이니 `npm` 줄을 실행하지 말고 그대로 두세요. 몇 분 뒤에 다시 찾아보고, 그때도 `부품 없음`이 나오면 그 답에 나온 한 줄을 실행하세요. `준비 중(색인 빔)`이면 아직 색인 전이니, Claude Code를 한 번 더 켜고 조금 뒤에 다시 찾아보세요.

지난 대화 조각이 처음 답에 들어갈 때 이 안내가 한 번 나와요: «지난 대화도 함께 찾습니다. 찾기는 내 PC 안에서 하고, 찾은 조각은 답을 쓸 때 Claude에게 전달됩니다. 메모리뱅크는 대화를 정리할 때도 Claude(Haiku)를 씁니다.» 그 뒤에 끄는 법이 내 컴퓨터의 실제 파일 경로로 붙어요.

- **깔기 전에 알아 둘 것**: memory-bank는 이 컴퓨터에 남은 Claude Code 대화를 모두 읽어 컴퓨터 안에 사본과 색인을 만들어요. 대화에 적은 비밀번호나 열쇠도 그대로 들어가요. 그 가운데 일부는 Claude에게 가요. ① `/km:search`가 찾은 조각(많아야 3건)은 답을 쓸 때 ② 지난 대화에서 뽑아 둔 결정은 글을 보낼 때마다(KM과 상관없이 memory-bank가 스스로 붙여요) ③ 대화 내용은 세션을 켜고 끌 때 정리하느라(Claude Haiku · 사용량을 조금 써요). `/km:index exclude`로 뺀 폴더는 노트 찾기에서만 빠져요. 그 폴더의 글을 이전 대화에서 다뤘으면 지난 대화 조각으로는 나올 수 있어요. 디스크는 1GB쯤 써요(1.11.0에서 잰 값). 지난 대화가 많으면 그 사본만큼 더 써요. 처음 한 번은 뜻으로 찾는 모델(약 130MB)을 huggingface.co에서 받아요. 회사 망에서 이 주소가 막혀 있으면 지난 대화를 글자로만 찾고, 다른 망에서 Claude Code를 한 번 켜 두면 받아 둬요.
- **끄기**: 플러그인을 끄거나 지우면 KM도 지난 대화를 읽지 않아요. 플러그인은 켜 둔 채 KM에서만 빼려면 `~/.config/km/km-config.json`(어느 폴더에서나 읽혀요. 한 폴더에서만 빼려면 그 폴더의 `km-config.json`)에 `"search": { "memoryBank": false }`를 적으세요. 그 파일이 없으면 `{ "search": { "memoryBank": false } }` 한 줄로 새로 만들면 돼요(위 ①만 멈춰요. ②와 ③까지 멈추려면 플러그인을 끄세요). 바로 찾지 말고 먼저 물어보게 하려면 `false` 대신 `"ask"`를 적으세요. `true`로 바꾸기 전에는 지난 대화를 부르지 않고 켜는 법만 알려 줘요.

**자주 하는 실수**: 질문 없이 `/km:search`만 치면 사용법만 나와요. 「vault 에서 찾지 못했습니다」가 뜨면 그 자료가 아직 없다는 뜻 — `/km:knowledge-manager`로 먼저 넣으세요.

---

## `/km:knowledge-manager` — 자료를 노트로 정리

**언제 쓰나**: 읽을 만한 링크·PDF·영상을 만났을 때. 요약하고, 태그 달고, 관련 노트와 연결한 노트를 만들어 줘요.

**치는 법**
```text
/km:knowledge-manager https://example.com/article
/km:knowledge-manager /path/to/document.pdf
/km:knowledge-manager https://threads.net/@user/post/123
/km:knowledge-manager https://youtube.com/watch?v=XXX
```

받는 입력: 일반 웹 URL · YouTube · Threads/Instagram 포스트 · PDF · 한글(HWP·HWPX) 문서 · Word·Excel·PowerPoint 문서 · Notion 페이지 · 「vault 에 있는 것 종합해줘」.

한글 문서·PDF·PowerPoint(PPTX)는 [kordoc](https://github.com/chrisryugj/kordoc)으로 Markdown 변환을 거쳐 정리하고(PDF는 쪽수·크기와 상관없이 늘 · 따로 묻지 않아요), 표가 복잡한 Excel/Word 문서도 기본 방법으로 잘 안 읽히면 kordoc을 써요(아래 «한글 문서 변환 — kordoc»).

웹 페이지와 SNS 글은 깔려 있는 브라우저(Aside → ego lite)를 km이 알아서 골라 열어요. 둘 다 없으면 Claude Code 내장 computer-use(맥에서 켜 둔 경우 · 화면에 떠 있는 페이지를 보기만 해요)나 기본 읽기(WebFetch)로 읽어요 — 브라우저 도구를 따로 설치하라고 하지 않아요. 그림까지 담으려면 링크 뒤에 «이미지도 함께»라고 적으세요.

처음엔 상세 수준·연결 강도 등을 물어보지만, `/km:setup` 인터뷰에서 만든 프로필(`_meta/USER-PROFILE.md`)이 있으면 그 값을 기본으로 잡고 확인만 받아요. 저장하기 전에 Claude가 중복·모순·빠진 내용을 살펴보고, 관련 노트 링크가 실제로 들어갔는지 스크립트로 확인해요. 작은 모델은 이 단계를 건너뛰기도 해요.

저장할 폴더의 노트들이 `2026-12-24 제목`처럼 뚜렷한 이름 모양을 쓰고 있으면 새 노트도 그 모양으로 이름을 지어요. 정해 주신 이름이 그 모양과 다르면 알맞은 이름을 한 번 권하고, 그대로 두겠다고 하면 정해 주신 이름으로 저장해요. 이미 있는 노트의 이름은 바꾸지 않아요. 모양을 직접 정하려면 `km-config.json`의 `storage.obsidian.noteName`에 `"YYYY-MM-DD 제목"`처럼 적고, 권하지 않게 하려면 `false`를 적으세요. 폴더째 저장(`/km:bulk`)에서는 끝에 몇 개가 다른지만 한 줄로 알려 줘요.

**결과는 어디에**: vault 안. 내가 쓴 글(원저자 = 본인)은 `Mine/` 아래, 남의 자료는 `Library/` 아래(예: 웹·YouTube 정리 → `Library/Zettelkasten/<주제>/`, 논문 → `Library/Papers/`). 끝나면 「처리 결과 보고」에 노트별 경로가 표로 나오고, 세션 기록이 `_km-log.md`에 한 줄 남아요.

**자주 하는 실수**: PDF를 미리 다른 도구로 바꿔서 넣는 것. 그럴 필요가 없어요 — PDF를 그대로 넣으면 km이 쪽수·크기와 상관없이 kordoc으로 Markdown으로 바꾼 뒤 정리해요(바꿀지 말지 묻지 않아요). kordoc은 `npx`로 실행하니 Node.js가 깔려 있어야 해요. 변환이 실패하면 km이 그 사실을 알리고 PDF를 직접 읽어 이어 가요.

---

## `/km:setup` — 처음 설정

(= `/km:knowledge-manager-setup`)

**언제 쓰나**: 설치 직후 한 번. vault 경로를 바꾸고 싶을 때 다시 한 번. 두 이름은 같은 명령이에요(`setup`이 짧은 별칭).

**치는 법**
```text
/km:setup
```

순서대로 물어봐요: ① Obsidian을 쓰는지 → ② vault 경로(안 쓰면 로컬 폴더 지정) → ③ 도구 연결(Obsidian·Notion 연결은 선택 · 브라우저 도구는 따로 설치하지 않아요) → ④ **프로필 인터뷰** 6가지(무슨 일을 어떻게 하는지 — 옵션 클릭이 아니라 대화로) → ⑤ 설정 파일 `km-config.json` 생성 → ⑥ vault 현관 문서 3종(`000-START-HERE/`의 START-HERE · VAULT-STRUCTURE · MOC-Map) 생성.

**결과는 어디에**: 프로젝트 폴더에 `km-config.json`, vault 안에 `_meta/USER-PROFILE.md`와 `000-START-HERE/` 문서 3개.

**자주 하는 실수**: Windows 경로를 역슬래시로 적기. `C:\Users\...`가 아니라 `C:/Users/...`예요.

### 토큰 파일 관리

**토큰이 든 파일은 커밋하지 않기**: 노션 토큰을 적은 `km-config.json`과 그 사본(`km-config.backup.*.json`), `.mcp.json`이 그래요. 토큰을 바꾸거나 지웠으면 같은 폴더의 `.km-kept`에 남은 앞 설정 파일도 지우세요(git에는 저절로 안 들어가요). 이 파일이 든 폴더를 git으로 관리한다면 터미널에서 그 폴더로 이동해 이렇게 하세요.
1. `.gitignore`에 `km-config*.json`과 `.mcp*.json`을 한 줄씩 적어요(파일이 없으면 그 이름으로 새로 만들어요). 맥이면 `.DS_Store`도 적어 두세요. 안 적으면 이 파일이 새로 생겼을 때 `/km:reform apply`가 멈춰요.
2. 이미 커밋한 적이 있으면 그것만으로는 계속 커밋돼요. `git rm --cached km-config.json`을 실행하세요. 파일은 그대로 남고 git에서만 빠져요. 사본과 `.mcp.json`도 이름만 바꿔 똑같이 하면 돼요.
3. 고친 `.gitignore`까지 커밋해요. `git add .gitignore`를 실행한 다음 `git commit -m "토큰이 든 파일을 git에서 뺌"`을 실행하세요. 2번에서 뺀 것도 함께 커밋돼요.
4. 원격 저장소에 올린 적이 있으면 옛 커밋에 토큰이 남아 있어요. 노션에서 토큰을 새로 발급하세요.
- 이 폴더를 다른 기기에서도 git으로 받아 쓰면 그 기기에서 3번 커밋을 받을 때(`git pull`) 그 기기의 `km-config.json`과 `.mcp.json`이 지워져요. 받기 전에 그 기기의 두 파일을 바탕화면처럼 볼트 밖에 있는 폴더에 복사해 두고, 받은 뒤 원래 폴더에 되돌려 놓으세요. `km-config.json`이 없으면 뺀 폴더(`/km:index exclude`)의 노트와 꺼 둔 지난 대화(`memoryBank`)가 다시 검색에 나올 수 있어요.
- 그 기기에서 이 파일을 고친 적이 있으면 받기가 멈추고, git이 고친 것을 커밋하라고 말해요. 커밋하지 마세요. 먼저 볼트 밖에 복사해 둔 다음 터미널에서 `git checkout -- km-config.json`을 실행하고(`.mcp.json`을 고쳤으면 그 이름으로) 다시 받으세요. 받은 뒤 복사해 둔 파일을 되돌려 놓으면 돼요.
- 2번을 하기 전에 만든 태그나 커밋으로 git에서 직접 되돌리면 `km-config.json`이 옛 내용으로 바뀌고 다시 git에 들어가요. 되돌리기 전에 볼트 밖에 사본을 두세요.
- 뺀 폴더 목록도 이 파일에 있어서 이제 git으로 옮겨지지 않아요. 폴더를 새로 빼면 다른 기기에서도 한 번 더 빼세요.

---

## `/km:interview` — 지식관리 설계 상담

**언제 쓰나**: 「폴더를 어떻게 나누지, MOC는 뭘로 잡지」가 막막할 때. 15분 안에 대화로 설계안을 뽑아요.

**치는 법**
```text
/km:interview
```

앵커 질문 5개를 하나씩 던지고 답마다 한 번 더 되물어요(옵션 클릭 없음). 중간에 끊겨도 그때까지 답을 `completeness: partial`로 저장해 둬요.

**결과는 어디에**: vault의 `_meta/KM-DESIGN.md` **한 파일뿐**. 이미 있으면 앞 설계를 볼트의 숨은 폴더 `.km-kept`에 남기고 새로 써요.

**자주 하는 실수**: 이 명령이 노트나 폴더를 옮겨 줄 거라 기대하기. 옮기는 건 하지 않아요 — 설계안 §G를 실제로 적용하려면 다음 절 `/km:reform plan`을 치세요.

---

## `/km:reform` — 대량 변형 (계획서 먼저, 적용은 따로)

**언제 쓰나**: 노트 수백 개의 폴더·프론트매터(frontmatter — 노트 맨 위 메타데이터)·링크를 한꺼번에 손봐야 할 때.

**치는 법**
```text
/km:reform plan
/km:reform apply _meta/REFORM-PLAN-<시각>.md
/km:reform check
/km:reform find <안 나온 노트>
```

`apply`를 치기 전에 먼저 볼트를 커밋하세요. 커밋하지 않은 것이 있으면 시작하지 않아요.

`plan`(인자 없이 쳐도 같음)은 **계획서만** 만들고 노트는 건드리지 않아요. `move`·`frontmatter`·`links`는 그 유형만 담는 plan 단축이에요. `apply`는 계획서 파일을 인자로 받아요. 커밋하지 않은 것(새로 만든 노트 포함)이 있으면 무엇이 남았는지 알려 주고, 없으면 git 태그(`km-reform-pre-<시각>`)를 남긴 뒤 시작해요. git이 무시하는 노트(`.gitignore`에 적힌 것)는 정리하지 않아요. 옮길 자리에 같은 이름의 노트가 있으면 옮기지 않고 이름을 보여 줘요. 옮긴 노트 하나만 가리키던 링크와 캔버스의 파일 카드는 새 자리로 고치고, 고치지 않은 것(첨부, 이름이 같은 노트가 여럿인 링크, 코드 안의 예, 베이스, 북마크 등)은 자리와 까닭을 알려 줘요. 끝나면 정리 전 노트가 모두 있는지 세어 알려 줘요. `check`는 링크가 깨지지 않았는지 보는 게이트예요.

**찾던 노트가 검색에 안 나올 때**: `/km:reform find <노트 이름>`을 치거나 «그 노트가 검색에 안 나와요»라고 말하세요. 빼 둔 폴더에 있는지, 색인이 낡았는지부터 보고, 아니면 질문의 어떤 낱말이 그 노트에 없는지 알려 줘요. 그리고 별칭(노트의 다른 이름), 목차 노트의 한 줄, 관련 노트의 링크 가운데 무엇을 보태면 되는지 글자까지 보여 주고 물어봐요. 고른 것만 고치고, 색인을 다시 지은 다음 같은 질문으로 다시 찾아 순위가 어떻게 달라졌는지 보여 줘요. 별칭 때문에 다른 노트가 뒤로 밀리면 그것도 말해 줘요. 고치지 않겠다고 하면 노트는 그대로예요. 고치기 전 사본이 있어서 되돌려 달라고 하면 되돌려요.

**결과는 어디에**: `_meta/REFORM-PLAN-<시각>.md`(계획서) · `_meta/REFORM-REPORT-<시각>.md`(적용 결과). 되돌리려면 Claude에게 «정리한 것 되돌려 줘»라고 말하세요. 제자리로 돌아갈 노트와 그대로 둘 노트를 먼저 보여 주고, 되돌릴지 언제나 물어봐요. 정리가 바꾼 노트 가운데 그 뒤로 손대지 않은 것만 되돌려요. 그 뒤에 고친 노트, 새로 쓴 노트, 볼트의 다른 파일은 그대로 두고 이름만 알려 줘요. KM은 정리하거나 되돌린 것을 커밋하지 않아요. 바뀐 자리를 보여 드리니 커밋은 직접 하세요. 앞의 커밋은 지우지 않아요. `git reset --hard`를 직접 치지 마세요. 정리한 뒤에 쓴 글까지 사라져요. 정리하는 동안에는 노트를 고치지 않는 것이 좋아요. 정리와 겹쳐 고친 노트는 되돌리기에서 빠져요. 외장 디스크(exFAT)와 WSL에서 쓰는 윈도우 폴더(`/mnt/c`)의 볼트는 되돌리지 못해요. 그런 볼트에서는 정리하기 전에 그렇게 말하고, 그래도 할지 물어봐요.

**자주 하는 실수**: vault가 git 저장소가 아니거나 커밋하지 않은 노트가 있으면 `apply`가 멈춰요. 먼저 `git -C <vault> init`을 하고 지금 노트를 커밋하세요. 노션 토큰을 적은 `km-config.json`은 커밋하지 말고 `.gitignore`에 적으세요(방법은 위 `/km:setup`의 «토큰이 든 파일은 커밋하지 않기»).

---

## `/km:bulk` — 폴더째 일괄 저장 (계획 표 먼저, 넣기는 확인 뒤)

**언제 쓰나**: 한 폴더에 쌓아 둔 원본 자료(`.md` `.txt` `.pdf`)를 노트로 한꺼번에 넣고 싶을 때. 파일마다 서브에이전트(따로 도는 일꾼 에이전트 `bulk-worker`) 하나가 노트 하나를 써요 — 한 번에 최대 4개씩 함께.

**치는 법**
```text
/km:bulk ~/자료폴더 --plan
/km:bulk ~/자료폴더
```

`--plan`은 어떤 파일을 넣고 어떤 파일을 왜 건너뛰는지 **표만** 보여 주고 아무것도 쓰지 않아요. `--plan` 없이 치면 같은 표를 보여 준 뒤 «표대로 넣기 · 일부만 · 멈추기»를 한 번 물어보고(고르는 창은 이것 하나 — 정리 방식은 프로필이나 기본값으로 정해 표 아래에 한 줄로 보여 줘요), 고르면 일꾼들이 파일마다 노트를 만들어요(Agent 도구가 없는 환경은 하나씩 차례로). 숨김 파일·링크·빈 파일·20MB 넘는 파일·그 밖의 종류는 건너뛰고 까닭을 적어요. 파일이나 하위 폴더 이름에 `$` · 백틱 · 큰따옴표 · 역슬래시 · 줄바꿈이 든 것도 건너뛰니, 이름을 바꾼 뒤 다시 실행하면 돼요.

**결과는 어디에**: 노트는 계획 표에 파일마다 적힌 저장 폴더에 생기고(폴더는 파일 이름·첫 제목 줄·본문 앞부분의 낱말로 스크립트가 정해요 — 같은 자료면 늘 같은 폴더 · 노트 파일 이름은 원본 파일 이름 그대로 · 이미 넣은 원본은 «이미 있음»으로 건너뜀), 폴더의 목차 노트에 링크 줄이 붙어요. 끝에 «넣은 것 · 건너뛴 것 · 실패»와 «일꾼 N개에 맡김 · 위임 확인» 요약이 나오고, 로컬 본문 색인을 만들어 두었다면 저장한 뒤 저절로 새로 고쳐요. 원본 폴더의 파일은 읽기만 해요. 일꾼 영수증 같은 실행 기록은 볼트 밖 임시 폴더에 남아요.

**자주 하는 실수**: 다른 편집기로 노트를 고친 뒤 색인을 그대로 두기. 그때는 `/km:index rebuild`를 쳐야 바뀐 내용으로 찾아요(자세한 내용: [로컬 본문 색인](body-fts-search.md)).

---

## `/km:tofugraph` — 검색 엔진(GraphRAG) 운영

**언제 쓰나**: `/km:search`에 의미 검색과 그래프 검색을 더하고 싶을 때. GraphRAG(노트 사이 연결까지 보는 검색 서버)를 설치·점검·수리해요. 없어도 `/km:search`는 로컬 본문 색인과 다음 단계 엔진으로 동작해요.

**실행 환경과 메모리**: 검색 서버를 설치하려면 Python 3.10 이상과 빈 디스크 5GB가 필요해요. 메모리가 8GB보다 적으면 설치가 멈추고, 켜 두는 동안 메모리를 많이 써서 8GB 컴퓨터에도 권하지 않아요. 그럴 때는 검색 서버 없이 쓰세요. 전용 그래픽카드가 없어도 돼요. 없으면 일반 메모리(RAM)에서 돌고, 맥에서는 내장 GPU가 같은 메모리를 함께 써요. NVIDIA 그래픽카드가 있으면 그래픽카드 메모리(VRAM)를 쓸 수 있는데, 얼마나 쓰는지는 아직 재지 않았어요. 켜 두면 메모리를 3.4GB쯤 쓰고, 깊은 검색을 쓰면 4.8GB쯤까지 늘어나며 서버를 끌 때까지 거의 줄지 않아요(기본 모델 · 노트 1,000개 볼트 · 맥에서 잰 값). 노트가 많으면 더 쓸 수 있어요. 설정에서 bge-m3로 바꾸면 노트 1,000개로 색인을 만들 때 11GB를 넘게 썼어요(기본 모델은 2.1GB). 서버를 켜 두는 동안 모델을 메모리에 올려 두므로, 메모리가 여유롭지 않다면 서버를 켜지 않고 로컬 본문 색인(`/km:index`)만 써도 돼요. 설치 스크립트로 켠 서버를 끄는 명령은 아직 없어요. 컴퓨터를 다시 시작하면 꺼지고, `/km:tofugraph serve`를 치기 전에는 저절로 켜지지 않아요.

**치는 법**
```text
/km:tofugraph
/km:tofugraph build
/km:tofugraph record
/km:tofugraph serve
/km:tofugraph search <질문>
/km:tofugraph status
/km:tofugraph heal
/km:tofugraph auto
```

인자 없이 치면 처음에는 5단계 설정 안내가, 설정을 마친 뒤에는 `doctor`(진단 + 처방)가 나와요. 처음이면 여기부터 시작하세요. `build`는 인덱스 구축(엔진이 없으면 설치 명령을 보여 주고 실행 여부를 물어요), `heal`은 1회 수리, `auto`는 1시간마다 감시·자가치유하는 데몬을 켜요. `auto`는 `.team-os` 배치에서만 돼요. 설치 스크립트로 설치한 경우에는 아직 쓸 수 없어요(서버가 꺼졌으면 `/km:tofugraph serve`). `guard-set`은 노트를 일부러 줄인 뒤 기준선을 다시 잡을 때만 쓰세요.

**결과는 어디에**: 검색 인덱스와 서버 상태. 노트 파일은 건드리지 않아요. 진단 결과는 채팅에 요약돼요(`[FAIL]`/`[WARN]`이면 처방 줄이 같이 나옴).

**볼트가 둘 이상이면**: 검색 서버는 마지막에 `build`한 볼트의 결과만 보여 줘요. 다른 볼트에서 검색하면 서버의 결과를 숨기고 그 볼트의 로컬 결과를 보여 줘요. 서버까지 쓰려면 그 볼트에서 `build`와 `serve`를 다시 하세요. 색인 하나에는 볼트 하나만 담아서, 볼트를 바꿔 `build`하면 앞 볼트의 색인은 옆에 `.before`를 붙여 남겨요. 앞 볼트를 다시 `build`하면 거기에 이어서 지어요. 디스크는 볼트 수만큼 더 써요. 필요 없는 것은 지워도 되지만, 직접 손본 관계도 함께 없어져요.

**2.0.4까지 만든 색인이면**: 업데이트한 뒤 `/km:tofugraph serve`를 한 번 하세요. 색인이 이 볼트의 것인지 확인하고 색인 안에 적어요. 적기 전에는 서버의 결과가 숨어요. 서버를 다시 켜지 않고 적기만 하려면 `/km:tofugraph record`를 쓰세요.

**자주 하는 실수**: 디스크 부족·OS 업데이트 경고까지 이 도구가 고쳐 주길 기대하기. 그런 건 보고만 하고 자동으로 지우지 않아요.

---

## `/km:km-update` — 플러그인 업데이트

**언제 쓰나**: 새 버전을 받을 때.

- 마켓에서 설치했으면(위 «설치와 업데이트»대로) 터미널에서 `claude plugin marketplace update tofukyung-plugins`와 `claude plugin update km@tofukyung-plugins` 두 줄을 차례로 실행하고 Claude Code를 다시 켜세요. `/km:km-update`를 치면 맞는 두 줄을 알려 줘요.
- `/km:km-update`는 «자동 업데이트를 켜시겠습니까?»도 한 번 물어봐요. «예»를 고르면 다음에 Claude Code를 켤 때부터 새 버전을 알아서 받아 둬요. 같은 마켓에서 설치한 다른 플러그인도 함께 업데이트돼요. 고칠 때는 앞 `~/.claude/settings.json`을 `~/.claude/.km-kept`에 남기고(바꾸는 기능이 없는 디스크와 윈도우에서는 고치지 않고 넣을 내용만 보여 줘요), «아니오»를 고르면 아무 설정도 바꾸지 않아요. 직접 켜거나 끄려면 `/plugin` → Marketplaces 탭 → `tofukyung-plugins`(전에 `km@knowledge-manager`로 설치했으면 `knowledge-manager`) → `Turn on auto-update`(끄기는 `Turn off auto-update`)를 누르세요.
- 저장소를 클론해 쓰면 이 명령이 vault 경로 설정을 잃지 않고 갱신해요(세부 단계는 아래 [개발자용 안내](#클론-환경-업데이트)를 보세요).

**자주 하는 실수**: 플러그인 파일을 손으로 고쳐 둔 채 클론 환경에서 실행하면 「Uncommitted changes detected」로 멈춰요. 변경을 stash하거나 커밋한 뒤 다시 치세요. vault 경로를 **바꾸려는** 거면 이 명령이 아니라 `/km:setup` 재실행이에요.

---

## 저장 방식

Obsidian을 쓰면 vault 안에, 안 쓰면 `/km:setup`에서 정한 로컬 폴더(`km-notes/`)에 Obsidian 호환 Markdown으로 저장돼요. 뼈대는 같아요.

```text
Your-Vault/
├── 000-START-HERE/     ← /km:setup이 만드는 현관 문서 3종
├── _meta/              ← USER-PROFILE · KM-DESIGN · REFORM-PLAN/REPORT
├── Mine/               ← 내가 쓴 글
└── Library/            ← 남의 자료 (Zettelkasten · Papers · Clippings …)
```

**숨은 폴더 `.km-kept`**: KM이 있던 노트나 문서, 설정 파일을 새 글로 바꿀 때 앞 파일을 지우지 않고 여기에 남겨요. 그 파일을 열어 둔 창에서 나중에 저장한 글도 여기에 들어가요. 그 자리는 다음에 `/km:reform`이나 `/km:tiro`를 하거나 설정을 바꿀 때 알려 줘요. 검색에는 나오지 않아요. KM이 비우지 않으니 필요 없으면 폴더째 지우세요. `/km:reform`을 되돌릴 때 쓰는 기록도 여기에 있어서, 지우면 그 정리는 되돌릴 수 없어요. 파일 이름 끝의 `.kept`를 떼면 원래 파일이에요. 외장 디스크(exFAT)나 윈도우, WSL에서 쓰는 윈도우 폴더(`/mnt/c`)의 볼트에서는 두 파일을 한 번에 바꿀 수 없어, 있는 노트를 고치지 않고 넣을 내용이나 새 파일로 보여 줘요. 새 노트를 저장하는 것은 그대로 돼요. 설정 파일과 구조 문서, 상담 설계는 거기서도 바뀌고 앞 파일이 남아요. 다만 바꾸는 사이에 이름이 잠깐 비어서, 바로 그때 컴퓨터가 꺼지면 빈 채로 남아요. 그러면 KM이 앞 파일의 자리를 알려 주니 제자리로 옮기세요. 윈도우와 WSL의 `/mnt/c`에서는 직접 확인해 보지 못했어요.

---

## 한글 문서 변환 — kordoc

km은 한글(HWP·HWPX) 문서·PDF·PowerPoint(PPTX)를 Markdown으로 바꿀 때(PDF는 쪽수·크기와 상관없이 늘), 그리고 표가 복잡한 Excel/Word 문서가 기본 방법으로 잘 안 읽힐 때 **[kordoc](https://github.com/chrisryugj/kordoc)**을 써요. km 저장소에는 kordoc 코드를 복사하거나 고쳐 넣지 않았어요. 변환할 때마다 원본 패키지([npm `kordoc`](https://www.npmjs.com/package/kordoc))의 최신판을 확인해 그대로 실행해요(`npx -y kordoc@latest` · 새 판이 나왔을 때만 내려받아요). 이 컴퓨터에서 처음 쓸 때는 용량이 커서 몇 분 걸릴 수 있고, PDF라면 받기 전에 한 줄로 알려요.

- 글자 인식(OCR)도 kordoc이 맡아요 — 이미지 파일은 OCR이 자동으로 적용되고, 글자가 안 뽑히는 스캔 PDF는 km이 `--ocr-mode on`을 붙여 한 번 더 돌려요(수식은 `--formula-ocr`). 따로 깔아야 하는 OCR 도구는 없어요.
- 만든 사람: 딴짓하는 류주임 — Threads [@chris_gomdori](https://www.threads.com/@chris_gomdori) · GitHub [@chrisryugj](https://github.com/chrisryugj)
- 원본 저장소: [github.com/chrisryugj/kordoc](https://github.com/chrisryugj/kordoc) · 라이선스 MIT
- kordoc은 km 없이 따로 쓸 수도 있어요(CLI · MCP 서버 · Claude Code 플러그인 — 자세한 건 [원본 README](https://github.com/chrisryugj/kordoc#readme)).
- 변환 결과가 이상하면 같은 파일을 `npx -y kordoc@latest <파일> -d <폴더>`로 직접 바꿔 보세요. 거기서도 같으면 [kordoc 저장소 이슈](https://github.com/chrisryugj/kordoc/issues)로, km에서만 그러면 [피드백 양식](https://github.com/treylom/knowledge-manager/issues/new?template=kit-feedback.yml)으로 알려 주세요.

---

## 문제 해결

- **도구 연결 확인**: `claude mcp list`로 obsidian 서버가 보이는지 확인하세요. Antigravity는 Agent 패널 → ⋯ → MCP Servers에서 Refresh를 누르세요.
- **검색이 자꾸 텍스트 검색으로 떨어질 때**: `/km:tofugraph`로 진단하세요. GraphRAG 서버 기본 주소는 `http://127.0.0.1:8400`이에요.
- **기타 참고 링크**: [Claude Code](https://code.claude.com) · [Claude Code Plugins](https://claude.com/blog/claude-code-plugins) · [MCP Protocol](https://modelcontextprotocol.io) · [Obsidian](https://obsidian.md) · [Antigravity MCP 설정 가이드](https://composio.dev/blog/howto-mcp-antigravity)

---

## 개발자용 안내

아래 내용은 저장소 클론 설치, CLI 직접 실행, 훅·에이전트·설정 키를 다루는 개발자용 참고 사항이에요.

### 저장소 클론 및 프로젝트 직접 설치

플러그인 마켓 대신 저장소를 클론해 특정 프로젝트에만 설치할 수 있어요.

```bash
bash scripts/install-to-project.sh /your/project
```

이 경우 명령 이름에서 `km:` 접두어를 빼고 실행해요(예: `/knowledge-manager`).

### 로컬 본문 색인(SQLite FTS5) CLI 직접 실행

노트 본문과 소제목 절 단위로도 후보를 찾고 싶으면, Python 기본 `sqlite3` FTS5로 자기 볼트만의 로컬 본문 색인 DB를 만들 수 있어요. 기본 위치가 볼트 바깥 로컬 캐시라서 git에 올라가지 않아요(`--db`로 바꿀 때는 볼트·저장소 바깥을 고르세요). Claude Code 안에서는 `/km:index rebuild` 한 줄로 만들고 새로 고칠 수 있어요(상태 확인은 `/km:index status`, 폴더 빼기는 `/km:index exclude add <폴더>`). 이 색인만으로 찾고 싶으면 `/km:index search <질문>`을 치거나 «로컬 색인으로 찾아 줘»라고 말하세요. 서버와 지난 대화는 보지 않고 맞는 노트를 10개까지 바로 보여 줘요. 터미널에서 직접 만들 때만, 플러그인으로 설치했다면 아래 두 줄을 실행해요(아래 명령은 Bash용이며, Windows 네이티브 PowerShell에서는 아직 검증하지 않았어요):

```bash
KM_FTS="$(find "$HOME/.claude/plugins/cache" -path '*/km/*/scripts/km_fts5_ws.py' 2>/dev/null | sed -E 's#^.*/km/([^/]+)/scripts/#\1 &#' | sort -V | tail -1 | sed 's/^[^ ]* //')"
if [ -f "$KM_FTS" ]; then python3 -I -B "$KM_FTS" build --vault "/path/to/your/vault"; else echo "km_fts5_ws.py 를 찾지 못했습니다 — 터미널에서 claude plugin marketplace update tofukyung-plugins 와 claude plugin update km@tofukyung-plugins 를 차례로 실행해(전에 km@knowledge-manager 로 설치했으면 tofukyung-plugins 자리에 knowledge-manager) 1.8.18 이상을 받은 뒤 다시 치세요"; fi
```

- 저장소를 클론했다면 `scripts/km_fts5_ws.py`, `install-to-project.sh`로 프로젝트에 설치했다면 `.claude/scripts/km_fts5_ws.py`를 써요.
- 만들어 두면 `/km:search`가 본문·소제목 후보(`[fts]`)를 검색 후보에 더해요. 발췌 한 줄(`[fts-snip]`)은 `KM_BODY_FTS_SNIPPET=on`일 때만 나와요. 본문 색인에서 후보가 잡히면(GraphRAG를 쓰지 않을 때) 답 끝 줄이 `검색: 로컬 본문 색인(FTS5) …`로 나와요.
- 한 번 만들어 두면 KM으로 저장할 때마다 뒤에서 저절로 다시 만들어요. Obsidian이나 다른 편집기로 직접 고친 노트는 `/km:index rebuild`나 같은 `build` 명령을 실행해야 색인에 들어가요. `build`·`status`에 `--format lines`를 붙이면 JSON 대신 한국어 몇 줄로 나오고, `build --exclude <볼트 기준 폴더>`로 색인에서 뺄 폴더를 줄 수 있어요.
- DB가 없거나 Claude Code 실행 전 셸에 `export KM_BODY_FTS=off`를 두면 기존 검색 경로로 조용히 넘어가요. 자세한 사용법은 [docs/body-fts-search.md](body-fts-search.md)를 보세요.

### 자동 추천 훅 구조

- 낱말 표: `scripts/km_route_words.json` (한·영)
- 판정 스크립트: `scripts/km_route_detect.py` (Python 기본 라이브러리만 · 네트워크·볼트 읽기 없음)
- 훅 정의: `hooks/hooks.json` (macOS · Linux · Windows)
- 비활성화: `KM_AUTO_ROUTE=off` 또는 `km-config.json`에 `"routing": {"auto": false}`

### 에이전트 도구 범위 (`tools:`)

`knowledge-manager` 에이전트는 `tools:` 줄 없이 배포돼요 — 세션이 가진 도구를 그대로 물려받아요. 좁히고 싶으면 설치된 플러그인의 에이전트 파일에 `tools:` 줄을 적으세요. 플러그인을 업데이트하면 에이전트 파일이 새 버전으로 바뀌니, 업데이트한 뒤 다시 적어야 해요.

### 설정 파일 위치와 세부 키

- **플러그인 설정 기준 파일**: 프로젝트의 `km-config.json` (예시: `km-config.example.json`)
- **MCP 등록 위치**:
  - Claude Code CLI: `~/.claude.json` (user 스코프)
  - Claude Desktop: `%APPDATA%\Claude\claude_desktop_config.json`
  - Antigravity: `~/.gemini/antigravity/mcp_config.json`
- **검색 서버 주소**: `km-config.json`의 `linking.semantic_adapter.endpoint` (기본 `http://127.0.0.1:8400`). 8400을 다른 프로그램이 쓰고 있으면 검색 서버가 다음 빈 번호로 켜지고, KM이 새 주소를 여기에 적어요. 직접 적어 둔 주소는 바꾸지 않아요
- **KM이 확인할 수 없는 검색 서버**: 다른 컴퓨터 · 도커 · 다른 계정에서 켠 서버, Windows의 Claude Code에서 쓰는 WSL의 서버, Claude Code를 모래상자(sandbox) 안에서 쓸 때의 서버예요. 그 서버가 이 볼트를 색인한 것이 맞으면 이 볼트의 `km-config.json`의 `search.sameVaultServer`에 서버 주소를 그대로 적으세요. 적기 전에는 그 서버의 결과를 숨기고 로컬 결과만 보여 줘요. 이 컴퓨터에서 켠 서버는 KM이 스스로 확인하니 적지 않아도 돼요
- **링크 가중치·MOC 게이트**: `km-config.json`의 `linking.scheme`(`"v2"` 기본) · `linking.mocGate`(`"auto"` 기본 / `"confirm"` = 후보 1개 확인)

### 클론 환경 업데이트

저장소를 클론해 쓰는 환경에서 `/km:km-update`를 실행하면 뒤에서 `bash scripts/km-update.sh`가 ① 잠긴 설정 파일 해제 → ② 템플릿 복원 → ③ `git pull` → ④ vault 경로 재적용 → ⑤ 다시 잠금 순으로 돌아요. 플러그인 폴더 자체가 최신이 되고 `km-config.json`의 vault 경로가 스킬 파일에 다시 적용돼요.
