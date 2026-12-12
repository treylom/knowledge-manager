---
name: km-star-prompt
description: Use when a km setup or a big km job (Mode R 대량 재편 · /km:reform apply · GraphRAG build · /knowledge-manager-at 대량 처리) has just finished — asks the user once, as a Yes/No choice, whether to star the km GitHub repo, and stars it through the user's own gh login only on Yes.
---

# GitHub 별 묻기 (예/아니오 · 한 사람에게 한 번)

OpenCodex 설치 끝 별 질문과 같은 방식이다. 별은 사용자 자신의 GitHub 계정에 남는 일이라, 사용자가 고르는 창에서 **예**를 고른 때만 누른다.

## 부르는 자리
- `/km:setup` 끝(Phase 5.9 · 완료 화면 전)
- Mode R 대량 재편 끝(`km-archive-reorganization.md` R5-4 · 보고서 뒤)
- `/km:reform apply` 끝(⑤ 리포트 뒤)
- GraphRAG `build` 가 끝 코드 0 으로 끝난 뒤(`km-graphrag-ops.md`)
- `/knowledge-manager-at` 처리 결과 보고 뒤

어느 자리든 이미 한 번 답했으면(`answered`) 다시 묻지 않는다 — 셋업에서 답했으면 대량 처리 끝에서도 안 묻는다.

## 순서

```bash
KM_STAR="${CLAUDE_PLUGIN_ROOT}/scripts/star-prompt.sh"
[ -f "$KM_STAR" ] || KM_STAR="$(find "$HOME/.claude/plugins" "$HOME/.codex/plugins" -name star-prompt.sh -path '*km*' 2>/dev/null | sort | tail -1)"
KM_STAR_REPOS="treylom/knowledge-manager"
case "${CLAUDE_PLUGIN_ROOT:-$KM_STAR}" in */tofukyung-plugins/*) KM_STAR_REPOS="$KM_STAR_REPOS treylom/tofukyung-plugins";; esac
echo "repos=$KM_STAR_REPOS"
if [ -f "$KM_STAR" ]; then bash "$KM_STAR" check $KM_STAR_REPOS; else echo no-gh; fi
```

1. 출력 `ask` 일 때만 `AskUserQuestion` 으로 한 번 묻는다 — «Knowledge Manager가 유용하셨다면 GitHub 별(Star)을 눌러 주시겠어요? (<repos 저장소 이름들> · 내 gh 로그인으로 누릅니다)» · **예, 별을 누를게요** / **아니오**. 결과 보고 글 속이나 긴 글 끝에 섞지 않고 고르는 창으로만 묻는다. 고르는 창이 없는 곳(Codex 등)에서는 그 응답 맨 위에 한 줄 «⭐ 한 번만 여쭤봅니다. Knowledge Manager가 유용하셨다면 GitHub 별(Star)을 누를까요? (예 / 아니오)» 로 묻고 사용자의 답을 기다린다.
2. **예** → `bash "$KM_STAR" yes $KM_STAR_REPOS` · **아니오** → `bash "$KM_STAR" no $KM_STAR_REPOS`. 나온 줄을 그대로 보여 준다. 답은 이 컴퓨터에 남는다(`~/.local/state/tofukyung-star/`).
3. `answered` · `starred`(이미 누름) · 고르지 않고 넘어감 → 묻지도 누르지도 않고 아무 줄도 더하지 않는다. `no-gh` · `no-login` 은 셋업 끝에서만 `bash "$KM_STAR" link $KM_STAR_REPOS` 한 줄을 보여 주고, 대량 처리 끝에서는 아무것도 하지 않는다.
4. 사용자가 **예**를 고르기 전에는 `yes` 를 부르지 않는다. 사용자 대신 답하거나 맡긴 일에서 동의를 짐작하지 않는다. 사람이 없는 실행(예약 작업·데몬·`--auto`)에서는 이 순서를 통째로 건너뛴다.
