#!/usr/bin/env python3
"""km_config.py — km-config.json 을 읽고 쓰는 한 곳 (표준 라이브러리만 · 모델 호출 없음).

/km:setup · Codex km-setup · /km:tofugraph 마법사 · /km:index exclude 가 모두 여기의 write_config 로 적는다.

  km_config.py setup --vault 노트폴더 [--obsidian on|off] [--notion on|off] [--backup] [--config ./km-config.json]
  km_config.py endpoint --api http://127.0.0.1:8401 --vault 노트폴더   검색 서버가 켜진 주소를 이 볼트의 설정에 적는다(/km:tofugraph serve 가 부른다)
  km_config.py show [./km-config.json]    설정 파일을 화면에 낸다 — 토큰 같은 비밀 값만 *** (명령 글이 cat · Read 대신 쓴다)
  km_config.py search-first on|off|status   «답하기 전에 내 노트 먼저 찾기»를 켜고 끈다(처음에는 꺼짐) → SEARCH_FIRST=on|off <파일>

옛 설정을 바탕으로 두고 이번에 답한 것(준 인자)만 바꾼다. 묻지 않은 칸은 이 대본이 모르는 칸까지 그대로 남고, 없는 칸만 기본값으로 채운다.
답이 전과 같으면 아무것도 바뀌지 않는다. Notion 토큰은 인자가 아니라 환경 변수 KM_NOTION_TOKEN 으로 받는다.
옛 파일이 깨졌으면 합치지 않고 사본을 둔 뒤 새로 쓴다 — 지난 대화 찾기를 끈 것만은 적힌 뜻대로 옮긴다(km_memory_bank.wish).
처음 상태로 돌아가려면 그 파일을 지우고 셋업을 다시 한다. 백업 파일에서는 아무것도 가져오지 않는다 — 있다고 알리기만 한다.

찍는 줄(그대로 둔 칸은 이름만 찍고 값은 찍지 않는다):
  CONFIG=ok <파일>           · CONFIG=failed <까닭> = 파일을 고치지 않았다(rc 2)
  CONFIG_BACKUP=<사본>       사본을 두었을 때
  CONFIG_KEPT=<칸 이름들>    묻지 않아서 그대로 둔 칸이 있을 때
  CONFIG_NOTE=<한 줄>        사용자에게 전할 말이 있을 때
  KM_CONFIG_AT=<파일> (볼트 <폴더>)   show: 지금 폴더에는 없고 다른 자리에 있을 때(km_where.py 가 아는 자리)
"""
import argparse
import contextlib
import json
import os
import re
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)   # -I 로 돌면 이 폴더가 길에 없다
import km_swap  # noqa: E402 — 사용자의 파일을 바꾸는 한 곳
from km_where import CutOff, NoLock, at, both, full, locked, lost, named, present, raw, real_path  # noqa: E402 — 설정 파일을 푸는 한 곳


class LinkRefused(OSError):
    """링크라서 고치지 않는 까닭 — 글을 사용자에게 그대로 보여도 된다."""


def reason(e):
    """못 읽거나 못 쓴 까닭 한 마디 — 이 대본이 지은 글은 그대로, 그 밖은 종류 이름만(다른 글에는 파일 내용이 섞일 수 있다)."""
    if isinstance(e, km_swap.NotPlaced):
        return e.strerror
    return str(e) if isinstance(e, (LinkRefused, NoLock, CutOff)) or type(e) in (ValueError, Changed) else type(e).__name__


SEEN = {}   # 읽은 설정 파일의 글자 그대로(없었으면 None) — 적기 바로 앞에 지금 것과 견준다


def bytes_of(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


class Changed(ValueError):
    """읽은 뒤에 다른 창이 그 파일을 고쳤다 — 덮지 않았다."""


def again(do):
    """do() 를 하되, 그 사이에 다른 창이 설정을 고쳤으면 처음부터(다시 읽고 · 고치고 · 쓰기) 다시."""
    for _ in range(20):
        with contextlib.suppress(Changed):
            return do()
    return do()


def read_config(path):
    """→ 설정(dict). 파일이 없으면 {} · 열 수 없거나 바꾸다 꺼져 비어 있으면(CutOff) OSError · 깨졌거나 맨 위가 객체가 아니면 ValueError."""
    try:
        text = raw(path) if path else None
    except FileNotFoundError:
        raise LinkRefused("%s 는 가리키는 파일이 없는 링크입니다" % path)
    SEEN[real_path(path or "")] = text
    if text is None:
        return {}
    cfg = json.loads(text.decode("utf-8-sig"), object_pairs_hook=both)
    if not isinstance(cfg, dict):
        raise ValueError("설정 파일의 맨 위가 객체가 아닙니다")
    return cfg


def inside(path, folder):
    """path 가 folder 안에 있나 — 글자가 아니라 같은 폴더인지로 본다(대소문자 · 한글 꼴 · 링크가 달라도)."""
    while folder and os.path.dirname(path) != path:
        path = os.path.dirname(path)
        try:
            if os.path.samefile(path, os.path.expanduser(folder)):
                return True
        except OSError:
            return False
    return False


def target_of(path, vault=""):
    """실제로 고칠 파일. 링크면 링크는 두고 가리키는 파일 — 링크가 있는 폴더나 볼트 안의 파일일 때만(이 폴더의 설정이 볼트의 설정을 가리키는 꼴)."""
    if not os.path.islink(path):
        return path
    real = os.path.realpath(path)
    if not present(real, True):
        raise LinkRefused("%s 는 가리키는 파일이 없는 링크라 고치지 않았습니다" % path)
    if inside(real, os.path.dirname(full(path))) or inside(real, vault):
        return real
    raise LinkRefused("%s 는 이 폴더와 볼트 밖의 파일(%s)을 가리키는 링크라 고치지 않았습니다 — 링크를 보통 파일로 바꾼 뒤 다시 하세요" % (path, real))


def put(path, data, mode=0o600, group=None, look=None):
    """data 를 path 에 둔다 — 다 쓴 새 파일과 한 번에 서로 바꾸고, 나온 앞 파일은 지우지 않는다(km_swap · 같은 폴더의 .km-kept). 없던 자리면 비었을 때만 놓는다.
    서로 바꾸는 기능이 없는 디스크와 윈도우에서는 앞 파일을 거기로 옮긴 뒤 놓는다. 그 사이에 이름이 잠깐 비므로, 읽는 쪽은 km_where.raw 로 읽는다(이 잠금을 기다린다).
    잠깐이라도 mode 보다 넓게 열리지 않는다. look = 바꾸기 바로 앞에 부를 것 → 바꿔도 되는 그 글(없으면 None). 본 글을 다시 읽지 않고 그대로 견준다 — 다시 읽으면 그 사이에 편집기가 저장한 글을 앞 글로 알고 바꾼다."""
    root = os.path.dirname(path) or "."

    def wear(new, old=""):
        allow = mode
        if old:
            km_swap.dress(new, old)
        if group is not None and mode & 0o070:
            try:
                os.chown(new, -1, group)
            except (OSError, AttributeError):  # 원래 그룹으로 둘 수 없으면 다른 그룹에 열지 않는다
                allow &= 0o707
        with contextlib.suppress(OSError):  # 권한을 바꿀 수 없는 디스크 — 0600 그대로
            os.chmod(new, allow)

    with locked(path):
        was = look() if look else bytes_of(path)
        how, kept = "done", None
        if was is None:
            if not km_swap.place(path, data, mode=mode):
                how = "changed"
        else:
            how, kept = km_swap.swap(path, data, lambda b: b == was, root, wear)
            if how == "no":
                how, kept = km_swap.in_turn(path, data, root, lambda b: b == was, wear)
            if how == "done" and not kept:      # 글은 이미 같다 — 권한만 맞춘다
                wear(path)
        if how == "changed":
            raise Changed("그 사이에 다른 창에서 바뀌어 덮어쓰지 않았습니다 — 다시 하세요")
        if kept:
            km_swap.told(kept)


def write_config(path, cfg, vault=""):
    """cfg 를 path 에 적는다 — 링크(target_of)와 원래 권한을 지키고, 새 파일은 이 사용자만 읽는다(0600). 못 쓰면 OSError · ValueError 그대로.

    vault = cfg 에 볼트 경로가 없을 때 볼트로 볼 폴더(볼트를 환경 변수로만 적어 둔 사람).
    read_config 로 읽은 뒤에 다른 창이 그 파일을 고쳤으면 덮지 않고 Changed(ValueError).
    Notion 토큰이 든 파일을 다른 계정도 읽을 수 있으면(옛 판이 넓혀 둔 것) 0600 으로 좁히고 한 줄로 말한다."""
    real = target_of(path, str(at(cfg, "storage", "obsidian", "vaultPath") or vault or ""))
    data = (json.dumps(cfg, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    try:
        was = os.stat(real)
    except FileNotFoundError:           # 다른 창이 바꾸는 중이면 끝나기를 기다렸다가 그 권한을 본다
        was = os.stat(real) if raw(real) is not None else None
    mode = was.st_mode & 0o777 if was else 0o600
    narrow = bool(mode & 0o077 and at(cfg, "storage", "notion", "token"))

    def still():
        now = bytes_of(real)
        if real in SEEN and now != SEEN[real]:
            raise Changed("그 사이에 다른 창에서 바뀌어 덮어쓰지 않았습니다 — 다시 하세요")
        return now
    real = real_path(real)   # 못 여는 경로면 그대로라 아래에서 못 쓰고 끝난다(있는 폴더로 되살리지 않는다)
    put(real, data, mode & 0o700 if narrow else mode, was.st_gid if was else None, still)
    for text, late in km_swap.changed(os.path.dirname(real)):
        print("CONFIG_NOTE=" + " ".join(text.split()), file=sys.stderr)
        km_swap.told(late)
    SEEN.pop(real, None)
    if narrow and not os.stat(real).st_mode & 0o077:
        print("CONFIG_NOTE=%s 에 Notion 토큰이 들어 있어, 이 사용자만 읽을 수 있게 권한을 좁혔습니다(전에는 이 컴퓨터의 다른 계정도 읽을 수 있었습니다)." % path, file=sys.stderr)


DEFAULTS = {  # 처음 하는 셋업이 쓰는 값
    "storage": {
        "primary": "local",
        "obsidian": {"enabled": False, "vaultPath": "", "defaultFolder": "Zettelkasten"},
        "notion": {"enabled": False, "token": ""},
        "local": {"enabled": True, "outputPath": "./km-notes"},
    },
    "browser": {"provider": "auto"},  # 자동 탐색(Aside → ego lite → 내장 computer-use → WebFetch)
    "defaults": {"detailLevel": 2, "connectionLevel": "normal"},
}
ASKED = ("storage.primary", "storage.obsidian.enabled", "storage.obsidian.vaultPath", "storage.notion.enabled", "storage.notion.token",
         "storage.local.enabled", "storage.local.outputPath")
FIRST = ("search", "graphrag", "linking", "routing")  # 꺼 두거나 고른 것이 적히는 칸 — 그대로 둔 칸을 말할 때 앞에 온다


# ---------- show ----------

SECRET = re.compile(r"token|key|secret|passw|passphrase|credential|authorization", re.I)


def veiled(node, secret=False):
    """이름에 token · key · secret · password 가 든 칸(그 아래 칸까지)의 값을 *** 로 바꾼 사본 — 빈 값과 참·거짓은 그대로(적혀 있는지는 보이게) · 도움말 칸(_…_help)은 안 가린다."""
    if isinstance(node, dict):
        return {k: veiled(v, secret or bool(SECRET.search(k)) and not (k[:1] == "_" and k[-5:] == "_help")) for k, v in node.items()}
    if isinstance(node, list):
        return [veiled(v, secret) for v in node]
    return "***" if secret and node not in ("", None) and not isinstance(node, bool) else node


def show(path):
    """가린 것이 없으면 적힌 글자 그대로 낸다. 가릴 수 없는 파일(비밀 이름이 보이는데 문법이 틀림 · 글자를 못 읽음)은 글을 내지 않고 까닭만 말한다."""
    if not present(path):
        lone = os.path.dirname(path) in ("", ".")
        print("KM_CONFIG=" + ("현재 폴더에 없음" if lone else "없음 — %s" % path))
        if lone:  # 디스크를 뒤지지 않게, 아는 자리를 바로 알려 준다
            sys.path.insert(0, HERE)
            try:
                import km_where
                rows = km_where.elsewhere()
            except (ImportError, OSError):  # 자리만 옛 판과 섞여 깔렸을 때 — 전처럼 한 줄로 끝낸다
                rows = []
            for line in km_where.lines(rows) if rows else ():
                print("KM_CONFIG_AT=" + line)
        return 0
    why, twice = "", []

    def pairs(items):
        got = both(items)
        if len(got) < len(items):  # 같은 이름이 두 번 적힘 — 적힌 글자를 그대로 내지 않고, 다른 대본이 읽는 대로 합친 것을 낸다
            twice.append(1)
        return got

    try:
        got = raw(path) or b""
        text = got.decode("utf-8-sig")
        cfg = json.loads(text, object_pairs_hook=pairs)
        if not isinstance(cfg, dict):
            why = "맨 위가 객체({ })가 아님"
        elif twice or veiled(cfg) != cfg:
            got = (json.dumps(veiled(cfg), ensure_ascii=False, indent=2) + "\n").encode("utf-8", "replace")
    except json.JSONDecodeError as e:
        end = r"(?=\s*[,}\]])"
        rest = re.sub(r'"_\w*_help"\s*:\s*"(?:[^"\\\n]|\\.)*"' + end + r'|"[^"\\\n]*"\s*:\s*(?:""|null|true|false)' + end, "", text)  # 도움말과 빈 칸은 뺀 글
        if SECRET.search(rest) or not text.lstrip().startswith("{"):
            why = "%d번째 줄에서 문법이 틀림(비밀 값이 들었을 수 있어 글은 내지 않음) · 고친 뒤 다시 하세요" % e.lineno
    except (OSError, ValueError, RecursionError) as e:
        why = str(e) if isinstance(e, CutOff) else "가리키는 파일이 없는 링크" if os.path.islink(path) and not os.path.exists(path) else type(e).__name__
    if why:
        print("KM_CONFIG=읽지 못함 — %s: %s" % (path, why))
    else:
        sys.stdout.buffer.write(got)
        sys.stdout.flush()
    return 0


# ---------- search-first ----------

def search_first(want):
    """routing.searchFirst 하나만 바꾼다. 고치는 파일 = 훅이 읽는 그 파일."""
    if not os.path.isfile(os.path.join(os.path.dirname(HERE), "hooks", "hooks.json")):
        print("SEARCH_FIRST=unavailable 플러그인으로 설치했을 때만 쓸 수 있습니다")
        return 0
    import km_route_detect as hook
    path = hook.settings_here()

    def write():
        cfg = read_config(path)
        if want != "status" and at(cfg, "routing", "searchFirst") is not (want == "on"):
            if not isinstance(cfg.get("routing") or {}, dict):
                raise ValueError("routing 칸의 꼴이 다릅니다")
            cfg["routing"] = {**(cfg.get("routing") or {}), "searchFirst": want == "on"}
            write_config(path, cfg)
    try:
        if not path:
            raise ValueError("이 폴더에서 쓰는 km-config.json 이 없습니다 — 그 파일이 있는 폴더에서 다시 하거나, 처음이면 /km:setup 을 하세요")
        again(write)
    except (OSError, ValueError) as e:
        print("CONFIG=failed %s" % reason(e))
        return 2
    print("SEARCH_FIRST=%s %s" % ("on" if hook.search_first(path) else "off", path))
    return 0


# ---------- setup ----------

def fill(node, usual):
    """없는 칸(null 포함)만 기본값으로 채운다 — 있는 값은 꼴이 달라도 두고 간다."""
    for k, v in usual.items():
        if node.get(k) is None:
            node[k] = {} if isinstance(v, dict) else v
        if isinstance(v, dict) and isinstance(node[k], dict):
            fill(node[k], v)


def same_folder(a, b):
    a, b = os.path.expanduser(a), os.path.expanduser(b)
    try:
        return os.path.samefile(a, b)
    except OSError:
        return full(a) == full(b)


def merged(old, a, said):
    """옛 설정 위에 이번 답 → (새 설정, 옛 노트 폴더 — 바뀌었을 때만 · 아니면 "")."""
    cfg = json.loads(json.dumps(old))
    fill(cfg, DEFAULTS)
    st = cfg["storage"]
    if not isinstance(st, dict) or not all(isinstance(st[k], dict) for k in ("obsidian", "notion", "local")):
        raise ValueError("storage 칸의 꼴이 다릅니다")
    ob, nt, local = st["obsidian"], st["notion"], st["local"]
    was, was_on = str(ob["vaultPath"]), ob["enabled"]
    ob["vaultPath"] = (full if os.pardir in a.vault.split(os.sep) else os.path.expanduser)(a.vault) if a.vault else was
    if a.obsidian:
        ob["enabled"] = a.obsidian == "on"
    moved = bool(was) and not same_folder(was, ob["vaultPath"])
    if not was or moved or ob["enabled"] != was_on:  # 저장 자리는 위 두 답에 딸린 값이다 — 답이 그대로면 손대지 않는다
        if st["primary"] in ("obsidian", "local"):
            st["primary"] = "obsidian" if ob["enabled"] else "local"
        if not ob["enabled"]:
            local["enabled"] = True
        if not ob["enabled"] or (was and same_folder(str(local["outputPath"]), was)):
            local["outputPath"] = ob["vaultPath"] or local["outputPath"]
    if a.notion:
        nt["enabled"] = a.notion == "on"
        if nt["enabled"]:
            nt["token"] = os.environ.get("KM_NOTION_TOKEN", "").strip() or nt["token"]
    if moved and at(cfg, "obsidianCli", "vault"):
        cfg["obsidianCli"]["vault"] = ""  # 옛 볼트의 이름 — 비면 새 폴더의 이름을 쓴다
    if said is not None and isinstance(cfg.get("search") or {}, dict):
        cfg["search"] = {**(cfg.get("search") or {}), "memoryBank": said}
    return cfg, was if moved else ""


def leaves(node, path=()):
    """(이름 조각들, 값) — 도움말 칸(_ 로 시작)과 빈 값은 건너뛴다."""
    for k, v in node.items():
        if k.startswith("_"):
            continue
        if isinstance(v, dict):
            yield from leaves(v, path + (k,))
        elif v not in ("", None, []):
            yield path + (k,), v


def lost_names(text, cfg):
    """깨진 옛 파일에 이름이 보이는데 새 설정에는 (값이) 없는 칸 → 화면에 낼 이름들 · 값은 내지 않는다."""
    have = {k for p, _ in leaves(cfg) for k in p}
    seen = re.findall(r'"([A-Za-z가-힣][\w .-]{0,40})"\s*:(?!\s*(?:""|null|\[\s*\]|\{))', text)  # 빈 값과 묶음의 이름은 뺀다
    return names_of([(k,) for k in dict.fromkeys(seen) if k not in have])


def names_of(paths):
    """화면에 낼 칸 이름 — 두 마디까지(storage 는 세 마디) · 여덟까지."""
    paths = sorted(paths, key=lambda p: p[0] not in FIRST)
    names = list(dict.fromkeys(re.sub(r"\s+", " ", ".".join(p[:3 if p[0] == "storage" else 2]))[:60] for p in paths))
    return " · ".join(names[:8]) + (" 외 %d개" % (len(names) - 8) if len(names) > 8 else "")


def keep_copy(path):
    """옛 파일의 사본을 같은 폴더에 둔다(이 사용자만 읽음 · 이름 = 이 기기의 시각) → 그 자리."""
    name = os.path.join(os.path.dirname(path), time.strftime("km-config.backup.%Y-%m-%dT%H-%M-%S"))
    bak, n = name + ".json", 1
    while os.path.lexists(bak):  # 같은 초에 만든 사본을 덮지 않는다
        n += 1
        bak = "%s-%d.json" % (name, n)

    def free():
        if os.path.lexists(bak):   # 다른 창이 같은 초에 만들었다
            raise Changed("사본의 이름이 겹침")

    with open(path, "rb") as f:
        put(bak, f.read(), look=free)
    return bak


def setup(a):
    sys.path.insert(0, HERE)
    from km_memory_bank import wish
    path, broken = a.config, b""
    there = present(path)
    backups = [] if there else sorted(f for f in os.listdir(os.path.dirname(path) or ".") if re.fullmatch(r"km-config\.backup\..+\.json", f))
    said = wish(path) if there else None
    try:
        old = read_config(path)
        cfg, moved = merged(old, a, said)
    except ValueError:
        with open(path, "rb") as f:
            broken = f.read() or b" "
        old, (cfg, moved) = {}, merged({}, a, said)
    ob, local = cfg["storage"]["obsidian"], cfg["storage"]["local"]
    if ob["enabled"] and not ob["vaultPath"]:
        raise ValueError("Obsidian 으로 저장하려면 볼트 경로가 있어야 합니다 — --vault 로 주세요")
    if a.vault and lost(full(a.vault)):
        raise ValueError("노트 폴더를 열 수 없습니다 — %s" % a.vault)
    target_of(path, ob["vaultPath"])  # 고칠 수 없는 링크면 사본도 만들지 않는다
    folder = lambda c: str(at(c, "storage", "obsidian", "vaultPath") or at(c, "storage", "local", "outputPath") or "")
    moved_notes = bool(moved or folder(old) and not same_folder(folder(old), folder(cfg)))  # 볼트 없이 ./km-notes 같은 폴더에 쓰던 사람도
    bak = keep_copy(path) if there and (a.backup or broken or moved_notes) else ""  # 노트 폴더가 바뀌면 부탁이 없어도 남긴다 — 옛 볼트로 돌아갈 길
    write_config(path, cfg)
    print("CONFIG=ok %s" % path)
    with contextlib.suppress(ImportError, OSError):
        import km_where
        km_where.remember(path)  # 다른 폴더에서 부탁해도 이 자리를 바로 알게
    if bak:
        print("CONFIG_BACKUP=%s" % bak)
    now = {p: v for p, v in leaves(cfg) if ".".join(p) not in ASKED}
    usual = dict(leaves(DEFAULTS))
    kept = names_of([p for p, v in leaves(old) if now.get(p) == v != usual.get(p)])
    if kept:
        print("CONFIG_KEPT=%s" % kept)
    if broken:
        gone = lost_names(broken.replace(b"\0", b"").decode("utf-8", "replace"), cfg)
        print("CONFIG_NOTE=옛 설정 파일이 깨져 있어 합치지 않고 새로 썼습니다. 옛 파일은 %s 에 그대로 있습니다.%s%s" % (
            bak, " 거기 적혀 있었고 새 파일에는 없는 칸: %s — 필요하면 옮겨 적으세요." % gone if gone else "",
            " 뺀 폴더 목록(excludeDirs)은 /km:index exclude 로 다시 정하세요 — 그 전까지 검색은 그 폴더도 봅니다." if b"excludedirs" in broken.replace(b"\0", b"").lower() else ""))
    left = names_of([p for p, v in now.items() if moved and isinstance(v, str) and (v + "/").startswith(moved.rstrip("/") + "/")])
    if left:
        print("CONFIG_NOTE=노트 폴더가 바뀌었는데 옛 폴더를 가리키는 칸이 남아 있습니다: %s — 새 폴더에 맞는지 보세요." % left)
    if not ob["vaultPath"]:
        print("CONFIG_NOTE=노트 폴더를 정하지 않아 노트는 %s 에 저장됩니다." % local["outputPath"])
    if backups:
        print("CONFIG_NOTE=이 폴더에 옛 설정의 백업이 있습니다: %s%s — 가져오지 않았습니다. 이어 쓰려면 그 파일의 이름을 km-config.json 으로 바꾸고 다시 셋업하세요." % (
            " · ".join(backups[:3]), " 외 %d개" % (len(backups) - 3) if len(backups) > 3 else ""))
    return 0


# ---------- endpoint ----------

USUAL = "http://127.0.0.1:8400"
BY_KM = "_endpoint_by_km"  # KM 이 스스로 적은 주소 — 지금 값과 같을 때만 KM 이 다시 고친다(사용자가 바꾸면 사용자의 것)


def same_address(a, b):
    a, b = (re.sub(r"(?i)^http://localhost(?=[:/]|$)", "http://127.0.0.1", str(x).strip()).rstrip("/").lower() for x in (a, b))
    return a == b


def endpoint(a):
    """서버가 켜진 주소를 /km:search 가 읽는 칸에 적는다. 이미 그 주소를 보고 있으면 아무것도 쓰지 않고 말도 없다."""
    files, done = [], []

    def tell(path):
        files[:] = [f for f in files if f != path]   # 다시 하는 때
        cfg = read_config(path)
        if not same_folder(named(path) or os.path.dirname(path), a.vault):
            return  # 다른 볼트의 설정
        files.append(path)
        spec = at(cfg, "linking", "semantic_adapter")
        if not isinstance(cfg.get("linking") or {}, dict) or not isinstance(spec or {}, dict):
            raise ValueError("linking 칸의 꼴이 다릅니다")
        now = str((spec or {}).get("endpoint") or "")
        by_km = bool(now) and now == (spec or {}).get(BY_KM)
        looks = now or os.environ.get("GRAPHRAG_API_URL") or USUAL
        if same_address(looks, a.api):
            return
        if looks != USUAL and not by_km or now == USUAL and not by_km:
            print("serve: 정해 두신 검색 서버 주소(%s)는 그대로 두었습니다. 지금 켠 서버는 %s 입니다 — 이 서버로 찾으려면 %s 의 linking.semantic_adapter.endpoint 를 이 주소로 바꾸세요" % (looks, a.api, path))
            return
        cfg["linking"] = {**(cfg.get("linking") or {}), "semantic_adapter": {**(spec or {}), "endpoint": a.api, BY_KM: a.api}}
        write_config(path, cfg, a.vault)
        print("serve: /km:search 가 이 주소로 찾도록 설정에 적었습니다 — %s" % path)

    for path in (full(a.config), os.path.join(a.vault, "km-config.json")):
        if not present(path, True) or os.path.realpath(path) in done:
            continue
        done.append(os.path.realpath(path))
        try:
            again(lambda: tell(path))
        except (OSError, ValueError) as e:
            files.append(path)
            print("serve: %s 에 새 주소를 적지 못했습니다(%s). linking.semantic_adapter.endpoint 에 직접 적으세요: %s" % (path, reason(e), a.api))
    if not files and not same_address(os.environ.get("GRAPHRAG_API_URL") or USUAL, a.api):
        print("serve: 이 볼트의 km-config.json 이 없어 주소를 적지 못했습니다. /km:setup 으로 만든 뒤 다시 켜세요: %s" % a.api)
    return 0


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="km-config.json 을 고치는 한 곳")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("setup", help="옛 설정 위에 이번에 답한 것만 바꾼다")
    p.add_argument("--config", default="./km-config.json")
    p.add_argument("--vault", default="", help="노트 폴더(Obsidian 볼트가 아니어도 됨 · 옛 설정에도 없으면 노트는 ./km-notes)")
    p.add_argument("--obsidian", choices=("on", "off"), help="on = Obsidian MCP 로 저장 · off = 그 폴더에 파일로 저장")
    p.add_argument("--notion", choices=("on", "off"))
    p.add_argument("--backup", action="store_true", help="옛 파일의 사본을 남긴다(노트 폴더가 바뀌면 안 붙여도 남김)")
    p = sub.add_parser("endpoint", help="검색 서버가 켜진 주소를 이 볼트의 설정에 적는다")
    p.add_argument("--config", default="./km-config.json")
    p.add_argument("--vault", required=True)
    p.add_argument("--api", required=True)
    p = sub.add_parser("show", help="설정 파일을 화면에 낸다(비밀 값은 ***)")
    p.add_argument("path", nargs="?", default="./km-config.json")
    p = sub.add_parser("search-first", help="답하기 전에 내 노트를 먼저 찾아보게 한다(기본 꺼짐)")
    p.add_argument("want", choices=("on", "off", "status"))
    a = ap.parse_args(argv)
    if a.cmd == "search-first":
        return search_first(a.want)
    if a.cmd == "show":
        return show(a.path)
    if a.cmd == "endpoint":
        return endpoint(a)
    try:
        return again(lambda: setup(a))
    except (OSError, ValueError) as e:
        print("CONFIG=failed %s" % reason(e))
        return 2


if __name__ == "__main__":
    sys.exit(main())
