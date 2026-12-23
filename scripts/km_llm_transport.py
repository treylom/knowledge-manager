#!/usr/bin/env python3
"""km_llm_transport.py - 모델 한 번 부르기의 두 길 (KM 2.0 · 전송부만).

  subscription-cli  이 컴퓨터에 이미 로그인된 Claude Code 를 `claude -p` 로 한 번 부른다.
                    API 열쇠를 쓰지 않는다 — 자식 프로세스 환경에서 열쇠·주소 값을 뺀다.
  api-sdk           Anthropic SDK 로 한 번 부른다. 열쇠는 SDK 가 환경에서 직접 읽는다.
                    이 대본은 열쇠를 읽지도, 적지도, 설정 파일에 남기지도 않는다.

이 파일이 하는 일은 «한 번 부르고 결과를 같은 꼴로 돌려주기»뿐이다.
묶음 실행·기록·이어하기는 여기 없다(부르는 쪽이 한다).

지키는 것
  1. `--bare` 는 어떤 길로도 붙지 않는다. 덧붙일 인자에 들어 있으면 부르기 전에 거절한다
     (`--bare` 는 구독 로그인 대신 API 열쇠만 보게 만들어, 구독 길이 몰래 유료로 바뀔 수 있다).
  2. 구독 길의 자식 환경에는 ANTHROPIC_API_KEY · ANTHROPIC_AUTH_TOKEN · ANTHROPIC_BASE_URL 이 없다.
  3. 구독 길은 SDK 를 불러오지 않는다(SDK import 0).
  4. 한 번 부르기 = 요청 한 번. 프로그램이 스스로 다시 보내는 길은 환경 값으로 끈다.
     그래도 다시 보낸 흔적(턴 수 > 1)이 보이면 답을 쓰지 않고 state='resent' 로 돌려준다.

돌려주는 값(dict)
  state   'ok' | 'empty' | 'refused' | 'truncated' | 'resent' | 'error' | 'timeout' | 'unavailable'
          ('unavailable' = 부르지 못해 요청이 나가지 않음 · 그 밖의 실패는 예외를 던지지 않고 state 로 돌려준다)
  text    답 글('ok' · 'truncated' 일 때만)
  usage   {'input_tokens': int|None, 'output_tokens': int|None}
  mode    부른 길
  detail  사람이 읽을 짧은 낱말(오류 종류 등 · 답 글이나 열쇠 값은 넣지 않는다)

실행(직접 부르기 · 프롬프트는 표준 입력):
  python3 -I -B scripts/km_llm_transport.py --mode subscription-cli --model claude-haiku-5-5 < prompt.txt
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import uuid

MODES = ("subscription-cli", "api-sdk")
DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_TIMEOUT = 600

# 구독 길의 자식 환경에서 빼는 이름. 열쇠·주소가 남으면 구독 대신 그쪽으로 요금이 나갈 수 있다.
DROP_KEYS = (
    "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_MODEL",
    "CLAUDECODE", "CLAUDE_PID", "CLAUDE_EFFORT", "CLAUDE_PLUGIN_DATA",
)
DROP_PREFIXES = ("CLAUDE_CODE_",)
# 프로그램이 스스로 다시 보내거나 다른 모델로 바꿔 보내는 길을 끈다.
LOCK_ENV = {
    "CLAUDE_CODE_MAX_RETRIES": "0",
    "CLAUDE_CODE_DISABLE_REFUSAL_RETRY": "1",
    "CLAUDE_CODE_DISABLE_REFUSAL_FALLBACK": "1",
    "CLAUDE_CODE_DISABLE_NONSTREAMING_FALLBACK": "1",
    "CLAUDE_CODE_NO_MODEL_FALLBACK": "1",
    "CLAUDE_CODE_DISABLE_MODEL_ACCESS_FALLBACK": "1",
    "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1",
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
}
FORBIDDEN_ARGS = ("--bare",)
DENY_TOOLS = (
    "Bash", "Read", "Write", "Edit", "MultiEdit", "Glob", "Grep", "LS", "NotebookEdit", "NotebookRead",
    "WebFetch", "WebSearch", "Task", "Agent", "Skill", "TodoWrite", "Workflow", "BashOutput", "KillShell",
    "SlashCommand", "ExitPlanMode",
)


class TransportRefused(ValueError):
    """부르기 전에 거절 — 요청은 나가지 않았다."""


def result(state, mode, text="", usage=None, detail=""):
    u = usage or {}
    return {"state": state, "mode": mode, "text": text if state in ("ok", "truncated") else "",
            "usage": {"input_tokens": u.get("input_tokens"), "output_tokens": u.get("output_tokens")},
            "detail": detail}


def check_args(args):
    """금지 인자가 있으면 TransportRefused. `--bare` · `--bare=...` 둘 다 잡는다."""
    for a in args:
        s = str(a)
        for bad in FORBIDDEN_ARGS:
            if s == bad or s.startswith(bad + "="):
                raise TransportRefused("금지 인자 %s — 구독 길이 유료 열쇠 길로 바뀔 수 있어 부르지 않음" % bad)
    return list(args)


def child_env(environ=None):
    """구독 길 자식 환경 — 열쇠·주소·부모 세션 표지를 빼고 «다시 보내지 않기» 값을 넣는다."""
    src = os.environ if environ is None else environ
    env = {k: v for k, v in src.items()
           if k not in DROP_KEYS and not any(k.startswith(p) for p in DROP_PREFIXES)}
    env.update(LOCK_ENV)
    return env


def settings_obj():
    return {"disableAllHooks": True, "enabledPlugins": {},
            "permissions": {"allow": [], "deny": list(DENY_TOOLS)}}


def build_argv(claude_bin, model, session_id, settings_path, extra_args=()):
    argv = [claude_bin, "-p", "--session-id", session_id, "--model", model,
            "--setting-sources", "", "--settings", settings_path,
            "--strict-mcp-config", "--no-session-persistence",
            "--output-format", "stream-json", "--verbose", "--tools", "", "--system-prompt", ""]
    argv += [str(a) for a in extra_args]
    return check_args(argv)


def run_process(argv, stdin_bytes, cwd, env, timeout):
    """→ (rc, stdout 글, 시간 초과인가). 시간 초과면 프로세스 묶음을 끝낸다."""
    p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         cwd=cwd, env=env, start_new_session=True)
    try:
        out, _ = p.communicate(stdin_bytes, timeout=timeout)
        return p.returncode, out.decode("utf-8", "replace"), False
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        out, _ = p.communicate()
        return p.returncode, out.decode("utf-8", "replace"), True


def parse_stream(out):
    """stream-json 출력에서 마지막 result 줄을 고른다. 못 찾으면 None."""
    last = None
    for line in out.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict) and obj.get("type") == "result":
            last = obj
    return last


def classify_cli(rc, out, timed_out, mode="subscription-cli"):
    if timed_out:
        return result("timeout", mode, detail="timeout")          # 갔는지 모름 — 부르는 쪽이 다시 보내지 않는다
    res = parse_stream(out)
    if res is None:
        return result("error", mode, detail="no_result rc=%s" % rc)
    usage = res.get("usage") if isinstance(res.get("usage"), dict) else {}
    turns = res.get("num_turns")
    if isinstance(turns, int) and turns > 1:
        return result("resent", mode, usage=usage, detail="num_turns=%d" % turns)
    stop = res.get("stop_reason")
    if stop == "refusal":
        return result("refused", mode, usage=usage, detail="refusal")
    if res.get("is_error") or res.get("subtype") not in (None, "success"):
        word = res.get("api_error") or res.get("subtype") or "error"
        return result("error", mode, usage=usage, detail=str(word)[:40] if str(word).replace("_", "").isalnum() else "error")
    text = res.get("result")
    if not isinstance(text, str) or not text.strip():
        return result("empty", mode, usage=usage, detail="empty")
    if stop == "max_tokens":
        return result("truncated", mode, text=text, usage=usage, detail="max_tokens")
    return result("ok", mode, text=text, usage=usage)


def call_subscription(prompt, model=DEFAULT_MODEL, *, timeout=DEFAULT_TIMEOUT, claude_bin=None,
                      extra_args=(), environ=None, run=run_process):
    """로그인된 Claude Code 로 한 번 부른다. API 열쇠를 쓰지 않는다."""
    mode = "subscription-cli"
    check_args(extra_args)                                        # 프로그램을 찾기 전에 먼저 거절
    exe = claude_bin or shutil.which("claude", path=(os.environ if environ is None else environ).get("PATH"))
    if not exe:
        return result("unavailable", mode, detail="claude_not_found")
    data = prompt if isinstance(prompt, bytes) else str(prompt).encode("utf-8")
    with tempfile.TemporaryDirectory(prefix="km-llm-") as work:
        sp = os.path.join(work, "settings.json")
        with open(sp, "w", encoding="utf-8") as f:
            json.dump(settings_obj(), f)
        argv = build_argv(exe, model, str(uuid.uuid4()), sp, extra_args)
        try:
            rc, out, timed_out = run(argv, data, work, child_env(environ), timeout)
        except OSError:                                           # 프로그램을 띄우지 못함 — 요청은 나가지 않았다
            return result("unavailable", mode, detail="spawn_failed")
    return classify_cli(rc, out, timed_out, mode)


def default_client():
    """SDK 클라이언트 — 여기서만 SDK 를 불러온다(구독 길은 이 함수를 지나지 않는다)."""
    import anthropic                                              # noqa: PLC0415
    return anthropic.Anthropic(max_retries=0)                     # 열쇠는 SDK 가 환경에서 읽는다 · 다시 보내기 0


def call_api(prompt, model=DEFAULT_MODEL, *, max_tokens=4096, timeout=DEFAULT_TIMEOUT, client_factory=default_client):
    """Anthropic SDK 로 한 번 부른다(유료). 열쇠가 없거나 SDK 가 없으면 부르지 않고 'unavailable'."""
    mode = "api-sdk"
    text_in = prompt.decode("utf-8") if isinstance(prompt, bytes) else str(prompt)
    try:
        client = client_factory()
    except ImportError:
        return result("unavailable", mode, detail="sdk_not_installed")
    except Exception as e:                                        # 열쇠 없음 등 — 글은 옮기지 않고 종류 이름만
        return result("unavailable", mode, detail=type(e).__name__[:40])
    try:
        msg = client.messages.create(model=model, max_tokens=max_tokens, timeout=timeout,
                                     messages=[{"role": "user", "content": text_in}])
    except Exception as e:
        return result("error", mode, detail=type(e).__name__[:40])
    u = getattr(msg, "usage", None)
    usage = {"input_tokens": getattr(u, "input_tokens", None), "output_tokens": getattr(u, "output_tokens", None)}
    stop = getattr(msg, "stop_reason", None)
    if stop == "refusal":
        return result("refused", mode, usage=usage, detail="refusal")
    text = "".join(getattr(b, "text", "") for b in (getattr(msg, "content", None) or [])
                   if getattr(b, "type", None) == "text")
    if not text.strip():
        return result("empty", mode, usage=usage, detail="empty")
    if stop == "max_tokens":
        return result("truncated", mode, text=text, usage=usage, detail="max_tokens")
    return result("ok", mode, text=text, usage=usage)


# 열쇠 꼴(낱말 경계 + 길이 조건) — 노트 발췌가 모델로 나가기 전에 가린다. 일반 글(task-… 등)은 건드리지 않는다.
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)", re.S),
    re.compile(r"(?<![A-Za-z0-9_-])sk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}"),
    re.compile(r"(?<![A-Za-z0-9])AKIA[0-9A-Z]{16}(?![0-9A-Z])"),
    re.compile(r"(?<![A-Za-z0-9])gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"(?<![A-Za-z0-9])xox[abps]-[A-Za-z0-9-]{10,}"),
)
REDACTED = "[REDACTED]"


def redact(text):
    """→ (가린 글, 가린 수). 값은 어디에도 남기지 않는다."""
    n = 0
    for pat in SECRET_PATTERNS:
        text, k = pat.subn(REDACTED, text)
        n += k
    return text, n


def call(mode, prompt, model=DEFAULT_MODEL, **kw):
    """mode 에 맞는 길로 한 번 부른다. 모르는 mode 는 거절(요청 0). 보내기 전에 열쇠 꼴을 가린다(redacted = 가린 수)."""
    if mode not in MODES:
        raise TransportRefused("모르는 mode %r — %s 중 하나" % (mode, " · ".join(MODES)))
    text = prompt.decode("utf-8") if isinstance(prompt, bytes) else str(prompt)
    text, n = redact(text)
    out = call_subscription(text, model, **kw) if mode == "subscription-cli" else call_api(text, model, **kw)
    if n:
        out["redacted"] = n
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="모델 한 번 부르기(프롬프트 = 표준 입력)")
    ap.add_argument("--mode", required=True, choices=MODES)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    ap.add_argument("--max-tokens", type=int, default=4096, help="api-sdk 길에서만 쓴다")
    a = ap.parse_args(argv)
    prompt = sys.stdin.buffer.read()
    if not prompt.strip():
        print(json.dumps(result("empty", a.mode, detail="empty_prompt"), ensure_ascii=False))
        return 2
    if a.mode == "api-sdk":
        r = call(a.mode, prompt, a.model, max_tokens=a.max_tokens, timeout=a.timeout)
    else:
        r = call(a.mode, prompt, a.model, timeout=a.timeout)
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r["state"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
