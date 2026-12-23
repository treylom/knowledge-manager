---
description: Knowledge Manager 업데이트 — 마켓에서 설치했으면 업데이트하는 명령을 알려 줌 · 저장소를 클론해 쓰면 새 버전을 받고 vault 경로 재적용 · 이럴 때(한) — km update / km 업데이트해줘 / km 최신으로 올려줘 · when (en) — km update / update the km plugin / upgrade km
allowed-tools: Bash
---

# /km:km-update — Knowledge Manager 업데이트

마켓에서 설치한 KM 이면 업데이트하는 명령을 알려 주고 끝냅니다. 저장소를 클론해 쓰면 최신 버전을 받고, 기존 vault 설정을 자동으로 재적용합니다.

## 실행

```bash
ROOT="${CLAUDE_PLUGIN_ROOT}"; MARKET=""
case "$ROOT" in */plugins/cache/*/km/*) MARKET="${ROOT%/km/*}"; MARKET="${MARKET##*/}" ;; esac   # 플러그인이 설치된 자리 = …/plugins/cache/<마켓>/km/<버전>
if [ -n "$MARKET" ]; then
  echo "마켓에서 설치한 KM 입니다. 여기서는 아무것도 바꾸지 않았습니다. 터미널에서 아래 두 줄을 차례로 실행하고 Claude Code 를 다시 켜세요."
  echo "claude plugin marketplace update $MARKET"
  echo "claude plugin update km@$MARKET"
elif [ -f scripts/km-update.sh ]; then
  bash scripts/km-update.sh
else
  echo "KM 을 어떻게 설치했는지 알 수 없습니다. 여기서는 아무것도 바꾸지 않았습니다. 아래에서 해당하는 것을 터미널에서 실행하고 Claude Code 를 다시 켜세요."
  for MARKET in knowledge-manager tofukyung-plugins; do
    echo "— $MARKET 마켓에서 설치했으면"
    echo "claude plugin marketplace update $MARKET"
    echo "claude plugin update km@$MARKET"
  done
  echo "— 저장소를 클론해 쓰면 그 폴더에서"
  echo "bash scripts/km-update.sh"
  echo "— 프로젝트에만 설치했으면 저장소를 새로 받은 폴더에서"
  echo "bash scripts/install-to-project.sh <프로젝트 폴더>"
fi
```

- 고치지 않고 칩니다. `claude plugin …` 줄이 찍혔으면 찍힌 글을 그대로 보여 주고 끝냅니다. 대신 실행하지 않습니다.

## 동작 순서 (저장소를 클론해 쓰는 경우)

1. skip-worktree 설정된 파일들의 잠금 해제
2. placeholder 템플릿으로 복원 (`git checkout HEAD`)
3. `git pull origin <current-branch>` 로 upstream 업데이트
4. `scripts/configure-vault-paths.sh` 재실행
5. skip-worktree 재설정

## 주의사항

- 아래 이름은 플러그인으로 깐 분이 치는 이름입니다. 프로젝트에만 깔았으면 `km:` 을 뺍니다.
- km-config.json 이외의 파일을 수동 편집했다면 stash 또는 commit 후 실행
- vault 경로를 **변경**하고 싶다면 `/km:km-update` 대신 `/km:knowledge-manager-setup` 재실행
- `/km:km-update` 실행 전 권장: `git status` 로 예상치 못한 로컬 변경 확인

## 에러 대응

| 에러 | 원인 | 해결 |
|---|---|---|
| "Uncommitted changes detected" | skip-worktree 바깥에서 수동 편집함 | `git stash` 또는 `git commit` 후 재실행 |
| "Merge conflict" | upstream이 치환 구간을 수정했음 | `git mergetool` 또는 수동 해결 후 `bash scripts/configure-vault-paths.sh` |
| "km-config.json not found" | setup 미실행 | `/km:knowledge-manager-setup` 먼저 실행 |
