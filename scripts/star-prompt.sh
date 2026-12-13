#!/usr/bin/env bash
# star-prompt.sh — 설치·설정 끝의 «GitHub 별» 한 번 묻기 도우미 (OpenCodex src/cli/star-prompt.ts 와 같은 방식)
#
# 규칙
#   - 묻기 전에는 아무것도 누르지 않는다. `yes` 는 사용자가 예/아니오 질문에 «예»를 고른 뒤에만 부른다.
#   - 별은 사용자 자신의 gh 로그인으로만 누른다(gh api -X PUT /user/starred/OWNER/REPO). 토큰을 받거나 저장하지 않는다.
#   - gh 가 없거나 로그인이 안 됐으면 묻지 않고 링크만 보여 준다.
#   - 한 번 답한 사람(예·아니오)에게 다시 묻지 않는다 — 답을 로컬 표시 파일에 남긴다. 답이 없으면(무응답) 아무것도 남기지 않는다.
#   - macOS · Linux · Windows(WSL · Git Bash) 의 bash 3.2 이상에서 돈다.
#
# 쓰는 법
#   star-prompt.sh check OWNER/REPO [OWNER/REPO ...]  → 한 낱말: ask | answered | starred | no-gh | no-login
#   star-prompt.sh yes   OWNER/REPO [...]   «예»를 고른 뒤 — 별을 누르고 답을 남김
#   star-prompt.sh no    OWNER/REPO [...]   «아니오»를 고른 뒤 — 답만 남기고 링크 한 줄
#   star-prompt.sh link  OWNER/REPO [...]   링크 줄만 (gh 없음 · 무응답)
# 환경
#   STAR_PROMPT_DRY_RUN=1   yes 가 별을 누르지 않고 누를 명령만 보여 줌(시험용)
#   STAR_PROMPT_STATE_DIR   표시 파일 자리(기본 ${XDG_STATE_HOME:-$HOME/.local/state}/tofukyung-star)
#   STAR_PROMPT_GH          gh 대신 쓸 명령(시험용)
set -u

cmd="${1:-}"; shift 2>/dev/null || true
# zsh(맥 Claude Code 의 Bash)는 따옴표 없는 변수를 낱말로 나누지 않아 저장소 여럿이 한 덩어리로 온다 — 여기서 빈칸으로 다시 나눈다
set -f; set -- $*; set +f
[ "$#" -ge 1 ] || { echo "usage: star-prompt.sh check|yes|no|link OWNER/REPO [...]" >&2; exit 2; }
for r in "$@"; do
  case "$r" in */*) ;; *) echo "OWNER/REPO 꼴이 아님: $r" >&2; exit 2;; esac
done

GH="${STAR_PROMPT_GH:-gh}"
STATE_DIR="${STAR_PROMPT_STATE_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}/tofukyung-star}"
MARK="$STATE_DIR/$(printf '%s' "$1" | tr '/' '_').answered"

links() { for r in "$@"; do echo "  - https://github.com/$r"; done; }
gh_ok() {
  command -v "$GH" >/dev/null 2>&1 || return 1
  "$GH" --version >/dev/null 2>&1 || return 1
  return 0
}
gh_login() { "$GH" auth status >/dev/null 2>&1; }
is_starred() { "$GH" api "/user/starred/$1" >/dev/null 2>&1; }
remember() { mkdir -p "$STATE_DIR" 2>/dev/null && printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" > "$MARK" 2>/dev/null; return 0; }

case "$cmd" in
  check)
    [ -f "$MARK" ] && { echo answered; exit 0; }
    gh_ok || { echo no-gh; exit 0; }
    gh_login || { echo no-login; exit 0; }
    for r in "$@"; do is_starred "$r" || { echo ask; exit 0; }; done
    echo starred ;;
  yes)
    remember yes
    if ! gh_ok || ! gh_login; then
      echo "gh 로그인이 없어 자동으로 누르지 못했습니다. 아래 링크에서 직접 눌러 주시면 감사하겠습니다:"; links "$@"; exit 0
    fi
    for r in "$@"; do
      if [ "${STAR_PROMPT_DRY_RUN:-0}" = 1 ]; then
        echo "  (마른 실행) $GH api -X PUT /user/starred/$r"
      elif "$GH" api -X PUT "/user/starred/$r" >/dev/null 2>&1; then
        echo "  별을 눌렀습니다: https://github.com/$r"
      else
        echo "  자동으로 누르지 못했습니다. 아래 링크에서 직접 눌러 주세요: https://github.com/$r"
      fi
    done
    echo "감사합니다! ⭐" ;;
  no)
    remember no
    echo "알겠습니다. 나중에 마음이 바뀌시면 아래에서 누르실 수 있습니다:"; links "$@" ;;
  link)
    echo "유용하셨다면 GitHub에서 별을 눌러 주세요:"; links "$@" ;;
  *) echo "usage: star-prompt.sh check|yes|no|link OWNER/REPO [...]" >&2; exit 2 ;;
esac
exit 0
