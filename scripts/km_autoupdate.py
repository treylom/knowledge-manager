#!/usr/bin/env python3
"""km_autoupdate.py — «자동 업데이트를 켜시겠습니까?» 를 한 번 묻고, «예»면 KM 을 받은 마켓의 자동 업데이트를 켠다.

Claude Code 는 남이 만든 마켓의 자동 업데이트를 꺼 두고, 켜는 명령도 없다(/plugin 화면의 «Turn on auto-update»뿐). 공식 문서가 적은
다른 길 = 설정 파일의 extraKnownMarketplaces.<마켓>.autoUpdate (code.claude.com/docs/en/settings-reference).

  km_autoupdate.py check [--root <플러그인 폴더>]   AUTOUPDATE=<상태> · ask 면 QUESTION/YES/YES_WHY/NO/NO_WHY 줄
  km_autoupdate.py yes   [--root …]                 «예»를 고른 뒤 — 사용자 settings.json 을 고침(사본을 먼저 남김)
  km_autoupdate.py no    [--root …]                 «아니오»를 고른 뒤 — 답만 남기고 나중에 켜는 법

상태(ask 가 아니면 묻지 않는다):
  ask · on(이미 켜짐) · answered(전에 답함) · managed(관리자 설정이 그 마켓을 정함) · not-plugin(git clone·프로젝트 설치)
  · not-claude(Codex) · off-by-env(자동 업데이트를 끄는 값이 있어 켜도 안 돎) · unknown(등록값을 못 읽음)

«켜짐»은 Claude Code 가 보는 차례대로 본다(plugins/loading 문서 · «Which marketplaces and plugins auto-update»):
설정 파일의 extraKnownMarketplaces 항목(가장 높은 파일 것을 통째로) → 없으면 known_marketplaces.json(/plugin 토글이 씀)
→ 없으면 꺼짐. 표준 라이브러리만 · 모델·망 0 · 어느 경우에도 끝 코드 0(업데이트 안내를 멈추지 않게).
"""
import argparse
import copy
import getpass
import importlib.util
import json
import os
import plistlib
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))


def _sibling(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mb = _sibling("km_memory_bank")   # Claude Code 의 설정 파일·플러그인 폴더 자리(한 곳에서만 정함)


def _plists():
    """macOS 의 MDM 관리자 설정 자리(managed-settings 문서 · com.anthropic.claudecode)."""
    if sys.platform != "darwin":
        return []
    base, name = "/Library/Managed Preferences", "com.anthropic.claudecode.plist"
    try:
        return [os.path.join(base, name), os.path.join(base, getpass.getuser(), name)]
    except (OSError, KeyError, ImportError):
        return [os.path.join(base, name)]


MANAGED_PLISTS = _plists()
KEY, ALIAS = "extraKnownMarketplaces", "additionalMarketplaces"   # 뒤 것 = 같은 뜻의 다른 이름(2.1.232+)
YES, NO = "예, 켭니다", "아니오"


def read_json(path):
    """객체면 dict, 없거나 못 읽거나 객체가 아니면 {}."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def declared(doc):
    """설정 파일 하나가 적은 마켓들. 두 이름이 다 있으면 Claude Code 는 정식 이름만 읽는다."""
    block = doc[KEY] if KEY in doc else doc.get(ALIAS)
    return block if isinstance(block, dict) else {}


def managed_docs():
    """관리자 설정 · 높은 차례부터(claude.ai 콘솔 → MDM → 파일)."""
    docs = [read_json(os.path.join(mb.config_dir(), "remote-settings.json"))]   # 콘솔이 내려 준 것의 사본
    for p in MANAGED_PLISTS:
        try:
            with open(p, "rb") as f:
                d = plistlib.load(f)
            docs.append(d if isinstance(d, dict) else {})
        except Exception:   # 없는 파일이 보통 · 깨진 plist 는 Claude Code 가 따로 알린다
            pass
    return docs + [read_json(p) for p in mb.settings_files() if p.startswith(os.path.join(mb.MANAGED, ""))]


def all_docs():
    """높은 차례부터. 관리자 설정 → 프로젝트 → 사용자."""
    top = os.path.join(mb.MANAGED, "")
    return managed_docs() + [read_json(p) for p in mb.settings_files() if not p.startswith(top)]


def is_on(market, docs, known):
    for doc in docs:
        entry = declared(doc).get(market)
        if entry is not None:   # 가장 높은 파일의 항목이 통째로 이긴다(아래 파일 것과 안 섞임)
            if isinstance(entry, dict) and isinstance(entry.get("autoUpdate"), bool):
                return entry["autoUpdate"]
            break
    return (known.get(market) or {}).get("autoUpdate") is True


def truthy(v):
    return str(v or "").strip().lower() in ("1", "true", "yes", "on")


def blocker(docs):
    """켜도 안 돌게 만드는 값의 이름, 없으면 None. 설정 파일의 env 블록은 셸 값 위에 덮인다."""
    merged = dict(os.environ)
    for doc in reversed(docs):
        if isinstance(doc.get("env"), dict):
            merged.update(doc["env"])
    if truthy(merged.get("FORCE_AUTOUPDATE_PLUGINS")):
        return None
    if truthy(merged.get("DISABLE_UPDATES")):
        return "DISABLE_UPDATES"
    # 앱이 Claude Code 판을 붙들어 두려고 끈 것(DISABLED_BY_HOST)은 플러그인까지 끄지 않는다(2.1.321 실행 파일)
    if truthy(merged.get("DISABLE_AUTOUPDATER")) and not truthy(merged.get("CLAUDE_CODE_AUTOUPDATER_DISABLED_BY_HOST")):
        return "DISABLE_AUTOUPDATER"
    if merged.get("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"):
        return "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"
    # 옛 전역 설정 autoUpdates: false 도 같은 효과(문서에는 없음 · 2.1.321 실행 파일)
    place = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~")
    g = read_json(os.path.join(place, ".claude.json"))
    if g.get("autoUpdates") is False and not (g.get("installMethod") == "native" and g.get("autoUpdatesProtectedForNative") is True):
        return ".claude.json 의 autoUpdates: false"
    return None


def mark_path():
    state = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.join(state, "tofukyung-km", "autoupdate.answered")


def remember(answer):
    path = mark_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {answer}\n")
    except OSError:
        pass


def is_codex(root):
    if "/.codex/" in os.path.realpath(root).replace("\\", "/") + "/":
        return True
    return bool(os.environ.get("CODEX_THREAD_ID") or os.environ.get("CODEX_SANDBOX")) and not os.environ.get("CLAUDECODE")


def from_marketplace(root):
    """/plugin install 로 받은 사본인가 — 플러그인 폴더의 cache/ 아래에 있는가."""
    cache = os.path.join(os.path.realpath(os.path.join(mb.plugins_dir(), "cache")), "")
    return os.path.realpath(root).startswith(cache) and not os.path.exists(os.path.join(root, ".git"))


def look(root):
    """(상태, 끌 값 이름, 켤 마켓들, {마켓: 등록값}, installed_plugins 의 id 들) — «전에 답함»은 보지 않는다."""
    if is_codex(root):
        return "not-claude", None, [], {}, []
    if not from_marketplace(root):
        return "not-plugin", None, [], {}, []
    record = read_json(os.path.join(mb.plugins_dir(), "installed_plugins.json")).get("plugins")
    ids = [k for k, v in record.items() if v] if isinstance(record, dict) else []
    known = read_json(os.path.join(mb.plugins_dir(), "known_marketplaces.json"))
    markets = sorted(m for m in {i.partition("@")[2] for i in ids if i.partition("@")[0] == "km"}
                     if isinstance(known.get(m), dict) and isinstance(known[m].get("source"), dict))
    if not markets:
        return "unknown", None, [], known, ids
    docs = all_docs()
    off = [m for m in markets if not is_on(m, docs, known)]
    if not off:
        return "on", None, markets, known, ids
    admin = {m for d in managed_docs() for m in declared(d)}
    free = [m for m in off if m not in admin and not known[m].get("declaredByManagedSettings")]
    if not free:
        return "managed", None, off, known, ids
    by = blocker(docs)
    return ("off-by-env" if by else "ask"), by, free, known, ids


def one_line(text):
    return " ".join(str(text).split())


def ask(root):
    """{state, question, yes, yes_why, no, no_why, markets} — ask 가 아니면 글은 빈칸."""
    try:
        state, _, markets, _, ids = look(root)
        if state == "ask" and os.path.isfile(mark_path()):
            state = "answered"
    except Exception:   # 이 컴퓨터에 뭐가 이상하든 업데이트 안내는 그대로 끝난다 — 모르면 안 묻는다
        state, markets, ids = "unknown", [], []
    out = dict(state=state, question="", yes="", yes_why="", no="", no_why="", markets=markets)
    if state != "ask":
        return out
    others = sorted({i.partition("@")[0] for i in ids if i.partition("@")[2] in markets and i.partition("@")[0] != "km"})
    names = "·".join(markets)
    out.update(
        question=one_line(f"자동 업데이트를 켜시겠습니까? 다음에 Claude Code 를 켤 때부터 KM 의 새 버전을 알아서 받아 둡니다. "
                          f"같은 마켓({names})에서 받은 다른 플러그인도 함께 업데이트됩니다{'(' + ', '.join(others) + ')' if others else ''}. "
                          "끄려면 /plugin → Marketplaces 탭 → 마켓 → Turn off auto-update."),
        yes=YES, yes_why="settings.json 에 autoUpdate 를 적습니다(고치기 전 파일을 남김)",
        no=NO, no_why="지금처럼 새 버전이 나올 때 직접 업데이트합니다")
    return out


def menu(markets, word="Turn on"):
    which = '·'.join(markets) or 'KM 을 받은 마켓'
    return f"/plugin → Marketplaces 탭 → {which}{' 를 하나씩' if len(markets) > 1 else ''} 고르기 → {word} auto-update"


class CannotEdit(Exception):
    pass


class ByHand(CannotEdit):
    """파일은 멀쩡한데 KM 이 안전하게 바꿀 길이 없다 — 넣을 내용을 보여 준다."""


def piece(markets, known):
    """설정 파일에 넣을 내용. 깃허브 저장소 이름만 있는 마켓일 때만 — 다른 꼴의 주소에는 열쇠가 섞일 수 있어 찍지 않는다."""
    rows = {m: {"source": known[m]["source"], "autoUpdate": True} for m in markets}
    if all(r["source"].get("source") == "github" and set(r["source"]) <= {"source", "repo", "ref"} for r in rows.values()):
        return ["직접 넣을 내용(이미 있는 칸과 합치기): " + json.dumps({KEY: rows}, ensure_ascii=False)]
    return []


def write_setting(path, markets, known):
    """path(사용자 settings.json)에 autoUpdate 를 적고 사본 자리를 돌려줌(새 파일이면 None). 못 고치면 아무것도 안 바꾼다."""
    target = os.path.realpath(path)   # 링크면 링크는 두고 가리키는 파일을 고친다
    if os.path.islink(target):
        raise CannotEdit("링크가 끝나지 않고 돕니다")
    try:
        with open(target, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        raw = None
    doc = {}
    text = ""
    if raw is not None:
        if not os.access(target, os.W_OK):
            raise CannotEdit("쓰기가 막힌 파일입니다")
        try:
            text = raw.decode("utf-8-sig")
            doc = json.loads(text) if text.strip() else {}
        except ValueError:
            raise CannotEdit("JSON 으로 읽히지 않습니다")
        if not isinstance(doc, dict):
            raise CannotEdit("맨 바깥이 객체가 아닙니다")
    key = ALIAS if KEY not in doc and ALIAS in doc else KEY   # 다른 이름을 쓰던 파일에 정식 이름을 더하면 옛 항목이 안 읽힌다
    block = doc.get(key, {})
    if not isinstance(block, dict):
        raise CannotEdit(f"{key} 가 객체가 아닙니다")
    for m in markets:
        entry = block.get(m, {})
        if not isinstance(entry, dict):
            raise CannotEdit(f"{key}.{m} 이 객체가 아닙니다")
        entry.setdefault("source", copy.deepcopy(known[m]["source"]))
        entry["autoUpdate"] = True
        block[m] = entry
    doc[key] = block

    indent = next((ln[:len(ln) - len(ln.lstrip())] for ln in text.splitlines() if ln[:1] in (" ", "\t") and ln.strip()), "  ")
    try:
        new = json.dumps(doc, ensure_ascii=False, indent=indent, allow_nan=False)
    except ValueError:   # 1e999 처럼 너무 큰 수 — 그대로 옮겨 적을 수 없다
        raise CannotEdit("다시 적을 수 없는 수가 들어 있습니다")
    if raw is None or text.endswith("\n"):
        new += "\n"
    if "\r\n" in text:
        new = new.replace("\n", "\r\n")
    data = new.encode("utf-8-sig" if raw is not None and raw.startswith(b"\xef\xbb\xbf") else "utf-8")

    os.makedirs(os.path.dirname(target), exist_ok=True)
    sw = _sibling("km_swap")
    with _sibling("km_where").locked(target):
        if raw is None:
            if not sw.place(target, data, mode=0o600):
                raise CannotEdit("고치는 사이에 다른 곳에서 바뀌었습니다")
            return None
        # 원래 파일을 지우지 않고 ~/.claude/.km-kept 에 남긴다 — 이 파일은 Claude Code 와 다른 플러그인도 쓴다
        how, kept = sw.swap(target, data, lambda b: b == raw, os.path.dirname(os.path.abspath(path)))
    if how == "changed":
        raise CannotEdit("고치는 사이에 다른 곳에서 바뀌었습니다" + (". 그때 저장된 글: " + kept if kept else ""))
    if how == "no":
        raise ByHand("이 디스크나 컴퓨터에서는 KM 이 있는 설정 파일을 안전하게 바꿀 수 없습니다")
    if kept:
        sw.told(kept)
    return kept


def turn_on(root):
    """«예» 뒤 — 찍을 줄들. «아니오» 뒤에 마음을 바꿔 불러도 켠다."""
    try:
        return _turn_on(root)
    except Exception as e:
        return [f"자동 업데이트 설정을 바꾸지 못했습니다({type(e).__name__}).", "직접 켜는 법: " + menu([])]


def _turn_on(root):
    state, by, markets, known, _ = look(root)
    if state == "on":
        return ["자동 업데이트는 이미 켜져 있습니다. 끄려면 " + menu(markets, "Turn off")]
    if state == "not-claude":
        return ["이곳에는 Claude Code 의 플러그인 자동 업데이트가 없어 아무것도 바꾸지 않았습니다."]
    if state == "not-plugin":
        return ["/plugin install 로 받은 KM 이 아니라서(git clone·프로젝트 설치) 아무것도 바꾸지 않았습니다."]
    if state == "unknown":
        return ["마켓 등록값을 읽지 못해 settings.json 을 고치지 않았습니다.", "직접 켜는 법: " + menu(markets)]
    if state == "managed":
        return ["관리자 설정이 이 마켓을 정해 두어 바꾸지 않았습니다. 바꾸려면 관리자에게 말씀하세요."]
    if state == "off-by-env":
        return [f"{by} 때문에 자동 업데이트가 돌지 않아 settings.json 을 고치지 않았습니다.",
                "그 값을 지우거나 FORCE_AUTOUPDATE_PLUGINS=1 을 함께 둔 뒤 켜세요: " + menu(markets)]
    remember("yes")
    path = os.path.join(mb.config_dir(), "settings.json")
    try:
        backup = write_setting(path, markets, known)
    except (CannotEdit, OSError, UnicodeError) as e:
        why = (e.strerror or type(e).__name__) if isinstance(e, OSError) else str(e) if isinstance(e, CannotEdit) else "글자를 옮겨 쓸 수 없습니다"
        return [f"{path} 를 고치지 않았습니다: {why}", *(piece(markets, known) if isinstance(e, ByHand) else []), "직접 켜는 법: " + menu(markets)]
    real = os.path.realpath(path)
    lines = [f"자동 업데이트를 켰습니다: {'·'.join(markets)}",
             f"고친 파일: {path}" + (f" (링크 → {real})" if os.path.islink(path) else ""),
             f"고치기 전 파일(지우지 않음): {backup}" if backup else "새로 만든 파일이라 사본은 없습니다.",
             "다음에 Claude Code 를 켤 때부터 새 버전을 알아서 받아 둡니다. 받은 버전은 그다음에 켤 때나 /reload-plugins 뒤부터 씁니다.",
             "끄는 법: " + menu(markets, "Turn off")]
    docs = all_docs()
    still = [m for m in markets if not is_on(m, docs, known)]
    if still:
        lines.append(f"주의: 이 폴더의 프로젝트 설정이 {'·'.join(still)} 를 따로 적어 두어, 여기서는 아직 꺼져 있습니다.")
    return lines


def remember_no(root):
    """«아니오» 뒤 — 답만 남긴다."""
    try:
        markets = look(root)[2]
    except Exception:
        markets = []
    remember("no")
    return ["알겠습니다. 나중에 켜려면 " + menu(markets)]


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser()
    a.add_argument("cmd", choices=("check", "yes", "no"))
    a.add_argument("--root", default=os.path.dirname(HERE))
    o = a.parse_args(argv)
    root = o.root or os.path.dirname(HERE)
    if o.cmd == "check":
        r = ask(root)
        print("AUTOUPDATE=" + r["state"])
        if r["state"] == "ask":
            for k in ("question", "yes", "yes_why", "no", "no_why"):
                print(f"{k.upper()}={r[k]}")
    else:
        print("\n".join((turn_on if o.cmd == "yes" else remember_no)(root)))


if __name__ == "__main__":
    main()
