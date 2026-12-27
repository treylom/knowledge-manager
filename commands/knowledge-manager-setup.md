---
description: Knowledge Manager 셋업 위저드 - 친절한 초기 설정 가이드
allowed-tools: Read, Write, Bash, Glob, AskUserQuestion, Agent, Task
---

# Knowledge Manager 셋업 위저드

초보자도 쉽게 따라할 수 있는 친절한 설정 가이드입니다.

사용자에게 하는 말은 한국어로 한다(사용자가 다른 언어로 말하면 그 언어로). 대본이 찍은 한글 줄을 다른 언어로 옮겨 읽어 주지 않는다.

명령 이름: 이 글의 `/km:이름` 은 플러그인으로 깐 분이 치는 이름이다. 이 명령을 `km:` 없이 불렀으면 프로젝트에만 깐 것이니, 사용자에게 보여 줄 때 `km:` 을 뺀다(`/knowledge-manager`).

---

## 인자가 `search-first` 로 시작하면 (한 줄로 켜고 끄기)

`/km:setup search-first on` · `off` · `status` 면 셋업을 시작하지 않는다. Phase 5.85 의 블록만 그 값으로 한 번 치고, 찍힌 줄의 뜻을 한 줄로 전한 뒤 끝낸다.

---

## 실행 시작

다음 메시지를 출력하고 셋업을 시작합니다:

```
═══════════════════════════════════════════════════════════
  🧠 Knowledge Manager 셋업 위저드
═══════════════════════════════════════════════════════════

안녕하세요! Knowledge Manager를 처음 사용하시는군요.
저와 함께 차근차근 설정해봐요. 어렵지 않아요! 😊

이 에이전트는 웹페이지, 문서, 소셜 미디어 등에서
콘텐츠를 가져와서 깔끔하게 정리해드립니다.

설정할 내용:
  📁 노트 저장 위치 (어디에 정리된 노트를 저장할지)
  🔌 필요한 도구 설치 (자동으로 도와드릴게요)

예상 소요 시간: 3-5분

준비되셨나요?
```

---

> **질문 창 규칙(판마다 같게)**: 이 문서의 `AskUserQuestion` 은 질문 글 · 선택지 글자 · 선택지 순서 · «(권장)» 표시를 적힌 그대로 쓴다. 환경 점검 일꾼 값(`mcp=` · `obsidian_cli=` 등) · 볼트 상태 · 앞 답을 보고 «(권장)» 을 옮기거나 선택지를 더하거나 빼지 않는다 — 다르게 띄우는 것은 이 문서가 조건을 적어 둔 갈래(예: vault 가 있을 때만 Obsidian 연결을 물음)뿐이다.
> **진행 글 규칙**: 진행 글과 답에 Phase · § 번호 · 훅 · 대본 · 발주 · 영수증 · 일꾼 같은 안쪽 말을 쓰지 않는다 — 사용자에게는 지금 무엇을 하는지만 평문 한 줄로 적는다(예: «노트 폴더와 이 컴퓨터 환경을 살펴보고 있어요»). 선택지 설명에도 절 번호를 넣지 않는다.
> **`/km:setup` 으로 읽혀 들어왔으면** 이 문서의 `${CLAUDE_PLUGIN_ROOT}` 글자는 바뀌어 있지 않다 — `/km:setup` 명령 글이 알려 준 플러그인 폴더 경로로 바꿔 넣고 친다.

**이미 셋업한 폴더인지 먼저 본다**: 첫 질문을 띄우기 전에 현재 폴더에 `km-config.json` 이 있는지 본다(Glob). 있으면 맨 아래 «재설정»의 물음을 첫 질문보다 먼저 띄우고, «기존 설정 유지»면 거기서 끝낸다. 없으면 이 이야기를 꺼내지 않는다.

## Phase 1: Obsidian 사용 여부 확인

### 사용자 질문

```
AskUserQuestion:
  question: "혹시 Obsidian을 사용하고 계신가요?"
  header: "Obsidian"
  options:
    - label: "네, 사용하고 있어요"
      description: "이미 Obsidian vault가 있어요"
    - label: "아니요, 처음 들어봐요"
      description: "Obsidian이 뭔지 모르겠어요"
    - label: "설치는 했는데 잘 몰라요"
      description: "설치만 했고 사용법을 모르겠어요"
```

---

## Phase 2-A: Obsidian 사용자 (이미 vault 있음)

### Vault 경로 확인

```
좋아요! 이미 Obsidian을 사용하고 계시군요. 👍

Obsidian vault 경로를 알려주세요.
(Obsidian 앱에서 좌측 하단 ⚙️ → 'Vault 정보' 에서 확인할 수 있어요)

예시:
  Windows: C:/Users/이름/Documents/MyVault
  Mac: /Users/이름/Documents/MyVault
```

경로는 사용자가 적은 글자 그대로 받는다(맨 앞의 `~` 만 홈 폴더의 전체 경로로 풀어 쓴다) — 위 예시 두 줄 말고 후보 경로를 지어 보이지 않는다(전역 지침 · 기억 · 지금 작업 폴더 · 일꾼 결과에 적힌 다른 볼트 경로를 예시나 고르기로 내놓지 않는다).

경로 입력 후(바로 Phase 2.9 의 일꾼을 띄우고 그 `exists` · `obsidian` 값으로 본다 — Agent 도구가 없으면 본 세션이 직접):
- 경로 존재 확인
- `.obsidian` 폴더 존재 확인 (vault 검증)

---

## Phase 2-B: Obsidian 미사용자 (처음이거나 잘 모름)

### Obsidian 소개

```
📚 Obsidian이란?

Obsidian은 메모 앱이에요!
일반 메모 앱과 다른 점은 노트들끼리 서로 연결할 수 있다는 거예요.

예를 들어:
  "AI 프롬프트" 노트에서 "GPT-5" 노트를 언급하면
  클릭 한 번으로 이동할 수 있어요.
  마치 위키피디아처럼요!

Knowledge Manager가 정리해주는 노트도
이런 식으로 서로 연결되어 있어요.

📂 Vault란?

Vault(볼트)는 그냥 "노트를 저장하는 폴더"예요.
어렵게 생각하지 마세요!

컴퓨터에 있는 아무 폴더나 Vault로 지정할 수 있어요.
Obsidian은 그 폴더 안에 있는 .md 파일들을 노트로 보여줘요.
```

### 선택지 제공

```
AskUserQuestion:
  question: "어떻게 하시겠어요?"
  header: "Setup"
  options:
    - label: "Obsidian 없이 사용할래요 (권장)"
      description: "일단 폴더만 지정하고, 나중에 Obsidian 연결해도 돼요"
    - label: "Obsidian을 설치하고 싶어요"
      description: "Obsidian 설치부터 도와드릴게요"
```

---

## Phase 2-B-1: Obsidian 없이 시작 (권장)

### 저장 폴더 지정

```
좋아요! 일단 간단하게 시작해볼게요.

노트를 저장할 폴더를 지정해주세요.
(나중에 이 폴더를 Obsidian vault로 열면 바로 사용할 수 있어요!)

💡 추천 위치:
  Windows: C:/Users/사용자이름/Documents/MyNotes
  Mac: /Users/사용자이름/Documents/MyNotes

원하는 폴더 경로를 알려주세요:
(폴더가 없으면 자동으로 만들어드릴게요)
```

폴더 생성:
```javascript
// 폴더 존재 확인 — 경로는 작은따옴표로 감싼다(큰따옴표 안에서는 이름의 $ 와 백틱이 풀린다 · 경로에 작은따옴표가 있으면 '\'' 로 적는다)
exists = Bash(`ls -la '${folderPath}' 2>/dev/null || echo "NOT_FOUND"`)

if (exists.includes("NOT_FOUND")) {
  // 폴더 생성
  Bash(`mkdir -p '${folderPath}'`)

  console.log(`
✅ 폴더를 만들었어요: ${folderPath}

이 폴더 안에 정리된 노트들이 저장될 거예요.
파일들은 .md (마크다운) 형식으로 저장돼요.
  `)
}
```

### 기본 폴더 구조 생성

```javascript
// Obsidian 스타일 폴더 구조 생성
const folders = [
  "Zettelkasten",      // 원자적 노트
  "Zettelkasten/AI-연구",
  "Zettelkasten/프로그래밍",
  "Zettelkasten/생산성",
  "Research",          // 연구 문서
  "Inbox"              // 임시 저장
]

folders.forEach(folder => {
  Bash(`mkdir -p '${folderPath}/${folder}'`)
})

console.log(`
📁 기본 폴더 구조를 만들었어요:

${folderPath}/
├── Zettelkasten/     ← 주요 노트들
│   ├── AI-연구/
│   ├── 프로그래밍/
│   └── 생산성/
├── Research/         ← 연구 문서
└── Inbox/            ← 임시 저장

나중에 폴더는 자유롭게 추가/수정하셔도 돼요!
`)
```

### Obsidian 안내 (선택적)

```
💡 나중에 Obsidian으로 보고 싶다면?

1. Obsidian 다운로드: https://obsidian.md
2. 설치 후 "Open folder as vault" 선택
3. 방금 만든 폴더 선택: ${folderPath}
4. 끝! 모든 노트가 예쁘게 보여요 ✨

지금은 건너뛰고, 나중에 해도 전혀 문제없어요.
파일들은 어차피 일반 텍스트 파일이라서요!
```

---

## Phase 2-B-2: Obsidian 설치 가이드

### 설치 안내

```
Obsidian 설치를 도와드릴게요! 🎉

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📥 Step 1: Obsidian 다운로드
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

아래 링크에서 Obsidian을 다운로드하세요:
👉 https://obsidian.md/download

운영체제에 맞는 버전을 선택하세요:
  - Windows: .exe 파일
  - Mac: .dmg 파일
  - Linux: .AppImage 또는 .deb

설치 파일을 다운로드했으면 알려주세요!
```

```
AskUserQuestion:
  question: "Obsidian 설치가 완료됐나요?"
  header: "Install"
  options:
    - label: "네, 설치했어요!"
      description: "다음 단계로 진행할게요"
    - label: "설치 중이에요"
      description: "잠시 기다려주세요"
    - label: "나중에 할래요"
      description: "일단 폴더만 지정하고 진행할게요"
```

### Vault 생성 가이드

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📂 Step 2: Vault(저장소) 만들기
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. Obsidian을 실행하세요

2. 첫 화면에서 "Create new vault" 클릭

3. Vault 이름 입력
   예: MyNotes, SecondBrain, 지식저장소 등

4. 저장 위치 선택
   💡 추천: Documents 폴더 안

5. "Create" 버튼 클릭

완료되면 vault 경로를 알려주세요!
(Obsidian 좌측 하단 ⚙️ → Vault 정보에서 확인)
```

---

## Phase 2.9: 읽고 모으는 일 맡기기 (서브에이전트 둘 이상 · 동시에)

Phase 2 의 어느 갈래든 노트 폴더 경로(`vaultPath` 또는 `localPath` — 아래 `VAULT_PATH`)가 정해진 **직후** 한 번 한다 — 2-A 는 경로를 받은 직후(아래 검증 전) · 2-B-1 은 폴더를 만든 뒤 · 2-B-2 는 경로를 받은 뒤. 사용자에게 묻는 것은 없다(질문 창의 순서·수는 그대로).

누가 무엇을 하는지의 정본 = `scripts/km_delegation.yaml` `commands.setup` — **질문 창 · 폴더 만들기 · MCP 설치 · `km-config.json` · `USER-PROFILE.md` · 구조 문서 저장(쓰기 전부)은 본 세션**, 읽고 모으는 일(볼트 훑기 · 환경 점검)은 일꾼(서브에이전트 — Agent 도구로 띄우는 따로 도는 에이전트)이 한다. Agent 도구를 쓸 수 없는 환경(Codex 등)이면 이 Phase 를 건너뛰고 아래 각 Phase 의 명령을 본 세션이 그대로 친다.

```bash
# 경로 = 아래 첫 줄 그대로(Claude Code 가 ${CLAUDE_PLUGIN_ROOT} 를 이 플러그인 절대 경로로 바꿔 넣는다 · `:-` 꼴과 셸 변수로 넘긴 값은 안 바뀜)
KM_GATE="${CLAUDE_PLUGIN_ROOT}/scripts/km_delegation_gate.py"
[ -f "$KM_GATE" ] || KM_GATE=".claude/scripts/km_delegation_gate.py"   # install-to-project.sh 로 설치한 프로젝트
[ -f "$KM_GATE" ] || KM_GATE="$(ls -d "$HOME"/.claude/plugins/cache/*/km/*/scripts/km_delegation_gate.py 2>/dev/null | sort -V | tail -1)"   # 그 밖 하네스
if [ -f "$KM_GATE" ]; then
  KM_GATE="$(cd "$(dirname "$KM_GATE")" && pwd)/km_delegation_gate.py"
  python3 -I -B "$KM_GATE" plan --command setup --vault "<VAULT_PATH>"
  echo "KM_GATE=$KM_GATE"
else
  echo "KM_GATE=없음"
fi
```

- `<VAULT_PATH>` 자리에는 Phase 2 에서 **사용자가 고른** 경로를 글자 그대로 넣는다(Bash 호출끼리는 셸 변수가 이어지지 않는다). 발주 기록은 볼트 밖 임시 폴더(`$TMPDIR/km-runs/` · 없으면 `/tmp/km-runs/` — 대본 기본값)에 둔다(셋업이 볼트에 만드는 파일은 그대로). `RUN=<기록 폴더>` 줄의 값을 발주문과 Phase 6 의 `<KM_RUN>` 자리에, 찍힌 `KM_GATE=` 값을 발주문의 `<KM_GATE>` 자리에 그대로 넣는다(`<KM_DIR>` = `<KM_GATE>` 에서 끝의 `/km_delegation_gate.py` 를 뗀 폴더). **답에는 대본 자리 · 플러그인 판 번호 · 캐시 · 작업본 이야기를 옮기지 않는다** — `KM_GATE=없음` 이어도 사용자에게 따로 설명하지 않고 완료 화면의 «위임 미통과» 한 줄로만 드러낸다. `KM_GATE=없음` 이 찍혔거나 exit 2 면 이 Phase 를 건너뛰고(본 세션이 각 Phase 명령을 직접) 완료 화면에 아래 «위임 미통과» 줄을 적는다.
- 발주 표의 줄마다 일꾼 하나 — **발주 표의 모든 줄을 한 응답 안의 Agent 호출로 동시에** 띄운다(빈 볼트도 볼트 훑기 + 환경 점검 = 최소 2). `subagent_type` = 발주 표의 «에이전트»(지금 명세 = `general-purpose`) · `model` = 발주 표의 «model» 값 그대로(지금 명세 = `haiku` · 본 세션 모델을 물려받지 않게).
- 발주문은 아래 틀을 글자 그대로 쓰고 `<…>` 만 채운다.

볼트 훑기(`vault-scan` · 볼트가 크면 `vault-scan-1` … 처럼 폴더를 나눠 받음):

```text
너는 /km:setup 의 읽기 일꾼이다(번호 <번호>). 파일을 쓰지 않고, 설치하지 않고, 질문 창을 띄우지 않는다 — 읽고 결과만 돌려준다.
- 노트 폴더: <VAULT_PATH>
- 볼 범위: 위 노트 폴더 안만. 다른 폴더·다른 볼트·전역 지침이나 기억에 적힌 경로는 열지도 돌려주지도 않는다.
- 맡은 폴더: <발주 표의 «폴더» 목록 · 없으면 노트 폴더 전체>
- 할 일: 경로가 있는지 · .obsidian 폴더가 있는지 · 최상위 폴더마다 .md 수(숨김 폴더 제외) · 전체 .md 수 · 목차 노트 후보(파일 이름이 -MOC.md 이거나 머리말 type: MOC · 최대 30개)
- 돌려줄 것(한 줄에 하나 · 이 꼴 그대로): exists=yes|no · obsidian=yes|no · md_total=<수> · folders=<폴더:수, …> · moc=<볼트 상대 경로, …> · 마지막 줄 done <번호>
- 마지막에 영수증 한 줄(이 명령 그대로): python3 -I -B "<KM_GATE>" receipt --run "<KM_RUN>" --id <번호> --status ok --model "<너의 모델 이름 · 모르면 unknown>"
```

환경 점검(`env-check`):

```text
너는 /km:setup 의 읽기 일꾼이다(번호 env-check). 파일을 쓰지 않고, 설치하지 않고, 설정을 바꾸지 않고, 질문 창을 띄우지 않는다 — 아래 명령만 쳐서 결과만 돌려준다.
- 돌려주지 않는 것: 경로·볼트 이름(mcp 는 등록 이름만) · 전역 지침이나 기억에 적힌 다른 볼트 · 위 칸 밖의 덧말.
- 칠 명령: claude --version · python3 "<KM_DIR>/km_browser_detect.py" --get provider (그 파일이 없으면 fallback 으로 적음) · test -f "/mnt/c/Program Files/Obsidian/Obsidian.com" · test -x /Applications/Obsidian.app/Contents/MacOS/obsidian-cli(파일이 있는지만 — Obsidian CLI 는 실행하지 않는다 · 2.0: Obsidian CLI 는 KM_OBSIDIAN_CLI=on 일 때만 실행한다(기본 끔 · 실행하면 Obsidian 앱 창이 뜰 수 있다)) · node --version · claude mcp list · test -f km-config.json
- 돌려줄 것(한 줄에 하나 · 이 꼴 그대로): claude=<판|NOT_FOUND> · browser=<ego|aside|fallback> · obsidian_cli=<있는 경로|none> · node=<판|NOT_FOUND> · mcp=<등록된 이름, …|none> · km_config=yes|no · 마지막 줄 done env-check
- 마지막에 영수증 한 줄(이 명령 그대로): python3 -I -B "<KM_GATE>" receipt --run "<KM_RUN>" --id env-check --status ok --model "<너의 모델 이름 · 모르면 unknown>"
```

일꾼 결과 쓰는 곳(본 세션) — 아래 칸 값만 쓰고, **질문 창의 추천 · 예시 · 고르기에는 넣지 않는다**(경로 질문은 Phase 2 의 글 그대로 · 사용자가 고른 경로 하나만 다룬다):
- `vault-scan` → Phase 2-A 의 «경로 존재 · `.obsidian` 폴더 확인»은 `exists` · `obsidian` 값으로 한다(다시 `ls` 하지 않는다). 경로가 없으면 «경로 오류» 안내대로 다시 받고, 새 경로로 이 Phase 를 한 번 더 한다.
- `env-check` → Phase 3 의 «환경 감지»(`claude`) · «웹 브라우저 확인»(`browser`) · «Obsidian CLI 감지»(`obsidian_cli`) · «Node.js 미설치»(`node`) 분기에 그 값을 쓴다 — 본 세션이 그 명령을 다시 치지 않는다. 설치 **뒤** 확인용 `claude mcp list` 는 본 세션이 친다(방금 바꾼 상태라서).
- 일꾼이 돌아오지 않았거나 꼴이 깨졌으면 그 값만 본 세션이 원래 명령으로 직접 구하고, 끝의 위임 확인에서 드러나게 둔다(영수증을 대신 쓰지 않는다).

---

## Phase 3: MCP 서버 설치 (claude mcp add 사용)

### 환경 감지

> Phase 2.9 의 `env-check` 결과가 있으면 그 `claude=` 값을 쓰고 아래 명령은 치지 않는다(아래 «웹 브라우저 확인» · «Obsidian CLI 감지»도 같은 꼴로 `browser=` · `obsidian_cli=` 값을 쓴다).

```javascript
// Claude Code CLI 환경인지 확인
const isClaudeCodeCLI = Bash(`claude --version 2>/dev/null || echo "NOT_FOUND"`)

if (isClaudeCodeCLI.includes("NOT_FOUND")) {
  // Antigravity 또는 다른 환경 → 수동 안내
  console.log(`
⚠️ Claude Code CLI가 감지되지 않았어요.
Antigravity 또는 다른 환경을 사용 중이신 것 같아요.

MCP 서버를 수동으로 설정해야 해요.
KM README 의 «자세한 사용 안내» → «설정 파일 위치와 세부 키»에 적힌 Antigravity 자리를 참고해주세요.
  `)
  // Phase 5로 건너뛰기 (설정 파일만 생성)
}
```

### 웹 브라우저 확인 (질문 없음)

먼저 이 컴퓨터에 쓸 수 있는 브라우저가 있는지 본다. 사용자에게 묻지 않는다.

```bash
# 경로 = 첫 줄 그대로(Claude Code 가 ${CLAUDE_PLUGIN_ROOT} 를 바꿔 넣음) → 플러그인 캐시의 가장 새 판 → Codex 플러그인 폴더
KM_BD="${CLAUDE_PLUGIN_ROOT}/scripts/km_browser_detect.py"
[ -f "$KM_BD" ] || KM_BD="$PWD/.claude/scripts/km_browser_detect.py"   # install-to-project.sh 로 설치한 프로젝트
[ -f "$KM_BD" ] || KM_BD="$(ls -d "$HOME"/.claude/plugins/cache/*/km/*/scripts/km_browser_detect.py 2>/dev/null | sort -V | tail -1)"
[ -f "$KM_BD" ] || KM_BD="$(find "$HOME/.codex/plugins" -name km_browser_detect.py 2>/dev/null | sort -V | tail -1)"
if [ -f "$KM_BD" ]; then python3 "$KM_BD" --get provider; else echo fallback; fi
```

- 출력 `aside` → `browserReady = "Aside"`. 사용자에게 한 줄만: «웹페이지는 Aside 브라우저로 읽어요.»
- 출력 `ego` → `browserReady = "ego lite"`. 같은 꼴로 한 줄만: «웹페이지는 ego lite 브라우저로 읽어요.»
- 출력 `fallback`(또는 감지기 없음) → `browserReady = null`. 설치를 묻지 않고 한 줄만: «웹페이지는 기본 읽기(WebFetch)로 읽어요. Aside 나 ego lite 를 깔면 SNS·막히는 페이지도 읽을 수 있어요 — 깔기만 하면 km 이 알아서 찾아요.»
- 어느 경우에도 브라우저 도구를 따로 설치하지 않는다(이 단계에 `AskUserQuestion` 없음).

### Obsidian MCP 설치 (vault 있는 경우)

vault가 설정된 경우에만:

```
AskUserQuestion:
  question: "Obsidian MCP 서버를 설치해서 vault와 연결할까요?"
  header: "Obsidian MCP"
  options:
    - label: "네, 연결해주세요 (권장)"
      description: "노트를 Obsidian vault에 직접 저장"
    - label: "아니요, 파일로 저장할게요"
      description: "일반 파일로 저장하고 나중에 연결"
```

이 창의 선택지와 «(권장)» 은 위 그대로다 — 환경 점검의 `mcp=` 에 `obsidian` 이 이미 있어도 옮기지 않는다(위 «질문 창 규칙»).

연결 승인 시:
```javascript
console.log(`
⏳ Obsidian MCP 서버를 설치하고 있어요...
`)

// vault 경로를 환경변수로 설정하여 MCP 서버 등록
// Windows 경로는 슬래시로 변환
const normalizedPath = vaultPath.replace(/\\/g, '/')

Bash(`claude mcp add obsidian -s user -e OBSIDIAN_VAULT_PATH="${normalizedPath}" -- npx -y @huangyihe/obsidian-mcp`)

// 설치 확인
const mcpList = Bash(`claude mcp list`)
if (mcpList.includes("obsidian")) {
  console.log(`
✅ Obsidian MCP 서버 설치 완료!

이제 정리된 노트가 바로 Obsidian vault에 저장돼요.
Vault 경로: ${vaultPath}

Obsidian 앱에서 실시간으로 확인할 수 있어요! 🎉
  `)
  obsidianMcpInstalled = true
} else {
  console.log(`
⚠️ 설치에 문제가 있었어요. 수동으로 설치해주세요:

터미널에서 실행:
  claude mcp add obsidian -s user -e OBSIDIAN_VAULT_PATH="${normalizedPath}" -- npx -y @huangyihe/obsidian-mcp
  `)
}

// Obsidian CLI (v1.12.4) 감지 — CLI가 있으면 MCP보다 빠른 접근 가능
// 플랫폼별 표준 경로에서 자동 감지
// 2.0: Obsidian CLI 는 KM_OBSIDIAN_CLI=on 일 때만 실행한다(기본 끔 · 실행하면 Obsidian 앱 창이 뜰 수 있다) — 여기서는 파일이 있는지만 본다(version 도 치지 않는다)
const cliWin = Bash(`test -f "/mnt/c/Program Files/Obsidian/Obsidian.com" && echo FOUND || echo "NOT_FOUND"`)
const cliMac = Bash(`test -x /Applications/Obsidian.app/Contents/MacOS/obsidian-cli && echo FOUND || echo "NOT_FOUND"`)

let detectedCliPath = null
if (!cliWin.includes("NOT_FOUND")) {
  detectedCliPath = "/mnt/c/Program Files/Obsidian/Obsidian.com"  // WSL/Windows
} else if (!cliMac.includes("NOT_FOUND")) {
  detectedCliPath = "/Applications/Obsidian.app/Contents/MacOS/obsidian-cli"  // macOS
}

if (detectedCliPath) {
  console.log(`
✅ Obsidian CLI (v1.12.4)가 감지되었어요!
   경로: ${detectedCliPath}
   기본으로는 쓰지 않아요(검색·저장은 볼트 파일을 직접 읽고 씁니다).
   쓰려면 환경값 KM_OBSIDIAN_CLI=on 을 켜세요.
   (backlinks, orphans, deadends 등 고급 기능도 사용 가능)

   주요 명령어: create, read, search, append, prepend, files,
   backlinks, orphans, deadends, unresolved, links, move, delete,
   property:set, property:read, property:remove, tags, properties, outline, rename

   ⚠️ Obsidian 데스크톱 앱이 실행 중이어야 CLI가 통신 가능합니다.
  `)
} else {
  console.log(`
💡 Obsidian CLI (v1.12.4) 설치 안내

   Obsidian 데스크톱 앱이 설치되어 있으면
   CLI로 더 빠르게 vault에 접근할 수 있어요.

   CLI 경로 (플랫폼별):
     Windows: "C:\\Program Files\\Obsidian\\Obsidian.com"
     WSL:     "/mnt/c/Program Files/Obsidian/Obsidian.com"
     macOS:   /Applications/Obsidian.app/Contents/MacOS/obsidian-cli

   필수 조건:
     - Obsidian 데스크톱 앱 설치 (https://obsidian.md/download)
     - Local REST API 플러그인 활성화
     - 앱 실행 중이어야 CLI 통신 가능

   CLI 없이도 MCP로 정상 작동하니, 지금은 건너뛰셔도 괜찮아요!
  `)
}
```

### Notion MCP 설치 (선택)

```
AskUserQuestion:
  question: "Notion과도 연결하시겠어요?"
  header: "Notion"
  options:
    - label: "아니요, 괜찮아요"
      description: "Notion 없이 진행"
    - label: "네, Notion도 연결할래요"
      description: "Notion API 토큰이 필요해요"
```

Notion 연결 승인 시:
```
Notion 연결을 위해 API 토큰이 필요해요.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📋 Notion API 토큰 발급 방법
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. https://www.notion.so/my-integrations 접속
2. "새 통합 만들기" 클릭
3. 이름 입력 (예: Knowledge Manager)
4. "제출" 클릭
5. "내부 통합 비밀 번호" 복사

토큰을 발급받으셨으면 알려주세요!
(형식: ntn_xxx... 또는 secret_xxx...)
```

```javascript
// 사용자가 토큰 입력 후
if (notionToken) {
  Bash(`claude mcp add notion -s user -e NOTION_TOKEN="${notionToken}" -- npx -y @notionhq/notion-mcp-server`)

  const mcpList = Bash(`claude mcp list`)
  if (mcpList.includes("notion")) {
    console.log(`✅ Notion MCP 서버 설치 완료!`)
    notionMcpInstalled = true
  }
}
```

---

## Phase 4: 사용자 프로파일 인터뷰 (핵심 — config는 여기서 유도된다)

> 앞의 Phase 1~3은 **기술 설정**(경로·MCP)이다. 이 Phase가 셋업의 본론 — **"당신이 무슨 일을 어떻게 하는지"를 알아야 시스템이 당신에게 맞게 굽는다.** 저장 노트의 상세수준·구조·연결을 매번 묻는 대신 여기서 한 번 캐서 기본값으로 굳힌다.

### 인터뷰 방식 (중요)
- **대화형 — AskUserQuestion 옵션 클릭 ❌.** 각 앵커를 평문으로 던지고, 답변마다 **적응형 후속 1~2개**를 되묻는다("왜?", "어떤 상황에서?", "최근 실제 사례 하나만"). 옵션형은 후속 분기가 불가능해 프로파일링이 안 된다.
- **첫 문장 고지**: "평가나 심문이 아니에요 — 당신을 알아야 정리·검색이 당신 방식에 맞게 작동합니다. 10~15분, 중간에 멈춰도 괜찮아요."
- 중간 이탈 허용 → 부분 프로필도 저장(`completeness: partial`).

### 앵커 질문 6종 (순서대로, 각 답변에 후속 되묻기)

| # | 앵커 | 캐는 것 | 후속 예시 |
|---|---|---|---|
| A | "요즘 시간을 가장 많이 쓰는 일 2~3가지는? 각각 주당 몇 시간쯤?" | 업무 정체성·비중 | "그중 가장 부담스러운 건? 왜?" |
| B | "그중 하나를 시작부터 끝까지 순서대로 — 쓰는 도구와 나오는 결과물 포함해서 얘기해 주세요." | 워크플로 해부 | "그 단계에서 손으로 옮기는 게 있나요?(복붙·정리·변환)" |
| C | "그 흐름에서 제일 지겹거나 자주 막히는 지점은? **최근 실제로 짜증 났던 일 하나**만." | 페인포인트(사례 강제) | "그때 얼마나 걸렸나요? 없었으면 뭘 했을까요?" |
| D | "매주 반복하는 일 중 '이건 기계가 해도 될 텐데' 싶은 게 있나요?" | 자동화 후보 | "그걸 안 맡기는 이유는?(신뢰? 방법을 몰라서?)" |
| E | "자료를 어디에 모으고 나중에 어떻게 다시 찾나요? **못 찾아서 다시 만든 적** 있나요?" | 정보 흐름·지식관리 습관 | "주로 어떤 형태?(글·링크·PDF·대화 캡처)" |
| F | "3개월 뒤 이 시스템이 해줬으면 하는 것 딱 하나는?" | 성공 기준 | "그게 되면 시간이 얼마나 돌아오나요?" |

### 산출 — USER-PROFILE.md 생성

위치: **KM 단독 설치 = vault 루트 `_meta/USER-PROFILE.md`** (ThisCode/ThisCodex 통합 설치면 `~/.claude/USER-PROFILE.md`). frontmatter 스키마:

```yaml
---
schema_version: user-profile-v1
interviewed: {today}              # 재인터뷰 트리거 = 90일 경과 or 사용자 요청
completeness: full | partial
roles: []                        # A — 업무 2~3 + 주당 시간
workflows: []                    # B — 단계·도구·산출물(업무당 1블록)
pain_points: []                  # C — 사례 포함, 심각도
automation_wishes: []            # D
info_flow: {}                    # E — 수집처·검색 습관·재작성 사례
north_star: ""                   # F
---
```

**이미 프로필이 있으면 덮기 전에 사본을 둔다** — 사용자가 손으로 고친 글이 들어 있을 수 있다. 프로필을 쓰기 **직전에** 아래 블록을 고치지 않고 한 번 친다(맨 앞에 `VAULT_PATH='<Phase 2 경로>'` 를 작은따옴표로 적는다 · 통합 설치면 대신 `KM_PROFILE="$HOME/.claude/USER-PROFILE.md"`):

```bash
case "${VAULT_PATH:-}" in "~"|"~/"*) VAULT_PATH="${HOME}${VAULT_PATH#?}" ;; esac   # 따옴표 안의 ~ 는 셸이 풀지 않는다
KM_PROFILE="${KM_PROFILE:-${VAULT_PATH:?VAULT_PATH 를 노트 폴더 경로로 적고 다시 치세요}/_meta/USER-PROFILE.md}"
if [ -n "${VAULT_PATH:-}" ] && [ ! -d "$VAULT_PATH" ]; then echo "PROFILE_BACKUP=failed — 노트 폴더가 없음: $VAULT_PATH"
elif [ ! -e "$KM_PROFILE" ] && [ ! -L "$KM_PROFILE" ]; then echo "PROFILE_BACKUP=none"; else
  BAK="$KM_PROFILE.backup.$(date +%Y%m%d-%H%M%S)"; [ ! -e "$BAK" ] || BAK="$BAK-$$"   # .md 로 끝나지 않아 검색과 노트 수에 안 잡힌다
  if cp -p "$KM_PROFILE" "$BAK" && cmp -s "$KM_PROFILE" "$BAK"; then echo "PROFILE_BACKUP=$BAK"; else rm -f "$BAK"; echo "PROFILE_BACKUP=failed"; fi
fi
```

- `none` = 처음 만드는 프로필이다. 그대로 쓴다.
- 자리가 찍히면 사본을 둔 것이다. 새 프로필을 쓰고, 완료 화면에 그 자리를 적는다.
- `failed` = 사본을 만들지 못했다. **프로필을 쓰지 않고** 있던 것을 그대로 두며, 완료 화면에 그렇게 적는다. «노트 폴더가 없음»이 붙어 있으면 경로를 고쳐 이 블록부터 다시 친다.

- 본문 = 인터뷰 대화의 **요약 산문**(후속 답변의 뉘앙스 보존 — frontmatter는 기계용, 본문은 봇이 읽는 컨텍스트용).
- 생성 후 안내: "저장했어요. **이 답들은 노트의 구조·저장 방식(폴더·분할·연결)에 직접 반영됩니다** — 이제 `/km:knowledge-manager`로 정리할 때 매번 묻던 상세수준·구조·연결을 이 프로필에서 기본값으로 잡고 확인만 받습니다."

### 프로필 → KM STEP 1 기본값 유도 (소비처)
- `roles`/`info_flow` → 상세수준·중점영역·노트분할·연결수준 기본값. 예: info_flow가 "링크·PDF 다수·자주 못 찾음" → 연결수준=최대·분할=3-tier. roles가 "코드 작업 중심" → 중점=기술/코드.
- KM STEP 1은 프로필 있으면 4질문을 **"이 기본값으로 저장할까요?" 1질문**으로 축약(없으면 기존 4질문 fallback).

---

---

## Phase 5: 설정 파일 생성

### km-config.json 생성

설정 파일은 Write 로 지어 쓰지 않고 **아래 대본이 쓴다.** 이 폴더에 이미 있던 `km-config.json` 을 바탕으로 두고 이번에 답한 것만 바꾸므로, 묻지 않은 칸(검색 서버 주소 · 고른 모델 · 꺼 둔 것 · 뺀 폴더 · 이 문서에 없는 칸)은 그대로 남는다. 옛 파일을 먼저 지우거나 이름을 바꾸지 않는다. 끝 줄의 `< >` 자리만 이번 답으로 바꾸고, **묻지 않은 것은 그 인자를 뺀다**:

```bash
KM_CFG="${CLAUDE_PLUGIN_ROOT}/scripts/km_config.py"
[ -f "$KM_CFG" ] || KM_CFG=".claude/scripts/km_config.py"
[ -f "$KM_CFG" ] || KM_CFG="$(find "$HOME/.claude/plugins/cache" -name km_config.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
python3 -I -B "$KM_CFG" setup --vault '<노트 폴더>' --obsidian <on|off> --notion <on|off>
```

- `--vault` = Phase 2 에서 정한 노트 폴더(Obsidian 을 안 써도 그 폴더). 작은따옴표로 감싼다(큰따옴표 안에서는 `$` 와 백틱이 풀려 다른 폴더가 적힌다) · 경로에 작은따옴표가 있으면 `'\''` 로 적는다.
- `--obsidian` = Obsidian MCP 를 연결했으면 `on` · «파일로 저장»이거나 Obsidian 을 안 쓰면 `off`(그 폴더에 파일로 저장).
- `--notion` = Notion 을 물었을 때만: 연결했으면 `on` · 아니면 `off`. 토큰을 받았으면 `python3` 앞에 `KM_NOTION_TOKEN='<토큰>'` 을 붙인다.
- 맨 아래 «재설정»에서 «기존 설정 백업 후 재설정»을 골랐으면 끝에 `--backup` 을 더한다.

찍힌 줄대로 한다:

- `CONFIG=ok` → 계속한다. `CONFIG_KEPT=` 가 있으면 완료 화면에 한 줄 적는다(Phase 6). `CONFIG_NOTE=` 는 그 글을 사용자에게 한 줄로 전한다. `CONFIG_BACKUP=` 이 있으면 «이전 설정의 사본: <그 자리>» 한 줄을 전한다.
- `CONFIG=failed` → 파일은 그대로다. 까닭을 전하고, 고친 뒤 이 블록만 다시 친다. Write 로 대신 쓰지 않는다.
- `CONFIG=` 줄이 아예 없음(`python3` 이 없는 컴퓨터) → 설정 파일을 쓰지 못한 것이다. 그렇게 전하고, `python3` 을 깐 뒤 이 블록을 다시 치게 한다(km 의 검색과 저장도 `python3` 을 쓴다).

```javascript
console.log(`
✅ 설정 파일 생성 완료: km-config.json
`)

// NEW: Apply vault paths to skill files
console.log(`
⏳ vault 경로를 스킬 파일들에 적용하고 있어요...
(skills/, agents/, commands/ 아래의 모든 .md 파일 업데이트)
`)

// 이 단계는 이 저장소를 클론해 그 루트(위 대본이 km-config.json 을 쓴 현재 폴더)에서 실행할 때만 동작해요 — configure-vault-paths.sh 는 자기 위치 기준 저장소 루트로 cd 해 그곳의 km-config.json 을 읽습니다. 플러그인 설치·프로젝트 설치에서는 이 단계를 건너뛰세요(스크립트가 프로젝트에 복사되지 않음).
const substResult = Bash(`bash scripts/configure-vault-paths.sh 2>&1`)
console.log(substResult)

console.log(`
✅ 모든 스킬 파일에 vault 경로가 적용되었어요.

💡 향후 업데이트
   최신 버전을 받으려면: /km:km-update
   vault 경로를 바꾸려면: /km:knowledge-manager-setup 재실행
`)
```

### MCP 설치 현황 확인

```javascript
console.log(`
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📋 MCP 서버 설치 현황
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
`)

// 최종 MCP 목록 확인
Bash(`claude mcp list`)
```

---

## Phase 5.5: 구조 문서 생성 (000-START-HERE)

설정 파일까지 끝났으니(Phase 5), 완료 안내(Phase 6) 전에 볼트의 **현관 문서 3종**을 만들어요.
입력은 두 가지예요 — Phase 2에서 정한 노트 폴더 경로(`vaultPath`, Obsidian을 안 쓰면 `localPath`. 둘은 똑같이 다루고, 폴더만 있으면 돼요)와 Phase 4 프로필(`_meta/USER-PROFILE.md` 의 `north_star` = 「이 볼트로 무엇을 이루고 싶은가」 한 줄)이에요.
산출은 `<노트 폴더>/000-START-HERE/` 아래 `START-HERE.md` · `VAULT-STRUCTURE.md` · `MOC-Map.md` 세 개이고, 나중에 검색(`/km:search`)이 답을 찾을 때 **가장 먼저 읽는** 안내 문서예요.

밖에서 넣어 주는 값은 `VAULT_PATH`(Phase 2 경로)와 `PLUGIN_ROOT`(이 플러그인 폴더) 둘뿐이에요. 아래 세 블록을 순서대로 실행해요.

### ① 값 모으기 (이름·날짜·목표·폴더 트리)

```bash
# VAULT_PATH = Phase 2 경로(vaultPath|localPath) · PLUGIN_ROOT = 이 플러그인 루트(templates/start-here/ 가 있는 곳)
# 색인에서 뺀 폴더(/km:index exclude)와 그 안의 노트는 안내 문서에도 적지 않아요 — 어느 폴더인지 모르면 문서를 만들지 않고 멈춰요
KM_FTS="${PLUGIN_ROOT:-.claude}/scripts/km_fts5_ws.py"
case "${VAULT_PATH:-}" in "~"|"~/"*) VAULT_PATH="${HOME}${VAULT_PATH#?}" ;; esac   # 따옴표 안의 ~ 는 셸이 풀지 않는다
mkdir -p "$VAULT_PATH"; KM_WHY="$(python3 -I -B "$KM_FTS" drop-excluded --check --vault "$VAULT_PATH" 2>&1)" || { echo "구조 문서를 만들지 않았어요 — ${KM_WHY}"; exit 1; }
SH_DIR="${VAULT_PATH}/000-START-HERE"; TPL="${PLUGIN_ROOT:-.claude}/templates/start-here"; [ -d "$TPL" ] || echo "templates/start-here 가 없어요: $TPL — 클론/플러그인 루트를 PLUGIN_ROOT 로 지정해 주세요"; mkdir -p "$SH_DIR"
VAULT_NAME="$(basename "$VAULT_PATH")"; DATE="$(date +%F)"
PROFILE="${VAULT_PATH}/_meta/USER-PROFILE.md"
NORTH_STAR="$( [ -f "$PROFILE" ] && sed -n 's/^north_star: *"\{0,1\}\([^"]*\)"\{0,1\}.*/\1/p' "$PROFILE" | head -1 )"
[ -n "$NORTH_STAR" ] || NORTH_STAR="(아직 비어 있음 — /km:setup 의 프로필 인터뷰에서 채워요)"
TREE="$( (cd "$VAULT_PATH" && find . -maxdepth 2 -type d -not -path '*/.*') | sort | python3 -I -B "$KM_FTS" drop-excluded --vault "$VAULT_PATH")"
```

`구조 문서를 만들지 않았어요 — …` 가 나오면 ②③으로 가지 않고, 그 줄을 완료 화면에 그대로 옮겨요(까닭을 고친 뒤 `/km:setup` 을 다시 하면 만들어져요).

### ② 허브(MOC) 찾아서 표 만들기

```bash
# 허브 후보를 세 갈래로 모아 합쳐요 — ①머리말 type ②머리말 tags ③파일 이름
# 000-START-HERE 안의 문서는 이 단계가 방금 만든 안내 문서라 허브로 세지 않아요(재실행 때 자기 자신을 잡는 것 방지)
KM_FTS="${PLUGIN_ROOT:-.claude}/scripts/km_fts5_ws.py"   # 색인에서 뺀 폴더의 것은 표에도 안 넣어요
MOC_LIST="$( { grep -rlE --include='*.md' '^type: *MOC|^tags:.*moc' "$VAULT_PATH" 2>/dev/null; find "$VAULT_PATH" -name '*-MOC.md' 2>/dev/null; } | sort -u | grep -v "^${SH_DIR}/" | python3 -I -B "$KM_FTS" drop-excluded --vault "$VAULT_PATH")"
MOC_COUNT="$(printf '%s\n' "$MOC_LIST" | grep -c '.')"; echo "MOC 수집: ${MOC_COUNT}건 (3축 합집합)"
TOPDIRS="$( (cd "$VAULT_PATH" && find . -maxdepth 1 -type d) | sed 's|^\./||' | grep -v '^\.' | sort | python3 -I -B "$KM_FTS" drop-excluded --vault "$VAULT_PATH")"
# 표 본문 — 헤더 `| 도메인 | 허브 MOC | 범위 | 상태 |` 는 템플릿에 이미 있어요
MOC_TABLE=""
if [ "$MOC_COUNT" -gt 0 ]; then
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    REL="${f#$VAULT_PATH/}"; STEM="$(basename "$f" .md)"
    TOP="$(printf '%s' "$REL" | awk -F/ 'NF>1{print $(1)} NF==1{print "(루트)"}')"
    if grep -qE '^type: *MOC' "$f"; then AXIS="type"; elif grep -qE '^tags:.*moc' "$f"; then AXIS="tags"; else AXIS="파일명"; fi
    MOC_TABLE="${MOC_TABLE}| ${TOP} | [[${STEM}]] | ${REL} | 기존(${AXIS}) |
"
  done <<EOF
$MOC_LIST
EOF
else
  while IFS= read -r d; do   # 허브가 하나도 없으면 번호 접두 폴더마다 씨앗 행
    [ -n "$d" ] || continue
    MOC_TABLE="${MOC_TABLE}| ${d} | [[${d}-MOC]] | ${d}/ | 생성 예정 |
"
  done <<EOF
$(printf '%s\n' "$TOPDIRS" | grep -E '^[0-9]{2,3}-')
EOF
fi
MOC_TABLE="$(printf '%s' "$MOC_TABLE")"
# 번호 접두 표 — 여기는 템플릿에 표 자리만 있어서 머리 두 줄까지 만들어 넣어요
PREFIX_TABLE="| 접두 | 폴더 | 상태 |
|---|---|---|"
while IFS= read -r d; do
  [ -n "$d" ] || continue
  P="$(printf '%s' "$d" | sed -n 's/^\([0-9]\{2,3\}\)-.*/\1/p')"
  if [ -n "$P" ]; then ROW="| ${P} | ${d} | ✅ |"; else ROW="| — | ${d} | ⚠️ 접두 없음 |"; fi
  PREFIX_TABLE="${PREFIX_TABLE}
${ROW}"
done <<EOF
$TOPDIRS
EOF
# 권한 표 본문 — 혼자 쓰는 볼트 기본값 한 줄
OWNER_ROWS="| (전체) | 본인 | ✅ | ✅ |
<!-- 협업자·봇이 있으면 폴더별 행을 추가하세요 -->"
```

### ③ 템플릿 채워서 저장 (이미 있으면 덮지 않기)

```bash
# 값은 환경변수로 넘겨요 — 따옴표·줄바꿈이 섞여도 안전해요
# 달라지는 문서는 초안을 옆에 두고 묻습니다. 초안의 이름에는 이번 실행의 번호가 들어가, 다른 창의 초안과 섞이지 않아요
KM_SWAP="${PLUGIN_ROOT:-.claude}/scripts/km_swap.py"; RUN="$(date +%Y%m%d-%H%M%S)-$$"
export VAULT_NAME DATE NORTH_STAR TREE PREFIX_TABLE OWNER_ROWS MOC_TABLE SH_DIR TPL KM_SWAP RUN
python3 - <<'PY' || { echo "구조 문서를 다 쓰지 못해 멈췄어요 — 있던 문서는 그대로예요"; exit 1; }
import os, pathlib, sys
sys.path.insert(0, os.path.dirname(os.environ["KM_SWAP"]))
import km_swap
sh = pathlib.Path(os.environ["SH_DIR"]); tpl = pathlib.Path(os.environ["TPL"])
keys = ["VAULT_NAME", "DATE", "NORTH_STAR", "TREE", "PREFIX_TABLE", "OWNER_ROWS", "MOC_TABLE"]
for name in ("START-HERE", "VAULT-STRUCTURE", "MOC-Map"):
    text = (tpl / (name + ".md")).read_text(encoding="utf-8")
    for k in keys: text = text.replace("{{" + k + "}}", os.environ.get(k, ""))
    dst = sh / (name + ".md")
    if not dst.exists() and km_swap.place(str(dst), text.encode("utf-8")):   # 그 사이에 생긴 파일은 덮지 않는다
        print("새로 만듦: " + str(dst))
    elif dst.read_text(encoding="utf-8") == text:
        print("그대로 둠(내용 같음): " + str(dst))
    else:
        new = "%s.%s.new" % (dst, os.environ["RUN"]); km_swap.place(new, text.encode("utf-8")); print("달라짐 → 초안: " + new)
PY
# 이미 있고 내용이 다른 파일 — 무엇이 달라지는지 보여 주고, 물어본 뒤에만 바꿔요. 지문 = 지금 보여 준 문서와 초안의 글
SHOWN="$(python3 -I -B "$KM_SWAP" drafts --vault "$VAULT_PATH" --dir "$SH_DIR" --run "$RUN" --show)"
MARK="$(printf '%s\n' "$SHOWN" | sed -n 's/^지문: //p')"
[ -z "$MARK" ] || printf '%s\n' "$SHOWN"
if [ -n "$MARK" ] && [ "${KM_STRUCT_OVERWRITE:-0}" = "1" ]; then
  python3 -I -B "$KM_SWAP" drafts --vault "$VAULT_PATH" --dir "$SH_DIR" --run "$RUN" --yes "$MARK" && echo "  갱신했어요(원래 파일은 «사본» 자리에 남겨 둠)" || echo "  «그대로 둠»이나 «달라진 곳»이라고 나온 문서는 갱신하지 못했어요"
elif [ -n "$MARK" ]; then echo "초안 번호: $RUN"; echo "❓ 위 파일을 새 내용으로 갱신할까요? (예/아니오)"; fi
# 채우지 못한 자리가 남았는지 확인 — 하나라도 남으면 멈춰요
while IFS= read -r F; do N="$(grep -c '{{' "$F")"; [ "$N" = "0" ] || { echo "❌ 치환 누락 ${N}건: $F"; exit 1; }; done < <(find "$SH_DIR" -maxdepth 1 -type f -name '*.md' | sort)
printf '✅ 구조 문서 3종을 만들었어요\n   - %s/START-HERE.md\n   - %s/VAULT-STRUCTURE.md\n   - %s/MOC-Map.md\n' "$SH_DIR" "$SH_DIR" "$SH_DIR"
echo "   폴더를 나누거나 허브를 더 만드는 게 고민되면 /km:interview 로 상담할 수 있어요"
```

- 사용자가 **「예」** 라고 답하면: `python3 -I -B "<PLUGIN_ROOT>/scripts/km_swap.py" drafts --vault "<VAULT_PATH>" --dir "<VAULT_PATH>/000-START-HERE" --run "<초안 번호>" --yes "<지문>"`
- 사용자가 **「아니오」** 라고 답하면: 같은 줄의 끝을 `--yes` 부터 `--no` 로 바꿔 쳐요(원래 파일은 손대지 않아요)
- 「예」를 친 뒤에 `지문:` 줄이 다시 나오면, 묻는 사이에 문서나 초안이 달라졌거나 일부를 못 바꾼 거예요. 같이 나온 «달라진 곳»을 보여 주고 다시 여쭌 뒤, 새로 찍힌 지문으로 쳐요. 여쭙지 않고 새 지문을 넣지 않아요.
- `<초안 번호>` 와 `<지문>` 은 방금 찍힌 값을 글자 그대로 넣어요. 그 번호의 초안만 다루고, 다른 창이나 전에 남은 `.new` 파일은 건드리지 않아요. «사본» 자리는 완료 화면에 적어요 — 원래 파일은 지우지 않고 볼트의 숨은 폴더 `.km-kept` 에 남아요. «그대로 둠»이 나오면 그 문서는 바꾸지 못한 거예요.
- 사람 없이 자동으로 돌릴 때(점검 스크립트 등)는 `KM_STRUCT_OVERWRITE=1` 을 앞에 붙여요. 묻지 않고 「예」와 같게 처리해요.

---

## Phase 5.8: 로컬 본문 색인 만들기 묻기 (예/아니오 · 2.0)

`/km:search` 는 검색 서버(GraphRAG)가 없어도 이 컴퓨터의 로컬 본문 색인(SQLite)으로 노트 본문을 찾는다. 만든 뒤에는 저장·대량 저장·대량 변형이 끝날 때마다 뒤에서 저절로 새로 고쳐진다. 모델을 부르지 않고 Obsidian 을 띄우지 않으며, 색인 파일은 볼트 밖 사용자 캐시 폴더에 둔다.

- `AskUserQuestion` 으로 한 번 묻는다 — 질문 «빠른 로컬 본문 색인(SQLite)도 지금 바로 만들까요? (권장: 예)» · 고르기 **예 (권장)** / **나중에**.
- **예** → 아래 블록을 고치지 않고 1회 친다(`VAULT_PATH` = Phase 2 경로(vaultPath|localPath) · 비면 방금 만든 `km-config.json` 값). 이미 색인이 있으면(재설정) 같은 블록이 지난번 뺀 폴더를 그대로 빼고 새로 짓는다.
- **나중에** 또는 고르지 않고 넘어감 → 치지 않는다. 완료 화면 «설치된 도구»에 `⬜ 로컬 본문 색인 — 나중에 /km:index rebuild` 한 줄.

```bash
KM_INDEX="${CLAUDE_PLUGIN_ROOT}/scripts/km_index.py"
[ -f "$KM_INDEX" ] || KM_INDEX=".claude/scripts/km_index.py"
[ -f "$KM_INDEX" ] || KM_INDEX="$(ls -d "$HOME"/.claude/plugins/cache/*/km/*/scripts/km_index.py 2>/dev/null | sort -V | tail -1)"
if [ -f "$KM_INDEX" ]; then python3 -I -B "$KM_INDEX" rebuild --vault "${VAULT_PATH:-}" --config ./km-config.json; else echo "KM_INDEX=대본 없음 — 나중에 /km:index rebuild"; fi
```

- `색인 만들기 완료` 와 `노트 N개` 가 찍히면 완료 화면 «설치된 도구»에 `✅ 로컬 본문 색인 — 노트 N개(찍힌 수 그대로)` 한 줄.
- `색인 만들기 실패: …` 면 그 이유 줄을 완료 화면에 그대로 옮기고 셋업은 계속한다(검색은 색인 없이 디스크 글자 검색으로 된다).

---

## Phase 5.85: 내 노트 먼저 찾기 묻기 (켜기 권장 · 처음에는 꺼짐)

켜 두면 답하기 전에 볼트를 먼저 찾아보라는 짧은 안내가 Claude 에게 간다. 먼저 아래 블록을 `status` 로 친다. `SEARCH_FIRST=off` 일 때만 `AskUserQuestion` 으로 한 번 묻는다 — 질문 «답하기 전에 내 노트를 먼저 찾아보게 할까요? (켜기를 권장합니다)» · 고르기 **켜기 (권장)** / **나중에**. **켜기**면 같은 블록을 `on` 으로 친다. 사용자 대신 고르지 않는다. `CONFIG=failed` 면 까닭을 한 줄로 전하고 셋업은 계속한다.

```bash
KM_CFG="${CLAUDE_PLUGIN_ROOT}/scripts/km_config.py"
[ -f "$KM_CFG" ] || KM_CFG=".claude/scripts/km_config.py"
[ -f "$KM_CFG" ] || KM_CFG="$(find "$HOME/.claude/plugins/cache" -name km_config.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
python3 -I -B "$KM_CFG" search-first <on|off|status>
```

---

## Phase 5.9: GitHub 별 묻기 (예/아니오 · 한 번만)

완료 화면을 쓰기 **전에** 한 번 확인한다. 별은 사용자 자신의 GitHub 계정에 남는 일이라, 사용자가 고르는 창에서 «예»를 고른 때만 누른다(OpenCodex 설치 끝 별 질문과 같은 방식). 순서 정본 = `skills/km-star-prompt.md`.

```bash
# 경로 = 첫 줄 그대로(Claude Code 가 ${CLAUDE_PLUGIN_ROOT} 를 바꿔 넣음) → 플러그인 캐시의 가장 새 판 → Codex 플러그인 폴더
KM_STAR="${CLAUDE_PLUGIN_ROOT}/scripts/star-prompt.sh"
[ -f "$KM_STAR" ] || KM_STAR="$(ls -d "$HOME"/.claude/plugins/cache/*/km/*/scripts/star-prompt.sh 2>/dev/null | sort -V | tail -1)"
[ -f "$KM_STAR" ] || KM_STAR="$(find "$HOME/.codex/plugins" -name star-prompt.sh -path '*km*' 2>/dev/null | sort -V | tail -1)"
KM_STAR_REPOS="treylom/knowledge-manager"
case "$KM_STAR" in */tofukyung-plugins/*) KM_STAR_REPOS="$KM_STAR_REPOS treylom/tofukyung-plugins";; esac
echo "repos=$KM_STAR_REPOS"
if [ -f "$KM_STAR" ]; then bash "$KM_STAR" check $KM_STAR_REPOS; else echo no-gh; fi
```

- 출력 `ask` 일 때만 `AskUserQuestion` 으로 한 번 묻는다 — 질문 «Knowledge Manager가 유용하셨다면 GitHub 별(Star)을 눌러 주시겠어요? (<repos 저장소 이름들> · 내 gh 로그인으로 누릅니다)» · 고르기 **예, 별을 누를게요** / **아니오**. 완료 화면 속이나 긴 글 끝에 섞지 않는다.
- **예** → `bash "$KM_STAR" yes $KM_STAR_REPOS` · **아니오** → `bash "$KM_STAR" no $KM_STAR_REPOS`. 나온 줄을 완료 화면 맨 아래에 그대로 붙인다. 답은 이 컴퓨터에 남아 재설정·대량 처리 끝에서 다시 묻지 않는다.
- `answered`(전에 답함) · `starred`(이미 누름) · `no-gh` · `no-login` · 고르지 않고 넘어감 → 묻지도 누르지도 않는다. `no-gh` · `no-login` 이면 완료 화면 맨 아래에 `bash "$KM_STAR" link $KM_STAR_REPOS` 가 낸 줄만 붙인다.
- 사용자가 **예**를 고르기 전에는 `yes` 를 부르지 않는다. 사용자 대신 답하거나 셋업을 맡긴 것에서 동의를 짐작하지 않는다.

---

## Phase 6: 완료!

완료 화면을 쓰기 **전에** 위임 확인을 한 번 한다(Phase 2.9 를 했을 때만 · 코드 관문):

```bash
python3 -I -B "<KM_GATE>" check --run "<KM_RUN>"; echo "DELEGATION_RC=$?"
```

`<KM_GATE>` · `<KM_RUN>` = Phase 2.9 에서 찍힌 값 그대로.

- exit 0 → 완료 화면 그대로.
- exit 0 이 아니면(1 = 영수증 모자람 · 2 = 측정 불가) 완료 화면 맨 위 «설정 요약» 바로 아래에 `⚠️ 서브에이전트 위임 미통과 — <까닭 줄 그대로>` 한 줄을 적는다(조용히 통과로 두지 않는다). 이 확인은 도구 호출을 직접 보지 못하고 영수증으로만 판정한다.
- Agent 도구가 없어 Phase 2.9 를 건너뛰었으면 확인도 건너뛴다.

지난 대화 검색(memory-bank 플러그인)이 이어져 있는지도 한 번 본다 — 있는 것을 찾기만 한다:

```bash
KM_MB="${CLAUDE_PLUGIN_ROOT}/scripts/km_memory_bank.py"
[ -f "$KM_MB" ] || KM_MB=".claude/scripts/km_memory_bank.py"
[ -f "$KM_MB" ] || KM_MB="$(find "$HOME/.claude/plugins/cache" -name km_memory_bank.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
if [ -f "$KM_MB" ]; then python3 -I -B "$KM_MB" --status --config ./km-config.json --config "$HOME/.config/km/km-config.json"; else echo "MB_STATE=absent mb_hits=0"; fi
```

- `MB_STATE=ok` → 완료 화면 «설치된 도구»에 `✅ 지난 대화 검색 — ` + `MB_TAIL=` 의 `연결됨(…)` 그대로. 바로 아래에 `MB_NOTE=` 의 글(찾은 조각이 누구에게 가는지 · 끄는 법)을 줄이지 말고 글자 그대로 적는다.
- `absent` → `⬜ 지난 대화 검색 — memory-bank 플러그인을 따로 깔면 /km:search 가 함께 찾아요(README 의 «자세한 사용 안내» → «지난 대화도 같이 찾기»)`.
- 그 밖 → `⬜ 지난 대화 검색 — ` + `MB_NOTE=` 의 글(없으면 `확인 못 함`).
- 이 셋업은 memory-bank 를 깔거나 켜지 않는다 — 이 컴퓨터의 대화를 모두 읽는 플러그인이라, 사용자가 docs/guide.ko.md 를 보고 스스로 고른다.

```
═══════════════════════════════════════════════════════════
  🎉 축하해요! 설정이 완료됐어요!
═══════════════════════════════════════════════════════════

📋 설정 요약

  📁 노트 저장 위치
     ${hasObsidianMcp ? "Obsidian vault: " + vaultPath : "로컬 폴더: " + localPath}
     ${덮기 전에 둔 사본이 있을 때만 한 줄씩 — "📄 전에 쓰던 프로필은 여기 남겨 두었어요: " + PROFILE_BACKUP 의 자리 · 구조 문서를 바꿨으면 "📄 바꾸기 전 구조 문서: " + 찍힌 «사본:» 자리 · PROFILE_BACKUP=failed 면 "⚠️ 프로필은 새로 쓰지 않았어요 — 사본을 만들지 못해 전 것을 그대로 두었어요"}
     ${Phase 5 에서 CONFIG_KEPT 가 찍혔을 때만 한 줄 — "⚙️ 그대로 둔 설정: " + CONFIG_KEPT 의 글 + " (처음 상태로 돌리려면 km-config.json 을 지우고 다시 셋업하세요)"}

  🔌 설치된 도구
     ${browserReady ? "✅ 웹 읽기 = " + browserReady + " (자동 탐색)" : "⬜ 웹 읽기 = 기본 읽기(WebFetch) — Aside 나 ego lite 를 깔면 자동으로 써요"}
     ${hasObsidianMcp ? "✅ Obsidian 연결" : "⬜ Obsidian (나중에 연결 가능)"}
     ${Phase 5.8 결과 한 줄 — "✅ 로컬 본문 색인 — 노트 N개" | "⬜ 로컬 본문 색인 — 나중에 /km:index rebuild" | 실패 이유 줄}
     ${지난 대화 검색 한 줄 — 위 확인 결과}
     ${Phase 5.85 결과 한 줄 — "✅ 내 노트 먼저 찾기 — 끄려면 /km:setup search-first off" | "⬜ 내 노트 먼저 찾기 — 켜려면 /km:setup search-first on" | unavailable 이면 이 줄을 뺀다}

═══════════════════════════════════════════════════════════

🚀 이제 사용해보세요!

  웹페이지 정리하기:
    /km:knowledge-manager https://example.com/article

  PDF 문서 정리하기:
    /km:knowledge-manager document.pdf

═══════════════════════════════════════════════════════════

💡 팁!

  • 정리된 노트는 ${hasObsidianMcp ? "Obsidian에서" : localPath + " 폴더에서"} 확인할 수 있어요
  • "상세하게 정리해줘" 라고 하면 더 자세한 노트를 만들어요
  • 도움이 필요하면 /km:knowledge-manager help 라고 해보세요
  • 볼트 구조 문서 3종: 000-START-HERE/START-HERE.md · VAULT-STRUCTURE.md · MOC-Map.md
    (MOC-Map 에는 이미 있는 목차 노트, 목차 노트가 없으면 번호 붙은 폴더마다 앞으로 만들 목차 노트 자리 «생성 예정» 이 적혀 있어요)
  • 폴더 나누기·MOC 설계가 고민된다면 /km:interview 로 상담할 수 있어요

═══════════════════════════════════════════════════════════

🔧 소셜 미디어(Threads, Instagram)

  SNS 글은 실제 브라우저로 열어야 읽을 수 있어요.
  Aside 나 ego lite 중 하나를 깔아 두면 km 이 알아서 그 브라우저로 엽니다.
  (따로 설정할 것은 없어요)

═══════════════════════════════════════════════════════════
```

---

## 에러 처리

### Node.js 미설치

```
❌ Node.js가 설치되어 있지 않은 것 같아요.

MCP 도구를 설치하려면 Node.js가 필요해요.

설치 방법:
  1. https://nodejs.org 접속
  2. LTS 버전 다운로드 (왼쪽 버튼)
  3. 설치 후 터미널/명령프롬프트 재시작

설치 후 다시 시도해주세요:
  /km:knowledge-manager-setup
```

### 경로 오류

```
❌ 입력한 경로를 찾을 수 없어요: {path}

확인해주세요:
  • 경로가 정확한가요?
  • 오타는 없나요?
  • Windows에서는 역슬래시(\) 대신 슬래시(/)를 사용해주세요

다시 입력해주세요:
```

### MCP 설치 실패

```
⚠️ 도구 설치에 문제가 생겼어요.

괜찮아요! 일단 기본 설정으로 진행하고,
나중에 다시 시도할 수 있어요.

계속 진행할까요?
```

---

## 재설정

프로필(`USER-PROFILE.md`)과 구조 문서 셋은 아래에서 무엇을 고르든 사본을 먼저 둔 뒤에만 바꾼다(Phase 4 · Phase 5.5).

기존 설정을 덮어쓰려면:

```
AskUserQuestion:
  question: "기존 설정 파일이 발견됐어요. 어떻게 할까요?"
  header: "Existing"
  options:
    - label: "기존 설정 유지"
      description: "아무것도 변경하지 않아요"
    - label: "기존 설정 백업 후 재설정"
      description: "기존 파일을 .backup으로 저장하고 새로 설정"
    - label: "기존 설정 덮어쓰기"
      description: "백업 없이, 이번에 답한 것만 바꾸고 나머지 설정은 그대로 둠"
```

백업이든 덮어쓰기든 파일을 먼저 옮기거나 지우지 않는다 — Phase 5 의 대본이 옛 설정 위에 이번에 답한 것만 바꾼다. 백업을 골랐으면 그 블록에 `--backup` 을 더한다(대본이 `km-config.backup.<때>.json` 을 같은 폴더에 둔다). 노트 폴더가 바뀌면 무엇을 골랐든 대본이 사본을 남긴다. 이 폴더의 다른 파일(`.mcp.json` 등)은 건드리지 않는다.

모두 처음 상태로 돌리고 싶다고 하면 `km-config.json` 을 지우고 셋업을 다시 하면 된다고 한 줄로 알린다(대신 지우지 않는다).
