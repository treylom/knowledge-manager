# Changelog

## 2.0.2 (2026-12-18) — 깊은 검색 고침 · 검색 엔진과 함께 올리는 판
- 매니페스트 2.0.1→2.0.2(.claude-plugin · .codex-plugin) · `scripts/tests/test_search_tier2_axes.sh` 버전 고정 2줄.
- **검색 엔진도 같이 올려야 합니다.** 아래 재순위 고침 둘은 엔진(ThisCode 의 GraphRAG · ThisCode 1.6.0)에 들어 있습니다. ThisCode 를 올린 뒤 검색 서버를 다시 켜야(`/km:tofugraph` 의 serve) 고침이 들어갑니다. 엔진이 예전 판이면 km 은 그대로 돌지만 깊은 검색의 단계 재순위를 건너뛸 수 있습니다.
  - 맥(Apple GPU)에서 재순위를 돌릴 때마다 검색 서버 메모리가 계속 늘던 문제를 고쳤습니다(입력 길이를 몇 가지 정해진 크기로 맞춰 돌림 · 시험한 입력에서 순서는 같았고 점수 차이는 소수 다섯째 자리 아래였습니다).
  - `KURE-Reranker-nano` 재순위 점수가 새 transformers(5.6.2)에서 엉뚱하게 나오던 문제를 고쳤습니다(모델이 배운 특수 기호 틀로 되돌림). 엔진이 토크나이저 지문을 재서 맞지 않으면 KURE 재순위만 끄고 검색은 계속하며, km 은 그때 `s2=skip(rerank-tokenizer-mismatch)`·`skip(rerank-tokenizer-unverified)` 로 까닭을 적습니다.
- 깊은 검색의 서버 요청 시한을 10초에서 60초로 늘렸습니다(첫 검색 `curl --max-time 60` 과 같게). 후보가 많은 재순위는 10초를 넘을 수 있어, 서버가 답을 냈는데도 «재순위 오류»로 멈추던 경우가 있었습니다. 시한을 넘기면 `stopped(rerank-timeout)` 으로 따로 적습니다.
- 보충 질의를 만드는 모델 호출이 실패하면(사용 한도 · 시간 초과 · 거절) `stopped(generate-error)` 로 적습니다. 전에는 «모델이 그만 찾자고 함»과 같은 `ran(hops=0)` 으로 보였습니다.
- 작은 볼트: 검색 서버의 현재 색인에 등록된 노트가 50개 이하이면 보충 질의(모델 호출)를 하지 않고 첫 후보를 한 번 재순위한 뒤 합칩니다(`s2=skip(small-vault)`). 노트 수는 서버가 주는 `snapshot_note_count` 로 재며, 서버가 이 값을 안 주면 작은 볼트로 보지 않습니다.
- 보충 검색이 새 노트를 하나도 못 더한 라운드는 보충 횟수(`hops`)에 세지 않습니다.
- 보충 질의는 질문의 언어와 근거 노트의 표기를 따릅니다(영어 질문으로 한국어 볼트를 찾을 때 검색어가 번역돼 노트를 다 놓치던 문제).
- 옵션 없는 기본 `/km:search`(QUICK)도 검색 서버를 한 번 함께 씁니다: 로컬 순위는 그대로 두고 서버에서만 나온 노트를 뒤에 덧붙입니다(`s2=skip(quick)` · `fused=append` · 모델 호출 0).
- `/km:tofugraph`: ThisCode 설치 도구(`install-graphrag.sh`)로 설치한 엔진을 찾아 그 색인으로 `build`·`serve` 합니다(새 명령 `serve`). 뜻 검색·재순위 모델을 `km-config.json` 의 `graphrag.embedModel`·`graphrag.rerankerModel` 로 고를 수 있습니다(비우면 엔진 기본값). `doctor` 가 설치 도구의 색인도 찾고, 깊은 검색의 단계 재순위가 돌 수 있는지(KURE 켜짐·꺼짐)를 알려 줍니다.

## 2.0.1 (2026-12-17) — 2.0.0 뒤에 고친 검색과 `/km:index` 를 실은 판
- 매니페스트 2.0.0→2.0.1(.claude-plugin · .codex-plugin) · `scripts/tests/test_search_tier2_axes.sh` 버전 고정 2줄. 판 번호가 2.0.0 그대로면 이미 2.0.0 을 받은 사람에게 플러그인 업데이트로 새 내용이 가지 않아 번호를 올렸습니다.
- 실린 것: 아래 2.0.0 절 안의 «검색 고침(2026-12-16)» 묶음 · «검색 서버 주소» · «답 끝 줄» · «다른 하네스용 검색 스킬» · «기본 길의 참조 읽기» · 로컬 본문 색인 명령 `/km:index`.
- 플러그인 없이 프로젝트에만 설치(`scripts/install-to-project.sh`)해도 `/km:index` 와 깊은 검색·`/km:tofugraph` 동의 단계가 돌도록, 설치 목록에 필요한 대본 7개(`km_index.py` · `km_deep.py` · `km_s2.py` · `km_fusion.py` · `km_pack.py` · `km_llm_transport.py` · `km_tofugraph_wizard.py`)를 더했습니다.
- `/km:tofugraph` 의 설정 마법사 줄이 플러그인이 없을 때 프로젝트의 `.claude/scripts/` 를 보게 했습니다. 프로젝트에만 설치한 경우 그래프 구축 도구는 실리지 않는다는 안내 한 줄을 더했습니다.

## 2.0.0 (2026-12-15) — 옛 길을 덜어낸 판: PDF 는 kordoc 하나 · 팀 명령 뺌 · 옛 스킬·옛 웹 도구 뺌
- 매니페스트 1.8.24→2.0.0(.claude-plugin · .codex-plugin) · `scripts/tests/test_search_tier2_axes.sh` 버전 고정 2줄. 아래 세 묶음이 이 판에 함께 들어갑니다.

### 검색 고침(2026-12-16 · 2.0.1 에 실림)
- 로컬 검색이 질문마다 볼트 노트를 모두 읽던 1단 확장 훑기를, 색인을 지을 때 적어 둔 노트별 값으로 바꿨습니다. 크기와 수정 시각이 그대로인 노트만 그 값을 쓰고, 고친 노트·새 노트는 예전처럼 읽습니다. 그 값을 쓰려면 이 판으로 색인을 다시 지어야 합니다(`/km:index rebuild`) — 옛 색인도 그대로 돌지만 예전처럼 다 읽습니다. 로컬 순위는 바뀌지 않습니다.
- 최근 수정 노트 보강의 5초 시한을 노트 목록을 다 지은 «뒤»에 켭니다(부하가 높을 때 한 장도 안 보고 끝나던 결함).
- 깊은 검색에서 로컬 순위와 검색 서버 순위를 합치는 가중을 3 대 2 에서 같은 가중(1 대 1)으로 바꿨습니다. 3 대 2 에서는 로컬 노트 10장이 늘 앞에 서서, 서버만 찾은 노트가 깊은 검색이 읽는 앞 8장에 들어오지 못했습니다.
- 위키링크 한 걸음을 로컬 순위에 넣는 스위치(`--rank-wikihop on` · `KM_RANK_WIKIHOP=on`)를 더했지만 기본은 꺼져 있습니다. 같은 120문항에서 앞 8장 근거 도달이 나아지지 않았습니다.
- 깊은 검색의 검색 서버 요청을 벤치 실행과 같게 맞췄습니다: 검색 깊이 100을 요청하고, 받은 순위에서 첫 검색은 앞 50장, 보충 검색은 질의마다 앞 25장을 씁니다(전에는 요청·사용 모두 20장). 보충 질의를 만들 때 보내는 발췌(첫 차례 5장 · 둘째 차례 누적 10장 · 노트당 앞 1,199자)는 그대로입니다.
- 깊은 검색의 보충 질의를 라운드마다 «기본 1개 · 서로 다른 두 대상을 나란히 찾을 때만 2개»까지 쓰게 했습니다(벤치 실행과 같은 규칙). 두 줄이면 검색을 두 번 하고 결과를 번갈아 합쳐 새 후보를 라운드당 최대 25장 더하며, 세 줄 이상이거나 꼴이 틀리면 그 라운드를 멈춥니다. 모델 호출은 라운드당 1번 · 최대 2번 그대로이고, 검색 서버 요청 상한은 검색 3→5번 · 재순위 5→8번으로 바뀌어 `/km:tofugraph` 고지문의 숫자도 같이 바뀌었으니 **동의를 한 번 더 받습니다**(고지문이 달라지면 이전 동의는 효력이 없습니다). 보내는 발췌(5장 · 누적 10장 · 노트당 앞 1,199자 · 합계 12,000자 이하)는 그대로입니다.
- `search.graphrag: false` 로 검색 서버를 끄면 규칙 원문 찾기 단계도 서버에 묻지 않습니다(전에는 규칙 찾기가 서버에 한 번 물었음 · `GRAPHRAG=disabled(config)`).
- 깊은 검색의 보충 라운드가 재순위 오류로 멈추면, 첫 검색 결과로 돌아가지 않고 직전에 성공한 라운드의 순위를 지킵니다. 검색 서버는 재순위 요청 한 번에 노트 100개까지 받아야 합니다(제품이 보낼 수 있는 최대 = 첫 50 + 보충 25 × 2라운드). 상한이 60인 옛 시험 서버에서는 후보가 60개를 넘는 순간 그 라운드가 멈춥니다.
- 알려진 한계: 크기를 같게 고치고 수정 시각을 되돌린 노트는 다음 색인 짓기 전까지 옛 값을 씁니다.

### 옛 스킬·옛 웹 도구를 빼고, 웹 열기 차례를 Aside → ego lite → 내장 computer-use → WebFetch 로
- 웹 페이지 여는 차례가 바뀌었습니다: **Aside → ego lite → Claude Code 내장 computer-use → WebFetch**. 앞의 둘은 `scripts/km_browser_detect.py` 가 «깔려 있고 대답하는» 첫 번째를 고릅니다(1.8.6 의 ego lite → Aside 에서 순서가 뒤집혔습니다 — 감지·부르는 방법은 그대로). 둘 다 없으면 `fallback` 이고, 그때는 내장 computer-use → WebFetch 입니다.
- 내장 computer-use 칸의 조건(Claude Code 공식 문서 «Let Claude use your computer from the CLI» · 2026-12-15 확인): CLI 에서는 macOS 14 이상 · 대화형 세션(`-p` 불가) · 기본은 꺼져 있고 사용자가 `/mcp` 에서 내장 서버 `computer-use` 를 켠 경우만. 윈도우·WSL 의 Claude Code CLI 에는 없습니다. 같은 문서의 앱 권한 표에서 브라우저는 «View only»(화면 캡처로 보기만 · 누르기·입력 불가)라서, km 은 이 칸을 «그 페이지가 이미 화면의 브라우저에 떠 있을 때 보이는 범위를 읽는» 데만 씁니다. 꺼져 있으면 건너뛰고 WebFetch 로 갑니다.
- 뺀 웹 도구: Playwright(`playwright-cli` · Playwright MCP) · Scrapling(`scripts/scrapling-crawl.py` 안내) · Hyperbrowser · 브라우저 공급자로서의 Antigravity · `stealth-browsing` 스킬(파일째). 명령·에이전트·스킬·Codex 사본·README 한·영·`.mcp.json.template`·`km-config.example.json` 에서 그 이름과 설치 안내를 모두 지웠습니다. `/km:knowledge-manager`·`/km:bulk` 의 허용 도구 줄에서도 `mcp__playwright__*`·`mcp__hyperbrowser__*` 를 뺐습니다.
- 예전 설정은 그대로 돕니다: `km-config.json` 의 `browser.provider` 에 `playwright`·`hyperbrowser`·`antigravity` 가 적혀 있어도 감지 대본이 `auto` 와 같게 다룹니다(고칠 필요 없음 · 출력 `reason` 에 그 사실을 한 줄 적음).
- SNS(Threads·Instagram 등): Aside·ego lite 로 엽니다. 둘 다 없으면 WebFetch 로는 본문이 나오지 않으므로 지어내지 않고 «실제 브라우저가 필요하다»고 알립니다.
- 설정 마법사(`/km:setup`): «Playwright MCP 서버를 설치할까요?» 질문과 설치 단계를 없앴습니다. 감지 결과에 따라 한 줄만 보여 줍니다 — «웹페이지는 Aside 브라우저로 읽어요.» / «웹페이지는 ego lite 브라우저로 읽어요.» / «웹페이지는 기본 읽기(WebFetch)로 읽어요. Aside 나 ego lite 를 깔면 SNS·막히는 페이지도 읽을 수 있어요 — 깔기만 하면 km 이 알아서 찾아요.» 끝 화면의 «고급 옵션 — Hyperbrowser» 안내는 SNS 안내 세 줄로 바꿨습니다.
- 뺀 OCR 스킬: `km-glm-ocr` · `km-paddleocr-vl`(파일째 · 에이전트 `skills:` 줄 · 스킬 표 · 참조 줄). **글자 인식은 kordoc 이 맡습니다.** kordoc 4.25.88 `--help`(2026-12-15)에서 확인한 것만 적었습니다: 이미지 파일은 OCR 자동 적용 · PDF 는 `--ocr-mode <auto|on|off|force>`(`auto` 기본 = 모델 캐시가 있을 때 자동 인식) · 수식 `--formula-ocr` · 손글씨 `--ocr-rec handwriting` · 기울거나 흐린 스캔 `--ocr-det medium`. 문서에 있던 `--ocr` 표기는 도움말에 없는 글자라 `--ocr-mode on` 으로 바꿨습니다.
- NotebookLM 통합 절(에이전트 정의)을 뺐습니다 — Playwright 자동화와 플러그인에 없는 에이전트 문서(`notebooklm-knowledge-manager.md`)를 가리키던 절입니다. 노트 분할 보기의 «⑤소스별»(NotebookLM 전용)도 함께 뺐습니다.
- PDF: kordoc 이 기본인 것은 그대로이고, «PDF 를 `Read` 로 바로 읽지 않는다»·«PDF 직접 Read 금지» 문장을 «kordoc 이 기본 · 쪽수가 적은 작은 PDF 는 `Read` 로 바로 읽어도 된다»로 누그러뜨렸습니다(명령 · 에이전트 · 스킬 3 · Codex 사본 2).
- 이미지를 못 내려받았을 때: 예전에는 Playwright 로 화면을 찍었는데, 이제 그 그림은 건너뛰고 원본 주소를 노트에 남깁니다.
- 낡은 표지 정리: 2026-03 이전부터 붙어 있던 «⭐ NEW»·«(NEW!)» 28줄 · `km-environment-detection` 의 «0.0 Team OS 인프라 확인»(팀 명령 전용 — `.team-os/registry.yaml`·`spawn-prompts` 와 플러그인에 없는 대시보드 확인) · 이미지 안내의 «AT 모드» 문장 2곳.
- 그대로 둔 것: `skills/pptx.md` 의 `playwright`(html2pptx 가 HTML 을 그릴 때 쓰는 라이브러리 — 웹 열기가 아님) · 실행 환경으로서의 Antigravity 안내(README · AGENTS.md · Codex 사본의 MCP 설정 자리) · `.team-os/graphrag` 경로(GraphRAG 엔진 기본 경로) · `km-rules-engine`·`km-archive-reorganization`·`km-batch-python`·`km-graphrag-search` 의 팀 작업 설명(이 플러그인의 팀 명령을 가리키지 않음) · 검색 문서의 «(1.8.x)» 표시(봉인 시험이 그 글자를 봄) · 지난 변경 기록과 `docs/plans/`.
- 시험: `scripts/tests/test_km_browser_detect.py` 를 새 순서로 고쳤습니다(둘 다 있으면 Aside · 예전 설정값 셋은 자동 순서 · 문서에 뺀 도구 이름이 남지 않았는지 · 내장 computer-use 칸에 조건이 적혔는지 · 설정 마법사가 브라우저 도구를 설치하지 않는지).
- 재지 않은 것: 내장 computer-use 로 실제 페이지를 읽는 판 · 스캔 PDF 의 `--ocr-mode on` · WSL·윈도우. 맥 실측은 작업 브랜치 결과 기록에 적습니다.

### 팀 명령 `/km:knowledge-manager-at` 을 뺌
- 뺀 것: 명령 `commands/knowledge-manager-at.md`(1.8.24 기준 1,221줄)와 에이전트 `agents/knowledge-manager-at.md`(157줄). 노트 정리는 `/km:knowledge-manager`(단일 에이전트 · 순차) 하나로 합니다. 폴더째 넣기는 `/km:bulk` 그대로입니다.
- 함께 고친 안내: README 한·영(명령 표의 줄 · «에이전트 팀으로 정리» 절 — «에이전트 도구» 문단은 `/km:knowledge-manager` 절로 옮김) · `CLAUDE.md` 명령 표 · `/km:knowledge-manager`(설명 줄의 «Agent Teams 미지원 환경용» · -at 안내 3줄) · `/km:reform`·`/km:interview` 각 1줄 · 에이전트 `knowledge-manager`(«-at 전용» 절과 -at 를 가리키는 3줄) · `km-workflow`(«병렬 검색 오케스트레이션» 절 · «워크플로우 (Agent Teams)» 절) · `km-environment-detection`(0.05 «병렬 모드 결정» · Phase 5 «병렬 검색 활성화») · `km-star-prompt`(별 묻는 자리 한 곳) · `km-image-pipeline`(참조 1줄).
- 까닭: 위 절들은 문서 스스로 «`/knowledge-manager-at` 의 설계 메모» · «병렬화는 `/knowledge-manager-at` 에서만» 이라고 적어 둔 곳입니다. 명령이 없어지면 가리킬 곳이 없습니다.
- 그대로 둔 것: 지난 변경 기록의 -at 문장 · `docs/plans/` 지난 설계 기록 · `scripts/tests/test_agent_frontmatter.py`(단일 에이전트가 팀을 꾸리지 않는다는 검사 — 그대로 통과) · `km-batch-python`·`km-archive-reorganization` 의 «Agent Teams worktree 버그» 설명(이 명령을 가리키지 않음).
- 화면 글이 바뀌는 곳: 명령 목록에 보이는 `/km:knowledge-manager` 설명이 «지식 관리 에이전트 - 단일 에이전트 순차 처리»가 됩니다(끝의 «(Agent Teams 미지원 환경용)» 빠짐). 명령 목록에서 `/km:knowledge-manager-at` 줄이 사라집니다.

### PDF 는 쪽수·크기와 상관없이 kordoc 하나로
- 무엇이 바뀌었나: `/km:knowledge-manager` 에 PDF 를 넣으면 쪽수·크기와 상관없이 [kordoc](https://github.com/chrisryugj/kordoc)(`npx -y kordoc@latest <파일> -d <폴더>`)으로 Markdown 으로 바꾼 뒤 그 md 를 읽어 정리합니다. «대용량 PDF입니까? marker_single 로 변환해서 처리하시겠습니까?» 질문(STEP 1.5 · -at 은 STEP 1.5B)을 없앴습니다. kordoc 이 기본이고, 쪽수가 적은 작은 PDF 를 `Read` 로 바로 읽는 것은 막지 않습니다(위 묶음). `/km:bulk` 일꾼도 PDF 를 같은 방법으로 읽습니다.
- 뺀 것: PDF 차례(Read → opendataloader-pdf → marker_single → GLM-OCR → Gemini OCR)와 `marker_single` 설치·사용 안내 전부(명령 2 · 에이전트 2 · 스킬 7 · Codex 스킬 사본 1 · README 한·영). 1.8.5 기록의 `marker_single` 문장은 지난 기록이라 그대로 둡니다.
- 실패했을 때: 최신판 변환이 실패하면(오류로 끝나거나 md 가 없거나 비면) `km-content-extraction` 에 적힌 확인된 판으로 한 번 더 돌리고, 그래도 안 되면 오류 한 줄을 알린 뒤 `Read`(쪽 범위를 나눠)로 읽어 이어 갑니다(끝 보고에 «kordoc 변환 실패 — Read 로 읽음»). 어느 경우에도 묻지 않습니다. kordoc 은 `npx` 로 실행하므로 Node.js 가 있어야 합니다(README 에 적음).
- 그림: PDF 에 그림이 있으면 kordoc 이 `-d` 폴더의 `images/<문서 이름>/` 에 그림 파일과 `manifest.json` 을 함께 냅니다. 이미지 수집 안내(`km-image-pipeline` · `km-content-extraction` · `km-export-formats` · 명령 두 개)의 폴더 경로를 그 꼴로 고쳤습니다.
- GLM-OCR · PaddleOCR-VL 스킬은 위 «옛 스킬·옛 웹 도구» 묶음에서 파일째 뺐습니다(글자 인식 = kordoc).
- 확인: 맥(Claude Code · kordoc 4.25.87)에서 1쪽 PDF 와 40쪽 PDF(그림 1장)를 kordoc 으로 직접 변환 — md 각 1개 · 40쪽은 5초 · 그림 폴더 꼴 확인. `/km:knowledge-manager` 저장 실측은 작업 브랜치 결과 기록에 적습니다. WSL·윈도우는 재지 않았습니다.

### 검색 서버 주소
- 명시한 서버가 답하지 않을 때 기본 주소로 다시 보내던 동작을 없앰 — 질의가 지정하지 않은 서버로 가지 않게. 서버 주소는 설정 → 환경값 `GRAPHRAG_API_URL` → 기본값 가운데 정해진 한 곳에만 한 번 보냅니다(`/km:search` · `.agent/skills/km-search` · 시험 `scripts/tests/test_search_tier1_endpoint.py`).

### 답 끝 줄
- 끝 줄의 글자 검색 칸 이름이 실제로 쓴 방식을 따릅니다 — 기본(볼트 파일을 직접 읽음)은 `· 로컬 <상태>(N건)`, Obsidian CLI 를 켜서(`KM_OBSIDIAN_CLI=on`) 실제로 불렀을 때만 `· CLI <상태>(N건)`. 상태 낱말 · 건수 · 칸 차례와 표지 이름(`CLI_STATE` · `cli_hits` · `KM_STAGES`)은 그대로입니다. 끝 줄을 «CLI» 낱말로 찾던 쪽은 «로컬»도 함께 봐야 합니다.

### 다른 하네스용 검색 스킬
- `.agent/skills/km-search`(Codex 등 다른 하네스가 읽는 사본)의 Tier 2 를 `/km:search` 와 같은 단계 대본 한 줄(`scripts/km_cli_stage.py` · Obsidian CLI 기본 끔 · 로컬 본문 색인 · 표지 줄 · 끝 줄 `· 로컬 …`/`· CLI …`)로 바꿨습니다. 예전 사본은 Obsidian CLI 를 직접 부르는 옛 절차(볼트 인자를 명령 뒤에 둠)였습니다. 깊은 검색(Tier 2-D)도 본 명령과 같은 꼴(대본이 찍은 `LOCAL_RANK_B64` 를 넘김)이고, 대본은 플러그인 폴더 → `~/.claude/plugins/cache` · `~/.codex/plugins` 차례로 찾습니다. 영수증에 Tier 2 칸(`t2:` · 단계 줄)을 더했습니다.

### 기본 길의 참조 읽기
- 기본 길(Obsidian CLI 끔)에서는 `/km:search` 가 Obsidian CLI 축 참조 파일(`search-references/tier2-struct-prelude.txt` · `tier2-cli.txt`)을 열지 않음 — 그 축 명령은 CLI 를 켰을 때만 쓰고, 끔이면 단계 대본이 이미 낸 1단 확장 줄과 원문으로 답합니다. 대본이 없을 때(`KM_STAGE=대본 없음`) `tier2-cli.txt` 로 가는 길은 그대로입니다.

### 짓지 않은 것
- 별칭 0.5 보조 표(머리말 별칭을 0.5 가중으로 따로 찾는 표)는 짓지 않음 — 지금 본문 색인(`scripts/km_fts5_ws.py`)이 별칭을 title 칸에 · 태그를 가중 tags 칸에 이미 담아, 그대로 더하면 같은 별칭·태그를 두 번 셉니다.

## 1.8.24 (2026-12-13) — 맥에서 `/km:setup` 을 돌릴 때마다 «GitHub 별» 창이 다시 뜨던 문제 고침
- 원인: 맥 Claude Code 의 Bash(zsh)는 따옴표 없는 변수를 낱말로 나누지 않아, 저장소 둘이 인자 하나로 `scripts/star-prompt.sh` 에 넘어갔습니다. 그래서 «이미 답함» 표시가 있어도 `check` 가 `ask` 를 냈습니다(저장소가 하나인 설치에서는 안 걸립니다).
- 고침: `scripts/star-prompt.sh` 가 받은 인자를 빈칸으로 다시 나눕니다. 부르는 쪽 글(`/km:setup` · `skills/km-star-prompt.md`)은 그대로입니다.
- 확인: 한 덩어리 인자 `check` = `answered`(고치기 전 = `ask`) · 나눈 인자 = `answered` · `test_star_prompt.sh` 7/7 · 맥 setup 한 판에서 별 창 0. WSL 은 bash 라 원래 안 걸리는 쪽이고 이 판으로 따로 재지는 않았습니다.
- 매니페스트 1.8.23→1.8.24(.claude-plugin · .codex-plugin) · `scripts/tests/test_search_tier2_axes.sh` 버전 고정 2줄.

## 1.8.23 (2026-12-13) — `/km:bulk` · `/km:setup` 이 서브에이전트(일꾼) 여럿에게 일을 나눠 맡김
- `/km:bulk`: 이제 파일 하나를 일꾼 하나가 맡아 한 번에 최대 4개씩 함께 노트를 씁니다(일꾼 모델 = haiku). 본 세션은 원본을 읽지 않고, 계획 표 · 확인 · 목차 노트 준비와 등록 · 링크 검사 · 기록 파일 · 구조 문서 갱신 · 요약만 합니다. 계획 표에 파일마다 저장 폴더와 목차 노트가 함께 나오고, 요약에 «일꾼 N개에 맡김» 과 «서브에이전트 위임 확인» 줄이 붙습니다. bulk 에서는 노트 분할이 «단일 노트»로 고정되고, 기존 노트 끝에 «관련 노트» 줄을 붙이지 않으며, PDF 마다 묻던 질문이 없어졌습니다. **bulk 의 고르는 창은 «표대로 넣기 · 일부만 · 멈추기» 확인 하나뿐입니다** — 정리 방식(상세 수준 · 중점 · 연결 수준)은 묻지 않고, 대본이 프로필(`_meta/USER-PROFILE.md`)의 낱말로 정하거나 없으면 기본값(상세 · 전체 균형 · 최대)을 써서 계획 표 아래 «정리 방식: …» 한 줄로 보여 줍니다(1.8.22 에서는 첫 파일에서 선호도 창이 한 번 떴습니다).
- `/km:setup`: 노트 폴더를 정한 직후 볼트 훑기와 환경 점검을 일꾼 둘 이상에게 동시에 맡깁니다. 질문 순서·질문 수·만드는 파일은 그대로이고, 위임이 확인되지 않으면 완료 화면에 한 줄로 알립니다.
- 누가 무엇을 하는지는 `scripts/km_delegation.yaml` 한 파일에 적혀 있고(모델을 바꾸려면 그 파일의 `model` 만 고칩니다), 새 대본 `scripts/km_delegation_gate.py` 가 쓰기 전에 발주 표를 찍고 끝에 일꾼 영수증과 실제 생긴 노트를 맞대어 확인합니다(표준 라이브러리만 · 도구 호출 자체는 보지 못하고 영수증과 파일로만 판정).
- `/km:bulk` 일꾼은 스킬을 싣지 않는 얇은 전용 에이전트 `bulk-worker`(`agents/bulk-worker.md`)입니다. 노트 한 장의 꼴: frontmatter `title · type: literature · tags · aliases · author · date · created · source · related` — `source` 는 절대 경로가 아니라 원본이 볼트 안이면 볼트 상대 경로, 홈 폴더 안이면 `~` 로 줄인 경로, 그 밖(WSL `/mnt/c/…` 등)이면 «원본 폴더 이름/상대 경로» 입니다(사용자 이름이 노트에 찍히지 않게) · 본문 `요약 · 핵심 내용 · 인용 · 관련 노트` 네 절은 항상 있습니다(인용할 문장이 없으면 «원본에서 그대로 옮긴 문장 없음»). 원본에 없는 내용은 쓰지 않습니다. 일꾼이 돌아올 때마다 대본이 노트의 frontmatter 칸과 네 절을 확인하고, 빠졌으면 한 번 다시 맡깁니다(칸·절 목록은 `km_delegation.yaml` 한곳). 노트 파일 이름도 대본이 정합니다 — 원본 파일 이름에서 확장자를 뺀 것(볼트에 같은 이름이 있으면 ` (2)`)이고 계획 표의 «저장 자리» 칸에 보입니다. 목차 노트 만들기와 링크 줄 붙이기도 대본 한 줄(`km_delegation_gate.py moc`)이 합니다. 확인 창의 제목·질문 글·선택지 글자도 정해져 있습니다.
- `/km:bulk` 저장 폴더는 모델이 아니라 대본이 정합니다 — `km_bulk_plan.py --json --vault <볼트>` 가 파일마다 종류 · 저장 폴더 · 근거 한 낱말을 싣습니다(frontmatter 종류 칸 → 파일·폴더 이름과 첫 제목 줄의 낱말 → 본문 앞 400자의 낱말 → 그 밖 순 · 같은 입력이면 늘 같은 결과). 발주 표에 «종류 · 저장 폴더 · 근거» 칸이 보이고, 폴더를 바꾸려면 `--folder` 로 정해 줍니다. 볼트에 같은 원본의 노트가 이미 있으면(새 `source` 꼴이든 예전 절대 경로든) 발주 표에 «이미 있음» 으로 나오고 일꾼에게 맡기지 않습니다.
- `/km:bulk` · `/km:setup` 의 발주 기록과 일꾼 영수증은 볼트 밖 임시 폴더(`$TMPDIR/km-runs/` · 없으면 `/tmp/km-runs/`)에 남습니다 — 볼트에 새 폴더가 생기지 않습니다. 대본 자리는 `/km:search` 와 같은 방식으로 찾습니다(Claude Code 가 바꿔 넣는 플러그인 경로 → 프로젝트 설치 → 설치된 플러그인 캐시의 가장 새 판).
- `/km:setup`: 볼트 경로를 물을 때 다른 볼트 경로를 후보로 보이지 않고, 읽기 일꾼은 고른 볼트 안만 봅니다. 질문 창의 선택지와 «(권장)» 표시는 문서에 적힌 그대로 띄웁니다(환경 점검 결과로 옮기지 않음 · 질문 수는 1.8.22 와 같음). 진행 글에 안쪽 절 번호 같은 말을 쓰지 않고, 끝 안내에 MOC-Map 에 무엇이 적혀 있는지 한 줄을 더했습니다.
- `/km:search`: `km-config.json` 에 `search.graphrag: false` · `search.memoryBank: false` 를 넣으면 그 폴더에서만 검색 서버와 지난 대화 조회를 끌 수 있습니다(키가 없으면 전과 같음). 설정 파일에 서버 주소를 적어 두면 그 주소가 안 될 때 이 컴퓨터의 다른 서버로 넘어가지 않습니다.
- `/km:search`: 연결된 검색 서버가 다른 볼트를 색인하고 있으면 그 결과는 기본으로 숨기고 한 줄로만 알리며, 내 볼트는 로컬에서 그대로 찾아 보여 줍니다(전에는 이때 내 볼트를 찾지 않았습니다). 서버 결과도 보려면 `search.showOtherVaultIndex: true`.
- 사용자가 할 일: 없음. Agent 도구가 없는 환경(Codex 등)은 지금처럼 순차로 처리합니다.
- 매니페스트 1.8.22→1.8.23(.claude-plugin · .codex-plugin) · `scripts/tests/test_search_tier2_axes.sh` 버전 고정 2줄 · `install-to-project.sh` 가 새 대본·명세를 함께 복사 · 새 시험 `scripts/tests/test_km_delegation_gate.py`.

## 1.8.22 (2026-12-13) — `/km:bulk` 후속 고침 · 검색 발췌 강조 겹침 수정
- 검색 결과 발췌: 원문에 이미 굵은 글씨가 있으면 `****낱말****` 로 겹쳐 보이던 것, 위키링크 `[[…]]` 안 낱말에 강조가 끼어 링크가 깨져 보이던 것을 고쳤다. 강조 전에 원문의 굵은 표시를 지우고(글자는 남김), 링크 안 일치는 강조하지 않는다. 강조는 여전히 4개까지.
- 발췌 강조를 `[[낱말]]` 대신 `**낱말**` 로 바꿨다(위키링크와 겹쳐 `[[[[…]]]]` 로 보이던 것 수정).
- `/km:bulk`: 끝 안내의 다시 색인 명령이 «제외 없음 / `--exclude`» 두 꼴로 보인다. 빈 볼트의 첫 노트에는 목차(MOC)를 만들고, 저장 폴더는 구조 문서를 먼저 따르며, 넣은 뒤 구조 문서를 새로 고친다. 구조 문서 경로에는 `Mine/`·`Library/` 접두 규칙을 적용하지 않고, 템플릿이 없으면 구조 문서 갱신을 건너뛴다.
- `/km:bulk` · `/km:knowledge-manager`: 빈 볼트에서 같은 자료를 넣으면 매번 같은 폴더에 들어간다. 구조 문서에 맞는 폴더가 없고 `Mine/`·`Library/` 도 없는 볼트는 정해진 표의 폴더(논문 → `10-논문/` · 웹 정리 → `20-웹정리/` · 본인 강의 → `70-내강의/` 등)를 쓰고, 저장 폴더를 고르는 창은 띄우지 않는다(계획 표 아래에 저장 폴더와 기록 파일 자리를 보여 주고 확인은 한 번). `Mine/`·`Library/` 를 쓰던 볼트는 그대로다.
- 기록 파일 `_km-log.md`: 볼트에 이미 있으면 그 파일에 이어 쓰고, 없으면 `Library/` 가 있는 볼트는 `Library/Research/_km-log.md`(이전과 같음), 그 밖은 `_meta/_km-log.md` 에 만든다. `/km:bulk` 계획 표 안내도 같은 말로 맞췄다.
- 사용자가 할 일: 없음.
- 매니페스트 1.8.21→1.8.22(.claude-plugin · .codex-plugin) · `scripts/tests/test_search_tier2_axes.sh` 버전 고정 2줄.

## 1.8.21 (2026-12-13) — `/km:bulk` 폴더째 원본 자료 일괄 저장(계획 표 먼저)
- 새 명령 `commands/bulk.md`(`/km:bulk <원본폴더> [--plan]`): 폴더 안 지원 파일(`.md` `.markdown` `.txt` `.pdf`)을 노트로 한꺼번에 넣는다. 순서 = 목록 대본 → 계획 표 → 확인(표대로 넣기 · 일부만 · 멈추기) → 파일마다 `/km:knowledge-manager` 한 건 저장 절차를 불러 노트 생성 → «넣은 것 · 건너뛴 것 · 실패» 요약 + 로컬 본문 색인 다시 짓기(`km_fts5_ws.py build`) 안내 한 줄. 노트 만드는 절차는 새로 쓰지 않고 한 건 처리를 가리켜 부른다. `--plan` = 표만 보여 주고 쓰기 0. 파일 하나가 실패해도 다음 파일로 간다. 원본 폴더는 읽기 전용.
- 새 대본 `scripts/km_bulk_plan.py`(Python 표준 라이브러리만 · 3.9 이상 · 새 의존 0): 폴더를 하위까지 훑어 «넣을 것» 과 «건너뛸 것(까닭)» 을 표 또는 `--json` 으로 낸다. 파일 안쪽은 읽지 않는다(이름·크기·종류만). 건너뜀 = 숨김 파일·폴더 · 심볼릭 링크(따라가지 않음) · 빈 파일 · `--max-mb`(기본 20) 초과 · 지원하지 않는 종류. exit 0 = 넣을 것 있음 · 1 = 없음 · 2 = 측정 불가(폴더 없음·폴더 아님).
- `scripts/km_fts5_ws.py`: `build`·`status` 에 `--format lines`(한국어 줄 글 — build = 노트 수·절 수·색인 파일 크기·걸린 시간 · status = 상태·FTS5 지원 여부·노트 수·절 수·마지막으로 만든 시각 · 기본 json 은 그대로) 와 `build --exclude <볼트 기준 폴더>`(여러 번 · 기본은 전부 넣음 · 절대 경로·`..` 거절 · 뺀 폴더는 색인 파일 `db_meta` 에 적혀 status 가 보여 줌 · 맞는 폴더가 없으면 줄 글에 «그런 폴더 없음») 를 더했다. 뺄 폴더를 안 줄 때 JSON 출력의 열쇠는 이전과 같다. `docs/body-fts-search.md`·README 해당 절 보강, `scripts/tests/test_km_fts5_ws_public.py` 에 시험 1건(`test_g`).
- 프로젝트 설치: `scripts/install-to-project.sh` 실행 도우미 목록에 `km_bulk_plan.py` 추가(8종 · `scripts/tests/test_install_to_project.sh` 기대 목록도 같이).
- 시험: 새 `scripts/tests/test_km_bulk_plan.py`(합성 폴더 · 갈래·까닭 · 종료 코드 0/1/2 · JSON · 같은 입력 같은 출력 · 원본 바이트·수정 시각 불변) — CI 에 추가. macOS 실측. 윈도우 WSL·네이티브 윈도우 실기와 슬래시 명령 본문의 Claude Code 안 실행은 미검증.
- 안내: `README.md` 한·영 명령 표와 `/km:bulk` 절.
- 사용자가 할 일: 없음. 쓰려면 `/km:bulk <폴더> --plan` 으로 표부터 본다.
- 매니페스트 1.8.20→1.8.21(.claude-plugin · .codex-plugin) · `scripts/tests/test_search_tier2_axes.sh` 버전 고정 2줄.

## 1.8.20 (2026-12-12) — 셋업·대량 작업 끝에 GitHub 별을 예/아니오로 한 번 묻기
- 새 도우미 `scripts/star-prompt.sh`(`check|yes|no|link OWNER/REPO…` · bash 3.2 이상 · 맥/리눅스/WSL 공용 명령만): gh 가 깔려 있고 로그인돼 있을 때만 묻고, 사용자가 **예**를 고른 때만 사용자 자신의 gh 로그인으로 `gh api -X PUT /user/starred/<저장소>` 를 부른다. 아니오·무응답·gh 미설치·로그인 안 됨이면 누르지 않는다. 한 번 답하면 `${XDG_STATE_HOME:-~/.local/state}/tofukyung-star/` 에 답을 남겨 다시 묻지 않는다(이미 별을 눌렀으면 묻지 않음). 토큰은 받거나 저장하지 않는다. `STAR_PROMPT_DRY_RUN=1` = 누르지 않고 명령만 보임.
- 순서 정본 새 `skills/km-star-prompt.md`: 고르는 창(`AskUserQuestion`)으로 «Knowledge Manager가 유용하셨다면 GitHub 별(Star)을 눌러 주시겠어요? (<저장소 이름들> · 내 gh 로그인으로 누릅니다)» — **예, 별을 누를게요** / **아니오** · 고르는 창이 없는 곳(Codex 등)은 응답 맨 위 한 줄. tofukyung-plugins 마켓플레이스로 깔았으면 질문에 그 저장소 이름도 밝히고 «예»면 둘 다 누른다.
- 묻는 자리: `/km:setup` 끝(Phase 5.9) · Mode R 대량 재편 끝 · `/km:reform apply` 끝 · 사람이 직접 부른 GraphRAG `build` 가 끝 코드 0 으로 끝난 뒤 · `/knowledge-manager-at` 처리 결과 보고 뒤. 어느 자리든 한 번 답했으면 다시 묻지 않는다.
- 시험: 새 `scripts/tests/test_star_prompt.sh`(가짜 gh · 7경우: 예 · 예 마른 실행 · 아니오 · gh 없음 · 로그인 없음 · 이미 답함 · 이미 별) — CI 에 추가.
- 사용자가 할 일: 없음. 별을 누르고 싶지 않으면 질문에 «아니오»를 고르면 다시 묻지 않는다.
- 매니페스트 1.8.19→1.8.20(.claude-plugin · .codex-plugin) · `scripts/tests/test_search_tier2_axes.sh` 버전 고정 2줄.

## 1.8.19 (2026-12-03) — `/km:tiro` 티로 회의 기록 가져오기(처음 세팅 · 지금 한 번 · 기간/노트 골라 가져오기 · 시간마다 자동)
- 새 명령 `commands/tiro.md`(`/km:tiro setup|now|pick|auto|status`): 티로(tiro.ooo) 회의 기록(요약 + 전사)을 볼트의 고른 폴더에 회의 1개 = 마크다운 파일 1개로 저장한다. 실제 가져오기는 새 대본 `scripts/km_tiro.py`(Python 표준 라이브러리만 · 3.9 이상 · LLM 호출 0)가 티로 공식 API(`GET /v1/external/workspaces` → `/workspaces/{guid}/notes` → `/notes/{guid}/paragraphs` · `/summaries`)를 읽기만 해서 한다.
- 가져오기 규칙: 같은 회의는 장부(`~/.km-tiro/ledger.json`, 회의 guid 기준)로 한 번만 저장 · 티로에서 내용이 바뀌면 사용자가 손대지 않은 파일만 다시 저장(고치거나 옮기거나 지운 파일은 덮어쓰거나 다시 만들지 않음 · «손댄 파일 보존») · 장부는 파일 하나 쓸 때마다 저장(중간에 끊겨도 앞서 쓴 기록 유지) · 무료 사용량 초과로 전사가 가려져 온 회의(`locked`)는 저장하지 않음 · 녹음 중이거나 요약이 아직 없는 회의는 기다렸다가 다음 실행에 다시 봄 · «지금 한 번»은 지난번 기준 시각에서 24시간 되짚어 조회하고 기준 시각은 성공했을 때만 전진 · 요청 한도(429)는 한 번 기다려 재시도.
- 개인 정보·키: 키는 대화·명령 인자로 받지 않고 사용자가 터미널에서 환경변수 또는 권한 600 파일(`set-key` 숨김 입력)로 넣는다 · 출력·로그·설정 파일에 키 값 0 · 시험용 주소 바꿈은 `127.0.0.1`/`localhost` 만 허용 · 다른 주소로 넘기는 응답(3xx)은 따라가지 않음(urllib 이 넘겨진 곳에도 인증 머리를 싣기 때문). 가리기(기본 켜짐 · 8갈래 각각 켜고 끄기: API 키 꼴·비밀번호 뒤 값·주민번호·카드·계좌·전화·메일·긴 숫자열)를 제목·파일명·요약·전사에 적용한다(외국인등록번호 · Bearer·JWT 꼴 키 · 15자리 카드 포함). 참석자 이름은 기본으로 인원 수만 적고, 전사의 화자도 기본으로 «화자 1·2…»로 바꿔 적는다(이름은 `--participants names` 일 때만).
- 안내 문서: 새 `docs/tiro-import.md`(방법 고르기 표 · 처음 세팅 · 파일 모양 · 가리기 · 문제 해결 · 키 없이 쓰는 티로 MCP 커넥터 소개), `README.md` 한·영 명령 표에 한 줄씩.
- 시간마다 자동(`/km:tiro auto on|off|status|print` · `km_tiro.py auto …`): 컴퓨터 예약에 «지금 한 번 가져오기»를 걸어 둔다 — macOS launchd(`~/Library/LaunchAgents/com.km-tiro.sync.plist` · 켠 즉시 1회 + 간격마다) · 리눅스 systemd 사용자 타이머(없으면 cron · `--platform linux-cron`, 다른 crontab 줄은 그대로) · 윈도 작업 스케줄러(`km-tiro-sync`). 간격은 사람마다 5~1440분에서 고름(기본 60). 예약은 파이썬 코드만 부르므로 LLM 호출 0. 키는 키 파일 길일 때만 켜짐(예약은 셸 환경변수를 못 읽음). `auto print` = 등록 없이 예약 내용과 켜기·끄기 명령만 보여 줌. crontab 을 읽지 못하면(«crontab 없음» 말고) 손대지 않고 멈춤 · 등록이 실패하면 이번에 만든 예약 파일을 거둬들임 · 다른 이름·운영체제로 다시 켜면 앞 예약을 지움 · 끄기는 꺼진 것을 확인한 뒤에만 기록을 지움 · systemd 값의 `%`·`$` 를 막음. 예약 실행과 손 실행이 겹치면 나중 것이 건너뜀(잠금 파일 · 잠근 프로세스가 없거나 2시간 넘은 잠금은 치움). 세팅 전 `status`·`check`·`sync` 가 빈 `~/.km-tiro` 폴더를 만들던 것을 고침.
- 프로젝트 설치: `scripts/install-to-project.sh` 실행 도우미 목록에 `km_tiro.py` 추가(7종).
- 보안 점검 반영: 예약 이름은 이 도구 것만 받음(맥 `com.km-tiro.` · 그 밖 `km-tiro-` 로 시작) · 이 도구가 만든 표시가 없는 예약 파일·cron 줄은 끄지도 덮지도 않음 · 저장 자리가 링크(끊긴 링크 포함)면 따라가 쓰지 않고 «손댄 파일»로 셈 · 노트 guid 는 영문·숫자·`-` 만 받음 · 목록 제목의 줄바꿈·제어 글자 제거 · 설정·장부·상태·로그 파일 권한 600, `~/.km-tiro` 700 · `set-key` 는 링크를 따라 쓰지 않고 처음부터 600 으로 만듦 · systemd 값에 줄바꿈 거절 · 가리기를 켠 채 갈래 0개 거절 · 이메일 규칙 길이 제한(8,000자 입력 0.455초 → 0.0001초) · 요약 번호를 주소에 넣을 때 이스케이프 · 안내 문서: 볼트 경로는 작은따옴표로 감싸 넣기, 맥 «전체 디스크 접근 권한»은 마지막 수단(볼트를 «문서»·«데스크톱»·iCloud 밖에 두기가 먼저).
- 예약 소유 확인 보강: 같은 이름으로 이미 올라가 있는 남의 launchd 작업 · 다른 자리의 같은 이름 systemd 단위는 끄지도 덮지도 않음 · 윈도 덮어쓰기(`/F`)는 우리 작업일 때만 · 예약 파일은 링크를 따라 쓰지 않고 임시 파일에 쓴 뒤 이름 바꾸기 · 다시 켜다 실패하면 원래 있던 예약 파일을 원래 내용으로 되돌림(새로 만든 것만 지움) · crontab 은 쓰기 직전에 다시 읽어 그 사이 바뀌었으면 쓰지 않음 · cron 표시에 설치 자리 지문 8자를 붙여 다른 설치의 같은 이름 줄은 건드리지 않음 · 최상위가 사전이 아닌 plist 도 «남의 것»으로 거절.
- 시험: 새 `scripts/tests/test_km_tiro.py`(가짜 티로 서버 · 188칸 — 세팅, 키 꼴·권한·노출 0, 다른 주소로 넘김(3xx) 거부, 머리 속성·파일명, 잠긴 전사 차단, 녹음 중 대기, 요약 권한 없음, 중복 건너뜀, 실패 때 기준 시각 유지·백오프, 다시 저장/손댄·옮긴 파일 보존, 중간 실패 때 장부 유지, 줄바꿈(CRLF) 재가져오기, 파일명 가리기, 화자 이름 숨김, 잘못된 날짜 입력, 세팅 전 읽기 명령이 아무것도 안 만듦, 예약 틀(launchd·cron·systemd·작업 스케줄러)과 가짜 예약 명령으로 켜기·상태·끄기, 겹침 잠금, 가리기 켜고 끄기, 쪽 넘기기, 429 재시도) — CI 에 추가. macOS 실측(시스템 파이썬 3.9.6 · 3.14, 빈 사용자 폴더에서 실제 티로 키로 세팅→목록→가져오기 · 시험용 이름으로 launchd 에 실제로 올려 1회 실행→내리고 지움→예약 0 확인) 통과. 리눅스·윈도 실기(예약 포함)는 미검증.
- 사용자가 할 일: 티로를 쓰지 않으면 할 일 없음. 쓰려면 `/km:tiro setup` 으로 시작(티로 API 키 발급 = https://platform.tiro.ooo/me/api-keys).
- 매니페스트 1.8.18→1.8.19(.claude-plugin · .codex-plugin) · `scripts/tests/test_search_tier2_axes.sh` 버전 고정 2줄.

## 1.8.18 (2026-11-30) — `/km:search` 로컬 본문 색인(SQLite FTS5) 선택 지원 및 프로젝트 설치 정합
- 새 대본 `scripts/km_fts5_ws.py`(Python 기본 `sqlite3` FTS5 `unicode61` · 임베딩 모델·외부 패키지·별도 서버 불필요): 사용자 자기 볼트에서 본문 전체(`notes_fts_uni`)와 H2/H3 소제목 단위(`sections_fts_uni`) 로컬 색인 DB 를 만들고(`build`), 1:1 RRF(`k=60`)로 질의(`query`)하거나 상태(`status`)를 확인할 수 있다. 노트를 더하거나 고친 뒤에는 같은 `build` 명령을 다시 실행해야 새 내용이 반영된다.
- 개인 정보·데이터 보호: DB 파일은 기본 위치가 볼트와 git 저장소 바깥 사용자 로컬 캐시 폴더이며(`.gitignore` 에 `*.db` 계열 패턴 추가), 빌드 시 심볼릭 링크는 가리키는 곳과 상관없이 건너뛰고(`O_NOFOLLOW` 포함), `--db` 대상에 일반 파일·심볼릭 링크·다른 SQLite DB 가 있으면 덮어쓰지 않고 중단한다. 임시 빌드 파일은 `tempfile.mkstemp` 로 배타 생성해 다 만든 뒤 한 번에 바꿔 끼운다.
- `/km:search` 단계 통합(`scripts/km_cli_stage.py`): 선택 단계 `stage_fts` 를 추가했다. 기본값 `KM_BODY_FTS=auto` 는 해당 볼트용 로컬 DB 가 있을 때만 상위 10건을 조회해 최대 8건의 `[fts]` 후보(경로·소제목 · 넘친 수는 `… 외 N건`)를 출력한다. 발췌 `[fts-snip]` 은 기본 끔(`KM_BODY_FTS_SNIPPET=off`, `on` 일 때 발췌 본문 160바이트 이하 한 줄 출력). GraphRAG 가 없을 때 후보가 잡히면 답 끝 줄이 `검색: 로컬 본문 색인(FTS5) …` 로 나온다. DB 미생성(`absent`)·끄기(`KM_BODY_FTS=off`)·DB 손상이나 FTS5 미지원(`error(…)`)·대본 모듈 없음(`unavailable`) 시 종료코드 0 으로 기존 경로(GraphRAG → Obsidian CLI → MCP → 텍스트 검색)로 조용히 폴백하며 GraphRAG 서버가 다른 볼트를 색인 중일 때(`VAULT_MODE=other`)는 로컬 DB 를 열지 않는다.
- 프로젝트 설치 정합(`scripts/install-to-project.sh` · `commands/search.md`): `install-to-project.sh` 가 실행 도우미 6종(`send_kakao.py`, `km_cli_stage.py`, `km_fts5_ws.py`, `km_cli_query.py`, `km_search_guard.py`, `km_tag_map.py`)을 `.claude/scripts/` 로 함께 설치하도록 확장했다. `commands/search.md` 의 Tier 2 대본 찾기에 프로젝트 설치본 자리를 더했다 — 찾는 순서는 플러그인 폴더(`${CLAUDE_PLUGIN_ROOT}/scripts/`) → 지금 작업 폴더의 `.claude/scripts/` → 전역 플러그인 캐시(`~/.claude/plugins/cache`)다.
- 안내 문서: 새 `docs/body-fts-search.md`, `README.md` 한·영 `/km:search` 절에 플러그인 터미널 빌드·재빌드·환경변수 끄기 안내를 추가했다. Codex 거울(`.agent/skills/km-search/SKILL.md`)에는 이 스킬 절차가 아직 본문 색인 단계를 자동 호출하지 않으며 직접 `query` 조회 또는 Claude Code `/km:search` 로 쓸 수 있음을 명시했다.
- 시험: 새 `scripts/tests/test_km_fts5_ws_public.py`(6건 — 합성 볼트 빌드, 질의·160B 발췌, 끄기·부재·손상·빈 볼트·`other`·FTS5 미지원 폴백, 외부 심링크·`--db` 덮어쓰기·임시 파일 보호, 빈 HOME 프로젝트 설치 종단간 실행) — CI 에 추가. macOS 실측 통과(Windows 실기는 미검증, `fcntl` 미사용·URI 경로 처리만 정적 확인).
- 사용자가 할 일: 기존 `/km:search` 는 설정 변경 없이 그대로 동작한다. 로컬 본문 색인을 쓰려면 터미널에서 플러그인 캐시(또는 `.claude/scripts/`·저장소 `scripts/`)의 `km_fts5_ws.py build --vault "<볼트경로>"` 를 실행한다(안내 `docs/body-fts-search.md`).
- 매니페스트 1.8.17→1.8.18(.claude-plugin · .codex-plugin) · `scripts/tests/test_search_tier2_axes.sh` 버전 고정 2줄.

## 1.8.17 (2026-11-23) — `/km:search` 가 근거 노트를 필요하면 20개까지 읽게
- 새 읽기 모드 WIDE(넓게 읽기): 답에 노트가 여럿 따로 들어가야 하는 질문에서 근거 노트를 최대 20개까지 읽는다. 들어가는 법은 셋이다 — 깃발 `--wide`·`-w` 또는 `--notes N`(1~20 으로 자름) · AUTO(전부·빠짐없이·목록·노트별 같은 전수 낱말, 요구 항목 6개 이상, 따로 짚은 대상 4개 이상) · DEEP 에서 8개를 다 읽고도 근거 없는 요구 항목이 남으면 올림.
- 읽는 법: 4개씩 묶어 한 번에 읽고 묶음마다 빠진 항목을 다시 본다. 앞 5개는 통째로, 6번째부터는 노트당 2,500자로 읽고(`km_note_caller.sh`), 잘린 노트가 필요한 항목과 맞으면 그 절을 다시 읽는다. 링크 추적과 규칙 원본 읽기도 20 안에 센다. 후보 수(top_k)는 WIDE 에서 20.
- 바뀌지 않은 것: QUICK(근거 1-2 · 총 3 · top_k 5)과 DEEP(3-5 · 링크 포함 총 8 · top_k 10) 기본값. 얕은 질문은 그대로 QUICK 이다.
- 표지: 시작 때 `READ_BUDGET=<모드>(cap N)`, 끝날 때 `reads=<k>` 를 찍는다.
- Codex 스킬 거울(`.agent/skills/km-search/SKILL.md`)에도 깃발·모드표·중단 규칙을 같이 넣었다.
- 시험: 새 `scripts/tests/test_search_read_budget.py`(문구·코드 계약 + 상한 블록 bash 실행) — CI 에 추가.
- 사용자가 할 일: 플러그인 업데이트 뒤 새 세션. 설정 바꿀 것 없음.
- 매니페스트 1.8.16→1.8.17(.claude-plugin · .codex-plugin) · `scripts/tests/test_search_tier2_axes.sh` 버전 고정 2줄.

## 1.8.16 (2026-11-20) — 에이전트 둘이 뜨게: `tools:` 줄 빼기 · `/knowledge-manager` 설명 바로잡기
- 에이전트 둘(`knowledge-manager` · `knowledge-manager-at`)이 뜨지 않던 것을 고쳤다. 앞머리(frontmatter) `tools:` 줄의 이름이 실제 도구 이름이 아니어서 Claude Code 가 «쓸 도구가 0개»로 보고 에이전트를 띄우지 않았다. 그 줄을 뺐다.
- 달라지는 점: 이제 두 에이전트는 **세션이 가진 도구를 그대로 물려받는다**(옛 `tools:` 줄이 적으려던 목록보다 넓다 — 세션에 있는 도구는 다 쓸 수 있다). 좁히고 싶으면 설치된 플러그인의 에이전트 파일(`agents/knowledge-manager.md` · `agents/knowledge-manager-at.md`) 앞머리에 `tools:` 줄을 직접 적는다(예: `tools: Read, Write, Bash`). MCP 도구도 쓰려면 `mcp__<서버>__*` 꼴로 함께 적는다. 도구 이름은 대소문자를 구별한다. 플러그인을 업데이트하면 에이전트 파일이 새 버전으로 바뀌므로 직접 적은 `tools:` 줄은 업데이트 뒤 다시 적어야 한다.
- `/knowledge-manager` 설명을 사실대로: 단일 에이전트 순차 처리이고 팀을 꾸리지 않는다. 팀 병렬은 `/knowledge-manager-at`. 에이전트 파일의 «명령 파일이 Agent Teams 를 자동 구성» 줄은 사실대로 고쳐 쓰고, 어느 명령도 실행하지 않던 Phase 0 · 0.5 는 «-at 전용» 절로 옮겼다. 스킬 두 곳(`km-environment-detection.md` 0.05 · `km-workflow.md` 병렬 검색 절)도 같은 뜻으로 고쳤다.
- 시험: 새 `scripts/tests/test_agent_frontmatter.py`(앞머리 tools 이름 · 본문이 쓰는 도구 · «명령이 팀을 꾸린다» 거짓 문장을 본다) — CI 에 추가.
- 사용자가 할 일: 플러그인 업데이트(`/plugin` 에서 km 업데이트 또는 `/km:km-update`) 뒤 새 세션(에이전트 목록은 세션을 열 때 읽는다). 설정 바꿀 것 없음.
- 매니페스트 1.8.15→1.8.16(.claude-plugin · .codex-plugin) · `scripts/tests/test_search_tier2_axes.sh` 버전 고정 2줄.

## 1.8.15 (2026-11-18) — README 에 kordoc 원본·만든 사람 표기 · PDF 안내 바로잡기
- README(한·영): 새 절 «한글 문서 변환 — kordoc» / «Korean Document Conversion — kordoc». km 이 kordoc 을 어디에 쓰는지, km 저장소에 kordoc 코드를 복사·수정해 넣지 않고 원본 패키지 최신판을 그대로 실행한다는 것(`npx -y kordoc@latest`), 만든 사람(딴짓하는 류주임 · Threads @chris_gomdori · GitHub @chrisryugj), 원본 저장소·라이선스(MIT), 변환이 이상할 때 kordoc 으로 직접 바꿔 보고 거기서도 같으면 kordoc 저장소 이슈로, km 에서만 그러면 km 피드백으로 알려 달라는 안내. 전에는 README 어디에도 kordoc 이 나오지 않았다.
- README `/km:knowledge-manager` 받는 입력에 한글(HWP·HWPX) 문서를 넣고, 한글 문서는 kordoc 으로 · 한국어 PDF·표가 복잡한 Excel/Word 는 기본 방법으로 잘 안 읽힐 때만 kordoc 으로 간다는 한 문장 추가(한·영).
- 출처: 만든 사람 표기·Threads 계정 = kordoc 저장소 소유자의 GitHub 프로필(이름·연결 계정) · 라이선스 = npm `kordoc` 패키지 정보와 원본 저장소 LICENSE 표기(MIT) · 2026-11-18 확인.
- PDF 안내 바로잡기(`skills/km-content-extraction.md` · `.agent/skills/km-content-extraction/SKILL.md`): 1.8.14 까지는 `pdfjs-dist` 를 kordoc 의 선택 의존성이라고 적었는데, kordoc 4.24.82 부터는 패키지 안에 든 엔진으로 PDF 를 읽고 `pdfjs-dist` 가 빠졌다(kordoc 변경 기록 · 4.24.83 패키지 정보에 `pdfjs-dist` 없음 확인). 따로 설치할 것이 없다는 결론은 같다. OCR 런타임은 그대로 선택 의존성.
- 사용자가 할 일: 플러그인 업데이트 뒤 새 세션(바뀐 PDF 안내는 그때부터 쓰인다). 설정 바꿀 것 없음.
- 매니페스트 1.8.14→1.8.15(.claude-plugin · .codex-plugin) · `scripts/tests/test_search_tier2_axes.sh` 버전 고정 2줄.

## 1.8.14 (2026-11-17) — 한글 문서 변환기 kordoc 을 늘 최신판으로
- 무엇이 바뀌었나: 한글·한국어 문서 변환 호출 `npx -y kordoc@4.24.47` → `npx -y kordoc@latest`(스킬 문서 4개 · 8곳: `skills/km-content-extraction.md` · `skills/km-workflow.md` · `.agent/skills/km-content-extraction/SKILL.md` · `.agent/skills/km-workflow/SKILL.md`). kordoc 은 새 판이 자주 나와서(2026-11-06 4.24.47 → 2026-11-17 4.24.83) 판 번호를 박아 두면 쓰는 사람은 계속 옛 판으로 변환하게 된다.
- 다시 `@latest` 로 가는 까닭: 1.8.3 은 npx 캐시에 남은 옛 판 때문에 `@latest` 를 골랐고, 1.8.12 는 판 번호를 박아 같은 문제를 풀면서 판이 바뀌는 때를 알 수 있게 했다. `@latest` 는 캐시에 옛 판이 있어도 실행할 때 npm 에서 최신판을 확인해 받으므로 캐시 문제는 그대로 풀린다(2026-11-17 작성자 기기에서 캐시의 4.24.45 가 4.24.83 으로 바뀌는 것을 확인). 대신 문서만 봐서는 어느 판으로 변환했는지 알 수 없다.
- 최신판이 실패할 때: 오류로 끝나거나 산출 md 가 없거나 비면, 마지막으로 확인한 판(`kordoc@4.24.83`)으로 한 번 더 돌린다. 다시 돌리는 명령은 km-content-extraction 의 버전 안내 줄 한 곳(Codex 사본도 한 곳)에만 적고, 워크플로 표는 그 줄을 가리킨다.
- 확인: kordoc 4.24.83 으로 HWP·HWPX·PDF·DOCX·XLSX 공개 문서 각 1건(공개 저장소 견본 4건 · 공공데이터포털 파일 1건) 변환 5/5 성공. 같은 파일을 4.24.47 로 변환한 결과와 대조하면 숫자 차이 0(5건 모두) · 표 줄 수 같음. 다른 점 두 가지 = 문서 속 BMP 그림을 PNG 로 저장(HWP·HWPX) · PDF 에서 두 줄로 갈렸던 한 문장을 한 줄로 이음. OCR(`--ocr`)은 다시 확인하지 않았다.
- anydoc 은 0.2.4 고정 그대로.
- 사용자가 할 일: 플러그인 업데이트(`/plugin` 에서 km 업데이트 또는 `/km:km-update`) 뒤 새 세션. 설정 바꿀 것 없음. 새 판이 나온 뒤 첫 변환은 npx 가 받느라 조금 더 걸린다(작성자 기기에서 받기와 판 확인 15초 · 받은 뒤 5개 변환 12초).
- 매니페스트 1.8.13→1.8.14(.claude-plugin · .codex-plugin) · `scripts/tests/test_search_tier2_axes.sh` 버전 고정 2줄.

## 1.8.13 (2026-11-12) — km:search 가 Obsidian CLI 단계를 빠뜨리지 않게: 단계를 대본 한 줄로
- 무엇이 바뀌었나: `/km:search` 의 Tier 2(볼트 확인 · 구조 문서 3개와 MOC-Map 경로 점수 · VAULT-STRUCTURE 폴더 줄 · 추천 태그 · CLI 글자 검색 · 1단 확장 = 속성·역링크·링크·태그·type)를 새 대본 `scripts/km_cli_stage.py` 가 한 번에 돈다. 명령 문서는 이 대본을 부르는 한 줄을 «글자 그대로» 실행하게 하고, 이 대본은 GraphRAG 결과가 있든(ok) 없든(꺼짐·실패) 늘 1회 돈다. 전에는 모델이 이 블록을 줄여 다시 쓰다가 단계를 빠뜨리는 일이 있었다.
- 같은/다른 볼트 가르기: 모델이 정하지 않고, 대본이 GraphRAG 결과 경로 상위 3건이 볼트에 실제로 있는지 보고 다시 정한다(`VAULT_MODE_CHECK=…` 줄 · 모델 판정과 다르면 대본 값을 따른다).
- 순서: 대본을 치기 «전»에는 볼트를 글자로 찾거나 읽지 않는다는 줄을 명령 문서 맨 앞 계약에 넣었다. 대본 뒤의 글자 찾기는 막지 않는다 — 명령 문서는 근거가 모자랄 때 `GREP_REASON=` 1줄을 먼저 찍게 하지만, 이 줄이 지켜지는지는 세지 않았다.
- 시한: CLI 호출마다 20초(`KM_CLI_TIMEOUT`) · 대본 1회 전체 90초(`KM_CLI_BUDGET`) · CLI 호출 최대 14번 · 시한 초과가 2번이면 남은 CLI 호출은 건너뛴다(글자 검색은 그래도 1회) · 첫 글자 검색이 빈 응답이거나 시한에 걸리면, 남은 시간이 호출 시한 이상일 때만 1회 다시.
- 볼트 지정: CLI 명령의 `vault=` 를 명령 «맨 앞»에 두도록 고쳤다(대본 · `search-references/tier2-cli.txt` 의 손 명령 · Tier 1-S · 역링크 1-hop). 명령 뒤에 붙인 `vault=` 는 무시되고 앱에서 지금 열린 볼트로 가는 것을 2026-11-11 확인했다 — 볼트를 여럿 연 기기에서는 전 판의 CLI 검색이 설정과 다른 볼트를 봤을 수 있다(전 판은 불일치 경고 1줄만 냈다). 손 명령에도 호출마다 20초 시한(`KM_CLI_TIMEOUT`)을 씌웠다.
- 새 대본 `scripts/km_tag_map.py`: 볼트의 TAG-Map(추천 태그 지도)을 만들고 읽는다. TAG-Map 이 없으면 추천 태그 단계는 `absent` 로 건너뛴다(검색은 계속). 만드는 법은 아직 안내하지 않는다 — 설치·셋업이 자동으로 만들지 않으므로 대부분 볼트에서 이 단계는 `absent`.
- 끝 줄: 답 마지막 줄은 여전히 «검색:» 으로 시작하지만 칸이 늘었다 — `· CLI <상태>(N건)` · 구조 문서 칸 안 `VS <n>줄` · `+ 태그 추천(<상태>)`. 다른 vault 면 `검색: GraphRAG 서버 (다른 vault 인덱스 — 서버 본문 기반)`. 대본이 그 줄을 찍고 모델은 그대로 옮겨 쓴다. 영수증은 `tiers_tried` 에 `t2:<CLI 상태>` 가 붙고, 대본의 `KM_STAGES …` 줄은 그 칸을 받는 helper 에만 넘긴다(실제 helper 로 기록 꼴을 확인하지는 않았다).
- 역링크 1-hop(Phase 2.5-B): Obsidian CLI `backlinks` 를 먼저 쓰고, CLI 가 없거나 목록이 아니면 전처럼 글자 찾기로 센다. 출력 줄 끝에 `BL_SRC=cli|grep|skip` 칸이 붙는다. Codex 사본(`.agent/skills/km-search/SKILL.md`)의 같은 블록도 같게 바꿨다.
- 사용자가 할 일: 플러그인 업데이트(`/plugin` 에서 km 업데이트 또는 `/km:km-update`) 뒤 새 세션에서 `/km:search` 를 쓰면 된다. 설정 바꿀 것 없음. Obsidian CLI 를 찾지 못한 기기에서는(윈도우는 CLI 기본 위치가 맥 경로라 `OBSIDIAN_CLI` 를 따로 주지 않으면 여기에 해당) 대본이 `CLI_STATE=absent` 를 찍고 구조 문서·텍스트 검색으로 계속 간다(맥에서 CLI 경로를 없는 곳으로 주고 1회 실행해 확인 · exit 0). 윈도우에서 실제로 돌려 보지는 않았다.
- 알려진 한계: 프로젝트 폴더 설치(`install-to-project.sh`)는 두 새 대본을 복사하지 않는다 — 그 설치에서는 (플러그인 캐시에도 대본이 없으면) 명령 문서가 «대본 없음»을 찍고 `search-references/tier2-cli.txt` 의 손 명령 절차로 간다(이 판에서 고친 볼트 지정·시한이 들어간 글). 대본의 시한 처리(프로세스 묶음째 끄기)는 맥·리눅스 방식이라 윈도우에서 CLI 가 시한에 걸리면 그 부분이 오류로 끝날 수 있다(코드 읽기로만 본 위험 · CLI 가 없으면 이 길에 안 들어감).
- 다음 판: 대본 전 볼트 찾기를 실제로 막는 «순서 지킴이» 훅은 이번 판에 넣지 않았다 — 이번 판에서 이 순서는 명령 문서로만 지킨다(훅은 시험을 거쳐 다음 판에). Codex 사본은 역링크 블록만 맞췄고, Codex 쪽 Tier 2 를 같은 대본 한 줄로 바꾸는 것도 다음 판.
- 시험: 봉인 시험 graph-expansion 의 줄 읽기가 새 `BL_SRC` 칸을 떼고 비교하도록 고침(기대 숫자 그대로 · 값 대조 58/58 같음) · `test_km_map_descent.py` B01 은 대본이 넘기는 `ROUTE_AMBIGUOUS` 를 입력으로 받게 고침 · `cells.manifest` 다시 봉인 · 매니페스트 1.8.12→1.8.13(.claude-plugin · .codex-plugin) · `test_search_tier2_axes.sh` 버전 고정 2줄.

## 1.8.12 (2026-11-08) — kepano/obsidian-skills 에서 세 조각 흡수: 설명서 정합 · 노트 문법 경고 검사 · 폴더 노트 표(.base) 검사기
- 설명서 = 실제로 도는 순서: 일반 웹 페이지 추출 1순위 = 브라우저 자동 탐색(ego lite → Aside) → playwright-cli → WebFetch. Scrapling(`scripts/scrapling-crawl.py`)은 플러그인에 없으므로 «선택 — 따로 설치한 경우에만 맨 앞에서 먼저 시도»로 내림(명령·에이전트·스킬·Codex 사본). 소셜 1순위도 명령 문서를 에이전트·스킬과 같게(브라우저 자동 탐색).
- 버전 고정: `kordoc@latest` → `kordoc@4.24.47` · `@firecrawl/anydoc` → `@0.2.4`(2026-11-06 두 버전 모두 실제 변환 실행 확인 · kordoc 4.24.47 은 2026-11-08 HWP·HWPX 각 1건도 다시 변환 확인). 1.8.3 은 «npx 캐시의 옛 버전» 문제로 `@latest` 를 골랐는데, 정확한 버전 번호를 적으면 같은 문제가 풀리고, 버전이 바뀌는 때를 알 수 있다. 올릴 때 = `npm view` 확인 + 1회 실행 + 문서 줄 함께.
- 노트 틀 = lint 필수 필드: 생성 틀에 `aliases`·`author`·`date` 추가(`agent-office/km-tools/lib/lint.py` 의 `REQUIRED_FIELDS` 와 맞춤) · 원자·MOC 틀에 빠져 있던 `source` 도 추가(원본 URL·파일명, 원본 없이 직접 쓴 노트면 «직접 작성» · 영어 vault 면 «original» 등 — 원본이 없을 수 있는 노트 틀 전부에 같은 규칙 · 소셜·유튜브·카톡·문헌 노트처럼 출처가 늘 있는 틀은 그대로) — 틀대로 만든 원자·MOC 노트의 lint 완전성(필수 5칸 중 채운 비율) 0.2 → 1.0(1.8.11 틀은 `tags` 만 있었음) · 카테고리 MOC 틀에도 `source` · 틀 안 날짜 꼴 = `YYYY-MM-DD` 하나(`created` 는 검색 시간축이 읽으므로 유지).
- 소셜 미디어 스킬 소개문(«Playwright CLI 기반»)도 실제 순서(브라우저 자동 탐색 → playwright-cli)로.
- 검색 설명서 `base:query` 줄: «쓰지 않는다(문법 미확정)» → 검색 축엔 안 쓰되 .base 검증용 문법·함정(오류도 종료코드 0 + `Error:` · 빈 .base 는 vault 전체) 실측으로 고침.
- 새 `scripts/km_ofm_lint.py`(경고 모드 · 표준 라이브러리): 헤딩·블록 링크 대상 · 콜아웃 타입 · 접기 위치 · `%%`/`==` 짝 · tags 공백·`#`. 링크 게이트와 «함께» 돌고(대체 ❌), 게이트가 면제하는 MOC 도 검사. 저장을 막지 않음(exit 0 · `--strict` 일 때만 1 · 측정 불가 2 — vault·노트 없음, 읽을 수 없는 노트(끊긴 심링크·권한)). 콜아웃 타입 검사는 사용자 CSS 로 만든 콜아웃에도 경고를 낸다(그땐 무시). 실제 vault 3만여 노트에 돌려 헛경고 3종(표 안 `\|` 별칭 · 조사·문장부호 앞에서 닫는 `==` · `f(x)==2` 같은 코드식)과 tags 경고 줄 번호 오귀속을 찾아 고침. 참고로 작성자 vault 에서는 경고가 1,854건(2026-11-06)에서 377건(2026-11-08 다시 측정 · 32,725 노트 · exit 0)으로 줄었다 — 다른 vault 에선 수치가 그대로 재현되지 않는다.
- 새 `scripts/km_base_check.py` + 문안 초안 `docs/plans/2026-11-06-folder-base-save-step-draft.md`: 폴더 노트 표(.base) 저장 조건 5 검사(시범 · 저장 흐름엔 아직 안 넣음 · exit 1 = 미통과 판정이고 저장을 막을지는 부르는 쪽이 정함). 폴더 조건은 경로 단위로 비교(`topic-x` 가 `topic-xy` 에 걸리지 않음) · 읽을 수 없는 .base·MOC = 측정 불가 2.
- `km_base_check.py` 는 Obsidian CLI 를 열어 둔 빈 파이프를 표준입력으로 주고 부른다 — 표준입력이 `/dev/null`(cron·CI)이면 큰 응답(2.3MB)이 0바이트로 오는 CLI 동작이 있어서다(실측).
- 시험: `scripts/tests/test_km_ofm_lint.py`(18) · `scripts/tests/test_km_base_check.py`(19) — CI 에 추가.
- 알려진 한계(다음 판): 닫히지 않은 `==` 가 아주 많은 긴 줄은 느림(40KB 한 줄 20~25초 · 두 번 측정) · `km_base_check.py` 중복 셈은 점 폴더(`.trash` 등) 안 .base 도 셈 · `--folder /` 는 폴더 조건이 늘 통과 · 끊긴 심링크 노트 하나가 있으면 전체 스캔이 측정 불가(2)로 끝남.
- 프로젝트 폴더 설치(`install-to-project.sh`)는 링크 게이트처럼 두 새 검사기도 복사하지 않는다 — 안내 문구의 «복사 안 함» 목록에 추가(그 설치에선 OFM 검사가 «측정 불가»로 건너뜀).
- 매니페스트: .claude-plugin 1.8.11→1.8.12 · .codex-plugin(동시) · `scripts/tests/test_search_tier2_axes.sh` 의 버전 고정 2줄.

## 1.8.11 (2026-11-07) — 검색 명령 문서의 내부 흔적 정리 · 영수증 helper 를 개인 경로 대신 git 뿌리에서 찾기
- `commands/search.md`·`.agent/skills/km-search/SKILL.md` 의 제목 괄호 3곳(메모리뱅크 축 · 영수증 · 1단 규칙 확장)에서 내부 사람 이름·메시지 번호·인용을 지우고 판·날짜만 남김(뜻 그대로).
- 영수증 helper(`km-search-receipt.py`) 폴백이 특정 사용자 홈 아래 고정 경로를 보던 것을, 플러그인 사본(`${CLAUDE_PLUGIN_ROOT}/scripts/`) → 볼트의 git 뿌리 → 지금 폴더의 git 뿌리 순으로 `.claude/scripts/km-search-receipt.py` 를 찾게 바꿈. 두 문서가 같은 꼴. 못 찾으면 기존처럼 영수증을 건너뜀. 실측: 볼트가 git 저장소가 아닌 설정(볼트 경로 = 동기화 사본)에서도 지금 폴더 쪽으로 찾음(bash·zsh × 볼트 경로 3가지 6/6) · git 밖 폴더 = 빈 값.
- Codex 사본도 플러그인 사본을 먼저 보게 됨(전엔 고정 경로 하나뿐).
- 시험: 기존 봉인 시험 그대로 통과(영수증 칸 포함) · 시험 파일 무변경.
- 매니페스트: .claude-plugin 1.8.10→1.8.11 · .codex-plugin(동시) · tier2 시험 버전 고정 2줄.

## 1.8.10 (2026-11-07) — km:search 지도 하강: 글자 점수가 애매하면 모델이 허브 설명을 읽고 내려간다
- 지금까지 Phase 0.4 는 MOC-Map 을 글자 점수(awk — 키워드가 몇 개 걸리나)로만 읽고 상위 허브 3개를 골랐다. 점수가 같은 허브가 많거나 키워드가 다 걸린 허브가 없으면 줄 순서로 잘렸다. 이제 그럴 때만 /km:search 를 돌리는 모델이 지도에 적힌 허브 한 줄 설명을 읽고 고른 뒤, 필요하면 폴더 하나 → 허브 노트 안 링크까지 내려간다(문서 목차를 먼저 읽고 내려가는 PageIndex 방식의 «추론 하강»을 지도에 맞춘 것 · 새 트리를 만들지 않고 있는 지도를 쓴다).
- 언제 타나: `route` 출력에 `ambiguous`·`ambiguity` 를 더함 — `no_match`(키워드가 걸린 허브 0) · `partial_match`(모든 키워드를 가진 허브 없음) · `tie_at_cut`(3번째와 4번째 허브 점수가 같음). 이 셋 중 하나이거나 Phase 0.6 의 `target_status=ambiguous` 면 하강, 아니면 현행 그대로. 다른 vault(`VAULT_MODE=other`)는 로컬 지도 접근 0 그대로.
- 기존 글자 점수 경로는 폴백으로 남는다: `route` 의 기존 칸(허브·점수·순서·근거 줄)은 1.8.9 와 글자까지 같다(지도 1개 × 시험 키워드 30벌 대조 30/30) · 메뉴 실패·고를 것 없음 = 글자 점수 허브 그대로.
- 새 하위 명령(모델 호출 없음 · 대본은 여전히 네트워크를 쓰지 않음): `menu`(글자가 하나라도 걸린 허브 ≤60 — 제목·폴더·한 줄 설명·vault 경로, 최상위 폴더별 허브 수 · `--folder` 면 그 폴더 아래 허브를 들어오는 링크 많은 순 ≤60 + 하위 폴더 수) · `outlinks`(허브 노트 한 개의 링크 ≤40, 링크가 놓인 줄 글 포함 — 본문 2,500자 예산과 별개 · 원문 찾기와 같은 «심볼릭 링크를 따라가지 않는 열기» · vault 밖·절대 경로 = «미확보» exit 3). 하강 단계는 합계 ≤3(메뉴 1 · 폴더 ≤1 · 허브 안 ≤1).
- 근거 수치 [주의: 골드셋 30문항은 사람 검수 전 초안] — 같은 30문항 · 같은 키워드(문항마다 1회 뽑아 고정) · 판정 모델 Sonnet(도구 끔 · 질문과 메뉴만 봄, 정답 이름은 프롬프트에 없음) · 2회 반복:
  - hit@5(상위 5 안에 정답 노트): 현행(허브 ≤3) 9/30 · 같은 점수 상위 5 12/30 · **새 경로 15/30**(2회 모두).
  - hit@1: 현행 6/30 · **새 경로 11/30 · 9/30**.
  - 정답이 지도에 있는 문항(21): 현행 9 · 상위 5 12 · 새 경로 13. 정답이 지도에 없는 문항(9 — 허브 «아래» 노트): 현행 0(허브만 내므로 원리상 0) · 새 경로 2.
  - 비용: 하강을 탄 문항 29/30(애매 신호가 거의 늘 켜짐 — `tie_at_cut` 26 · `partial_match` 16 · `no_match` 1) · 문항당 모델 판단 단계 평균 1.47·1.57 · 문항당 시간 현행 0.03초 → 새 경로 평균 6.2초(중앙 5.3·6.2 · 최대 11.8) · 단계당 입력 약 4.7천 토큰(최대 1.1만).
  - 잃은 문항도 있다: «같은 점수 상위 5»는 맞혔는데 새 경로가 놓친 문항 회차마다 3(현행 허브 3개 대비로는 2·1) · 현행이 1위로 맞혔는데 새 경로가 1위를 놓친 문항 2·3. 시험의 판정 모델은 별도 호출로 흉내 낸 것이고, 실제 /km:search 에선 실행 중인 모델이 같은 메뉴를 읽는다.
- 한계: Codex 쪽 사본(`.agent/skills/km-search/SKILL.md`)엔 이번 판이 들어가지 않았다(Claude Code 명령만 · 1.8.7 과 같은 처리). 애매 신호가 거의 늘 켜지므로 사실상 하강이 기본 경로가 된다 — 신호를 좁히면(예: `tie_at_cut` 제외 → 17/30 에서만 하강) 같은 30문항에서 hit@5 가 11·10 으로 떨어졌다(같은 문항으로 고른 사후 비교라 참고만).
- 시험: `scripts/tests/test_km_map_descent.py`(17칸 — 기존 칸 불변 · 애매 신호 3종 · awk 와 같은 점수 · 메뉴 상한·폴더·vault 밖 링크 · 허브 링크 2,500자 뒤까지 · vault 밖·심볼릭 링크 = 미확보 · 명령 본문의 새 블록을 bash·zsh 로 실제 실행) — CI 에 추가.
- 매니페스트: .claude-plugin 1.8.9→1.8.10 · .codex-plugin(동시) · tier2 시험 버전 고정 2줄.

## 1.8.9 (2026-11-06) — 명령 본문의 `$0`·`$1`·`$2` 가 질문 낱말로 바뀌던 문제
- Claude Code 는 슬래시 명령 본문을 싣기 전에 `$ARGUMENTS` 와 함께 `$0`·`$1`·`$2`… 도 사용자가 친 낱말로 바꿔 넣는다(`$0` = 첫 낱말, `$1` = 둘째 낱말) — 코드 블록·작은따옴표 안도 가리지 않는다. 그래서 `/km:search 8월 중순 회의 기록` 처럼 낱말이 두 개 이상인 질문이면 1단 검색 함수가 `"중순/api/search?q=…"` 로 깨져 서버를 못 부르고, 메모리뱅크 축 awk 가 `{print "V\t" 8월}` 로 깨졌다(실제 모델은 부르지 않고, 가짜 API 서버로 슬래시 명령이 보내는 첫 요청을 받아 확인). 그 번호의 낱말이 없으면 그대로 남아서 한 낱말 질문에선 안 보였다.
- 고친 곳 10곳 — `commands/search.md` 9곳(메모리뱅크 축 awk 4 · `gr_fetch` 1 · `cliq` 2 · 최신 확인 질의 awk 2) · `commands/knowledge-manager-setup.md` 1곳(awk). 뜻이 같고 치환되지 않는 꼴로: 셸 `"$1"` → `"${1}"` · awk `$0`·`$1` → `$(0)`·`$(1)`. Codex 사본(`.agent/skills/km-search/SKILL.md`)의 같은 3줄(5곳)도 똑같이 고침 — Codex 는 치환하지 않지만, Tier 0 시험이 두 파일이 글자까지 같은지 대조한다.
- `\$1` 로 막으면 안 된다 — Claude Code 가 역슬래시를 떼고 `$1` 을 남긴다(실측).
- 그대로 둔 것: `commands/search-references/*.txt` 와 스킬로 등록되지 않은 `skills/*.md` 단독 파일은 Read 로만 읽혀 치환되지 않는다(가짜 서버가 받은 요청 본문에 실리지 않음을 확인).
- 시험: `scripts/tests/test_command_posargs.py` — `commands/*.md` · `skills/*/SKILL.md` 에 `$숫자` 0 (일부러 넣은 틀린 꼴은 잡고 고친 꼴은 통과하는지 함께 확인) + 바꾼 꼴이 옛 꼴과 같은 출력(awk·bash·zsh) — CI 에 추가. 옛 판(1.8.8)에선 2파일 FAIL.
- 매니페스트: .claude-plugin 1.8.8→1.8.9 · .codex-plugin(동시) · tier2 시험 버전 고정 2줄.

## 1.8.8 (2026-11-05) — PDF 전용 명령 지움
- /km:pdf 명령(`commands/pdf.md`)을 지움 — PDF 도 `/km:knowledge-manager` 로 저장되므로 따로 명령이 필요 없음. 큰 PDF·한글 경로 PDF 는 `marker_single` 로 바로 바꾼다(README·명령·에이전트 안내를 그 길로 고침). PDF 처리 기능(`skills/pdf.md` 안내·추출 스킬·kordoc)은 그대로. 판 번호 1.8.7→1.8.8(플러그인 설정 2곳 · 시험 2줄).

## 1.8.7 (2026-11-05) — km:search 원문은 결과 경로로 찾기 · 지도 노트 위키링크 이름 풀기
- 원문 찾기: 검색 결과의 원문을 `entity`(이름)가 아니라 결과의 `source_note`(경로)로 찾는다 — `scripts/km_note_caller.sh` → `scripts/km_search_guard.py`. 같은 vault 면 vault 안의 그 경로만 읽고 서버를 부르지 않는다. 다른 vault 면 서버 `/api/note` 를 한 번 부르되, 돌아온 `note_path` 가 기대한 `source_note` 와 유니코드 정규화(NFC) 뒤 글자 그대로 같을 때만 본문을 쓴다(이름만 같은 노트 ❌ · 앞 폴더 떼기 ❌). 경로 없음·절대 경로·부모 폴더 탈출·심볼릭 링크·다른 경로·깨진 응답·HTTP 실패·256KB 넘는 노트 = «원문 미확보»(exit 3) — 확보 0건을 성공으로 세지 않는다. 연결 3초·전체 15초·본문 앞 2,500자는 그대로. 같은 vault 읽기는 심볼릭 링크를 따라가지 않는 열기(`O_NOFOLLOW` · 폴더 기준 열기)가 되는 OS(맥·리눅스)에서만 하고, 그게 안 되는 파이썬(Windows 등)에선 멈추지 않고 «원문 미확보»로 빠진다(Windows 실측 전).
- 지도 노트 위키링크 이름 풀기: 지도(MOC) 노트에 실제로 적힌 `[[이름]]` 을 따라갈 때 `scripts/km_wikilink_resolver.py` 가 같은 vault 의 md 파일 목록에서 이름을 푼다. 후보 1개 = 그 경로 · 2개 이상 = 같은 줄의 백틱 폴더 힌트(vault 뿌리 기준 경로)로 좁히고, 안 좁혀지면 «모호»(추측 ❌) · `/` 가 든 링크 = 폴더 경계 기준 끝맞춤(여전히 후보 1개만) · 다른 vault = 로컬 파일 목록·본문 읽기 0 · 파일 목록을 끝까지 못 읽었으면(읽기 오류·유니코드 정규화 충돌) «미확보». 풀린 경로는 위 원문 찾기 검사를 그대로 거친다.
- Phase 0.4(구조 문서 축): MOC-Map 앞 130줄만 보던 허브 매핑을 지도 전체로 넓힘(점수·순서·최대 3허브 규칙은 그대로). 130줄은 근거로 읽는 줄 수 상한이고 후보를 찾는 범위를 자르지 않는다. 출력 줄이 `ROUTE_SCAN=ok|unmeasured ROUTE_HUB_COUNT=…` + 결과 JSON 으로 바뀜.
- 한계: 본문은 앞 2,500자 고정 — 찾던 내용이 그 뒤에 있으면 못 가져온다(실측 사례는 2,500자 경계 1자 앞에서 끝났다). Codex 쪽 사본(`.agent/skills/km-search/SKILL.md`)엔 이번 판이 들어가지 않았다(Claude Code 명령만).
- 시험: `scripts/tests/test_km_note_fragment_boundary.py`(경계 1자 앞에서 끝나는 주소 = 통째로 옴 · 1자 밀면 잘림 · 같은/다른 vault 두 길) · `scripts/tests/test_km_note_guard_platform.py`(심볼릭 링크 막는 열기가 없는 파이썬 흉내 → «원문 미확보» exit 3 · 원래 환경은 그대로 읽음) — CI 에 추가.
- 매니페스트: .claude-plugin 1.8.6→1.8.7 · .codex-plugin(동시) · tier2 시험 버전 고정 2줄.

## 1.8.6 (2026-11-05) — 브라우저 자동 탐색: ego lite → Aside → 기존 순서
- 웹 페이지를 브라우저로 열어야 할 때 km 이 먼저 `scripts/km_browser_detect.py` 를 한 번 돌려, 깔려 있고 대답하는 브라우저를 고른다: ego lite(`ego-browser skill` 안내가 끝까지 나옴) → Aside(`aside --version` 성공) → 기존 순서(Playwright CLI → Playwright MCP → WebFetch). 사용자가 브라우저를 고르거나 설정하는 단계는 없다.
- 실행 파일 절대 경로를 돌려준다 — `~/.local/bin` 이 PATH 에 없는 맥에서도 ego lite·Aside 를 찾는다(고정 설치 폴더도 본다). 확인 명령마다 시한(기본 15초 · `KM_BROWSER_PROBE_TIMEOUT`)이 있어, 멈춘 CLI 가 있어도 한 도구당 최대 15초만 기다린다.
- ego lite 가 꺼져 있어도 `ego-browser nodejs` 명령이 앱 창을 띄운다(맥 실측) — 따로 켜는 단계 없음.
- ego lite 는 에이전트 작업을 별도 작업 공간에서 해서 창엔 빈 새 탭만 보인다 — 처음 열 때 «숫자 버튼 → ‘km read’ 공간» 한 줄을 사용자에게 알린다(맥 실측).
- ego lite 가 사이트 권한 창(알림 허용 등)에서 «사용자 차례»로 멈추면 다른 브라우저로 넘어가지 않고, ego lite 창에서 무엇을 누르면 되는지 안내한 뒤 같은 작업 공간에서 이어 간다. 1.8.6 맥 실측에서는 «실행 중 실패하면 다음 칸» 문장대로 Aside 로 넘어갔다. ego lite 안내대로 권한 창은 사용자가 처리하고, 봇이 우회하지 않는다. 추출 스킬·에이전트·스텔스 문서의 «실패하면 다음 순위» 줄 4곳에도 같은 예외를 넣었다.
- `browser.provider`: 새 기본값 `auto`(설정 마법사 · km-config.example.json). 예전 기본값 `aside`(1.8.4~1.8.5 예시)가 적힌 설정은 Aside 가 깔려 있고 대답하면 Aside 를 먼저 쓰고, 아니면 자동 순서로 넘어간다. `playwright`(예전 설정 마법사 기본값)는 `auto` 와 같게 다뤄 자동 순서(ego lite → Aside → 기존 순서)를 따른다. `hyperbrowser`·`antigravity` 를 적은 경우만 그대로 따른다.
- 설정 마법사(`/km:setup`): Playwright 설치 질문 전에 감지기를 돌려, ego lite·Aside 가 있으면 질문을 건너뛰고 «웹페이지는 ego lite(또는 Aside)로 읽어요» 한 줄만 보여 준다. 끝 요약의 도구 줄도 실제 상태대로. (1.8.5 실측: ego lite 가 있어도 «웹 = Playwright 필수»로 설치를 권하고, 끝 안내도 «웹페이지 = Playwright 먼저 설치».)
- 문서: 명령(`commands/knowledge-manager.md`)·브라우저 추상화·추출 스킬·에이전트 정의·Codex 사본의 «Aside 3순위» 자리를 «브라우저 자동 탐색» 자리로 바꿈. Scrapling 이 없을 때 3순위(브라우저)를 건너뛰고 Playwright CLI 로 가던 문장도 고침.
- 시험: `scripts/tests/test_km_browser_detect.py`(ego 만 · Aside 만 · 둘 다 · 둘 다 없음 + PATH 밖 설치 · 대답 없는 CLI · 시한 · 설정값 갈래) — CI 에 추가.
- 한계: 설정은 지금 작업 폴더의 `km-config.json` 을 vault 쪽보다 먼저 읽는다 · 감지 대본이 여러 판 깔려 있으면 이름순 마지막 하나를 쓴다 · Windows 는 PATH 만 본다(고정 설치 폴더는 맥·리눅스 기준 · 실측 전).
- 매니페스트: .claude-plugin 1.8.5→1.8.6 · .codex-plugin(동시) · tier2 시험 버전 고정 2줄.

## 1.8.5 (2026-10-31) — km:search 규칙 원본 단계 · 메모리뱅크 3건 고정 · 깊음 모드 그래프 확장
- 규칙 원본 축(구 Tier 1-R)을 Tier 0 블록(메모리뱅크 블록과 같은 Bash 호출)으로 옮김. 돌릴지 판정을 모델이 넘기는 `VAULT_MODE` 대신 `km_rules_route.py --auto` 가 직접 함(끔 스위치·서버 응답·결과 source_note 의 vault 실재) — `other` 확정 때만 건너뜀. 실측: 옛 판은 모델이 블록 자체를 안 돌린 회차가 15 중 11.
- 순위: rg 축 길이 정규화(BM25 꼴) · 조사 떼기 = 남는 줄기 2자 이상일 때만 · 루트 AGENTS.md·CLAUDE.md 를 코퍼스에 늘 포함. 원본 우선 원칙(규칙·절차 질문이면 후보 원본 최소 1개 Read · 원본 = 현재 기준).
- 끝 결정까지 읽기: 규칙 원본 후보마다 그 파일의 결정 표지(해제·대체·정정·철회) 줄 번호를 들여쓴 한 줄로 덧붙임 — 질문 낱말 겹침이 가장 큰 제목 절의 줄 범위 + 그 절 안 표지 줄 + 파일 마지막 표지 + «그 줄까지 읽고 날짜가 가장 늦은 결정 = 현재 기준». 실측 동기: 원본을 열고도 앞 «재개» 문단만 읽고 몇 줄 아래 «해제» 문단을 놓친 회차(9문항 중 1).
- 노트 미리 찾기: 후보 원본 안 `[[노트]]`(+ 백틱 `이름.md` · vault 에 실재하는 백틱 슬러그)를 대본이 vaultPath 안 파일 이름(`rg --files` · 없으면 os.walk · 시한 20초)으로 미리 풀어 `↳ 가리키는 노트` 줄로 덧붙임 — 경로 · «규칙 원본» · «볼트에 없음» · 찾기 실패는 «노트 찾기 못 함(부재 아님)» · 늘 «레포 전체 훑기 ❌». 고른 절 안 링크 먼저, 파일 전체 ≤12 · «못 함» 줄 끝 = vault 한정 `rg --files --hidden -g <이름>.md -- "$VAULT_PATH"`. 실측 동기: 노트 1개를 찾으려 레포 루트에서 prune 없는 find·grep -r 로 문항 시한 초과(4칸 중 3칸). 두 판 번갈아 3회 × 켬·끔: 첫 시도 시한 4/6 → 0/6.
- 영수증 절 vault-lookup = 시한 20초(`KM_VL_TIMEOUT`) — perl 로 감싸 프로세스 묶음째 끔 · 넘기면 `VL_HITS=timeout` + 기존 «VL_UNAVAILABLE=1 — 부재 단정 금지»(timeout = 부재 증거 아님). 실측 동기: 부하 때 vault-lookup 단독 183–221초.
- Tier 1 끔 스위치(`~/.claude-state/km-search-graphrag-off` 있으면 Tier 1 건너뜀 · `GRAPHRAG_STATE=disabled` · 실패 상태로 셈 · tier4 안내 문구 · Codex 쪽 km-search SKILL 같은 스위치) — 그동안 설치 캐시에만 있던 로컬 손질을 원본에 들임.
- 경로 줄 `${CLAUDE_PLUGIN_ROOT:-}` → `${CLAUDE_PLUGIN_ROOT}`(Claude Code 가 명령 본문의 `${CLAUDE_PLUGIN_ROOT}` 만 절대 경로로 바꿔 넣음 · `:-` 꼴은 그대로 남아 find 폴백으로 빠짐) — 규칙 원본 줄 · Tier 1-S `KM_CLI_Q` 줄 · 영수증 helper 줄.
- 영수증 helper 는 플러그인에 싣지 않는다 — 착수 게이트(vault 훅)와 짝인 vault 사본 하나가 정본이고 그쪽이 보통 길(사본이 둘이면 서로 어긋난다). helper 가 구판(`--km-mode` 모름)이면 `tiers_tried` 끝에 `rcpt:repo-legacy` + `RECEIPT_FALLBACK=repo-legacy` 줄(`src` 는 그대로 — 착수 게이트가 `src=manual` 만 셈).
- Tier 0(메모리뱅크): `--limit 3` 인데 6건이 나오던 문제 수리. memory-bank `search` 의 기본(both) 모드는 의미 검색 상위 N 과 글자 검색 상위 N 을 합친 뒤 자르지 않아 최대 2N 을 낸다. 이제 의미(`--vector --limit 2`)와 글자(`--text --limit 1`)를 따로 1번씩 부르고 `Lines A-B in <jsonl 경로>` 로 중복을 지워 합계 ≤3 으로 고정한다(겹치면 점수가 있는 의미 쪽을 남김). 라벨 `[mb:의미]`(% = 의미 유사도) · `[mb:글자]`(글자 그대로 일치 · 점수 없음). `MB_HITS` = 중복 제거 뒤 블록 수.
- Tier 0: 종료 코드를 `grep` 이 아니라 `node` 에서 받는다(옛 블록은 파이프 끝 `grep -v` 의 종료 코드로 ok/error 를 갈랐다). 한쪽만 실패해도 `error`, 살아 있는 쪽 블록은 그대로 보인다. 걸러 낸 블록을 bash 출력에 찍는다(옛 블록은 상태 줄만 찍어 결과 블록이 모델에 닿지 않았다).
- Phase 2.5-B(그래프 확장): backlinks 계수 명령과 정수 `BACKLINKS_N` 을 참조 파일(`search-references/phase-2.5-graph.txt`)에서 본문으로 옮김 — DEEP 이 참조 파일을 읽지 않아도 돈다. 계수 = 목록 자르기 전 전체 파일 수 · 0 도 0. 참조 파일엔 «본문으로 옮김» 1줄과 링크 추적 예산만 남김. 정상 QUICK 경로의 참조 Read = 0 은 그대로.
- 끝 줄 형식: DEEP 이고 `VAULT_MODE` 가 `other` 가 아니면 `+ 그래프 확장(backlinks N)` 생략 금지. 생략은 QUICK(2.5-B 안 돌림)·`other` 만. 같은 규칙을 적어 둔 참조 파일(`search-references/modes-output.txt`)도 맞춤 · `tier2-cli.txt` 의 «2.5-B backlinks 호출 = 1단 ② 로 대체»에 «grep 계수는 그대로» 덧붙임.
- 영수증: DEEP 이면 `--graph-expansion <done|skipped:사유>` · `--backlinks <N>` 을 넘긴다 — 단 helper `--help` 에 두 인자가 있을 때만(모르는 helper 에 넘기면 argparse 오류로 영수증이 깨진다). 없으면 `KM_RECEIPT_GRAPH_FIELDS=unsupported` 1줄.
- Phase 0.4(구조 문서 축) 절을 Tier 1 성공 계약 뒤(Tier 1-S 앞)로 옮김 — 실행 순서 계약(Tier 1 curl 전 vault 접근 금지)과 문서 차례를 맞춤. 본문 그대로, 제목 단계만 `##`→`####`(Tier 1 아래로 들어가게).
- 두 진입 파일(commands/search.md · .agent/skills/km-search/SKILL.md) 같은 뜻으로 수정.
- 시험: `scripts/tests/test_km_rules_route.py`(규칙 원본 대본) · `test_search_tier0_mb.sh`(가짜 memory-bank CLI · 의미 2+글자 1 → 3 · 겹침 → 2 · CLI 없음 → absent · 오류 → error · 결과 없음 → 0 · `--limit` 무시 CLI → 3 · 같은 가짜로 옛 블록 → 6) · `test_search_graph_expansion.sh`(링크 있는 노트 → 독립 계수와 같음 · 고아 노트 → 0 · 영수증 새/옛/반쪽 helper · 절 차례). 두 셸 시험은 bash 와 zsh 에서 돌리고 CI 에 추가.
- 보안·실패 처리 고침(공개 전 검토 반영): ① 그래프 확장 = fail-closed — vault·노트를 먼저 확인하고 backlink·outlink 를 따로 재며 grep 오류(없는 vault·없는/읽기 불가 노트·읽기 불가 하위 폴더)면 `done/backlinks 0` 이 아니라 `failed:<사유>` · 빈 계수 · 블록 rc 1, 끝 줄 `그래프 확장(실패: <사유>)` · vault 는 실제 경로로 훑음(심볼릭 링크 vault 를 0 으로 세던 문제) · vault 밖 노트(절대·`..`·현재 폴더의 같은 이름)·줄바꿈 든 경로는 `failed:no-note` · 훑기는 `command grep`(하네스가 grep 을 셸 함수로 덮어도 실제 grep) ② «노트 찾기 못 함» 뒤 명령을 따로 한 줄(`↳ $ …`)로 · vault 경로는 문자열이 아니라 `"$VAULT_PATH"` 변수 · 노트 이름은 늘 작은따옴표로 감싼 `-g` 값(작은따옴표·`$(…)`·백틱·`=이름` 이 명령이 되던 문제 · 표시용 이름으로 명령 시작점을 속이던 문제 · 출력에 찍는 경로·이름의 제어 문자 = `?`) ③ `--auto` 탐침: `source_note` = vault 상대 경로만(절대·`..`·NUL·비문자열·깨진 유니코드·앞뒤 공백·vault 밖으로 풀리는 링크 = 거절 수만 `notes_rejected=N` · 예외 없음 · 거절만으로 `other` 확정 ❌) · 설정 vault 폴더가 없으면 `unknown` · endpoint = http/https + 그 host 만(계정 정보·`?`·`#` 붙은 주소 거절) · redirect 안 따라감 · 응답 1MiB 상한 · 연결·헤더·본문 합친 벽시계 예산(한 바이트·한 줄씩 흘리는 응답) · 응답 모양 검사 ④ 시험 모집단 권위: tier0·graph 시험이 칸 id 목록과 개수를 정확히 대조(칸 하나 빠지면 실패) · node 없음 = 실패(rc 1) · CI 는 zsh 를 깔고 `KM_TEST_REQUIRE_SHELLS="bash zsh"` 로 셸이 빠지면 실패 · 규칙 원본 시험을 CI 에 추가.
- 재검 2차 반영: ① 그래프 확장 노트 = 마지막 경로 칸까지 풀어(심볼릭 링크 따라감 · 최대 8번) 실제 폴더가 vault 안일 때만 받고, 그 폴더로 들어가 `O_NOFOLLOW` 로 한 번 연 파일 바이트만 읽음(vault 밖을 가리키는 노트 링크 = `failed:no-note` · 확인 뒤 바꿔치기 = 열기 거절 · 읽기 실패 = `failed:outlink-scan`) ② `km_rules_route.py` 잘못된 설정 모양(`storage`·`storage.obsidian`·`linking.semantic_adapter`·`search.ruleCorpus` 칸이 객체가 아님 · 문자열·목록 칸 형 틀림)과 `KM_RULES_PROBE_TIMEOUT`(숫자 아님·무한·0 이하·30초 초과) = traceback 없이 기본값 + stderr `RULES_CONFIG_IGNORED=<칸>: <사유>` ③ 영수증: 모드가 정해졌는데 vault 판정이 없으면 `--vault-mode unknown` 을 넘김 · Codex 쪽 영수증 블록은 그래프 칸을 `--km-mode DEEP --vault-mode …` 와 한 묶음으로(helper 가 네 인자를 다 알 때만) ④ 시험 권위 = 시험 파일 밖 `scripts/tests/cells.manifest`(칸 id 정본 + 시험 파일 구역별 sha256) 를 `scripts/tests/seal_cells.py check` 가 판정 · manifest sha256 은 저장소 밖(CI 저장소 변수 `KM_TEST_MANIFEST_SEAL`)에 고정 — 칸 삭제·id 중복·본문 바꿔치기·다시 봉인한 사본 = 실패.
- 매니페스트: .claude-plugin 1.8.4→1.8.5 · .codex-plugin 1.8.4→1.8.5(동시) · tier2 시험 버전 고정 2줄 1.8.5.

## 1.8.4 (2026-10-14)
- 브라우저가 필요한 자리(Scrapling 으로는 안 열리지만 브라우저로는 누구나 볼 수 있는 공개 페이지 · SNS · 브라우저 조작)는 Playwright 대신 Aside(`aside exec` · WSL `aside.exe exec`)를 먼저 쓴다. 일반 페이지는 기존 순서(Scrapling → … → WebFetch) 그대로. Aside 가 없거나 실패하면 그 이유를 남기고 Playwright 등 기존 순서로 넘어간다. km-config `browser.provider`(브라우저가 필요할 때의 공급자) 기본 aside.

## 1.8.3 (2026-09-28)
- kordoc 최신판 고정: 한글·한국어 문서 변환 호출을 `npx kordoc` → `npx -y kordoc@latest` 로 교체(skills/km-content-extraction.md · .agent/skills/km-content-extraction · .agent/skills/km-workflow). npx 캐시에 옛 판이 남아 있어도 항상 최신판(2026-09-28 확인 = 4.15.7)을 받는다.
- 안내 갱신: 지원 형식에 이미지(OCR) 추가 · 「PDF 는 `pdfjs-dist@4` peer 필요」 문구 삭제(4.15.7 은 선택 의존성으로 자동 설치 — HWP·PDF 변환 실측 OK) · `--ocr`·`--formula-ocr`·`--format chunks` 옵션 안내.
- 매니페스트: .claude-plugin 1.8.2→1.8.3 · .codex-plugin 1.8.2→1.8.3(동시) · tier2 시험 버전 고정 2줄 1.8.3.

## 1.8.2 (2026-09-24)
- /km:knowledge-manager STEP 0: `/using-superpowers` 강제 호출 게이트 제거(아키텍처 Phase 0 요약 · STEP 0 제목 · MANDATORY 배너 · 0-PRE MUST 3줄). superpowers 는 비자명 build/bug 착수 때만 부르는 운영 방침에 맞춤. km-pipeline 오버레이 참조는 그대로 둠.
- skills/km-pipeline.md: 같은 강제 문구 5곳 제거(Constraints 1번 · Mandatory Skills 표 행 · Phase 0 의 MUST 줄과 제목 「스킬 활성화」 · 「추가된 것」 표 행 · Final Reminder 1번). 뒤 번호를 당기고 「세 가지 → 두 가지 절대 규칙」. Phase 0 의 모드 감지·선호도 수집 줄은 유지.
- commands/knowledge-manager.md Auto-Learned Patterns 의 2026-04-04 기록(게이트 삽입 권고)에 폐지 표기 — 실행 프롬프트에 실려 반대 지시로 읽히지 않게.
- 매니페스트: .claude-plugin 1.8.1→1.8.2 · .codex-plugin 1.8.1→1.8.2(동시) · tier2 시험의 매니페스트 버전 고정 2줄 1.8.2.

## 1.8.1 (2026-09-22)
- /km:search Phase 0.6: 대상 고정(target binding · `target_status` resolved/unspecified/ambiguous · 공개 입력에서만 별칭) + Tier 1 질의 고정·`target_hit` 라벨.
- Tier 1-T: 대상 보강 질의 1회(순위 재배열 없음).
- DEEP 읽기 중단 규칙(미독·미충족·충돌이 남으면 「충분」으로 멈추지 않음).
- 요구 항목 커버리지 표(requirements 가 있을 때).
- 근거: 2026-09-21 채점(55) · 같은 6문항×3방식 18행 재관측에서 코드+Jev 방식 3문항이 FAIL→PASS(원18행 PASS 합계 5 = 수리 전과 동일 · 대조군 6은 API 제한으로 미실행 · 수리 단독 인과·모델 우열 미분리).
- 매니페스트: .claude-plugin 1.8.0→1.8.1 · .codex-plugin 1.7.1→1.8.1(동시) · 시험: tier1-unchanged → tier1-contract(앵커 6 + 미끼) · plugin-version 기대값 1.8.1(두 매니페스트).
- 내부 추적: r6 L1-a~d(절차 수리 4건의 내부 식별자 — 본문에는 노출하지 않음).

## 1.7.1 (2026-09-08)
- /km:search Phase 2.5: 링크 확장에 «허브로 올라가는 링크 우선» 축 역이식(vault 2026-07-13 벤치 근거 — 주변 노트엔 도달하나 허브 미도달이 주 실패 모드) · 링크 추적 예산 명시(A+B 합산 QUICK ≤1 / DEEP ≤3 · 총 Read QUICK 3 / DEEP 8) — fable51 재기획 D-15(2026-09-08).
- 매니페스트: `.codex-plugin/plugin.json` version 1.5.0→1.7.1 동시 bump(1.5.1~1.7.0 세 판 연속 정지 결손 보수 — 릴리스 절차: 두 매니페스트 동시).

## 1.7.0 (2026-09-07)

- /km:search Tier 2: 0-α 활성 vault 대조 · 0-β 질문 분해(in-context JSON, --decomp=sub 헤드리스 haiku 옵션) · 0-γ intent→CLI 재조립 규칙표(relation/meta/tag/nav/content/temporal/mixed) · 분해 실패 = 1.6.0 규칙 파이프라인 그대로 · 1단 3축(prop/bl/ln) 항상 유지. 근거 = vault 36-p4 v0.1.
- 손질(예시 5 실측): nav = 파일명 축 [name] 최상위 · relation = 역링크 0 → 본문 언급 [mention] 폴백.
- 손질 3: nav 파일명 축 = 경로 전체 + 한↔영 동의어표(회의록→meeting|minutes 등 10쌍).
- README: /km:search 절 최신화 — 1.5.1~1.7.0 기능표 + 2026-09-08 실측 사례 6건(한/영) · 영문판 search 절 신설.

## 1.6.0 (2026-09-07)

- /km:search Tier 2: Obsidian CLI 5축(backlinks·links·properties·search:context·tags)을 규칙으로 «항상» 실행(상위 QUICK 2/DEEP 5 노트 · 축 라벨) + 신호어는 진입 순서만 + obsidianCli.vault 키 + 0B/No-matches 구별.

## 1.5.1 (2026-09-07)

- /km:search Tier 1-S 신선도 보강: /health finished_at 나이 > KM_SEARCH_STALE_MIN(40분) 또는 최근지향 질의면 Obsidian CLI 결과를 [fresh:cli] 로 보강(Tier 1 결과 불변). 근거 = vault 25-p2.

## 1.5.0 (2026-09-06)

- 파이프라인 스킬 이름을 `km-pipeline` 으로 바꿨습니다(명령·스킬 문서와 테스트 픽스처의 표기도 함께 맞춤). 동작 변화는 없습니다.

## 1.4.3 (2026-09-05)

- 설치 테스트 2건을 추가했습니다(`scripts/tests/test_install_to_project.sh` 18/18). ① 교체 1단계에서 이전 파일을 옆으로 옮기는 이름 바꾸기가 아예 실패한 경우: 프로젝트의 파일이 체크섬까지 그대로 남고, 옆으로 옮긴 사본도 새 파일도 남지 않으며, 무엇을 옮기지 못했는지 알린 뒤 멈춥니다. ② 그 이름 바꾸기가 이전 사본과 원래 자리를 둘 다 남긴 채 설치가 중단된 경우: 두 사본 중 어느 쪽도 손대지 않고, 이전 사본이 어디에 있는지 알린 뒤 종료 코드 143 으로 멈춥니다.
- `agent-office/km-tools` 테스트에서 검사 출처 예시로 쓰던 사람 이름을 중립적인 값(`subagent:검토자-a`)으로 바꿨습니다. 검사 동작과 기대값은 그대로입니다.

## 1.4.2 (2026-09-05)

- 설치기: 설치 도중 중단(Ctrl-C·종료 신호)돼도 이전 파일을 되돌립니다. 되돌리지 못한 이전 사본은 새 파일 «안»이 아니라 옆(.old-*)에 두고 그 위치를 알립니다(1.4.1 검토 잔여 R1·R2).
- 팀 모드(`/knowledge-manager-at`) 문서의 Team OS 전용 경로(`.team-os/spawn-prompts`·`registry.yaml`) 11곳에 「이 플러그인에는 포함되지 않음 — 없으면 생략」 안내를 달고, 죽은 검색 스크립트 호출 1곳을 GraphRAG API 호출로 바꿨습니다. 실행 중 생성되는 `.team-os/artifacts` 등 상태 경로는 그대로입니다.
- 문서 정리: 셋업 명령 표기를 실제 명령 `/knowledge-manager-setup` 으로 통일했습니다(README·설치기 안내·`.mcp.json.template` 등 8곳). 존재하지 않는 `/tofugraph bench` 안내 3곳을 지웠습니다.
- README: 설치 스크립트가 복사하는 것(커맨드·스킬·에이전트), `.agent/skills/` 와 Claude Code 의 관계, Playwright MCP 패키지명(`@modelcontextprotocol/server-playwright`), Claude Code CLI 의 MCP 등록 위치를 실제 동작에 맞게 고쳤습니다.
- `scripts/scrapling-crawl.py` 를 안내하던 문서 8곳에 「이 플러그인에 포함되지 않음 — 별도 준비, 없으면 playwright-cli」 를 명시했습니다.
- 스크립트: 경로 접두어 제거가 glob 문자에 안전하도록 인용(`install-to-project.sh`·테스트), `configure-vault-paths.sh` 의 `sed -i` 를 macOS/Linux 공통 방식으로, `_lib-config.sh` 의 Node 인라인 문자열을 환경변수 전달로 바꿨습니다(특수문자 경로 안전).
- 설치기 usage 에 프로젝트로 복사되지 않는 파일(설정 스크립트·템플릿)을 적었습니다. `commands/knowledge-manager-setup.md` 의 저장소 전용 단계에 안내를 달고 템플릿 경로에 폴백을 두었습니다.
- 에이전트 문서의 개인 PC 경로 5곳을 `{{VAULT_PATH}}`·`./km-temp/` 로 바꿨고, `AGENTS.md` 의 두 자가 검사 기대값을 실제와 맞췄습니다. `CLAUDE.md` 의 저장소 트리를 현재 파일 목록에 맞게 갱신했습니다.
- 존재하지 않는 스킬 `km-graphrag-workflow.md` 참조를 `km-graphrag-ops.md`·`/km:search` 로, 죽은 `.team-os/…` 검색 경로를 GraphRAG API 호출로 바꿨습니다. 1.4.1 항목의 문안(원자적→검사 후 교체 등)도 다듬었습니다.

## 1.4.1 (2026-09-05)

- `scripts/install-to-project.sh` 가 심볼릭 링크를 따라가지 않습니다 — 설치기가 쓰는 경로(`.claude/`·`commands/`·`skills/`·`agents/`·`scripts/`·설치 대상 파일) 중 하나라도 심볼릭 링크이면 아무것도 쓰지 않고 종료 코드 1 로 멈춥니다(프로젝트 밖으로 파일이 새는 경로 차단).
- 설치가 검사 후 교체 방식으로 바뀌었습니다 — 파일을 `.claude/.km-install-staging.<pid>/` 에 먼저 모아 검사한 뒤 이름 바꾸기로 교체합니다. 검사 단계에서 실패하면 프로젝트는 그대로이고, 교체 단계에서 실패하면 이전 파일을 되돌린 뒤 멈춥니다(되돌리지 못하면 그 위치를 알려 줍니다). 프로젝트가 그대로이거나 이전 파일을 되돌린 경우에는 다시 실행하면 됩니다. 기존 파일 보존 규칙(같은 경로만 갱신, 나머지는 그대로)은 변하지 않았습니다.
- 플러그인에 없는 스크립트를 가리키던 문서 3건을 정리했습니다 — `skills/stealth-browsing.md`·`skills/km-content-extraction.md`(TS 스텔스 스크립트)·`skills/km-paddleocr-vl.md`(`paddleocr-env-check.py`)에 「플러그인 미포함」을 명시했습니다. 대체 수단으로 안내한 Scrapling stealth 모드의 `scripts/scrapling-crawl.py` 도 이 플러그인에 포함되지 않으며(별도 준비), 없으면 `playwright-cli` 로 갑니다.
- `scripts/tests/test_km_link_gate.sh` 의 픽스처를 저장소 안(`scripts/tests/fixtures/km-link-gate-vault/`)으로 옮겨 신선한 clone 에서도 바로 돕니다.
- GitHub Actions 워크플로(`.github/workflows/test.yml`)를 추가했습니다 — 셸 테스트 3종과 `agent-office/km-tools` pytest 를 push·PR 마다 실행합니다.
- 설치 테스트 4건을 추가했습니다(실패 시 무변경 · 링크 거부 3종) — `scripts/tests/test_install_to_project.sh` 8/8.

## 1.4.0 (2026-09-05)

- 저장소 안 `.claude/` 미러를 제거했습니다. 커맨드·스킬·에이전트는 최상위 `commands/`·`skills/`·`agents/` 한 곳에만 있고, 프로젝트 설치는 `scripts/install-to-project.sh` 가 담당합니다.
- `scripts/install-to-project.sh` 추가 — `bash scripts/install-to-project.sh /your/project` 로 커맨드·스킬·에이전트를 프로젝트 `.claude/` 에 복사하고, `scripts/send_kakao.py` 와 `km-config.example.json` 도 함께 놓습니다. 복사 뒤 파일 수를 디렉터리별로 검사해 하나라도 빠지면 종료 코드 1 로 멈춥니다.
- 설치 스크립트는 프로젝트에 이미 있던 파일을 지우지 않습니다 — 같은 경로의 파일만 새 내용으로 바뀌고 나머지는 그대로 남습니다. 검사 기준은 「저장소가 제공하는 파일이 전부 프로젝트에 있는가」입니다.
- `.claude/` 에만 있던 파일 8개를 최상위로 옮겼습니다 — `skills/docx.md`, `skills/drawio-diagram.md`, `skills/notion-knowledge-capture.md`, `skills/notion-research-documentation.md`, `skills/pptx.md`, `skills/stealth-browsing.md`, `skills/xlsx.md`, `scripts/send_kakao.py`.
- 미러 사이에서 어긋나 있던 `km-link-strengthening` 스킬 1건을 최상위 최신 파일로 정리했습니다.

## 1.3.0 (2026-09-04)

- `/km:interview` 신설 — 폴더 나누기·MOC 허브·wiki 대상/비대상·스킬 추천을 상담해 `_meta/KM-DESIGN.md` 로 정리합니다.
- `/km:reform` 신설 — 기본은 `plan`(변경 계획서만 작성), `apply` 는 사용자가 명시할 때만 실행합니다. 적용 전 git 스냅샷을 자동으로 남기고 롤백 방법을 1줄로 안내하며, `check` 로 링크 상태를 검사합니다.
- `/km:setup` 에 Phase 5.5 추가 — `000-START-HERE/` 에 구조 문서 3종(START-HERE · VAULT-STRUCTURE · MOC-Map)을 템플릿으로 생성합니다.
- `/km:search` 에 Phase 0.4 구조 문서 축 추가 — Tier 2·3 보다 먼저 실행하고 티어 표시 줄을 확장합니다. 링크 게이트 `scripts/km_link_gate.py`(노트마다 MOC 링크 1개 이상·일반 링크 1개 이상, 종료 코드 0/1/2)와 지식원 `km-vault-design-principles` 를 함께 추가했습니다.
- 알려진 한계: Codex·Antigravity 공용 스킬 미러(`.agent/skills/` — `.codex-plugin/plugin.json` 이 가리키는 곳)에는 `km-search` 구조 문서 축을 이식했지만, `km-setup` 미러에는 Phase 5.5 가 아직 없고 `/km:interview`·`/km:reform` 은 Claude Code 커맨드로만 제공됩니다(Codex·Antigravity 에서는 아직 쓸 수 없음 — 다음 패치).

## 1.2.5 이전

- git 이력 참조
