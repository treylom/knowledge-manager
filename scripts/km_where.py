"""km_where.py — km-config.json 이 어디 있는지 아는 한 곳(표준 라이브러리만 · 모델 호출 없음 · 디스크를 훑지 않음).

설정 파일은 셋업한 폴더에 있어서, 다른 폴더에서 부탁하면 «어디 있는지 모름»이 된다. 그때 디스크 전체를 찾으면 몇 분이 걸린다.
여기서는 아래 자리만 차례로 본다(파일이 있는지만 보는 것이라 바로 끝난다).

  1. KM_CONFIG 환경 변수 · 지금 폴더 · CLAUDE_PROJECT_DIR           → here()
  2. 지금 폴더의 위쪽 폴더들(볼트 안의 하위 폴더에서 켠 경우)
  3. 전에 셋업한 자리(셋업이 remember() 로 적어 둔 목록)
  4. Obsidian 이 아는 볼트들의 맨 위 폴더
  5. ~/.config/km/km-config.json                                    → elsewhere()

for_vault() 는 하나를 찾으면 멈추는 here() 와 달리, 아는 자리를 모두 모은 뒤에 그 볼트의 것을 가린다. 위의 자리마다 그 위쪽 폴더도 보고,
Claude Code 를 켠 적이 있는 폴더들(~/.claude.json 의 목록 · 폴더 이름만 읽음)도 본다 — 자리를 적기 전(2.0.5 까지)에 셋업한 폴더의 끔을 놓치지 않게.

쓰는 곳: km_route_detect.py(질문에 자리를 한 줄로 붙임) · km_config.py(show · setup) · km_index.py(status · search) ·
km_search_server.py · km_memory_bank.py · km_deep.py · km_rules_route.py(그 볼트의 설정만 본다 — for_vault()).
"""
import json
import os
import re
import sys

NAME = "km-config.json"


def at(cfg, *keys):
    """cfg 안의 한 칸 · 없으면 None."""
    for k in keys:
        cfg = cfg.get(k) if isinstance(cfg, dict) else None
    return cfg


def full(path, base=""):
    """사람이 준 경로 하나 → ~ 와 상대 경로를 푼 온전한 경로(base = 상대 경로의 시작 · 없으면 지금 폴더). 볼트 · 설정 · 색인의 경로는 모두 여기를 거친다.
    `..` 는 앞의 링크를 풀고 나서 올라간다 — 글자만 지우면(os.path.abspath) A/링크/.. 가 링크가 가리키는 폴더의 위가 아니라 A 가 된다. `..` 가 없으면 os.path.abspath 와 같다.
    full(p) 는 p 와 같은 것을 가리키거나, p 를 못 열면 full(p) 도 못 연다 — `..` 앞이 열리는 폴더가 아니면(끊긴 링크 · 없는 폴더 · 파일 · 고리) `..` 를 남겨 둔다(lost)."""
    path = os.path.expanduser(path)
    path = path if os.path.isabs(path) else os.path.join(base or os.getcwd(), path)
    if os.name == "nt" or not lost(path):   # 윈도우는 스스로 글자만 지운다
        return os.path.abspath(path)
    parts = path.split(os.sep)
    if not os.path.isdir(os.sep.join(parts[:len(parts) - parts[::-1].index(os.pardir)])):
        return path
    out, rest = os.sep, parts
    while rest:
        part = rest.pop(0)
        if part not in ("", os.curdir, os.pardir):
            out = os.path.join(out, part)
        elif part == os.pardir and os.path.islink(out):   # 링크 하나를 가리키는 글자로 바꿔 놓고 다시 올라간다
            to = os.readlink(out)
            out, rest = os.sep if os.path.isabs(to) else os.path.dirname(out), to.split(os.sep) + [part] + rest
        elif part == os.pardir:
            out = os.path.dirname(out)
    return out


def lost(path):
    """full 이 못 푼 경로인가 — `..` 앞이 열리는 폴더가 아니어서 `..` 가 남았다. 이 글자로 위 폴더를 짐작하거나 파일을 만들지 않는다."""
    return os.pardir in path.split(os.sep)


def real_path(path):
    """링크를 다 푼 진짜 자리. 못 푸는 경로는 그대로 — os.path.realpath 는 못 여는 폴더의 `..` 도 글자로 지워 있는 폴더로 되살린다."""
    path = full(path)
    return path if lost(path) else os.path.realpath(path)


def seize(fd):
    """열어 둔 파일이나 폴더에 잠금을 건다 → True · 다른 프로세스가 쥐고 있으면 False · 이 디스크에 잠금이 없으면 None. 프로세스가 어떻게 끝나든 저절로 풀린다."""
    import errno   # 잠금에만 쓰는 것은 여기서 부른다 — 이 파일은 묻는 글마다 뜨는 대본도 읽는다
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except ImportError:
        return None
    except OSError as e:
        return False if e.errno in (errno.EWOULDBLOCK, errno.EAGAIN, errno.EACCES) else None


def lock_elsewhere(path, what=""):
    """폴더나 그 안의 파일에 잠금을 걸 수 없는 디스크일 때 대신 거는 파일 → fd. 자리는 이 계정의 집 폴더 아래 한 곳이고 이름은 폴더의 번호라,
    폴더를 어떻게 부르든 · 창마다 환경값(HOME · TMPDIR · XDG_…)이 달라도 같은 파일이다. 거기에 못 두면 NoLock(부르는 쪽은 쓰지 않는다)."""
    import hashlib
    try:
        at_ = os.stat(os.path.dirname(real_path(path)))
        name = hashlib.sha256(("%s:%s:%s" % (at_.st_dev, at_.st_ino, what)).encode("utf-8", "surrogatepass")).hexdigest()[:16]
        folder = os.path.join(own_home(), ".local", "state", "tofukyung-km", "locks")
        os.makedirs(folder, mode=0o700, exist_ok=True)
        return os.open(os.path.join(folder, name), os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    except (OSError, KeyError) as e:
        raise NoLock("동시에 고치는 것을 막을 잠금을 둘 자리가 없어 쓰지 않았습니다(%s): %s" % (type(e).__name__, path)) from e


def own_home():
    """이 계정의 집 폴더 — 환경값이 아니라 컴퓨터에 적힌 것."""
    if os.name == "nt":
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 40, None, 0, buf) or not buf.value:   # 40 = 사용자 폴더
            raise OSError("사용자 폴더를 모름")
        return buf.value
    import pwd
    return pwd.getpwuid(os.getuid()).pw_dir


class NoLock(OSError):
    """잠금을 못 잡아 쓰지 않았다 — 글에 까닭과 할 일이 있다."""


LOCK_WAIT_S = 30


class locked:
    """with locked(path): — path 를 «다시 보고 바꾸는» 짧은 토막을 한 번에 한 프로세스만 하게 한다. 색인 · 설정 · 셋업한 자리의 목록이 모두 이것을 쓴다.

    그 파일이 든 진짜 폴더 자체에 잠금을 건다: 링크 · 대소문자 · 한글 꼴을 달리 주어도 같은 잠금이고, 잠금 파일이 남지 않는다. 폴더에 걸 수 없으면
    (윈도우 · 잠금이 없는 디스크) lock_elsewhere 의 파일에 건다 — 그때 다른 컴퓨터(집 폴더가 다른 WSL 과 윈도우도)가 같은 디스크에 함께 쓰는 것은 못 막는다.
    30초를 기다려도 못 잡으면 아무것도 안 쓰고 NoLock(OSError). 하나를 쥔 채 또 잡지 않는다(서로 기다리는 일이 없게)."""
    held = False

    def __init__(self, path):
        self.path, self.fd = path, None

    def __enter__(self):
        import time
        if locked.held:
            raise RuntimeError("잠금을 쥔 채 또 잡으려 함: %s" % self.path)
        folder = os.path.dirname(real_path(self.path))
        if os.name != "nt":
            try:
                self.fd = os.open(folder, os.O_RDONLY)
            except OSError:   # 이름만 보이는 폴더
                pass
        try:
            end = time.monotonic() + LOCK_WAIT_S
            while True:
                got = None if self.fd is None else seize(self.fd)
                if got is None:   # 폴더에는 걸 수 없다 → 집 폴더 아래의 파일
                    self.drop()
                    self.fd = lock_elsewhere(self.path)
                    got = seize(self.fd)
                if got:
                    break
                if got is None:
                    raise NoLock("동시에 고치는 것을 막을 잠금을 걸 수 없어 쓰지 않았습니다: %s" % folder)
                if time.monotonic() > end:
                    raise NoLock("다른 창이 이 폴더의 파일을 바꾸고 있어 쓰지 않았습니다: %s — 잠시 뒤에 다시 하세요" % folder)
                time.sleep(0.05)
        except BaseException:
            self.drop()
            raise
        locked.held = True

    def __exit__(self, *_):
        locked.held = False
        self.drop()

    def drop(self):
        fd, self.fd = self.fd, None
        if fd is not None:
            os.close(fd)   # 닫으면 풀린다


class CutOff(OSError):
    """설정 파일을 바꾸다 꺼져 그 자리가 비어 있다 — 글에 앞 설정의 자리와 할 일이 있다. 설정이 없는 것이 아니라 못 읽는 것이다. kept = 남긴 앞 파일."""


def seen(path, opens=False, kind="S_ISREG"):
    """눈에 보이나 → True · False = 정말 없음(그 이름이 없거나 앞이 폴더가 아님) · 그 밖에는 OSError = 알 수 없음(들어갈 수 없는 폴더 · 끊긴 디스크).
    os.path.exists · isfile · isdir · lexists 는 이 셋째를 «없음»이라고 해서, 설정이 있는지 묻는 곳에는 쓰지 않는다. opens = 링크를 따라가 그 끝이 보통 파일(kind)일 때만."""
    import stat
    try:
        mode = (os.stat if opens else os.lstat)(path).st_mode
    except (FileNotFoundError, NotADirectoryError, ValueError):
        return False
    return not opens or getattr(stat, kind)(mode)


def keeps(path):
    """그 파일 곁에 남기는 폴더가 있나 — KM 이 거기서 바꾼 적이 있나. 알 수 없으면 OSError."""
    return seen(os.path.join(os.path.dirname(path) or ".", ".km-kept"), True, "S_ISDIR")


def gone(path):
    """안 보이는 설정 파일 → None = 없음(사용자가 지운 것도) · "" = 다른 창이 바꾸는 중이었고 이제 있음 · 남긴 앞 파일 = 바꾸다 꺼져 비어 있음.

    서로 바꾸는 기능이 없는 디스크 · 윈도우에서는 바꾸는 사이에 이름이 잠깐 빈다(km_swap.in_turn). 그때 «설정 없음»으로 보면 꺼 둔 서버에 묻게 된다.
    그래서 같은 폴더에 .km-kept 가 있으면(거기서 바꾼 적이 있으면) 바꾸는 쪽과 같은 잠금을 쥐고 본 것만 믿는다 — 쥐지 않고 본 «없음»은 몇 번을 보아도 다음 바꾸기의 빈 순간일 수 있다. 못 잡으면 NoLock(OSError) = 모름."""
    path = real_path(path) if os.path.islink(path) else path
    if not keeps(path):
        return None   # 거의 모든 때 — 자리마다 묻는 대본이 많아 여기서 바로 끝낸다
    with still(path):
        return "" if seen(path) else left(path)


def still(path):
    """with still(path): — 그 동안 다른 창이 path 를 바꾸지 않는다(바꾸는 쪽과 같은 잠금 · 이미 쥐고 있으면 그대로)."""
    import contextlib
    return contextlib.nullcontext() if locked.held else locked(path)


def left(path):
    """바꾸다 꺼져 빈 자리의 앞 파일 · 없으면 None. still 안에서 부른다."""
    if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from km_swap import cut
    return cut(path)


def present(path, opens=False):
    """여기에 설정이 있나 — 있는지 보는 곳은 모두 이것 하나다. 지금 있음 · 바꾸는 중 · 막 바꿈 · 바꾸다 꺼짐은 모두 있는 것이다. 알 수 없어도 있는 것으로 본다(읽을 때 못 읽는다).

    먼저 파일이 있는지 따로 보고 없으면 버리는 줄을 두지 않는다 — 이름이 잠깐 빈 순간에 본 «없음»이 끔을 켬으로 만든다(gone). opens = 끊긴 링크와 폴더는 없는 것으로(가리키는 파일이 있어야 하는 곳)."""
    try:
        if seen(path, opens):
            return True
        said = gone(path)
    except OSError:
        return True
    return bool(said) or said == "" and not (opens and os.path.isdir(path))


def raw(path):
    """설정 파일의 글(바이트) · 정말 없으면 None · 그 밖에는 모두 OSError = 모름(바꾸다 꺼져 비어 있으면 CutOff · 끊긴 링크면 FileNotFoundError · 잠금을 못 잡으면 NoLock).
    부르는 쪽은 모름을 켬으로 치지 않는다. 안 보이면 바꾸는 쪽과 같은 잠금을 쥐고 한 번 더 읽는다 — 그때의 «없음»만 없는 것이다."""
    try:
        with open(path, "rb") as f:
            return f.read()
    except (FileNotFoundError, NotADirectoryError):
        spot = real_path(path) if os.path.islink(path) else path
        if keeps(spot):
            with still(spot):
                try:
                    with open(spot, "rb") as f:
                        return f.read()
                except (FileNotFoundError, NotADirectoryError):
                    kept = left(spot)
            if kept:
                e = CutOff("%s 를 바꾸다 꺼져 그 자리가 비어 있습니다. 앞 설정은 %s 에 있습니다. 제자리로 옮긴 뒤 다시 하세요(그 설정이 필요 없으면 그 파일을 지우세요)" % (flat(path), flat(kept)))
                e.kept = kept
                raise e
        if os.path.islink(path):
            raise
        return None


def both(pairs):
    """한 칸을 두 번 적었으면 합친다 — JSON 은 뒤의 것만 남겨, 앞 칸에 적은 끔이 사라진다. 묶음은 안쪽까지, 목록은 이어서.
    값이 다르면 뒤의 것이지만, 빈 값과 켬(true)은 앞에 적은 값을 못 지운다(끔은 끔 · 빈 글자도 켜고 끄는 칸에서는 끔이다)."""
    got = {}
    for k, v in pairs:
        was = got.get(k)
        if isinstance(was, dict) and isinstance(v, dict):
            v = both([*was.items(), *v.items()])
        elif isinstance(was, list) and isinstance(v, list):
            v = was + [x for x in v if x not in was]
        elif isinstance(was, (dict, list)) or v is None or v == "" and was not in (None, True, "true") or v in (True, "true") and was is not None:
            v = was if k in got else v
        got[k] = v
    return got


def vault_of(path):
    """그 설정에 적힌 노트 폴더 — 정말 있는 폴더일 때만(없거나 못 읽으면 "")."""
    got, whole = read_names(path)
    return got[0] if got and whole and os.path.isdir(got[0]) else ""


def here(env=None, cwd=None):
    """이 폴더에서 쓰는 설정 파일 · 없으면 ""."""
    env = os.environ if env is None else env
    cwd = cwd or os.getcwd()
    for p in (env.get("KM_CONFIG"), os.path.join(cwd, NAME), env.get("CLAUDE_PROJECT_DIR") and os.path.join(env["CLAUDE_PROJECT_DIR"], NAME)):
        if p and present(p, True):
            return full(p)
    return ""


def notebooks(env=None):
    """셋업한 자리를 적어 두는 파일 — 맨 앞의 것에 적고, 읽을 때는 모두 본다(XDG_STATE_HOME 을 나중에 정한 사람)."""
    env = os.environ if env is None else env
    states = [env.get("XDG_STATE_HOME"), os.path.join(os.path.expanduser("~"), ".local", "state")]
    return [os.path.join(s, "tofukyung-km", "config-places.json") for s in dict.fromkeys(filter(None, states))]


def claude_lists(env=None):
    """Claude Code 가 켠 폴더를 적는 파일 — CLAUDE_CONFIG_DIR 을 나중에 정했으면 앞의 것도 남아 있다."""
    env = os.environ if env is None else env
    home = os.path.expanduser("~")
    return [os.path.join(d, ".claude.json") for d in dict.fromkeys(filter(None, (env.get("CLAUDE_CONFIG_DIR"), home, os.path.join(home, ".claude"))))]


def load(path):
    """목록 파일 하나 · 파일이 없으면 None(그때만) · 있는데 못 읽거나(끊긴 링크도) 글이 null 이면 OSError 나 ValueError. 같은 칸이 두 번이면 합친다(both)."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            got = json.load(f, object_pairs_hook=both)
        if got is None:
            raise ValueError(path)
        return got
    except (FileNotFoundError, NotADirectoryError):
        if os.path.islink(path):
            raise
        return None
    except RecursionError:
        raise ValueError(path)


MISSED = []      # 이 실행이 자리를 모으다가 다 읽지 못한 목록들. 모을 때 못 읽은 것을 나중에 다시 읽어 «다 읽힌다»고 하지 않게 unread 가 함께 본다


def listed(path, pick, far=False):
    """목록 파일 하나 → (모양이 맞는 항목들, 다 읽었나). pick(맨 위 값) = 항목들, 모양이 틀린 항목은 None.
    틀린 항목이 있어도 나머지는 쓰고, 다 읽지 못했다고 말한다 — 그 항목이 가리키던 자리에 끔이 있을 수 있다. far = 윈도우의 다른 사용자 것(원래 못 여는 것은 넘어간다)."""
    try:
        got = load(path)
        got = [] if got is None else pick(got)
    except PermissionError:
        return [], far
    except (OSError, ValueError, TypeError):
        return [], False
    good = [x for x in got if x]
    return good, len(good) == len(got)


def gather(files, pick):
    """목록 파일들 [(파일, far)] → 항목들. 다 읽지 못한 파일은 MISSED 에 적는다."""
    out = []
    for path, far in files:
        good, whole = listed(path, lambda top: pick(top, far), far)
        out += good
        if not whole:
            MISSED.append(path)
    return out


def table(top, name):
    """맨 위 묶음 안의 묶음 하나 · 안 적혔으면 빈 묶음 · 꼴이 다르면 ValueError."""
    got = top.get(name, {}) if isinstance(top, dict) else None
    if not isinstance(got, dict):
        raise ValueError(name)
    return got


def spot_rows(top, far=False):
    """셋업한 자리들의 목록 → 자리들."""
    if not isinstance(top, list):
        raise ValueError("목록이 아님")
    return [p if isinstance(p, str) and os.path.isabs(p) else None for p in top]


def unread(env=None):
    """자리를 적어 둔 목록 가운데 있는데 다 읽지 못한 파일 · 다 읽히면 "" — 그 안의 자리를 모르니 끔이 있는지도 모른다. 자리를 모을 때와 같은 길로 읽고, 앞서 모으다 못 읽은 것도 친다."""
    remembered(env), claude_folders(env), obsidian_vaults(env)
    bad = MISSED[:1]
    MISSED.clear()
    return "".join(bad)


def remembered(env=None):
    return list(dict.fromkeys(gather([(p, False) for p in notebooks(env)], spot_rows)))


def remember(path):
    """셋업한 자리를 맨 앞에 적는다 — 못 적어도 셋업은 그대로 끝난다. 못 읽는 목록은 덮지 않는다(거기 적힌 자리의 끔을 «없음»으로 만들게 된다)."""
    path, book = full(path), notebooks()[0]
    if lost(path):
        return
    tmp = "%s.%d" % (book, os.getpid())
    try:
        os.makedirs(os.path.dirname(book), mode=0o700, exist_ok=True)
        with locked(book):   # 읽고 · 더하고 · 바꾸는 것을 한 번에 — 두 창의 셋업이 겹쳐도 둘 다 남는다
            if not listed(book, spot_rows)[1]:
                return
            rows = [path] + [p for p in remembered() if p != path]
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
                json.dump(rows, f, ensure_ascii=False, indent=1)
            os.replace(tmp, book)
    except (OSError, ValueError):
        pass


def obsidian_vaults(env=None):
    """Obsidian 이 아는 볼트 폴더들 — 열어 둔 것이 앞."""
    def rows(top, far):
        out = []
        for v in table(top, "vaults").values():
            p = v.get("path") if isinstance(v, dict) else None
            if far and isinstance(p, str) and p[1:2] == ":":
                p = "/mnt/%s/%s" % (p[0].lower(), p[2:].replace("\\", "/").lstrip("/"))
            try:
                far and isinstance(p, str) and seen(os.path.join(p, NAME))
            except PermissionError:      # 윈도우의 다른 사용자 볼트는 원래 못 연다
                continue
            except OSError:
                pass
            out.append((not v.get("open"), p) if isinstance(p, str) and (far and p or os.path.isabs(p)) else None)
        return out
    return [p for _shut, p in sorted(gather(obsidian_lists(env), rows), key=lambda r: r[0])]


def obsidian_lists(env=None):
    """Obsidian 이 볼트를 적는 파일들 → [(파일, WSL 에서 본 윈도우 쪽 것인가)]."""
    env = os.environ if env is None else env
    home = os.path.expanduser("~")
    files = [os.path.join(home, "Library", "Application Support", "obsidian", "obsidian.json"),
             os.path.join(home, ".config", "obsidian", "obsidian.json"),
             os.path.join(home, ".var", "app", "md.obsidian.Obsidian", "config", "obsidian", "obsidian.json")]
    if env.get("APPDATA"):
        files.append(os.path.join(env["APPDATA"], "obsidian", "obsidian.json"))
    users = env.get("KM_WINDOWS_USERS") or ("/mnt/c/Users" if sys.platform.startswith("linux") else "")  # WSL — 윈도우 쪽 Obsidian(환경값은 시험이 다른 폴더로 바꿀 때 쓴다)
    far = []
    if os.path.isdir(users):
        try:
            far = [os.path.join(users, u, "AppData", "Roaming", "obsidian", "obsidian.json") for u in sorted(os.listdir(users))]
        except OSError:
            far = [users]            # 누가 있는지 못 보았다. 권한이 없는 것이면 넘어가고, 다른 까닭이면 못 읽은 목록으로 친다
    return [(f, False) for f in files] + [(f, True) for f in far]


def claude_folders(env=None):
    """Claude Code 를 켠 적이 있는 폴더들 — 폴더 이름만 읽는다."""
    return sorted(set(gather([(p, False) for p in claude_lists(env)], lambda top, far: list(filter(None, table(top, "projects"))))))


def elsewhere(env=None, cwd=None):
    """이 폴더 밖에서 찾은 설정 파일들 → [(파일, 적힌 노트 폴더)] · 같은 파일은 한 번."""
    cwd = full(cwd or os.getcwd())
    cands = ups(cwd) + remembered(env) + [os.path.join(v, NAME) for v in obsidian_vaults(env)] + [os.path.join(os.path.expanduser("~"), ".config", "km", NAME)]
    out, seen = [], set()
    for p in cands:
        if present(p, True) and os.path.realpath(p) not in seen:
            seen.add(os.path.realpath(p))
            out.append((p, vault_of(p)))
    return out


def named(path):
    """그 설정 파일이 스스로 적은 노트 폴더 · 안 적혔으면 "". JSON 이 깨졌으면 글에서 그 칸을 찾는다. 상대 경로는 그 파일의 폴더에서."""
    return (read_names(path)[0] or [""])[-1]


def read_names(path):
    """→ ([적힌 노트 폴더], JSON 이 온전한가). 푸는 법은 값을 읽는 곳과 하나다(both · at) — 같은 칸이 두 번이면 뒤의 것, 빈 값은 앞의 값을 못 지운다.
    깨진 파일은 글에 보이는 것을 모두 준다 — 주석으로 남긴 옛 경로가 어느 것인지 알 수 없다."""
    try:
        text = raw(path)
    except CutOff as e:      # 어느 볼트의 것인지는 남긴 앞 파일로 안다
        try:
            with open(e.kept, "rb") as f:
                text = f.read()
        except OSError:
            return [], False
    except OSError:
        return [], False
    if text is None:
        return [], False
    text = text.replace(b"\0", b"").decode("utf-8-sig", "replace")
    whole = True
    try:
        got = [at(json.loads(text, object_pairs_hook=both), "storage", "obsidian", "vaultPath")]
    except (ValueError, RecursionError):
        got, whole = [], False
        for m in re.finditer(r'"vaultPath"\s*:\s*(?=")', text):
            try:
                got.append(json.JSONDecoder(strict=False).raw_decode(text, m.end())[0])
            except ValueError:
                continue
    out, base = [], os.path.realpath(os.path.dirname(full(path)))
    for p in [p.strip() for p in got if isinstance(p, str) and p.strip()]:
        if sys.platform.startswith("linux") and p[1:3] in (":\\", ":/"):   # WSL — 윈도우 쪽에서 적은 경로
            p = "/mnt/%s/%s" % (p[0].lower(), p[2:].replace("\\", "/").lstrip("/"))
        out.append(full(p, base))
    return out, whole


def same_folder(a, b):
    """같은 폴더인가 — 글자가 아니라 폴더로 본다(링크 · 한글 모아쓰기와 풀어쓰기 · 대소문자)."""
    try:
        return os.path.samefile(a, b)
    except (OSError, ValueError):
        return False


def spots(folder):
    """받은 경로가 서는 자리들 — 적힌 그대로가 맨 앞, 링크를 앞에서부터 하나씩 푼 자리, 다 푼 진짜 자리가 맨 뒤."""
    out = [full(folder)]
    if lost(out[0]):
        return out
    for _ in range(40):
        parts = out[-1].split(os.sep)
        n = next((n for n in range(2, len(parts) + 1) if os.path.islink(os.sep.join(parts[:n]))), 0)
        if not n:
            break
        link = os.sep.join(parts[:n])
        try:
            out.append(full(os.path.join(os.path.dirname(link), os.readlink(link), *parts[n:])))
        except OSError:
            break
    return list(dict.fromkeys([p for p in out if p != os.path.realpath(out[0])] + [os.path.realpath(out[0])]))


def is_vault(folder):
    return os.path.isdir(os.path.join(folder, ".obsidian"))


def climb(folder):
    """그 폴더와 위쪽 폴더들 — 스스로 볼트인 폴더(.obsidian)에서 멈춘다."""
    out = [folder]
    while not lost(folder) and not is_vault(out[-1]) and out[-1] != os.path.dirname(out[-1]):
        out.append(os.path.dirname(out[-1]))
    return out


def roads(folder, files=()):
    """그 폴더는 어느 볼트의 것인가를 정하는 한 곳 → 볼트일 수 있는 폴더들(그 폴더와 위쪽).

    진짜 자리가 볼트 안이면(.obsidian 이 있거나, 아는 설정 파일이 그 위쪽 폴더를 볼트로 적었으면) 그 길만 — 다른 볼트에 있는 링크로 왔어도 링크가 걸린 볼트의 것이 아니다.
    아니면(볼트의 하위 폴더가 볼트 밖을 가리키는 링크인 사람) 링크가 걸린 자리들의 길도 본다."""
    *links, real = spots(folder)
    up = climb(real)
    if is_vault(up[-1]) or any(same_folder(n, f) for p in files for n in read_names(p)[0] for f in up):
        return up
    return up + [f for p in links for f in climb(p)]


def whose(path, vault, mine=None):
    """그 설정 파일은 누구의 것인가 → "이 볼트" · "다른 볼트" · "모두"(볼트가 안 적혔고 어느 볼트에도 안 든 파일). mine = roads(vault)."""
    mine, said = mine or roads(vault, [path]), read_names(path)[0]
    if not said and shut(path):
        return "이 볼트"      # 어느 볼트를 적었는지 모른다. 이 볼트의 끔일 수 있으니 다른 파일의 켬이 이기지 않게 한다
    ours = lambda folder: any(same_folder(f, folder) for f in mine)
    real = [p for p in said if os.path.isdir(p)]
    if real:   # 깨진 파일에 여럿이 보이면 하나만 이 볼트여도 이 볼트의 것(못 읽었으니 묻지 않게 된다)
        return "이 볼트" if any(map(ours, real)) else "다른 볼트"
    spot = os.path.dirname(full(path))
    if not said and same_folder(spot, os.path.join(os.path.expanduser("~"), ".config", "km")):
        return "모두"   # 홈 폴더가 볼트여도
    up = roads(spot)
    if any(same_folder(f, vault) for f in up):
        return "이 볼트"
    near = [f for f in up if is_vault(f)]
    if near:
        return "이 볼트" if any(map(ours, near)) else "다른 볼트"
    return "다른 볼트" if said else "모두"   # 없어진 폴더를 적은 파일은, 볼트 안에 있을 때만 그 볼트의 것(볼트를 옮긴 뒤 · 다른 컴퓨터에서 적은 경로)


def shut(path):
    """있는데 열지 못하는 파일인가(권한 · 끊긴 디스크 · 바꾸는 중). 열리는데 글이 깨진 것은 아니다."""
    try:
        raw(path)
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return False


def of(vault, files):
    """그 파일들 가운데 다른 볼트의 것을 뺀 나머지(볼트를 모르면 그대로)."""
    files = [p for p in files if p]
    vault = full(vault) if vault else ""
    if not os.path.isdir(vault):
        return files
    mine = roads(vault, there(*known_places(vault, more=files)))
    return [p for p in files if whose(p, vault, mine) != "다른 볼트"]


def ups(folder):
    folder = full(folder)
    out, up = [], folder if lost(folder) else os.path.dirname(folder)
    while not lost(up) and up != os.path.dirname(up):
        out.append(os.path.join(up, NAME))
        up = os.path.dirname(up)
    return out


def known_places(vault, env=None, cwd=None, more=()):
    """설정 파일이 있을 수 있는 자리 모두 → (볼트와 셋업한 자리, 지금 폴더 쪽, Claude 를 켠 폴더들). 폴더마다 적힌 경로와 진짜 경로의 위쪽을 다 본다."""
    env = os.environ if env is None else env

    def along(*folders):   # 그 폴더의 것과 그 위쪽 폴더들의 것
        return [p for f in folders if f for s in spots(f) for p in [os.path.join(s, NAME)] + ups(s)]
    return ([env.get("KM_CONFIG")] + along(vault) + remembered(env) + along(*obsidian_vaults(env)),
            along(cwd or os.getcwd(), env.get("CLAUDE_PROJECT_DIR"), os.path.join(os.path.expanduser("~"), ".config", "km")) + list(more),
            along(*claude_folders(env)))


def there(*lists):
    return [p for p in dict.fromkeys(q for x in lists for q in x) if p and present(p)]


def for_vault(vault, env=None, cwd=None, more=()):
    """→ ([이 볼트의 설정 파일], [모든 폴더용 설정 파일]) — 어느 폴더에서 쳐도 같다. 다른 볼트의 파일은 지금 폴더에 있어도 빠진다.
    more = 부른 쪽이 아는 파일들(같이 거른다).

    볼트를 모르거나 그 폴더가 없으면 찾은 파일이 모두 «모든 폴더용»으로 온다."""
    vault = full(vault) if vault else ""
    vault = vault if os.path.isdir(vault) else ""
    known, near, far = known_places(vault, env, cwd, more)
    files = there(known, near, far)
    mine = roads(vault, files) if vault else []
    kinds = {p: whose(p, vault, mine) if vault else "모두" for p in files}

    def pick(kind, order, seen):   # 같은 파일을 두 이름(링크)으로 찾았으면 한 번
        return [p for p in order if kinds.get(p) == kind and not (os.path.realpath(p) in seen or seen.add(os.path.realpath(p)))]
    seen = set()
    return pick("이 볼트", known + far + near, seen), pick("모두", known + near + far, seen)


def only_vault(rows):
    """찾은 설정들이 모두 같은 노트 폴더 하나를 가리키면 (그 폴더, 그 설정 파일) · 아니면 ("", ""). 못 읽은 설정이나 목록이 있으면 하나뿐인지 모른다."""
    named = [(v, p) for p, v in rows if v]
    if unread() or any(not v and not read_names(p)[1] for p, v in rows):
        return "", ""
    return named[0] if named and len({os.path.realpath(v) for v, _p in named}) == 1 else ("", "")


def flat(s):
    """화면과 문맥에 낼 글 — 줄바꿈 같은 제어 글자는 빈칸으로."""
    return "".join(c if c.isprintable() else " " for c in s)


def lines(rows):
    """찾은 자리를 한 줄씩 — «<파일> (볼트 <폴더>)» · 다섯까지."""
    return [flat(p) + (" (볼트 %s)" % flat(v) if v else " (볼트 폴더 안 적힘)") for p, v in rows[:5]]
