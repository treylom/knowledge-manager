#!/usr/bin/env bash
# star-prompt.test.sh — star-prompt.sh 네 경우(예 · 아니오 · gh 없음 · 이미 답함) + 로그인 없음 · 이미 별 있음.
# 가짜 gh 로 돌린다(진짜 별을 누르지 않음). 쓰는 법: bash star-prompt.test.sh [path/to/star-prompt.sh]
set -u
S="${1:-$(cd "$(dirname "$0")/.." && pwd)/star-prompt.sh}"
T="$(mktemp -d "${TMPDIR:-/tmp}/star test.XXXXXX")"; trap 'rm -rf "$T"' EXIT
pass=0; fail=0
ok() { echo "ok   $1"; pass=$((pass+1)); }
no() { echo "FAIL $1"; fail=$((fail+1)); }

cat > "$T/gh" <<'EOF'
#!/usr/bin/env bash
echo "$*" >> "$FAKE_GH_LOG"
case "$1" in
  --version) exit 0 ;;
  auth) [ "${FAKE_GH_LOGIN:-1}" = 1 ] ;;
  api) if [ "$2" = "-X" ]; then exit 0; else [ "${FAKE_GH_STARRED:-0}" = 1 ]; fi ;;
esac
EOF
chmod +x "$T/gh"
export FAKE_GH_LOG="$T/log" STAR_PROMPT_GH="$T/gh"
R=owner/repo
fresh() { rm -rf "$T/state" "$T/log"; : > "$T/log"; export STAR_PROMPT_STATE_DIR="$T/state"; }

# ① 예
fresh
c="$(bash "$S" check "$R")"; out="$(bash "$S" yes "$R")"
if [ "$c" = ask ] && grep -q '^api -X PUT /user/starred/owner/repo$' "$T/log" && grep -q ' yes$' "$T/state/owner_repo.answered" && [ "$(bash "$S" check "$R")" = answered ]
then ok "① 예: check=ask → PUT 한 번 → 표시 yes → 다시 check=answered"; else no "① 예 ($c) $out"; fi

# ① 예 (마른 실행) — PUT 이 일어나지 않아야 함
fresh
out="$(STAR_PROMPT_DRY_RUN=1 bash "$S" yes "$R")"
if ! grep -q -- '-X PUT' "$T/log" && printf '%s' "$out" | grep -q '마른 실행'; then ok "①' 예 마른 실행: PUT 없음 · 명령만 보임"; else no "①' 마른 실행 $out"; fi

# ② 아니오
fresh
out="$(bash "$S" no "$R")"
if ! grep -q -- '-X PUT' "$T/log" && grep -q ' no$' "$T/state/owner_repo.answered" && printf '%s' "$out" | grep -q 'https://github.com/owner/repo' && [ "$(bash "$S" check "$R")" = answered ]
then ok "② 아니오: PUT 없음 · 표시 no · 링크 한 줄 · 다시 안 물음"; else no "② 아니오 $out"; fi

# ③ gh 없음
fresh
c="$(STAR_PROMPT_GH="$T/no-such-gh" bash "$S" check "$R")"; out="$(STAR_PROMPT_GH="$T/no-such-gh" bash "$S" yes "$R")"
if [ "$c" = no-gh ] && printf '%s' "$out" | grep -q 'https://github.com/owner/repo'
then ok "③ gh 없음: check=no-gh(안 물음) · yes 가 와도 링크만"; else no "③ gh 없음 ($c) $out"; fi

# ③' gh 로그인 없음
fresh
c="$(FAKE_GH_LOGIN=0 bash "$S" check "$R")"
if [ "$c" = no-login ] && ! grep -q -- '-X PUT' "$T/log"; then ok "③' 로그인 없음: check=no-login · PUT 없음"; else no "③' 로그인 없음 ($c)"; fi

# ④ 이미 답함 — 표시 파일이 있으면 gh 를 부르지도 않음
fresh; mkdir -p "$T/state"; echo "2026-12-12T00:00:00Z no" > "$T/state/owner_repo.answered"
c="$(bash "$S" check "$R")"
if [ "$c" = answered ] && [ ! -s "$T/log" ]; then ok "④ 이미 답함: check=answered · gh 호출 0"; else no "④ 이미 답함 ($c)"; fi

# ⑤ 이미 별 있음 — 묻지 않음
fresh
c="$(FAKE_GH_STARRED=1 bash "$S" check "$R" other/repo)"
if [ "$c" = starred ]; then ok "⑤ 이미 별: check=starred(안 물음)"; else no "⑤ 이미 별 ($c)"; fi

echo "결과: $pass 통과 · $fail 실패"
[ "$fail" = 0 ]
