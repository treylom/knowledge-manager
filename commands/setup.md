---
description: Knowledge Manager 셋업 위저드 (짧은 이름) — /km:knowledge-manager-setup과 동일 · 이럴 때(한) — km setup / km 설치/셋업/처음 설정 / km 볼트 경로 바꿔 · when (en) — km setup / set up km / configure km / change vault path
allowedTools: Read, Write, Bash, Glob, Grep, AskUserQuestion, Agent, Task
---

# /km:setup — 셋업 위저드

`/km:knowledge-manager-setup`의 짧은 별칭입니다.

`${CLAUDE_PLUGIN_ROOT}/commands/knowledge-manager-setup.md` 파일을 읽고, 거기 정의된 셋업 위저드 절차를 그대로 수행하세요. 인자: $ARGUMENTS

이 플러그인 폴더 = `${CLAUDE_PLUGIN_ROOT}` — 읽어 들인 파일 안의 `${CLAUDE_PLUGIN_ROOT}` 글자는 Claude Code 가 바꿔 넣지 않으므로(바꿔 넣는 것은 이 명령 글뿐), 그 파일의 Bash 블록을 칠 때 그 글자를 이 폴더 경로로 바꿔 넣고 친다.
