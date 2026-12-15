# Knowledge Manager 콘텐츠 추출 스킬

> Knowledge Manager 에이전트의 다양한 소스별 콘텐츠 추출 절차

---

## 🚨 MANDATORY TOOL CALLS (필수 도구 호출!)

**이 Phase에서 반드시 도구를 실제로 호출해야 합니다!**

### 웹/소셜 미디어 URL (🚨 CRITICAL!)

**URL 감지 시 반드시 다음 우선순위로 호출:**

```bash
# 선택: Scrapling (플러그인 미포함 · 따로 설치한 경우에만 1순위 앞에서 먼저 시도 · Python, JS 렌더링, 3x 빠름)
# scripts/scrapling-crawl.py 는 이 플러그인에 포함되지 않음 — 별도 준비, 없으면 1순위(브라우저 자동 탐색)로
python3 scripts/scrapling-crawl.py fetch "[URL]" --mode dynamic --output markdown

# 선택: Scrapling Stealth (안티봇 우회 필요 시)
python3 scripts/scrapling-crawl.py fetch "[URL]" --mode stealth --output markdown

# 1순위: 브라우저 (1.8.6 — 자동 탐색: ego lite → Aside → 다음 순위)
# 먼저 «브라우저 자동 탐색» 블록(skills/km-browser-abstraction.md · commands/knowledge-manager.md 같은 글자)을 실행해 provider·bin 을 얻는다.
# provider=ego   → "<bin>" nodejs -e '…page.goto("[URL]") … document.body.innerText …'  (블록의 예시 그대로)
# provider=aside → "<bin>" exec "[URL] 페이지를 열고 본문 텍스트를 요약 없이 그대로 돌려줘. 제목·작성자·날짜·이미지 설명 포함."
# provider=fallback → 2순위(Playwright CLI)로.
# 남의 로그인 벽·페이월·CAPTCHA·robots/ToS 금지 페이지는 어느 브라우저로도 열지 않는다.
# 실패하면: 실패 이유를 남기고 다음 순위로 넘어간다.
# 단, ego lite 가 사용자 차례로 멈추면(권한 창 등 · 오류에 permission prompt / user now controls) 넘어가지 않는다 — 자동 탐색 블록의 예외대로 누를 곳을 안내하고 같은 작업 공간에서 이어 간다.

# 2순위: Playwright CLI (Bash 기반 - 폴백 + 스크린샷)
playwright-cli open [URL]
playwright-cli snapshot          # 접근성 스냅샷으로 전체 텍스트 추출
playwright-cli screenshot        # 시각적 확인 필요 시
playwright-cli close
```

```tool-call
# 3순위: Playwright MCP (CLI 실패 시)
mcp__playwright__browser_navigate({ url: "[URL]" })
mcp__playwright__browser_wait_for({ time: 3 })
mcp__playwright__browser_snapshot()

# 4순위: WebFetch (정적 콘텐츠 추출 가능)
WebFetch({ url: "[URL]", prompt: "전체 내용 추출" })

# 5순위: Hyperbrowser (클라우드, 크레딧 소진 주의)
mcp__hyperbrowser__scrape_webpage({ url: "[URL]", outputFormat: ["markdown"] })
```

### ❌ 절대 금지

```
❌ 도구 호출 없이 내용 추측/생성
❌ 이전 대화 기억에만 의존
❌ 크롤링 결과 없이 노트 작성
❌ 1순위 실패 시 바로 포기 - 반드시 Fallback 순서대로 시도
```

⚠️ **도구 호출 없이 응답하면 작업 실패로 간주됩니다!**

---

## 소스별 추출 방법 개요

| 소스 유형 | 🚨 필수 도구 호출 | 이미지 처리 | 참조 스킬 |
|----------|------------------|-----------|----------|
| **YouTube** | `youtube-transcript-api` → `yt-dlp` 폴백 | 썸네일만 | → km-youtube-transcript.md |
| **소셜 미디어** | 브라우저 자동 탐색(ego lite → Aside) ⭐ (fallback: playwright-cli → MCP → WebFetch · 실패 이유 기록) | 미디어 URL 수집 | → km-social-media.md |
| **일반 웹 페이지** | 브라우저 자동 탐색(ego lite → Aside) ⭐ → playwright-cli → MCP → WebFetch (Scrapling 은 선택 — 플러그인 미포함 · 따로 설치한 경우에만 맨 앞에서 먼저 시도) | img/figure 파싱 + 차트 스크린샷 | 이 문서 |
| PDF | **kordoc**: `npx -y kordoc@latest <files> -d <outdir>` → md 변환 후 `Read` (kordoc 이 기본 · 작은 PDF 는 `Read` 로 바로 읽어도 됨 · 사용자에게 묻지 않음) | kordoc `-d` 폴더의 `images/<문서 이름>/` 스캔 | → 아래 "PDF 파일 — kordoc 하나" |
| Word (DOCX) | **1순위**: `npx -y @firecrawl/anydoc@0.2.4 "[파일]"` → **2순위**: `Read` | 임베디드 이미지 설명 추출 | → 아래 "Word 문서" · docx 스킬은 **편집 전용** |
| Excel (XLSX) | **1순위**: `npx -y @firecrawl/anydoc@0.2.4 "[파일]"` (수식 없는 표 한정) → **2순위**: `xlsx` 스킬 (수식·분석·편집) | 차트 없음 (데이터만) | → 아래 "Excel" — 🔴 수식 셀 소실·헤더 밀림 주의 |
| CSV | `Read` 도구 (anydoc 편입 보류 — 헤더 밀림) | 해당 없음 | → 아래 "CSV" |
| PowerPoint | `Read` 도구 | 슬라이드 이미지 설명 추출 | → pptx 스킬 (anydoc 은 슬라이드 경계 소실로 미편입) |
| 한글 (HWP/HWPX) | **kordoc**: `npx -y kordoc@latest <files> -d <outdir>` → md 변환 후 `Read` | 변환 md 표·수치 원문 대조 | → 아래 "한국어 로컬 문서 fallback" |
| 이미지 | `Read` 도구 (Vision) · 글자를 그대로 옮겨야 하는 스캔본·문서 사진은 kordoc(이미지는 OCR 자동 적용) | 원본 그대로 활용 | 이 문서 |
| Notion | `mcp__notion__API-get-block-children` | image 블록 URL 수집 | 이 문서 |
| Vault 종합 | Obsidian CLI search (fallback: MCP search) | 기존 attachments/ 참조 | 이 문서 |

> **한국어 로컬 문서 변환 fallback = kordoc**: 입력이 로컬 문서인데 기본 경로(`Read`·기존 어댑터)로 충실히 못 읽는 형식 — **HWP·HWPX, 표가 복잡한 XLSX/DOCX** — 은 [kordoc](https://github.com/chrisryugj/kordoc)으로 마크다운 변환 후 진행한다. **PDF 는 fallback 이 아니라 처음부터 kordoc 이 기본이다**(언어 무관 · 쪽수가 적은 작은 PDF 는 Read 로 바로 읽어도 됨 — 아래 "PDF 파일 — kordoc 하나").
>
> ```bash
> npx -y kordoc@latest <files> -d <outdir>   # HWP3/HWP/HWPX/HWPML/PDF/XLS/XLSX/DOCX/이미지(OCR 자동 적용) → Markdown
> ```
>
> - 변환된 md 는 **원문 보존 검증**(표 행수·수치 표본 대조) 후 사용한다.
> - kordoc = 늘 최신판(`@latest`) — npx 캐시에 옛 판이 있어도 실행할 때 npm 에서 최신판을 확인해 받는다(2026-11-17 확인: 캐시의 4.24.45 가 4.24.83 으로 바뀜). 최신판 변환이 실패하면(오류로 끝나거나 산출 md 가 없거나 비면) 마지막으로 확인한 판으로 한 번 더 돌린다: `npx -y kordoc@4.24.83 <files> -d <outdir>`(2026-11-17 HWP·HWPX·PDF·DOCX·XLSX 각 1건 변환 확인). anydoc 은 0.2.4 고정 그대로 — 올릴 때는 `npm view <패키지> version` 으로 새 판을 확인하고 한 번 돌려 본 뒤 이 줄과 호출을 함께 바꾼다.
> - PDF 는 따로 설치할 것이 없다 — kordoc 4.24.82 부터 패키지 안에 든 엔진으로 PDF 를 읽는다(`pdfjs-dist` 빠짐 · kordoc 변경 기록). OCR 런타임은 kordoc 의 선택 의존성으로 함께 설치된다(4.15.7 실측 · 4.24.83 패키지 정보에서도 선택 의존성). 4.24.83 은 2026-11-17 HWP·HWPX·PDF·DOCX·XLSX 변환을 다시 확인 · OCR 은 다시 확인하지 않음. OCR 모델은 첫 사용 때 자동으로 받는다 — 스캔 PDF `--ocr-mode on`(~18MB) · 수식 `--formula-ocr`(~155MB).
> - **글자 인식(OCR)은 kordoc 이 맡는다**(kordoc 4.25.88 `--help` · 2026-12-15 확인). 이미지 파일(PNG/JPG/WebP/TIFF/GIF/BMP/AVIF/HEIC/PCX)은 OCR 이 자동으로 적용된다. PDF 는 `--ocr-mode <auto|on|off|force>` — `auto`(기본)는 모델 캐시가 있을 때 자동 인식 · `on` 은 필요한 쪽·그림 인식 · `force` 는 전 쪽 재인식. 글자가 안 뽑히는 스캔 PDF 는 `--ocr-mode on` 을 붙여 한 번 더 돌린다. 손글씨 서류는 `--ocr-rec handwriting`, 기울거나 흐린 스캔은 `--ocr-det medium`. 따로 까는 OCR 도구는 쓰지 않는다.
> - RAG 용 구조 청크가 필요하면 `--format chunks`(헤딩 위계·표 독립 청크 JSON).
> - MCP 로도 쓸 수 있다(`kordoc-mcp` 바이너리). 다만 KM ingest 는 CLI 일괄 변환이 기본 핏이라 CLI 를 우선한다.

> **anydoc ↔ kordoc 역할 분리** (겹치는 포맷이 있어 순서를 못 박아 둔다):
>
> | | anydoc | kordoc |
> |---|---|---|
> | 고유 영역 | epub · rtf · odt/ods/odp · ppt 계열(단 KM 편입 보류 — 슬라이드 경계 소실) | **HWP3/HWP/HWPX/HWPML** (anydoc 미지원) |
> | 겹치는 영역 | DOCX · XLS/XLSX · PDF | DOCX · XLS/XLSX · PDF |
> | 성격 | 순수 Rust · 로컬 · API 키 불필요 · **1회 호출 = 1개 문서** | Node · 한국어 문서 특화 · `<files>` 복수 일괄 |
>
> - **DOCX·XLSX 기본 경로 = anydoc**(아래 각 절). 표가 복잡해 anydoc 산출이 깨지거나 **한글(HWP) 계열**이면 kordoc.
> - anydoc 의 지원 포맷 목록에 **HWP 는 없다**(`anydoc --help` 기준) — 한글 문서는 처음부터 kordoc.
> - 🔴 **PDF 는 anydoc 으로 보내지 않는다** — 글자 손실은 0이지만 다단 레이아웃을 표로 오인해 **읽는 순서가 무너진다**(내부 실측: 특징 문구 6개의 등장 순서가 뒤섞임). 종료코드도 글자수도 이 결함을 못 잡는다. 스캔·이미지 PDF 는 `unsupported` 로 실패한다. PDF 는 **kordoc** 으로 보낸다(위 소스별 표).
> - **kordoc 이 지원하지 않는 CSV 는 anydoc 만 가능하나 KM 은 편입 보류**(헤더 밀림 — 아래 CSV 절).
> - 어느 쪽을 쓰든 위의 **원문 보존 검증**(표 행수·수치 표본 대조)은 동일하게 적용한다.

---

## 병렬 입력 처리 (Parallel Input Processing) ⭐

### 개요

다중 소스 입력 시 **병렬 처리**로 속도를 높일 수 있습니다.

### 병렬 처리 조건

```
병렬 처리 가능:
✅ 여러 URL 동시 크롤링(scrapling·WebFetch — aside 는 차례로)
✅ 여러 Threads/Instagram 포스트 동시 수집
✅ 여러 파일 동시 읽기
✅ 여러 Notion 페이지 동시 가져오기
✅ 여러 검색 쿼리 동시 실행

순차 처리 필요:
❌ 단일 브라우저 세션에서 연속 페이지 이동
❌ 의존성 있는 데이터 (A 결과로 B 결정)
```

### 1. 다중 URL 크롤링

```
시나리오: 사용자가 3개 URL 제공
- https://example1.com/article
- https://threads.net/@user/post/123
- https://example2.com/docs

→ 자동 탐색이 aside 로 잡히는 페이지일 때, 3개 aside exec Bash 호출 차례로 실행:

3개 도구 호출:
1. aside exec "example1.com/... 본문 그대로"
2. aside exec "threads.net/... 본문 그대로"
3. aside exec "example2.com/... 본문 그대로"

각 결과 수집 후 통합 분석
```

### 2. PDF 목차 기반 처리 ⭐

> 페이지 번호가 아닌 **목차/섹션 구조**에 따라 나눠 논리적 단위로 처리

```
시나리오: 100페이지 PDF 처리

Step 1: kordoc 으로 PDF 전체를 한 번에 Markdown 으로 변환 (쪽수와 상관없이 호출 한 번)

  npx -y kordoc@latest "doc.pdf" -d <outdir>
  → <outdir>/doc.md

Step 2: 변환 md 에서 목차/구조 파악

  - md 의 헤딩 줄(#, ##, ###)을 모아 목차 구성
  - 헤딩이 없으면 "1.", "1.1", "Chapter", "Section" 같은 번호 패턴·단독 줄로 추정

  결과 예시:
  목차 구조:
  - 1. 서론
  - 2. 방법론
  - 3. 결과
  - 4. 결론
  - 부록

Step 3: 섹션별 읽기·분석

  헤딩 경계로 md 를 나눠 섹션 단위로 읽는다(길면 Read 의 offset·limit).
  서로 의존하지 않는 섹션은 동시에 분석할 수 있다.

Step 4: 결과 통합

  섹션을 원래 목차 순서로 묶는다
  → 전체 문서 또는 섹션별 개별 노트 생성
```

#### 목차 기반 처리의 장점

| 기존 (페이지 청크) | 개선 (목차 기반) |
|-------------------|-----------------|
| 논리적 단위 무시 | 논리적 단위 유지 |
| 문장 중간에서 잘릴 수 있음 | 섹션 완결성 보장 |
| 맥락 손실 가능 | 맥락 보존 |
| 단순 병합만 가능 | 섹션별 분석/노트 가능 |

### 3. 다중 파일 동시 읽기

```
시나리오: 5개 문서 파일 분석 요청

→ 5개 Read 도구 병렬 호출:

동일 메시지에서:
1. Bash: npx -y kordoc@latest "doc1.pdf" -d <outdir> → Read(file_path="<outdir>/doc1.md")   # PDF 는 kordoc 변환 md 를 읽는다
2. Read(file_path="doc2.docx")
3. Read(file_path="doc3.xlsx")
4. Read(file_path="doc4.pptx")
5. Read(file_path="doc5.md")

각 결과 수집 후 통합 분석
```

### 4. 다중 Notion 페이지 동시 가져오기

```
시나리오: 관련 Notion 페이지 5개 수집

Step 1: 검색으로 관련 페이지 ID 확보
mcp__notion__API-post-search(query="AI 에이전트")

Step 2: 페이지 내용 병렬 가져오기
동일 메시지에서:
1. mcp__notion__API-get-block-children(block_id="page1_id")
2. mcp__notion__API-get-block-children(block_id="page2_id")
3. mcp__notion__API-get-block-children(block_id="page3_id")
...

Step 3: 결과 통합
```

### 5. Vault 검색 병렬화

```
시나리오: 여러 키워드로 관련 노트 검색

→ 여러 검색 쿼리 병렬 실행:

# 1순위: Obsidian CLI search (병렬 Bash 호출)
# Obsidian CLI 경로 (km-config.json obsidianCli.path 또는 /knowledge-manager-setup 참조)
OBSIDIAN_CLI="$OBSIDIAN_CLI"
동일 메시지에서:
1. "$OBSIDIAN_CLI" search query="AI 에이전트" format=json
2. "$OBSIDIAN_CLI" search query="MCP 프로토콜" format=json
3. "$OBSIDIAN_CLI" search query="프롬프트 엔지니어링" format=json

# CLI 실패 시: Obsidian MCP fallback
1. mcp__obsidian__search_vault(query="AI 에이전트")
2. mcp__obsidian__search_vault(query="MCP 프로토콜")
3. mcp__obsidian__search_vault(query="프롬프트 엔지니어링")

결과 병합 후 중복 제거
→ CLI read 루프 또는 mcp__obsidian__read_multiple_notes로 일괄 읽기
```

### 에러 처리

```
병렬 처리 중 일부 실패 시:

원칙: 실패한 항목만 건너뛰고 나머지 계속 진행

예시:
- URL 3개 중 1개 실패 → 2개 결과로 진행
- PDF 섹션 5개 중 1개 실패 → 4개 섹션 결과 + 실패 섹션 재시도 또는 스킵

사용자 보고:
"3개 URL 중 2개 성공, 1개 실패 (example.com - 접근 불가)
성공한 2개 콘텐츠로 분석을 진행합니다."
```

---

## 2A. 웹 크롤링 (🚨 브라우저 자동 탐색 먼저!)

### 브라우징 스택 우선순위 (CRITICAL!)

```
선택: scrapling-crawl.py --mode dynamic / stealth (플러그인 미포함 · 따로 설치한 경우에만 1순위 앞에서 먼저 시도 · Python, JS 렌더링, 3x 빠름, 안티봇 우회)
1순위: 브라우저 자동 탐색 — ego lite → Aside (1.8.6 · 일반 페이지·막히는 사이트·SNS · 실패하면 이유를 남긴다)
2순위: playwright-cli (Bash, 폴백 + 스크린샷)
3순위: Playwright MCP (CLI 실패 시 - 동일 기능, MCP 프로토콜)
4순위: WebFetch (정적 콘텐츠 추출 가능 - 허용)
5순위: Hyperbrowser (클라우드, 유료 - 크레딧 소진 주의)
```

### YouTube URL (🚨 전용 파이프라인!)

**다음 URL 패턴은 YouTube 트랜스크립트 파이프라인으로 처리:**
- `youtube.com/watch?v=*`
- `youtu.be/*`
- `youtube.com/shorts/*`

```
참조 스킬: → km-youtube-transcript.md

Step 1: Video ID 추출 (URL 파싱)
Step 2: 트랜스크립트 추출 (youtube-transcript-api → yt-dlp 폴백)
Step 3: 메타데이터 + 챕터 수집 (🚨 정확성 보장!)
        1순위: yt-dlp --dump-json
        2순위: 브라우저 자동 탐색(ego lite → Aside · 메타데이터)
        3순위: playwright-cli open → snapshot (⭐ 핵심 폴백)
        4순위: Playwright MCP (CLI 실패 시)
        → 챕터가 있으면 타임라인 타임스탬프로 활용!
Step 4: 콘텐츠 분석 (프리셋 반영 — 타임라인, 인사이트, 인용구)
```

**트랜스크립트 추출에는 Playwright/WebFetch·aside 사용 금지** — 자막은 반드시 youtube-transcript-api 또는 yt-dlp 사용.
**메타데이터/챕터 수집에는 브라우저(자동 탐색: ego lite → Aside)·playwright-cli 사용 가능** — yt-dlp 실패 시 자동 탐색 브라우저, 그다음 playwright-cli로 제목, 채널, 업로드일, 챕터 등 수집.

### 소셜 미디어 URL

**다음 URL 패턴은 브라우저 자동 탐색(ego lite → Aside)으로 크롤링(없으면 Playwright CLI):**
- `threads.net/*` → km-social-media.md 스킬 참조
- `instagram.com/p/*` → km-social-media.md 스킬 참조
- `instagram.com/reel/*` → km-social-media.md 스킬 참조

### 선택: Scrapling (플러그인 미포함 · 따로 설치한 경우에만 1순위 앞에서 먼저 시도)

```bash
# 기본 크롤링 (dynamic 모드 — JS 렌더링, 가장 빠름)
python3 scripts/scrapling-crawl.py fetch "[URL]" --mode dynamic --output markdown

# 이미지 포함 추출
python3 scripts/scrapling-crawl.py fetch "[URL]" --mode dynamic --images --output json
```

### 선택: Scrapling Stealth (봇 탐지 시 · 위와 같은 조건)

```bash
# 안티봇 우회 크롤링
python3 scripts/scrapling-crawl.py fetch "[URL]" --mode stealth --output markdown
```

### 1순위: 브라우저 자동 탐색 — ego lite → Aside (1.8.6 — 일반 웹 페이지·공개 페이지·SNS)

```bash
# 브라우저 (1.8.6 — 자동 탐색: ego lite → Aside → 다음 순위)
# 먼저 «브라우저 자동 탐색» 블록(skills/km-browser-abstraction.md · commands/knowledge-manager.md 같은 글자)을 실행해 provider·bin 을 얻는다.
# provider=ego   → "<bin>" nodejs -e '…page.goto("[URL]") … document.body.innerText …'  (블록의 예시 그대로)
# provider=aside → "<bin>" exec "[URL] 페이지를 열고 본문 텍스트를 요약 없이 그대로 돌려줘. 제목·작성자·날짜·이미지 설명 포함."
# provider=fallback → 2순위(Playwright CLI)로.
# 남의 로그인 벽·페이월·CAPTCHA·robots/ToS 금지 페이지는 어느 브라우저로도 열지 않는다.
# 실패하면: 실패 이유를 남기고 다음 순위로 넘어간다.
# 단, ego lite 가 사용자 차례로 멈추면(권한 창 등 · 오류에 permission prompt / user now controls) 넘어가지 않는다 — 자동 탐색 블록의 예외대로 누를 곳을 안내하고 같은 작업 공간에서 이어 간다.
```

### 2순위: Playwright CLI (자동 탐색 브라우저 실패·없음 + 스크린샷)

```bash
playwright-cli open "[URL]"
playwright-cli press End           # 페이지 하단으로 스크롤 (선택)
playwright-cli snapshot            # 접근성 스냅샷으로 텍스트 추출
playwright-cli screenshot          # 시각적 캡처 (선택)
playwright-cli close
```

### 3순위: Playwright MCP (CLI 실패 시)

```tool-call
mcp__playwright__browser_navigate({ url: "[URL]" })
mcp__playwright__browser_wait_for({ time: 3 })
mcp__playwright__browser_snapshot()
```

### 4순위: WebFetch (Playwright 모두 실패 시 - 허용)

```tool-call
WebFetch({ url: "[URL]", prompt: "전체 내용을 추출해줘" })
```

> WebFetch는 JavaScript 렌더링이 불가하지만, 정적 콘텐츠 추출에는 유효합니다.

### 웹 크롤링 완료 검증 (필수!)

```
□ 자동 탐색 브라우저(ego lite → Aside)로 먼저 열었나? (실패하면 이유를 남겼나? · Scrapling 을 따로 설치했다면 그보다 먼저 시도했나?)
□ 자동 탐색 브라우저 또는 playwright-cli snapshot 호출 완료? (Scrapling 을 쓴 경우 scrapling-crawl.py 포함)
□ 출력에서 실제 콘텐츠 확인 가능?
□ 실패 시 다음 순위 Fallback 시도 완료?

⚠️ 모든 순위에서 실패한 경우에만 사용자에게 수동 확인 요청!
```

### 웹 크롤링 에러 처리

| 에러 | 대응 |
|------|------|
| scrapling 미설치 | 선택 기능 — 쓰려면 `pip install "scrapling[fetchers]"` + 별도 `scripts/scrapling-crawl.py` 준비, 아니면 자동 탐색 브라우저로 |
| 봇 감지/차단 | 자동 탐색 브라우저 → playwright-cli 폴백 (Scrapling 설치했다면 **--mode stealth** 를 먼저) |
| 콘텐츠 미로드 | stealth 모드 재시도, Playwright 폴백 |
| 네트워크 오류 | 지수 백오프로 재시도 |
| 스크린샷 필요 | **Playwright 사용** (Scrapling은 스크린샷 미지원) |

### 레거시 스텔스 스크립트 폴백 (Scrapling stealth 모드로 대체)

예전 문서가 가리키던 TS 스텔스 스크립트는 이 플러그인에 포함되어 있지 않습니다. 브라우저 자동 탐색이 실패하면 `playwright-cli` 폴백으로 넘어갑니다(Scrapling stealth 는 따로 설치한 경우의 선택).

상세 참조: → stealth-browsing.md 스킬

---

## 2B. 로컬 파일 처리

### PDF 파일 — kordoc 하나

```
📋 PDF 처리 (CRITICAL!)

PDF 는 kordoc 으로 Markdown 으로 바꾼 뒤 그 md 를 읽는 것이 기본이다.
- 변환할지·어떤 방식으로 할지 사용자에게 묻지 않는다 (AskUserQuestion ❌)
- kordoc 이 기본이다 · 쪽수가 적은 작은 PDF 는 Read 로 바로 읽어도 된다
```

#### 변환

```bash
npx -y kordoc@latest "{PDF경로}" -d "${TMPDIR:-/tmp}/km-pdf"
# 출력: <-d 폴더>/{파일명}.md
#       그림이 있으면 <-d 폴더>/images/{파일명}/ (그림 파일 + manifest.json) — md 에는 ![image](images/{파일명}/image_001.png) 꼴로 들어간다
Read("<-d 폴더>/{파일명}.md")
```

- 변환 md 는 임시 폴더에 둔다(원본 PDF 옆·vault 안에 두지 않는다).
- 변환된 md 는 **원문 보존 검증**(표 행수·수치 표본 대조) 후 사용한다.
- 2026-12-15 맥 실측(kordoc 4.25.87): 1쪽 PDF → md 1개 · 40쪽 PDF(그림 1장) → md 1개 + `images/<문서 이름>/image_001.png` + `manifest.json`, 변환 5초.

#### 실패했을 때

1. 오류로 끝나거나 md 가 없거나 비면 → 위 "한국어 로컬 문서 변환 fallback" 의 버전 안내 줄에 적힌 확인된 판으로 한 번 더 돌린다.
2. 그래도 안 되면 → 오류 한 줄을 사용자에게 알리고 `Read`(쪽 범위를 나눠)로 읽어 이어 간다. 끝 보고에 «kordoc 변환 실패 — Read 로 읽음»을 적는다. 이때도 질문하지 않는다.

> 스캔 PDF·수식의 OCR 옵션은 위 kordoc 안내 줄(`--ocr-mode on` · `--formula-ocr`)을 본다. 글자 인식은 kordoc 이 맡는다 — 따로 까는 OCR 도구는 쓰지 않는다.

### Word 문서 (DOCX)

```
1순위: anydoc (기본 경로 — 로컬 실행, API 키 불필요, MIT)

npx -y @firecrawl/anydoc@0.2.4 "{파일경로}"                # Markdown 을 stdout 으로
npx -y @firecrawl/anydoc@0.2.4 "{파일경로}" -o "{출력.md}"  # 파일로 저장

- 헤딩/리스트/테이블을 GitHub-Flavored Markdown 으로 변환
- 한글 docx 1건 실측(2026-08-05): 한글 글자수 1258 = 1258, 문단 순서 보존
- 왕복 약 0.9초 (14KB docx 1건). 이 중 약 0.4초는 npx 기동 비용 — 순수 변환 시간은 미측정
- exit: 0 성공 / 1 변환 실패 / 2 사용법 오류
- doc·docm·odt·rtf 도 같은 명령 (내용 마커로 포맷 자동 판별)

2순위: Read 도구 (anydoc 실패 시 폴백)

3순위: docx 스킬 — ⚠️ 추출용이 아니다
  tracked changes·주석·서식 보존 편집·신규 문서 생성이 필요할 때만.
  단순 텍스트 추출에는 과하다.

한글(HWP/HWPX)이거나 표가 복잡해 산출이 깨지면 → kordoc (위 "역할 분리" 표)

Step 2: 구조화된 정보 추출
  - 섹션별 콘텐츠 분리
  - 메타데이터 추출 (작성자, 날짜 등)
```

### Excel 파일 (XLSX)

```
1순위: anydoc — 단, 수식이 없는 데이터 표에 한정

npx -y @firecrawl/anydoc@0.2.4 "{파일경로}"

- 표 구조·병합 셀을 마크다운 표로 보존
- 🔴 실측 결함 2개 (fixture 대조) — 호출 전 확인:
  (a) 수식 셀이 빈칸으로 나온다. '=SUM(B2:B3)' 는 수식도 계산값도 없이 사라짐
  (b) 첫 행이 빈 헤더로 잡혀 진짜 헤더가 데이터 첫 행으로 밀린다
      |  |  |            ← 이게 헤더로 잡힘
      | 항목 | 금액 |     ← 진짜 헤더가 데이터로 내려감
  ⇒ 집계·인용에 쓰기 전 헤더 위치와 수식 셀 유무를 먼저 확인

2순위: xlsx 스킬 — 아래 중 하나라도 걸리면 anydoc 대신 이쪽
  - 수식이 든 시트 (합계·참조·재계산)
  - 데이터 분석·통계·차트/시각화 데이터 추출
  - 파일을 수정하거나 새로 생성해야 할 때

CRITICAL: 수식은 항상 그대로 사용! (xlsx 스킬 경로)
✅ sheet['B10'] = '=SUM(B2:B9)'
❌ sheet['B10'] = 5000  # 하드코딩 금지
```

### CSV 파일

```
Read 도구로 충분 (anydoc 편입 보류)

이유: anydoc 의 CSV 경로에도 위 (b) 헤더 밀림이 있고,
      CSV 는 애초에 Read 로 온전히 읽혀 편입 실익이 작다.
```

### PowerPoint 파일

```
Step 1: pptx 스킬로 텍스트 추출
  - markitdown 사용
  - 슬라이드별 콘텐츠 분리

Step 2: 구조 보존
  - 슬라이드 제목 → 섹션 헤딩
  - 불릿 포인트 → 리스트
  - 발표자 노트 포함

Step 3: 시각 요소 처리
  - 차트/다이어그램 설명 추출
  - 이미지 대체 텍스트 포함
```

### 텍스트 파일 (TXT/MD)

```
Step 1: 직접 파일 읽기
  - Read 도구 사용
  - 인코딩 자동 감지

Step 2: 마크다운 파싱 (MD 파일)
  - 헤딩, 링크, 이미지 파싱
  - 프론트매터 추출

Step 3: 구조화
  - 섹션 분리
  - 메타데이터 생성
```

---

## 2C. 이미지 분석

```
Step 1: 이미지 파일 읽기
  - Read 도구로 이미지 로드
  - Claude Vision으로 분석

Step 2: 콘텐츠 유형 식별
  - 다이어그램: 구조 및 관계 설명
  - 차트: 데이터 포인트 및 트렌드 추출
  - 스크린샷: UI 요소 및 텍스트 추출
  - 텍스트 이미지: OCR 수행

Step 3: 시각 요소 설명
  - 이미지 내용 상세 설명 생성
  - 텍스트가 있으면 추출
  - 맥락적 해석 제공

Step 4: 노트 통합
  - 이미지 설명을 노트에 포함
  - 필요 시 이미지 첨부 폴더에 저장
```

---

## 2D. Notion 가져오기

```
Step 1: Notion 소스 식별
  - URL 패턴: https://www.notion.so/...
  - Page ID 추출

Step 2: Notion 콘텐츠 가져오기
  Notion MCP 도구 사용:
  - mcp__notion__API-post-search: 페이지 검색
  - mcp__notion__API-retrieve-a-page: 페이지 조회
  - mcp__notion__API-get-block-children: 블록 내용 가져오기
  - mcp__notion__API-query-data-source: 데이터베이스 쿼리

Step 3: Notion 블록 파싱
  지원 블록 유형:
  - paragraph → 문단
  - heading_1, heading_2, heading_3 → 헤딩
  - bulleted_list_item → 불릿 리스트
  - numbered_list_item → 번호 리스트
  - code → 코드 블록
  - quote → 인용
  - toggle → 토글
  - callout → 콜아웃
  - image → 이미지
  - bookmark → 북마크

Step 4: 중간 형식으로 변환
  - 구조 보존
  - 메타데이터 추출 (제목, 태그, 속성)
  - 중첩 블록 처리
  - 관계/링크 유지
```

---

## 2F. Image Extraction Pipeline (모든 모드 — 기본 auto 활성화)

> **웹/PDF 소스에서는 기본적으로 auto 모드로 이미지를 추출합니다.**
> image_extraction = false일 때만 스킵합니다.
> 참조 스킬: → `km-image-pipeline.md`
>
> 같은 에이전트가 추출과 저장을 모두 하므로 Image Catalog 파일은 만들지 않는다. 추출 정보를 메모리(변수)에 보관 → Phase 5에서 직접 저장

### 웹 이미지 추출

```
Step 1: 접근성 스냅샷 파싱
  browser_snapshot 결과에서 이미지 요소 식별:
  - <img> 태그: src, alt, width, height 수집
  - <figure> + <figcaption>: 캡션 텍스트 수집
  - 주변 heading (가장 가까운 h1-h6) 기록

Step 2: URL 수집 및 필터링
  - src URL을 절대 경로로 변환 (상대 경로 → 절대)
  - 필터링 적용:
    ✅ 포함: width/height > 100px, figure 내 이미지, alt-text 있는 이미지
    ❌ 제외: < 100x100px, 광고 도메인(ads.*, doubleclick.*), data:image/ < 5KB

Step 3: 차트/그래프 감지
  - <canvas> 요소 → browser_take_screenshot으로 캡처
  - <svg> 요소 (data-viz 관련) → 스크린샷 캡처
  - class/id 패턴 감지: chart, graph, plot, d3, echarts, highcharts, recharts

Step 4: 유형 분류
  | 식별 패턴 | 유형 분류 |
  |----------|---------|
  | <canvas>, .chart, .graph | chart |
  | <svg>, .diagram, .architecture | diagram |
  | 큰 이미지(>400px), .screenshot | screenshot |
  | <figure> + <figcaption> | photo/illustration |

Step 5: Image Catalog 생성
  각 이미지에 대해:
  - Type, Source(web), URL, Context(주변 텍스트), Alt-text Hint, Placement 기록
```

### PDF 이미지 추출

```
Step 1: kordoc 출력 스캔
  Glob("<kordoc -d 폴더>/images/{name}/*") → 추출된 이미지 파일 목록 (manifest.json 포함)

Step 2: 이미지 ↔ 마크다운 위치 매핑
  - 마크다운 내 ![image](images/{name}/image_NNN.png) 패턴 검색
  - 해당 이미지 참조의 위치(섹션/헤딩) 기록

Step 3: 유형 분류
  - Read(이미지 파일) → Claude Vision으로 유형 판별
  - chart, diagram, photo, table-screenshot 등 분류
  - 또는 파일명/주변 텍스트 기반 추정 (Vision 비용 절감)

Step 4: Image Catalog 생성
  - Source: pdf
  - Path: <kordoc -d 폴더>/images/{name}/{filename}
```

### 이미지 필터링 기준

```
자동 제외:
├── 크기 < 100x100px (아이콘)
├── 크기 = 1x1px (트래킹 픽셀)
├── 도메인: ads.*, doubleclick.*, googlesyndication.*, adnxs.*
├── class/id: nav, menu, header, footer, social, share
└── base64 인라인 < 5KB

자동 포함 (우선):
├── <figure> + <figcaption>
├── <canvas>, <svg> (데이터 시각화)
├── class: chart, graph, diagram, architecture, flow
└── alt-text에 "Figure", "Chart", "Table", "Diagram" 포함
```

### "auto" 모드 필터 (기본값 — 웹/PDF 소스)

image_extraction = "auto" 시 추가 제한 적용:

| 조건 | auto | true | false |
|------|------|------|-------|
| 우선순위 1-2 (차트/다이어그램) | **포함** | 포함 | 제외 |
| 우선순위 3-4 (스크린샷/사진) | 제외 | **포함** | 제외 |
| 우선순위 5 (장식) | 제외 | 제외 | 제외 |
| 최대 개수 (단일 에이전트) | 10개 | 무제한 | 0 |
| 최대 개수 (모바일) | 5개 | 무제한 | 0 |
| 파일 크기 제한 | 2MB | 5MB (경고) | - |

**auto 모드 소스별 기본 적용:**

| 소스 유형 | 기본값 | 근거 |
|----------|--------|------|
| 웹 URL (일반) | **auto** | 기사/문서에 유용한 차트 많음 |
| PDF | **auto** | 연구/보고서에 차트 필수 |
| 소셜 미디어 | **false** | 미디어 별도 처리 |
| Vault 종합 | **false** | 기존 Resources/images 참조 |
| Notion | **auto** | 웹과 유사 |

---

## 2E. Vault 지식 종합

기존 Obsidian 노트들을 종합하여 새로운 인사이트 노트 생성

### Step 1: 사용자 의도 파악

```
파싱할 요소:
- 주제/테마 키워드: "AI Safety", "MCP", "에이전트"
- 종합 유형:
  * 종합 정리: 모든 관련 지식 통합
  * 인사이트 도출: 노트 간 새로운 연결 발견
  * 질문 답변: vault 지식 기반 답변
  * 트렌드 분석: 시간별 학습 변화 분석
- 범위: 전체 vault / 특정 폴더 / 특정 태그
```

### Step 2: 관련 노트 검색 및 수집

```
# Obsidian CLI 경로 (km-config.json obsidianCli.path 또는 /knowledge-manager-setup 참조)
OBSIDIAN_CLI="$OBSIDIAN_CLI"

# 1순위: Obsidian CLI search
"$OBSIDIAN_CLI" search query="[주제 키워드]" format=json

# CLI 실패 시: Obsidian MCP fallback
mcp__obsidian__search_vault({ query: "[주제 키워드]" })

# MCP 실패 시: Grep fallback
Grep(pattern="[키워드]", path="{{VAULT_PATH}}/")

# 폴더별 목록 (옵션)
# 1순위: Bash ls 또는 Glob
Glob(pattern="**/*.md", path="{{VAULT_PATH}}/[특정 폴더]/")
# 2순위: mcp__obsidian__list_notes({ folder: "[특정 폴더]" })

필터링 기준:
- 태그 매칭
- 제목 키워드 포함
- 콘텐츠 관련성
- 날짜 범위 (지정 시)
```

### Step 3: 노트 읽기 및 분석

```
# Obsidian CLI 경로 (km-config.json obsidianCli.path 또는 /knowledge-manager-setup 참조)
OBSIDIAN_CLI="$OBSIDIAN_CLI"

# 1순위: Obsidian CLI read (순차 루프)
for path in [관련 노트 경로 배열]:
    "$OBSIDIAN_CLI" read path="{path}"

# CLI 실패 시: MCP fallback
mcp__obsidian__read_multiple_notes({ paths: [관련 노트 경로 배열] })

# MCP 실패 시: Read 도구 fallback
Read(file_path="{{VAULT_PATH}}/{path}")

각 노트에서 추출:
- 핵심 개념 (핵심 개념 섹션)
- 주요 인사이트
- 제기된 질문
- 언급된 연결
- 메타데이터 (태그, 카테고리, 날짜)
```

### Step 4: 교차 노트 분석

```
패턴 식별:
- 반복되는 테마
- 모순 또는 긴장
- 시간에 따른 아이디어 발전
- 지식 격차
- 예상치 못한 연결
```

### Step 5: 종합 생성

#### A. 종합 정리 (Comprehensive Summary)
- 모든 관련 지식의 통합 개요
- 하위 주제별 정리
- 개념 발전 타임라인
- 핵심 시사점

#### B. 인사이트 도출 (Insight Generation)
- 노트 간 새로운 연결
- 개별 노트에서 보이지 않던 패턴
- 시사점 및 예측
- 추가 탐구를 위한 질문

#### C. 질문 답변 (Question Answering)
- vault 지식 기반 직접 답변
- 노트로부터의 근거 제시
- 확신도 수준
- 식별된 지식 격차

#### D. 트렌드 분석 (Trend Analysis)
- 시간에 따른 사고 변화
- 새롭게 떠오르는 패턴
- 초점 또는 이해의 변화
- 향후 방향

### 종합 노트 템플릿

```markdown
# [주제] - 지식 종합 노트

## 메타 정보
- 종합 일시: YYYY-MM-DD HH:mm
- 분석된 노트 수: N개
- 주요 출처 노트: [[노트1]], [[노트2]], ...

## 핵심 인사이트 (Key Insights)

### 1. [인사이트 제목]
[인사이트 설명]
- 근거: [[출처노트1]], [[출처노트2]]
- 확신도: 높음/중간/낮음

### 2. [인사이트 제목]
...

## 주제별 종합

### [하위주제 1]
[종합 내용]
관련 노트: [[노트A]], [[노트B]]

### [하위주제 2]
...

## 발견된 패턴

### 공통 주제
- [패턴 1]: 설명
- [패턴 2]: 설명

### 흥미로운 연결
- [[노트X]] ↔ [[노트Y]]: 연결 이유

### 긴장/모순점
- [모순 1]: 설명 및 해석

## 지식 격차 (Knowledge Gaps)
- [ ] 아직 탐구되지 않은 영역
- [ ] 더 깊이 파야 할 질문

## 다음 단계 제안
1. [제안 1]
2. [제안 2]

## 원본 노트 목록
| 노트 | 핵심 기여 | 날짜 |
|------|----------|------|
| [[노트1]] | 기여 내용 | YYYY-MM-DD |
| [[노트2]] | 기여 내용 | YYYY-MM-DD |
```

---

## 특수 처리

### 배치 처리

```
여러 소스 입력 시:

1. 각 소스 순차 처리
2. 소스 추적 유지
3. 소스 간 교차 참조 식별
4. 종합 연결 맵 생성
5. 요약 보고서 생성
```

### 대용량 문서 처리

```
대용량 문서 처리 전략:

1. 청크 단위 처리
   - 섹션별 분할
   - 순차 처리
   - 결과 통합

2. 진행 상황 표시
   - 처리 중인 섹션 안내
   - 예상 완료 시간 (가능 시)

3. 품질 유지
   - 청크 간 맥락 유지
   - 연결 정보 보존
```

### 혼합 소스 처리

```
여러 유형의 소스가 함께 제공될 때:

예: URL + PDF + "이전 노트도 참고해서"

처리 순서:
1. 각 소스 유형 식별
2. 개별 추출 수행
3. 추출 결과 통합
4. 교차 참조 분석
5. 통합 노트 생성
```

---

## 스킬 참조

- **km-youtube-transcript.md**: YouTube 트랜스크립트 추출 + 분석
- **km-social-media.md**: 소셜 미디어 전용 추출
- **pdf.md**: PDF 상세 처리
- **xlsx.md**: Excel 상세 처리
- **docx.md**: Word 상세 처리
- **pptx.md**: PowerPoint 상세 처리
- **notion-knowledge-capture.md**: Notion 상세 처리
