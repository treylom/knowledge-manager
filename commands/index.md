---
description: 로컬 본문 색인(SQLite) 보기·다시 짓기·뺄 폴더 — status · rebuild · exclude (모델 호출 없음 · Obsidian 안 띄움)
allowed-tools: Bash
argument-hint: "status | rebuild | exclude [list | add 폴더… | remove 폴더… | clear]"
---

# /km:index — 로컬 본문 색인 관리

`/km:search` 는 서버(GraphRAG)가 없어도 이 컴퓨터의 **로컬 본문 색인(SQLite)** 으로 노트 본문을 찾습니다.
이 명령은 그 색인을 보고·다시 짓고·뺄 폴더를 정하는 얇은 보조 명령입니다. 쓰지 않아도 저장·검색은 그대로 됩니다.

| 치는 법 | 하는 일 |
|---|---|
| `/km:index status` | 색인이 있는지 · 노트 수 · 마지막으로 지은 시각 · 뺀 폴더 |
| `/km:index rebuild` | 볼트 전체로 색인을 새로 지음(지난번에 뺀 폴더는 그대로 뺌) |
| `/km:index exclude` | 지금 뺀 폴더 보기 |
| `/km:index exclude add 폴더…` | 그 폴더(볼트 기준)를 색인에서 빼고 곧바로 다시 지음 |
| `/km:index exclude remove 폴더…` | 뺀 목록에서 지우고 곧바로 다시 지음 |
| `/km:index exclude clear` | 뺀 폴더를 모두 되돌리고 곧바로 다시 지음 |

색인 파일은 볼트 안이 아니라 사용자 캐시 폴더에 둡니다(볼트·git 에 안 섞임). 볼트 경로는 `/km:setup` 이 만든 `km-config.json` 의 `storage.obsidian.vaultPath` 를 씁니다.

## 실행

사용자가 친 인자: `$ARGUMENTS`

1. 인자를 아래 꼴 가운데 **하나로만** 옮긴다. 비었으면 `status`. 이 밖의 낱말이면 실행하지 말고 위 표를 보여 준다.
   - `status` · `rebuild` · `exclude` · `exclude list` · `exclude clear`
   - `exclude add '폴더'…` · `exclude remove '폴더'…` — 폴더 이름은 하나씩 **작은따옴표로 감싼다**. 이름에 작은따옴표가 들었으면 실행하지 말고 «폴더 이름에 작은따옴표가 있어 뺄 수 없습니다» 한 줄로 답한다.
2. 아래 블록을 한 번 친다 — `<위 꼴>` 자리만 바꾸고 나머지 줄은 고치지 않는다.

```bash
KM_INDEX="${CLAUDE_PLUGIN_ROOT}/scripts/km_index.py"
[ -f "$KM_INDEX" ] || KM_INDEX=".claude/scripts/km_index.py"
[ -f "$KM_INDEX" ] || KM_INDEX="$(ls -d "$HOME"/.claude/plugins/cache/*/km/*/scripts/km_index.py 2>/dev/null | sort -V | tail -1)"
if [ -f "$KM_INDEX" ]; then python3 -I -B "$KM_INDEX" <위 꼴> --config ./km-config.json; else echo "KM_INDEX=대본 없음 — km 플러그인을 다시 설치하세요"; fi
```

3. 대본이 찍은 한국어 줄을 그대로 보여 준다. 덧붙일 말은 한 줄까지:
   - `볼트 경로를 모릅니다` → `/km:setup` 을 먼저 하거나, 볼트 폴더를 알려 주면 `--vault '<폴더>'` 를 붙여 한 번 더 친다.
   - `색인 만들기 실패: … FTS5 …` → 이 컴퓨터의 파이썬 SQLite 가 본문 색인을 지원하지 않는 것이다. 검색은 색인 없이 디스크 글자 검색으로 계속 된다.
   - 다른 `색인 만들기 실패` → 그 이유 줄을 그대로 전한다(볼트 밖 폴더·`..` 는 뺄 수 없음 등).

## 지키는 것

- 이 명령은 Obsidian 앱·Obsidian CLI·검색 서버·모델을 부르지 않는다. 볼트 노트는 읽기만 하고 고치지 않는다.
- 색인 파일 자리를 바꾸려면 환경값 `KM_BODY_FTS_DB` 또는 `KM_BODY_FTS_CACHE_DIR`(검색도 같은 값을 본다).
