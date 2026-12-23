---
description: vault 검색 — WIDE 고정(넓은 검색 · 노트를 여럿 따로 읽어 모으는 답) · 근거 노트 읽기 상한 20 · /km:search --wide 와 같은 절차 · 이럴 때(한) — km w / 볼트에서 X 전부 / 관련 노트 다 보여줘 / 빠짐없이 목록 / 타임라인 · when (en) — km w / list all my notes on X / every note about X / timeline of X
allowedTools: Bash, Read, Glob, Grep, mcp__obsidian__*
---

# /km:search-w — 넓은 검색(WIDE 고정)

`/km:search` 를 모드만 WIDE 로 고정해 부르는 짧은 이름입니다. 검색 절차는 `/km:search` 와 같습니다.

`${CLAUDE_PLUGIN_ROOT}/commands/search.md` 파일을 읽고, 거기 정의된 검색 절차를 처음부터 끝까지 그대로 수행하세요. 다만 아래 셋은 이 글이 정한 값으로 고정합니다.

1. **질문** = 아래 «받은 인자»에서 모드 깃발(`--quick` `-q` `--deep` `-d` `--wide` `-w` `--notes` 와 그 뒤 숫자)을 떼어 낸 나머지입니다. `--no-moc` 은 그대로 둡니다. 읽어 들인 `search.md` 안의 인자 자리(대문자 ARGUMENTS 앞에 달러 기호가 붙은 글자 · 읽어 들인 파일에서는 바뀌지 않고 남아 있음)는 이 질문으로 읽습니다.
2. **모드 = WIDE.** `search.md` Phase 0 의 깃발 파싱과 AUTO 라우팅은 건너뛰고 `KM_MODE=WIDE` 로 둡니다(`KM_NOTES` 는 빈 값). 인자에 다른 모드 깃발이 있어도, 질문 모양이 달라 보여도 바꾸지 않습니다. 중간에 QUICK·DEEP 로 바꾸지 않습니다(`search.md` 의 «DEEP 에서 승격» 줄은 이 명령에서는 쓰지 않습니다).
3. **근거 노트 읽기 상한 = 20.** Phase 0 의 모드 블록이 `READ_BUDGET=WIDE(cap 20)` 을 찍습니다. 링크 추적·규칙 원본 Read 까지 합쳐 근거 노트는 20개를 넘게 읽지 않습니다(참조 파일 Read 는 셈 밖 · `search.md` 와 같음). `echo "READ_BUDGET=WIDE(cap 20) reads=<읽은 근거 노트 수>"` 1줄은 근거 노트 읽기를 모두 마친 뒤 마지막에 한 번만 찍습니다 — 읽기 전에는 찍지 않습니다(숫자를 지어내지 않습니다).

받은 인자: $ARGUMENTS

질문이 비어 있으면 «사용법: `/km:search-w <질문>` · 예시: `/km:search-w 이 볼트의 회의 기록 전부 목록`» 한 줄만 보여 주고 끝냅니다.

이 플러그인 폴더 = `${CLAUDE_PLUGIN_ROOT}` — 읽어 들인 `search.md` 의 Bash 블록에 남아 있는 플러그인 폴더 변수(CLAUDE_PLUGIN_ROOT 를 달러 기호와 중괄호로 감싼 글자)는 Claude Code 가 바꿔 넣지 않으므로(바꿔 넣는 것은 이 명령 글뿐), 그 블록을 칠 때 그 글자를 이 폴더 경로로 바꿔 넣고 친다.
