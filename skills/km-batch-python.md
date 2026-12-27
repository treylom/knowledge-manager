---
name: km-batch-python
description: Use when needing python 배치 실행 + auto-sync 보호 — 규칙서 기반 Python 스크립트의 안전한 실행 프로토콜. worktree 버그 우회, --dry-run 필수, auto-sync 경합 대응.
---

# Python Batch Execution Skill

규칙서 기반 Python 스크립트를 안전하게 실행하는 프로토콜.
Agent Teams worktree 버그를 우회하고, auto-sync 와 겹쳤을 때를 다룬다.

> **KM 은 커밋도 push 도 하지 않는다**: 스크립트를 돌린 뒤에도, 정리가 모두 끝난 뒤에도 git 의 스테이지와 커밋을 건드리지 않는다. 다른 창에서 쓰는 노트와 사용자가 올려 둔 글까지 담길 수 있다. 끝나면 `commands/reform.md` 의 «바뀐 자리 보기»로 바뀐 자리를 모두 보여 주고 «커밋은 직접 하세요»라고 말한다. 정리의 번호가 없으면(① 스냅샷 없이 쓴 때) 바뀐 노트의 이름을 알린다.
>
> **토큰이 든 설정 파일은 커밋하지 않는다**: `git status --short --untracked-files=all` 에 `km-config*.json` 이나 `.mcp*.json` 이 있으면 사용자에게 알린다. 토큰이 들어 있을 수 있으니 그 두 줄을 그 파일이 있는 폴더의 `.gitignore` 에 적으라고 알린다(파일은 열지 않는다 · 이미 git 에 들어 있으면 KM README 의 «자세한 사용 안내» → «토큰 파일 관리»).

## 적용 시점

- `km-archive-reorganization.md` Phase R4에서 호출
- 독립적으로도 사용 가능 (대규모 배치 파일 수정 시)

---

## 핵심 원칙

### CRITICAL: 실행 주체

| 허용 | 금지 |
|------|------|
| Lead가 Python 스크립트 생성 + 직접 Bash 실행 | Agent Teams 팀원에게 Write/Bash 위임 |
| Lead가 mcp__obsidian__create_note 직접 호출 | Task 에이전트에게 MCP 호출 위임 |

> **Why**: Agent Teams worktree 버그 — 팀원의 파일 수정이 TeamDelete 시 유실됨.
> 검증된 사례: 얼룩소 프로젝트 (Bug-2026-02-25-1700)

### Auto-sync 보호

OneDrive 같은 동기화 프로그램이 정리한 노트를 옛 글로 덮을 수 있다. 묶음마다 Step 5 로 확인하고, 덮였으면 아래 «경합 발생 시 복구»를 따른다.

---

## 실행 프로토콜 (5단계)

### Step 1: 스크립트 생성

```
스크립트 저장 위치: /tmp/{script_name}.py
```

> `/tmp/`에 생성하여 vault 오염 방지.

### 스크립트 필수 구조

```python
#!/usr/bin/env python3
"""
{스크립트 설명}
Usage: python3 -I -B {script_name}.py [--dry-run] --vault {vault} [--reform {때}] {target_folder}
"""
import argparse, glob, os, re, sys
sys.path.insert(0, "<KM_DIR>")   # 이 글이 있는 skills 폴더 곁의 scripts 폴더(절대 경로)
import km_swap                   # 노트는 이것으로만 고친다 — open(…, "w") 로 쓰면 열려 있는 편집기가 저장한 글이 사라질 수 있다

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", help="대상 폴더 경로")
    parser.add_argument("--vault", required=True, help="볼트 폴더 — 고치기 전 파일을 그 안의 .km-kept 에 남긴다")
    parser.add_argument("--reform", default="", help="/km:reform 의 번호(km-reform-pre- 뒤의 글자) — 이것이 있어야 되돌리기의 기록에 남는다")
    parser.add_argument("--dry-run", action="store_true", help="변경 없이 예상 결과만 출력")
    args = parser.parse_args()

    changed = 0
    skipped = 0
    errors = []

    for filepath in glob.glob(os.path.join(args.target, "**/*.md"), recursive=True):
        try:
            raw = km_swap.read(filepath)
            content = raw.decode("utf-8").replace("\r\n", "\n")
            new_content = process(content, filepath)  # 규칙 적용

            if new_content == content:
                skipped += 1
            elif args.dry_run:
                changed += 1
                print(f"  [DRY-RUN] Would modify: {filepath}")
            else:
                why = km_swap.edit(filepath, raw, new_content.encode("utf-8"), args.vault, args.reform)
                if why:
                    raise OSError(why)
                changed += 1
        except Exception as e:
            errors.append((filepath, str(e)))
            print(f"  [ERROR] {filepath}: {e}")

    print(f"\nResults: {changed} modified, {skipped} unchanged, {len(errors)} errors")
    if errors:
        print("Errors:")
        for f, e in errors:
            print(f"  - {f}: {e}")

def process(content, filepath):
    """규칙서 기반 변환 로직"""
    # ... 규칙 적용 코드 ...
    return content

if __name__ == "__main__":
    main()
```

### Step 2: Dry-run 실행

```bash
python3 -I -B /tmp/{script_name}.py --dry-run --vault {vault} {target_folder}
```

- 변경 예정 파일 수 확인
- «같은 이름이 있어 안 옮김»이 나오면 그 이름을 사용자에게 보여 준다
- 스냅샷이 «이번 정리에서 뺍니다»라고 한 노트가 나오면 대상에서 빼고 다시 돌린다(정리 앞의 글이 git 에 없다)
- 에러 예상치 확인
- 예상과 다르면 스크립트 수정

### Step 3: 사용자 승인

```
Dry-run 결과:
- 변경 예정: {N}개 파일
- 예상 에러: {N}개

실행하시겠습니까? (예/아니오)
```

> 사용자 승인 없이 실행 금지.

### Step 4: 실행

```bash
# 실행 — /km:reform 의 번호가 있으면 --reform 으로 넘긴다(되돌리기의 기록)
python3 -I -B /tmp/{script_name}.py --vault {vault} --reform {때} {target_folder}
```

### Step 5: Spot-check 검증

```
1. Glob으로 변경된 파일 목록 확인
2. 5개 랜덤 파일 Read로 내용 확인
3. 예상 구조와 일치하는지 검증
```

---

## 표준 스크립트 템플릿

### apply_footers.py (푸터 삽입)

```python
# 핵심 데이터 구조 (규칙서에서 변환)
SERIES_REGISTRY = {
    "시리즈명": {
        "category": "카테고리-MOC",
        "members": ["파일1.md", "파일2.md"],  # 순서대로
        "status": "complete"  # complete | ongoing
    }
}

CROSS_LINKS = {
    "교차주제": {
        "catA": "카테고리A-MOC",
        "catB": "카테고리B-MOC",
        "pairs": [("파일A.md", "파일B.md")]
    }
}

CLUSTERS = {
    "클러스터명": ["파일1.md", "파일2.md", "파일3.md"]
}

def generate_footer(filepath, content):
    """규칙서 기반 푸터 생성"""
    sections = []
    filename = os.path.basename(filepath)

    # 같은 시리즈
    series_section = get_series_section(filename)
    if series_section:
        sections.append(series_section)

    # 유사 주제 (최대 5개, 교차 카테고리 최대 3개)
    similar = get_similar_topics(filename, max_total=5, max_cross=3)
    if similar:
        sections.append(similar)

    # 답글/원글
    replies = get_reply_chain(filename)
    if replies:
        sections.append(replies)

    if not sections:
        return ""

    footer = "\n---\n\n## 관련 노트\n\n"
    footer += "\n\n".join(sections)
    footer += f"\n\n---\n← [[{get_category_moc(filename)}|카테고리]] · [[메인-MOC|전체 목록]]"
    return footer
```

### update_mocs.py (MOC 업데이트)

새 MOC 는 `km_swap.make(path, data, vault, reform)`(이미 있으면 False — 만들지 않는다), 있는 MOC 는 Step 1 처럼 `km_swap.edit` 로 쓴다. `reform` = `/km:reform` 의 번호.

```python
def generate_main_moc(categories, series, stats):
    """메인 MOC 생성"""
    content = f"""---
title: "{project_name} MOC"
type: MOC
---

# {project_name} MOC

## 카테고리

| 카테고리 | 편수 | 설명 |
|---------|------|------|
"""
    for cat in categories:
        content += f"| [[{cat['moc']}|{cat['name']}]] | {cat['count']} | {cat['desc']} |\n"

    content += "\n## 시리즈 인덱스\n\n| 시리즈 | 편수 | 카테고리 |\n|--------|------|--------|\n"
    for s in series:
        content += f"| {s['name']} | {s['count']} | [[{s['category']}]] |\n"

    content += f"\n## 통계\n\n- **전체 글**: {stats['total']}편\n"
    return content

def generate_category_moc(category, members, series):
    """카테고리별 MOC 생성"""
    # ... 카테고리 소속 글 + 시리즈 + 교차 링크 ...
```

### restructure.py (폴더 재구조화)

```python
import os
import sys
import unicodedata

sys.path.insert(0, "<KM_DIR>")   # 이 글이 있는 skills 폴더 곁의 scripts 폴더(절대 경로)
import km_swap

def same(path):
    """미리 보기에 쓴다. 맥과 윈도우는 대소문자나 한글 자모 꼴만 다른 이름도 같은 파일로 본다 · 같은 폴더를 다르게 적은 것(전체 경로 · 링크)도 하나로"""
    folder, name = os.path.split(path)
    return unicodedata.normalize("NFC", os.path.join(os.path.realpath(folder), name)).casefold()

def fid(path):
    """이름과 파일 번호 — 둘 다 같아야 같은 파일이다(리눅스에서는 Notes/a.md 와 notes/a.md 가 서로 다른 노트다) · 없으면 None"""
    try:
        s = os.lstat(path)
        return (same(path), s.st_dev, s.st_ino)
    except OSError:
        return None

def restructure(file_assignments, vault, reform="", dry_run=False):
    """파일을 새 카테고리 폴더로 이동 — 옮길 자리에 같은 이름의 노트가 있으면 옮기지 않고 알린다(덮어쓰면 한쪽이 사라진다). reform = /km:reform 의 번호(되돌리기의 기록)"""
    taken, left = set(), set()   # 이번에 채운 자리 · 이번에 비울 파일(미리 보기에서만 쓴다 — 실제로 옮길 때는 디스크를 그대로 믿는다)
    for filepath, new_folder in file_assignments.items():
        new_path = os.path.join(new_folder, os.path.basename(filepath))
        here, there, at_dest = fid(filepath), same(new_path), fid(new_path)
        if there in taken or (at_dest is not None and at_dest != here and not (dry_run and at_dest in left)):
            print(f"  [같은 이름이 있어 안 옮김] {filepath} → {new_path}")
            continue
        taken.add(there)
        left.add(here)
        if dry_run:
            print(f"  [DRY-RUN] {filepath} → {new_path}")
        else:
            code, said = km_swap.move(vault, filepath, new_path, reform)   # 그 자리가 비었을 때만 옮긴다(본 뒤에 생긴 것도 안 덮는다)
            if code:
                print(f"  [안 옮김] {filepath} → {new_path}: {said}")
```

---

## Auto-sync 경합 대응

### 경합 발생 시 복구

auto-sync 가 옛 글로 덮은 노트는 `git checkout` 으로 되돌리지 않는다 — 그 사이에 사용자가 저장한 글이 함께 있을 수 있다. 스크립트를 한 번 더 돌리면 지금 글에 규칙을 다시 적용한다.

```bash
python3 -I -B /tmp/{script_name}.py --vault {vault} --reform {때} {target_folder}
```

### 감지 방법

```bash
# git status에서 예상치 않은 변경 확인
git status --short | head -20

# 최근 커밋과 working tree 차이 확인
git diff --stat
```

---

## 에러 처리

### 개별 파일 에러

- 해당 파일 스킵, 나머지 계속 처리
- 에러 로그에 기록
- «그 사이에 저장된 노트라 고치지 않음» = 사용자가 고치고 있던 노트다. 그대로 두고 이름을 알린다
- «안전하게 바꿀 수 없어 그대로 둠» = 외장 디스크(exFAT) · 윈도우 · WSL 에서 쓰는 윈도우 폴더(`/mnt/c`). 노트는 하나도 안 바뀌니, `--dry-run` 결과를 보여 주고 직접 고치게 한다. 다른 방법으로 덮어쓰지 않는다
- 배치 완료 후 에러 파일 목록 표시

### 전체 배치 에러

- 즉시 중단
- 되돌릴지 사용자에게 묻고, 되돌리겠다고 하면 `commands/reform.md` 의 «⑥ 롤백»을 따른다(이 정리가 바꾼 노트만 되돌린다 · `git checkout` ❌)
- 원인 분석 후 스크립트 수정

### 인코딩 에러

```python
# UTF-8 with BOM 대응
content = raw.decode("utf-8-sig").replace("\r\n", "\n")
```

---

## 참조

| 스킬 | 관계 |
|------|------|
| `km-archive-reorganization.md` | Phase R4에서 이 스킬 호출 |
| `km-rules-engine.md` | Step 6에서 스크립트 생성 지시 |

## 검증된 사례

- **얼룩소 아카이브**: apply_footers.py (587파일), update_mocs.py (9개 MOC)
  - auto-sync 경합 1회 발생
  - 결과: 587/587 100% 커버리지
