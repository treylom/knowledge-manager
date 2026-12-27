---
name: km-archive-reorganization
description: Use when needing Archive Reorganization Mode (Mode R) - 대규모 vault 폴더 재편을 위한 6-Phase 반복 적용 워크플로우. 얼룩소 프로젝트 4단계를 일반화.
---

# Archive Reorganization Skill (Mode R)

> **2.0 · Obsidian CLI 기본 끔**: 이 문서에서 Obsidian CLI(`"$OBSIDIAN_CLI" …`)로 하는 «Tier 1»·«CLI:» 단계는 환경값 `KM_OBSIDIAN_CLI=on` 일 때만 친다. 꺼져 있으면(기본) 그 단계를 건너뛰고 다음 길 — Obsidian MCP 가 설정돼 있으면 MCP, 아니면 Read·Grep 으로 볼트 파일을 직접 — 로 간다. 노트를 옮기거나 고치는 것은 어느 때나 아래의 `km_swap` 으로만 한다(CLI 를 실행하면 Obsidian 앱 창이 뜰 수 있다).

대규모 vault 폴더(50+ 파일)를 체계적으로 재편하는 워크플로우.
얼룩소 아카이브 재편 프로젝트(587편, 8카테고리, 34시리즈)에서 검증된 패턴.

> **KM 은 커밋도 push 도 하지 않는다**: 스크립트를 돌린 뒤에도, 정리가 모두 끝난 뒤에도 git 의 스테이지와 커밋을 건드리지 않는다. 다른 창에서 쓰는 노트와 사용자가 올려 둔 글까지 담길 수 있다. 끝나면 `commands/reform.md` 의 «바뀐 자리 보기»로 바뀐 자리를 모두 보여 주고 «커밋은 직접 하세요»라고 말한다.
>
> **토큰이 든 설정 파일은 커밋하지 않는다**: `git status --short --untracked-files=all` 에 `km-config*.json` 이나 `.mcp*.json` 이 있으면 사용자에게 알린다. 토큰이 들어 있을 수 있으니 그 두 줄을 그 파일이 있는 폴더의 `.gitignore` 에 적으라고 알린다(파일은 열지 않는다 · 이미 git 에 들어 있으면 KM README 의 «자세한 사용 안내» → «토큰 파일 관리»).

> **시작하기 전에 되돌릴 수 있게 해 둔다**: `/km:reform apply` 로 들어온 것이 아니면, Phase R0 을 시작하기 전에 `commands/reform.md` 의 «① 스냅샷» 블록을, 맨 앞에 `VAULT_PATH='<볼트 폴더>'` 한 줄만 더해 그대로 친다. 그 블록이 멈추면(볼트가 git 이 아님 · 커밋하지 않은 것이 있음 등) 찍힌 까닭을 보여 주고 이 작업도 여기서 끝낸다. 스냅샷 없이 시작하지 않는다. 그 블록이 «이번 정리에서 뺍니다»라고 한 노트는 이 작업의 대상에서도 뺀다. Phase R4 가 끝나면 같은 글의 «③-1 사라진 노트 확인»을 하고, 되돌리겠다고 하면 «⑥ 롤백»을 그대로 따른다.

## Obsidian 도구 우선순위 (3-Tier Fallback)

```bash
OBSIDIAN_CLI="/mnt/c/Program Files/Obsidian/Obsidian.com"
```

| 작업 | Tier 1: Obsidian CLI(KM_OBSIDIAN_CLI=on 일 때만) | Tier 2: Obsidian MCP | Tier 3: Raw |
|------|---------------------|---------------------|-------------|
| 노트 읽기 | `"$OBSIDIAN_CLI" read path="{path}"` | `mcp__obsidian__read_note` | `Read(file_path)` |
| 노트 검색 | `"$OBSIDIAN_CLI" search query="{q}" format=json` | `mcp__obsidian__search_vault` | `Grep(pattern)` |
| 파일 이동 | 쓰지 않음 | 쓰지 않음 | `km_swap.py move --reform <때>` — 같은 이름이 있으면 옮기지 않고, 되돌리기의 기록에 남는다(아래 «개별 파일 이동») |
| 노트 만들기 · 고치기 | 쓰지 않음 | 쓰지 않음 | `km-batch-python.md` 의 스크립트(`km_swap.make` · `km_swap.edit`) |

> **Python 배치 스크립트** 내에서는 노트를 직접 고치되, 쓰기는 `km_swap.edit`, 새 파일은 `km_swap.make`, 옮기기는 `km_swap.move` 로만 하고, 셋 모두에 `/km:reform` 의 번호(`reform`)를 넘깁니다(`km-batch-python.md` 의 본보기 그대로). 번호를 넘긴 것만 기록에 남아 되돌릴 수 있습니다. `open(…, "w")` 나 `shutil.move` 로 노트를 덮지 않습니다.
> CLI/MCP 는 읽기와 검증에만 씁니다. 그것으로 옮기거나 고친 노트는 기록에 안 남아 되돌리지 못합니다.

## 적용 조건

| 조건 | 설명 |
|------|------|
| 대상 파일 수 | 50+ 파일 |
| 사용자 표현 | "아카이브 정리", "카테고리 재편", "일괄 링크", "대규모 재편" |
| 기존 vault 폴더 지칭 | Mode R 자동 제안 |

## 사전 질문 (Mode R 진입 시)

```json
AskUserQuestion({
  "questions": [
    {
      "question": "재편 대상 폴더와 범위를 알려주세요.",
      "header": "대상 폴더",
      "options": [
        {"label": "특정 폴더", "description": "vault 내 특정 폴더 지정"},
        {"label": "전체 vault", "description": "vault 전체 재편"}
      ]
    },
    {
      "question": "어떤 재편을 원하시나요?",
      "header": "재편 범위",
      "options": [
        {"label": "카테고리 재분류", "description": "파일을 새 카테고리로 재배치"},
        {"label": "링크 강화", "description": "기존 구조 유지, 교차 링크만 추가"},
        {"label": "풀 재편", "description": "카테고리 + 링크 + MOC + 시리즈 전체"}
      ]
    }
  ]
})
```

---

## Phase R0: 사전 정리 (Pre-Cleanup)

**목적**: 분석 전 데이터 품질 확보. Lead가 직접 수행.

### R0-1. Merge Conflict 스캔

```bash
# vault 전체에서 merge conflict 마커 검색
grep -rl "<<<<<<< " {target_folder}/ | wc -l
```

발견 시 Python 스크립트로 일괄 해결:
```python
# resolve_conflicts.py - "ours" 버전 유지
import re, glob, sys
sys.path.insert(0, "<KM_DIR>")   # 이 글이 있는 skills 폴더 곁의 scripts 폴더(절대 경로)
import km_swap
for f in glob.glob("{target}/**/*.md", recursive=True):
    raw = km_swap.read(f)
    content = raw.decode("utf-8").replace("\r\n", "\n")
    if "<<<<<<< " in content:
        content = re.sub(r'<<<<<<< .*?\n(.*?)=======\n.*?>>>>>>> .*?\n', r'\1', content, flags=re.DOTALL)
        print(f, km_swap.edit(f, raw, content.encode("utf-8"), "{vault}", "{때}") or "고침")   # {때} = ① 스냅샷이 찍은 km-reform-pre- 뒤의 글자
```

### R0-2. Dead Link 스캔

```bash
# 무효 URL 패턴 검색 (사용자 지정 또는 자동 감지)
grep -rl "https://{dead_domain}" {target_folder}/ | wc -l
```

발견 시 링크 텍스트만 보존, URL 제거.

### R0-3. 레거시/중복 폴더 탐지

```
1. Glob으로 폴더 구조 스캔
2. 동일 파일명 중복 탐지
3. 빈 폴더 탐지
4. 사용자 확인 후 통합/삭제
```

### R0-4. Auto-sync 보호

OneDrive 같은 동기화 프로그램이 정리한 노트를 옛 글로 덮을 수 있다. 정리 작업마다 바뀐 노트 몇 개를 다시 읽어 확인하고, 덮였으면 `km-batch-python.md` 의 «경합 발생 시 복구»를 따른다.

---

## Phase R1: Progressive Reading + 분석

**목적**: 대상 파일 전체의 주제 클러스터, 시리즈, 교차 링크 파악.

### Progressive Reading 전략

```
Level 1: frontmatter + 첫 5줄 (전체 파일)
Level 2: 전문 읽기 (Hub 후보 + 분류 애매한 파일만)
```

> **Why**: 587편 전문 읽기는 비현실적. frontmatter + 첫 5줄로 90%+ 분류 가능.

### 파일 수에 따른 분석 전략

| 파일 수 | 전략 | 에이전트 |
|--------|------|---------|
| 50-100 | 단일 분석 | Lead 직접 또는 1 Explore |
| 100-300 | 2-3 병렬 분석 | Explore 에이전트 2-3개 |
| 300+ | 5 병렬 분석 | Explore 에이전트 5개 (얼룩소 패턴) |

### 에이전트 스폰 (AT 모드)

```
Task(analyst-{name}):
  subagent_type: "Explore"
  model: "sonnet[1m]"
  prompt: |
    {target_folder}의 파일들을 Progressive Reading으로 분석하세요.
    Level 1: frontmatter + 첫 5줄 스캔
    Level 2: 분류 애매한 파일만 전문 읽기

    산출물 형식:
    topic_clusters: [클러스터명, 멤버 파일 목록]
    series: [시리즈명, 멤버, 순서, 근거]
    reply_chains: [원글→답글 관계]
    hubs: [3+ 연결 가능한 노트]
    cross_links: [카테고리 A ↔ 카테고리 B 연결]
```

### 산출물 저장

```
.team-os/artifacts/analyst-{name}-result.txt
```

> **CRITICAL**: Explore 에이전트는 읽기 전용. 파일 저장은 Lead가 직접 수행.

---

## Phase R2: 카테고리 설계

**목적**: analyst 결과를 종합하여 카테고리 구조 확정.

### R2-1. 결과 종합

```
1. 모든 analyst-*-result.txt 읽기
2. topic_clusters 병합 → 카테고리 후보 도출
3. 중복/유사 클러스터 병합
4. 파일 수 균형 확인 (극단적 불균형 시 분할/병합)
```

### R2-2. CATEGORY_DESIGN.md 생성

```markdown
# Category Design

## 카테고리 구조

| # | 카테고리명 | 폴더 경로 | 예상 파일 수 | 설명 |
|---|----------|----------|------------|------|
| 1 | {name} | {folder} | {count} | {description} |

## 파일 분배 규칙

| 규칙 | 설명 |
|------|------|
| 주 카테고리 | 파일의 핵심 주제 기준 |
| 교차 카테고리 | 2개+ 카테고리에 관련 시 주 카테고리에 배치, 유사주제 링크로 연결 |
| 미분류 | '기타' 카테고리에 임시 배치, 추후 재분류 |
```

### R2-3. DA 검증 (km-rules-engine.md 참조)

```
DA에게 CATEGORY_DESIGN.md 제출
→ CONCERN 시 이슈 수정
→ ACCEPTABLE 시 동결
→ 최대 3회 반복
```

---

## Phase R3: 규칙서 생성

**목적**: 일관된 적용을 위한 규칙서 설계. 상세 패턴: `km-rules-engine.md` 참조.

### 규칙서 구성요소

| 구성요소 | 설명 |
|---------|------|
| Footer 템플릿 | `## 관련 노트` 구조 (시리즈, 유사주제, 답글/원글) |
| 시리즈 레지스트리 | 시리즈명, 멤버, 순서, 상태 |
| 교차 카테고리 링크 맵 | 카테고리 A ↔ B 연결 규칙 |
| 허브 노트 목록 | 3+ 연결 가능한 허브 노트 |
| MOC 계획 | 메인 MOC + 카테고리별 MOC 구조 |

### 규칙서 생성 절차

```
1. analyst 결과 + CATEGORY_DESIGN.md 종합
2. {TARGET}_RULES.md 초안 작성
3. 3개 예시 파일에 시범 적용
4. DA 검증 (CONCERN → 수정 → ACCEPTABLE)
5. 규칙서 동결 → .team-os/artifacts/{TARGET}_RULES.md 저장
```

### Footer 템플릿 (검증된 패턴)

```markdown
---

## 관련 노트

### 같은 시리즈
- [[시리즈 글 제목]] — n/N편

### 유사 주제
- [[관련 글 제목]] — 연결 근거 키워드

### 답글/원글
- 원글: [[원글 제목]]
- 답글: [[답글 제목]]

---
← [[카테고리-MOC|카테고리명]] · [[메인-MOC|전체 목록]]
```

> **빈 섹션 규칙**: 해당 없는 섹션은 ### 헤더 자체를 생략. 빈 헤더 금지.

---

## Phase R4: 배치 실행

**목적**: 동결된 규칙서를 전체 파일에 일괄 적용. 상세 패턴: `km-batch-python.md` 참조.

### CRITICAL: 실행 주체 규칙

| 허용 | 금지 |
|------|------|
| Lead가 Python 스크립트 생성 + 직접 실행 | Agent Teams 팀원에게 쓰기 위임 |
| Lead가 Bash로 스크립트 실행 | Task 에이전트에게 Write/Bash 위임 |

> **Why**: Agent Teams worktree 버그로 팀원의 파일 수정이 TeamDelete 시 유실됨.
> 얼룩소 프로젝트에서 실제 발생 → Python 폴백으로 해결.

### 실행 순서

```
1. /tmp/에 Python 스크립트 생성
2. --dry-run으로 변경 예정 파일 수 확인
3. 사용자 승인
4. 실행
5. Glob/Read로 5개 랜덤 파일 spot-check
6. 다음 스크립트로 진행
```

### 표준 스크립트 목록

| 스크립트 | 용도 |
|---------|------|
| `apply_footers.py` | 전체 파일에 관련 노트 푸터 삽입/교체 |
| `update_mocs.py` | MOC 파일 생성/강화 |
| `restructure.py` | 폴더 재구조화 (파일 이동) — 같은 이름이 있으면 옮기지 않고 알린다(`km-batch-python.md` 의 본보기 그대로) |
| `fix_frontmatter.py` | frontmatter 배치 수정 (태그, 카테고리) |
| `remove_dead_links.py` | dead link 일괄 제거 |

### 개별 파일 이동 (소량, 비배치)

소량이면 스크립트를 만들지 않고 한 장씩 옮깁니다. 옮길 자리에 같은 이름의 노트가 있으면 옮기지 않으니 사용자에게 알립니다(덮어쓰면 한쪽이 사라집니다). Obsidian CLI 나 MCP 로 옮기지 않습니다 — 기록에 안 남아 되돌리지 못합니다:

```bash
V="/path/to/your/vault"; TS="<때>"   # ① 스냅샷이 찍은 km-reform-pre- 뒤의 글자 · <KM_DIR> = 이 글이 있는 skills 폴더 곁의 scripts 폴더
python3 -I -B "<KM_DIR>/km_swap.py" move --vault "$V" --reform "$TS" --new "$V/Library/Zettelkasten/AI-연구/old-note.md" --to "$V/Library/Zettelkasten/AI-도구/old-note.md"
python3 -I -B "<KM_DIR>/km_reform_run.py" relink --vault "$V" --ts "$TS"   # 다 옮긴 뒤 한 번 — 옮긴 노트 하나만 가리키던 링크와 캔버스의 파일 카드를 새 자리로 고친다. 끝 코드 3 이면 그대로 둔 링크와 파일이 찍힌다. 그대로 보여 준다
```

스크립트(`restructure.py`)로 옮겼을 때도 마지막 줄은 한 번 칩니다.

---

## Phase R5: 검증 + 보고

**목적**: 전체 적용 결과 검증 + 요약 보고서 생성.

### R5-1. 자동 검증

```python
# verify_coverage.py
import glob

target_files = glob.glob("{target}/**/*.md", recursive=True)
files_with_footer = [f for f in target_files if "## 관련 노트" in open(f).read()]
coverage = len(files_with_footer) / len(target_files) * 100

# MOC 완전성
moc_files = glob.glob("{target}/*-MOC.md")
for moc in moc_files:
    content = open(moc).read()
    # 카테고리 내 파일이 MOC에 등록되어 있는지 확인

# 깨진 wikilink
import re
all_links = set()
for f in target_files:
    content = open(f).read()
    links = re.findall(r'\[\[([^\]|]+)', content)
    all_links.update(links)
# all_links vs 실제 파일명 비교
```

### R5-2. 검증 기준

| 지표 | 목표 |
|------|------|
| 푸터 커버리지 | 100% (모든 대상 파일) |
| MOC 완전성 | 100% (모든 파일이 해당 MOC에 등록) |
| 깨진 wikilink | 0개 |
| 시리즈 양방향 링크 | 100% (A→B이면 B→A도 존재) |

### R5-3. 보고서 생성

```markdown
## Archive Reorganization Report

### 대상
- 폴더: {target_folder}
- 파일 수: {total_files}

### 결과
| 지표 | 결과 |
|------|------|
| 카테고리 | {N}개 |
| 시리즈 | {N}개 |
| MOC | {N}개 |
| 푸터 커버리지 | {N}/{total} ({pct}%) |
| 깨진 wikilink | {N}개 |

### 주요 변경
- 이동된 파일: {N}
- 추가된 링크: {N}
- 생성된 MOC: {N}

### DA 검증
- CATEGORY_DESIGN: {ACCEPTABLE/CONCERN}
- RULES: {ACCEPTABLE/CONCERN}
- 반복 횟수: {N}
```

---

### R5-4. GitHub 별 묻기 (한 번만)

보고서를 낸 끝난 **뒤** `skills/km-star-prompt.md` 순서대로 GitHub 별을 예/아니오로 한 번 묻는다 — 전에 답했거나(셋업 포함) 이미 눌렀으면 묻지 않고, **예**일 때만 사용자 gh 로그인으로 누른다. 결과 보고 글 속에 섞지 않는다.

## 참조 스킬

| 스킬 | 용도 |
|------|------|
| `km-rules-engine.md` | 규칙서 설계 + DA 검증 패턴 |
| `km-batch-python.md` | Python 배치 실행 + auto-sync 보호 |
| `km-export-formats.md` | 노트 출력 형식 |
| `drawio-diagram.md` | 작업 과정 시각화 |

## 검증된 사례

- **얼룩소 아카이브 재편** (2026-02-25): 587편, 8카테고리, 34시리즈, 100% 커버리지
  - 문서: `Library/Research/얼룩소-아카이브/얼룩소-아카이브-작업과정-2026-02-25.md`
  - 커밋: `b49799c`
