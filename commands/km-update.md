---
description: Knowledge Manager 업데이트 — 마켓에서 설치했으면 업데이트하는 명령을 알려 줌 · 저장소를 클론해 쓰면 새 버전을 받고 vault 경로 재적용 · 이럴 때(한) — km update / km 업데이트해줘 / km 최신으로 올려줘 · when (en) — km update / update the km plugin / upgrade km
allowed-tools: Bash, Read, AskUserQuestion
---

# /km:km-update — Knowledge Manager 업데이트

마켓에서 설치한 KM 이면 업데이트하는 명령을 알려 주고, 자동 업데이트를 켤지 한 번 묻습니다. 저장소를 클론해 쓰면 최신 버전을 받고, 기존 vault 설정을 자동으로 재적용합니다.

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
  for MARKET in tofukyung-plugins knowledge-manager; do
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

- 고치지 않고 칩니다. `claude plugin …` 줄이 찍혔으면 찍힌 글을 그대로 보여 주고 아래 «자동 업데이트 묻기»로 갑니다. 대신 실행하지 않습니다.
- 저장소를 클론해 써서 `bash scripts/km-update.sh` 가 돌았는데 실패했으면 아래 «에러 대응»대로 말하고, 묻는 절은 건너뜁니다.

## 자동 업데이트 묻기

사람이 없는 실행(예약 작업·데몬·`claude -p`)에서는 이 절을 통째로 건너뜁니다. 답이 없으면 아무것도 고치지 않고 그대로 마칩니다.

```bash
KM_AU="${CLAUDE_PLUGIN_ROOT}/scripts/km_autoupdate.py"
if [ -f "$KM_AU" ]; then python3 -I -B "$KM_AU" check; else echo "AUTOUPDATE=not-plugin"; fi
```

1. 첫 줄이 `AUTOUPDATE=ask` 일 때만 묻습니다. 물음 = `QUESTION=` 뒤의 글 그대로 · 고를 것 = `YES=`(설명 `YES_WHY=`) · `NO=`(설명 `NO_WHY=`). 다른 값이면 묻지 않고, 그 값을 말하지도 않습니다(이미 켰거나, 전에 답했거나, 관리자가 정했거나, 플러그인으로 설치하지 않은 것).
2. 별을 물을지는 `${CLAUDE_PLUGIN_ROOT}/skills/km-star-prompt.md` 를 읽고 그 순서의 `check` 로 정합니다(전에 답했으면 묻지 않음 · 그 파일이 없으면 건너뜀).
3. 둘 다 물을 것이면 `AskUserQuestion` **한 번**에 물음 두 개로 묻습니다. 자동 업데이트가 먼저입니다. 하나만이면 그 하나만 묻습니다.
4. «예»를 골랐을 때만 `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/km_autoupdate.py" yes`, «아니오»를 골랐으면 같은 줄의 끝을 `no` 로 칩니다. 고르지 않고 넘어갔으면 아무것도 치지 않습니다. 나온 줄은 그대로 보여 줍니다. 별의 답은 그 스킬대로 합니다.
5. «예»를 골랐으면 «자동 업데이트는 다음에 Claude Code 를 켤 때부터 됩니다. 위의 두 줄을 아직 실행하지 않았으면 이번 한 번은 직접 실행하세요.»까지만 말합니다. 지금 버전이 최신인지는 여기서 보지 않으므로 «아직 업데이트되지 않았다»나 «최신이다»라고 말하지 않습니다.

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
