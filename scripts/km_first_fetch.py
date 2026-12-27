#!/usr/bin/env python3
"""km_first_fetch.py <임시 폴더> — 문서 변환 도구(kordoc)를 이 컴퓨터에서 처음 받게 되는지 본다. 읽기만 하고, 받지 않는다.

이미 받아 두었으면 아무것도 찍지 않고 0. 처음이면 사용자에게 전할 한 줄을 찍고 1.
같은 임시 폴더로 다시 부르면 조용히 0 이다(그때 다음 줄의 npx 가 받는다). Node 가 없으면 조용히 0(다음 줄의 오류가 까닭을 말한다)."""
import glob
import os
import shutil
import subprocess
import sys

SAY = "문서 변환 도구(kordoc)를 처음 받습니다. 용량이 커서 몇 분 걸릴 수 있어요. 다음부터는 바로 시작합니다."


def kept(cache):
    return bool(cache) and bool(glob.glob(os.path.join(glob.escape(cache), "_npx", "*", "node_modules", "kordoc", "package.json")))


def first_time():
    """kordoc 을 아직 받은 적이 없는가"""
    npm = shutil.which("npm")
    if not shutil.which("npx") or not npm:
        return False
    env = {k.lower(): v for k, v in os.environ.items()}
    if any(kept(x) for x in (env.get("npm_config_cache"), os.path.expanduser("~/.npm"), os.path.join(env["localappdata"], "npm-cache") if env.get("localappdata") else "")):
        return False
    try:                                                          # 받아 두는 자리를 바꿔 쓰는 컴퓨터
        said = subprocess.run([npm, "config", "get", "cache"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        said = ""
    return not kept(said)


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    told = os.path.join(argv[0], "kordoc-first") if argv else ""
    if (told and os.path.exists(told)) or not first_time():
        return 0
    if told:
        try:
            with open(told, "w", encoding="utf-8") as f:
                f.write(SAY + "\n")
        except OSError:
            return 0                                              # 적어 두지 못하면 되풀이해 멈추지 않게 바로 받는다
    print(SAY)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
