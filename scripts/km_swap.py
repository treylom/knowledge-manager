#!/usr/bin/env python3
"""km_swap.py — 사용자의 파일을 바꾸거나 놓는 자리는 모두 여기 하나.

원칙: KM 은 사용자가 열어 둘 수 있는 파일을 지우지도, 그 속을 다시 쓰지도 않는다. Obsidian 이나 편집기는 KM 의 잠금을 모르고,
연 채로 있다가 언제든 다시 쓴다. 그래서 바꿀 때는 새 글을 곁에 다 쓴 뒤 두 파일을 한 번에 서로 바꾸고, 나온 원래 파일은
<볼트>/.km-kept/<시각-아무 글자>/ 에 그대로(같은 파일로) 남긴다. 늦게 저장한 글은 그 파일에 들어간다. KM 은 그것을 지우지 않는다.
서로 바꾸는 기능이 없는 디스크 · 윈도우에서 문서 · 설정 · 태그 지도는 앞 파일을 거기로 옮긴 뒤 빈 자리에 놓는다(in_turn). 어느 길에도 덮는 이름 바꾸기는 없다.

  km_swap.py move  --vault V --new F (--place <자리를 적은 파일> | --to F) [--reform <때>]   다 쓴 노트를 그 자리가 비었을 때만 옮긴다
  km_swap.py state --of F                                                  문서의 지문(없으면 «없음») — 고치기로 하기 앞에 한 번 찍어 둔다
  km_swap.py renew --vault V --new F --to F --was <찍어 둔 지문>             문서를 새 글로 바꾼다. 그때와 달라졌으면(지워졌거나 새로 생긴 것도) 그대로 둔다. 앞 문서는 남긴다
  km_swap.py drafts --vault V --dir D --run R (--show | --yes <지문> | --no)  그 번호의 초안(<문서>.R.new)만: 달라진 곳과 지문을 보임 · 예 = 보여 준 그대로일 때만 바꿈 · 아니오 = 초안을 치워 둠
exit 0 = 됨 · 1 = 못 함(그 자리에 있던 것은 그대로 · 까닭을 말한다). 표준 라이브러리만 · 모델과 망 없음.
"""
from __future__ import annotations

import argparse
import contextlib
import errno
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import time

sys.dont_write_bytecode = True
KEEP = ".km-kept"            # 이름이 점으로 시작하고 안의 파일은 .md 로 끝나지 않는다 → 검색 · 색인 · 그래프 · Obsidian 이 노트로 보지 않는다
_BIN = getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
_CANNOT = {getattr(errno, x, None) for x in ("ENOTSUP", "EOPNOTSUPP", "EINVAL", "ENOSYS", "EXDEV")}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(path) -> bytes | None:
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def fit(stem: str, tail: str) -> str:
    """파일 이름 하나의 길이 한도(255바이트)에 맞춘 이름."""
    while len((stem + tail).encode("utf-8", "surrogateescape")) > 240:
        stem = stem[:-1]
    return stem + tail


def _call(a: str, b: str, mac: int, linux: int) -> bool | None:
    """이름 바꾸기 특수 꼴 → True · False(b 가 있음) · None(이 컴퓨터나 디스크에 없음 — 아무것도 안 바뀜)."""
    import ctypes
    x, y = os.fsencode(a), os.fsencode(b)
    try:
        if sys.platform == "darwin":
            r = ctypes.CDLL(None, use_errno=True).renamex_np(x, y, mac)
        elif sys.platform.startswith("linux"):
            r = ctypes.CDLL(None, use_errno=True).renameat2(-100, x, -100, y, linux)
        else:
            return None
    except (AttributeError, TypeError):
        return None
    if r == 0:
        return True
    e = ctypes.get_errno()
    if e == errno.EEXIST:
        return False
    if e in _CANNOT:
        return None
    raise OSError(e, os.strerror(e), b)


def exchange(a: str, b: str) -> bool | None:
    """두 파일을 한 번에 서로 바꾼다. 이름이 비는 때가 없다."""
    return _call(a, b, 2, 2)


def shift(src: str, dst: str) -> bool | None:
    """src 를 dst 로 옮긴다 — 그 자리가 비었을 때만 → True · False(있음) · None(덮지 않고 옮기는 길이 없는 디스크)."""
    if os.name == "nt":
        try:
            os.rename(src, dst)      # 윈도우의 이름 바꾸기는 있는 파일을 덮지 않는다
            return True
        except FileExistsError:
            return False
    got = _call(src, dst, 4, 1)
    if got is None and not os.path.islink(src):
        was = os.lstat(src).st_ino
        try:
            os.link(src, dst)
        except FileExistsError:
            return False
        except OSError as e:
            if e.errno == errno.ENOENT:
                raise
            return None
        old = os.path.join(os.path.dirname(src), ".km-old-%s" % os.urandom(6).hex())
        os.rename(src, old)          # 아무도 모르는 이름으로 옮겨 놓고 본다 — 그 사이에 편집기가 src 에 새 파일을 놓았으면 그것은 사용자의 글이라 되돌린다
        if os.lstat(old).st_ino != was:
            with contextlib.suppress(FileExistsError):      # 그 이름에 또 저장했으면 사용자가 스스로 덮은 것이다
                os.link(old, src)
        os.unlink(old)               # 이름 하나만 뗀다 — 글은 dst 에(그 사이에 저장한 것은 src 에) 그대로 있다
        return True
    return got


def _write(path: str, data: bytes, mode: int = 0o600) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_APPEND | _BIN, mode)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def dress(new: str, old: str) -> None:
    """새 파일에 앞 파일의 권한 · 색 표시 · 만든 날을 옮긴다. 맥은 셋 다 · 리눅스는 만든 날을 정할 수 없다."""
    if sys.platform == "darwin":
        import ctypes
        if ctypes.CDLL(None, use_errno=True).copyfile(os.fsencode(old), os.fsencode(new), None, 7):   # 7 = 권한 · 시각 · 색 표시
            e = ctypes.get_errno()
            raise OSError(e, os.strerror(e), new)
        born = os.stat(old).st_birthtime
        os.utime(new, (born, born))      # 고친 날을 만든 날로 낮추면 만든 날도 그날이 된다
    else:
        shutil.copystat(old, new)
    os.utime(new)


# ── 남기는 자리 ────────────────────────────────────────────────────
def _top(root: str) -> str:
    """root 안의 남기는 폴더. 본인만 열 수 있고 git 에는 안 들어간다."""
    top = os.path.join(root, KEEP)
    if os.path.islink(top):
        raise OSError(errno.ELOOP, "링크라 쓰지 않습니다", top)
    try:
        os.mkdir(top, 0o700)
    except FileExistsError:
        pass
    mine = os.path.join(top, ".gitignore")
    if (read(mine) or b"").strip() != b"*":      # 디스크가 차서 빈 채로 남은 것도 — 토큰이 든 앞 설정 파일이 git 에 잡히지 않게. KM 이 만든 파일이라 덮는다
        tmp = os.path.join(top, ".gitignore.%s" % os.urandom(4).hex())
        try:
            _write(tmp, b"*\n")
            os.replace(tmp, mine)
        finally:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
    return top


def _side(root: str, folder: str) -> str:
    """남길 폴더 하나를 새로 만든다. root 가 다른 디스크면 그 파일 곁에 — 옮기지 않고 이름만 바꿔야 같은 파일로 남는다."""
    if os.stat(root).st_dev != os.stat(folder).st_dev:
        root = folder
    top = _top(root)
    side = os.path.join(top, time.strftime("%Y%m%d-%H%M%S-") + os.urandom(4).hex())
    os.mkdir(side, 0o700)
    return side


def _note_info(side: str, name: str, path: str, before: bytes | None, after: bytes | None, gap: bool = False) -> None:
    """gap = 앞 파일을 먼저 옮기는 바꾸기(in_turn) — 도중에 꺼지면 그 자리가 비어 있다."""
    _write(os.path.join(side, "info.json"), json.dumps({"file": name, "from": path, "before": digest(before) if before is not None else "",
                                                       "after": digest(after) if after is not None else "", "gap": gap}, ensure_ascii=False).encode("utf-8"))


def _drop(side: str) -> None:
    """바꾸지 못했을 때 우리가 만든 것만 치운다 — 노트 자리에 간 적이 없는 파일들이다."""
    for name in os.listdir(side):
        os.unlink(os.path.join(side, name))
    os.rmdir(side)


_SEEN = {}                   # 남긴 파일 → 이 실행이 마지막으로 본 [크기, 시각, 지문]


def _look(path: str, was: bytes | None = None) -> bytes:
    """남긴 파일의 글. was = 바꾸려던 그 글 — 다르면 그 뒤에 저장된 글이라 아직 말하지 않은 것으로 둔다(다음 changed 가 알린다)."""
    st, data = os.stat(path), read(path) or b""
    _SEEN[path] = [st.st_size, st.st_mtime_ns, digest(data)] if was is None or was == data else [0, 0, digest(was)]
    return data


def told(*kept) -> None:
    """이 남긴 파일의 자리를 사용자에게 말했다 — 우리가 본 글의 크기 · 시각 · 지문을 적어 둔다. 본 뒤에 달라졌으면(말하기 앞이라도) 다음에 changed 가 알린다.
    바꾸다 끊겨 원래 자리가 아직 비어 있으면 적지 않는다 — 채워질 때까지 매번 말한다."""
    for path in kept:
        try:
            info = json.loads(read(os.path.join(os.path.dirname(path), "info.json")) or b"{}")
            if info.get("gap") and not os.path.lexists(info["from"]):
                continue
            mark = json.dumps(_SEEN[path]).encode()
            tmp = os.path.join(os.path.dirname(path), "told.%s" % os.urandom(4).hex())
            _write(tmp, mark)
            os.replace(tmp, os.path.join(os.path.dirname(path), "told"))
        except (OSError, KeyError):  # 못 적으면 다음에 한 번 더 말할 뿐이다
            pass


def cut(path: str) -> str | None:
    """그 자리가 비어 있을 때: 바꾸다 끊겨 빈 것이면 남긴 앞 파일 · 아니면(처음부터 없음 · 사용자가 지움) None. 보기만 한다(km_where.gone 이 설정 파일에 쓴다)."""
    top, name = os.path.join(os.path.dirname(path), KEEP), fit(os.path.basename(path), ".kept")
    try:
        sides = sorted(os.listdir(top), reverse=True)
    except (FileNotFoundError, NotADirectoryError):
        return None
    for side in sides:
        kept = os.path.join(top, side, name)
        if os.path.lexists(kept) and not os.path.lexists(os.path.join(top, side, "told")):
            try:
                gap = json.loads(read(os.path.join(top, side, "info.json")) or b"{}").get("gap")
            except (ValueError, AttributeError):
                gap = True
            if gap:
                return kept
    return None


def changed(*roots) -> list:
    """앞서 남긴 파일 가운데 사용자가 알아야 할 것 → [(말, 그 파일)]. 보기만 한다. 말한 뒤에 told 를 부른다."""
    out, sides = [], []
    for top in dict.fromkeys(os.path.join(os.path.realpath(r), KEEP) for r in roots):
        try:
            sides += [os.path.join(top, n) for n in sorted(os.listdir(top))]
        except OSError:
            pass
    for side in sides:
        try:
            info = json.loads(read(os.path.join(side, "info.json")) or b"{}")
            path = os.path.join(side, os.path.basename(info["file"]))
            st, mark = os.stat(path), json.loads(read(os.path.join(side, "told")) or b"null")
            if mark and mark[:2] == [st.st_size, st.st_mtime_ns]:
                continue
            now = digest(_look(path))
            if mark and mark[2] == now or now == info["after"]:      # after = 우리가 쓴 새 글. 바꾸기 앞에 끊겼으니 원래 파일은 제자리에 있다
                continue
            if mark is None and now == info["before"]:
                if time.time() - os.stat(side).st_mtime < 60:        # 다른 창이 지금 바꾸고 있다
                    continue
                out.append(("앞서 도중에 끊긴 바꾸기에서 나온 원래 파일: %s (원래 자리: %s)" % (path, info["from"]), path))
            else:
                out.append(("바꾼 뒤에 앞 파일에 저장된 글이 있습니다: %s (원래 자리: %s). 두 글을 견주어 보세요" % (path, info["from"]), path))
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            continue
    return out


# ── 정리 한 번의 기록 ──────────────────────────────────────────────
# /km:reform 의 되돌리기(km_reform_run.py)는 이 기록에 있는 것만 되돌린다. 정리만 아는 번호(reform)를 넘긴 바꾸기만 적힌다 — 다른 창의 고침은 섞이지 않는다.
def log_of(root: str, reform: str) -> str:
    return os.path.join(os.path.realpath(root), KEEP, "reform", reform + ".jsonl")


def spot(root: str, path: str) -> str:
    """볼트 기준 자리(/ 로 이음). 볼트 밖이면 OSError."""
    root = os.path.join(os.path.realpath(root), "")
    path = os.path.join(os.path.realpath(os.path.dirname(os.path.abspath(path))), os.path.basename(path))
    if not path.startswith(root):
        raise OSError(errno.EXDEV, "볼트 밖이라 바꾸지 않습니다", path)
    return path[len(root):].replace(os.sep, "/")


def _log(root: str, reform: str, row: dict) -> None:
    """한 줄을 덧붙여 디스크에 다 적힌 뒤에 돌아온다. 앞에도 줄바꿈을 두어, 쓰다 꺼진 줄이 있어도 다음 줄은 온전하다."""
    path = log_of(root, reform)
    if not re.fullmatch(r"[\w-]+", reform) or not os.path.isfile(path) or os.path.exists(path[:-6] + ".closed"):
        raise OSError(errno.ENOENT, "이 번호의 정리 기록이 없거나 이미 되돌리기 시작한 정리라 바꾸지 않습니다", path)
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | _BIN)
    try:
        data = b"\n" + json.dumps(row, ensure_ascii=False).encode("utf-8", "surrogatepass") + b"\n"
        if os.write(fd, data) != len(data):
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC), path)
        os.fsync(fd)
    finally:
        os.close(fd)


@contextlib.contextmanager
def _noted(root: str, reform: str, row: dict):
    """바꾸기 앞에 한 줄(하려는 것), 뒤에 한 줄(된 것). 앞줄을 못 적으면 바꾸지 않는다. 뒷줄을 못 적었으면(꺼짐 · 디스크가 참) 되돌릴 때 디스크를 보고 안다."""
    done = {"ok": False}
    if reform:
        row = {"id": os.urandom(6).hex(), **row}
        _log(root, reform, row)
    yield done
    if reform:
        with contextlib.suppress(OSError):
            _log(root, reform, {"of": row["id"], **done})


# ── 바꾸기 ─────────────────────────────────────────────────────────
def swap(path: str, data: bytes, same, root: str = "", wear=None) -> tuple:
    """파일의 글을 data 로 바꾼다 → (어떻게, 남긴 파일 또는 None). same(글) = 바꾸려던 그 글 그대로인가.

    done    바꿨다(이미 그 글이면 아무것도 안 하고 남긴 것도 없다).
    changed 그 글이 아니라 안 바꿨다. 남긴 파일이 있으면 바꾸는 사이에 저장된 글이다.
    no      링크로 이어진 파일이거나, 서로 바꾸는 기능이 없는 디스크 · 컴퓨터. 원래 파일에 손대지 않았다.
    파일이 없으면 FileNotFoundError. root = 남기는 폴더를 둘 자리(볼트)."""
    folder, base = os.path.realpath(os.path.dirname(os.path.abspath(path))), os.path.basename(path)
    path = os.path.join(folder, base)
    if os.path.islink(path):
        return "no", None
    old = read(path)
    if old is None:
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), path)
    if not same(old):
        return "changed", None
    if old == data:
        return "done", None
    if os.stat(path).st_nlink > 1:           # 바꾸면 이어진 다른 이름은 앞 글로 남는다
        return "no", None
    side = _side(os.path.realpath(root or folder), folder)
    name = fit(base, ".kept")
    mine = os.path.join(side, name)
    try:
        _write(mine, data)
        (wear or dress)(mine, path)
        _note_info(side, name, path, old, data)
    except BaseException:
        _drop(side)
        raise
    try:                                     # 여기부터 mine 은 사용자의 파일일 수 있다
        got = exchange(mine, path)
    except OSError:                          # 안 바뀌었다
        _drop(side)
        raise
    if not got:
        _drop(side)
        return "no", None
    if same(_look(mine)):
        return "done", mine
    if read(path) == data:                   # 마지막으로 본 뒤에 저장된 글이 나왔다 — 제자리로 되돌린다. 그 사이에 또 저장됐으면 그것을 둔다
        exchange(mine, path)
    return "changed", None if _look(mine) == data else mine


def edit(path: str, raw: bytes, new: bytes, root: str, reform: str = "") -> str:
    """노트의 글을 raw 에서 new 로 → 빈 글(됨) 또는 못 고친 까닭. 여러 노트를 한 번에 고치는 스크립트가 부른다(skills/km-batch-python.md). reform = 정리의 번호(되돌릴 기록)."""
    if raw == new:
        return ""
    with _noted(root, reform, {"do": "edit", "path": spot(root, path) if reform else "", "before": digest(raw), "after": digest(new)}) as done:
        how, kept = swap(path, new, lambda b: b == raw, root)
        done.update(ok=how == "done", kept=spot(root, kept) if kept and reform else "")
    if kept:
        told(kept)
    return {"done": "", "no": "이 디스크나 컴퓨터에서는 있는 노트를 안전하게 바꿀 수 없어 그대로 둠",
            "changed": "그 사이에 저장된 노트라 고치지 않음" + (" · 함께 저장된 다른 글: %s" % kept if kept else "")}[how]


def place(path: str, data: bytes, tail: str = "", mode: int = 0o666, wear=None, was: str = "") -> str | None:
    """새 파일을 놓는다 — 그 자리가 비었을 때만 → 놓은 자리 또는 None(이미 있음).

    다 쓴 파일을 덮지 않는 이름 바꾸기나 하드 링크로 한 번에 놓는다. 둘 다 없는 디스크(exFAT 같은 것)에서는 있으면 멈추는 꼴로 그 자리에 쓴다.
    tail 이 있으면 그때 이름 뒤에 아무 글자를 붙인다. 쓰다 멈춰도 그 이름은 지우지 않는다(그 사이에 사용자가 열었을 수 있다) — 그때 난 오류에 half = 그 자리를 붙인다.
    wear(새 파일) = 놓기 앞에 권한 같은 것을 입힌다. was = 그 자리의 앞 글을 남긴 파일 — 쓰는 사이에 그 자리에 저장한 것이 있으면 이것과 함께 말한다."""
    if os.path.lexists(path):
        return None
    folder = os.path.dirname(os.path.abspath(path))
    tmp = os.path.join(folder, ".km-new-%s" % os.urandom(6).hex())
    try:
        _write(tmp, data, mode)
        if wear:
            wear(tmp)
        got = shift(tmp, path)
        if got is None:
            if tail:
                stem, ext = os.path.splitext(os.path.basename(path))
                path = os.path.join(folder, fit(stem, "%s%s" % (tail, os.urandom(3).hex())) + ext)
            try:
                _write(path, data, mode)
                got = True
                if read(path) != data:
                    print("확인해 주세요 — 파일을 놓는 순간에 같은 파일에 저장한 것이 있어 두 글이 섞였을 수 있습니다: %s%s" % (path, " · 앞 글: %s" % was if was else ""), file=sys.stderr)
            except FileExistsError:
                got = False
            except OSError as e:
                e.half = path
                raise
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    return path if got else None


def aside(path: str, root: str, was: bytes | None = None, gap: bool = False) -> str:
    """파일을 지우지 않고 남기는 폴더로 옮긴다(같은 파일) → 옮긴 자리. was = 우리가 아는 그 글(없으면 지금 글) — 그 뒤에 저장된 글이 옮겨졌으면 다음 실행이 알린다."""
    folder, base = os.path.realpath(os.path.dirname(os.path.abspath(path))), os.path.basename(path)
    path = os.path.join(folder, base)
    data = read(path)
    if data is None:
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), path)
    data = data if was is None else was
    side = _side(os.path.realpath(root), folder)
    name = fit(base, ".kept")
    try:
        _note_info(side, name, path, data, None, gap)
        os.rename(path, os.path.join(side, name))      # 방금 만든 폴더 안이라 덮을 것이 없다
    except OSError:
        _drop(side)
        raise
    _SEEN[os.path.join(side, name)] = [0, 0, digest(data)]
    return os.path.join(side, name)


class NotPlaced(OSError):
    """새 글을 놓지 못했다 — strerror 에 까닭과 앞 글이 있는 자리가 있다."""


def _back(kept: str, path: str) -> bool:
    """남긴 파일의 글을 빈 제자리로 → 제자리에 놓였나(그 사이에 다른 문서가 생겼으면 그것을 둔다). 덮지 않고 옮길 수 있으면 같은 파일로, 아니면 새로 쓰고 남긴 파일은 둔다."""
    try:
        got = shift(kept, path)
        if got:
            with contextlib.suppress(OSError):
                _drop(os.path.dirname(kept))
        elif got is None:
            got = place(path, read(kept) or b"", mode=stat.S_IMODE(os.stat(kept).st_mode), wear=lambda new: dress(new, kept)) is not None
        return bool(got)
    except OSError:
        return False


def in_turn(path: str, data: bytes, root: str = "", same=lambda b: True, wear=None) -> tuple:
    """서로 바꿀 수 없는 곳의 바꾸기: 앞 파일을 남기는 폴더로 옮긴 뒤 빈 자리에 새 글을 놓는다 → (done | changed, 남긴 파일 또는 None). 뜻은 swap 과 같다.

    그 사이에 이름이 잠깐 빈다. 못 놓으면 NotPlaced — 그 자리에 다른 문서가 생겼으면 그것을 두고, 비었으면 앞 글을 되놓는다. 덮는 일은 없다."""
    folder = os.path.realpath(os.path.dirname(os.path.abspath(path)))
    path, root = os.path.join(folder, os.path.basename(path)), root or folder
    if os.path.islink(path):
        raise OSError(errno.ELOOP, "링크라 바꾸지 않습니다", path)
    old = read(path)
    if old is None:
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), path)
    if not same(old):
        return "changed", None
    if old == data:
        return "done", None
    room = shutil.disk_usage(folder)
    if room.total and room.free < 2 * len(data) + len(old) + 65536:      # 옮긴 뒤에 자리가 모자라면 그 이름이 빈다(크기를 말하지 않는 디스크면 그냥 한다)
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC), path)
    kept = aside(path, root, old, gap=True)
    try:
        if not same(_look(kept)):            # 마지막으로 본 뒤에 저장된 글이다
            back = _back(kept, path)
            return "changed", kept if os.path.lexists(kept) and not back else None
        if place(path, data, mode=0o600 if wear else stat.S_IMODE(os.stat(kept).st_mode), wear=wear or (lambda new: dress(new, kept)), was=kept):
            return "done", kept
        why = FileExistsError(errno.EEXIST, "그 사이에 다른 문서가 생겨 그것을 두었습니다", path)
    except OSError as e:
        why = e
    except BaseException:
        _back(kept, path)
        raise
    if getattr(why, "half", "") == path:     # 쓰다 만 우리 글을 치운다 — 그 사이에 사용자가 거기에 저장했으면 그것은 제자리로
        with contextlib.suppress(OSError):
            half = aside(path, root, data)
            if data.startswith(_look(half)):
                told(half)
            else:
                _back(half, path)
    _back(kept, path)
    text = why.strerror or type(why).__name__
    if os.path.lexists(kept):
        text += ". 앞 글: %s" % kept
        told(kept)
    raise NotPlaced(why.errno, text, path)


def renew(path: str, data: bytes, root: str, was=...) -> str | None:
    """문서를 새 글로 바꾼다 → 남긴 앞 문서 또는 None. 못 하면 앞 문서를 제자리에 두고 OSError.

    was = 사용자가 보거나 승인한 그 문서의 글 · None = 그때 없던 문서. 그것과 같을 때만 바꾸거나 만든다: 그 사이에 지운 문서를 되살리지도, 생긴 문서를 덮지도 않는다.
    안 주면 지금 한 번 읽은 것을 그것으로 삼는다."""
    if os.path.islink(path):
        raise OSError(errno.ELOOP, "링크라 바꾸지 않습니다", path)
    if was is ...:
        was = read(path)
    if was is None:
        if place(path, data):
            return None
        raise OSError(errno.EBUSY, "그 사이에 문서가 생겨 그것을 두었습니다", path)
    same = lambda b: b == was
    try:
        how, kept = swap(path, data, same, root)
        if how == "no":
            how, kept = in_turn(path, data, root, same)
    except FileNotFoundError:
        raise OSError(errno.EBUSY, "그 사이에 문서가 없어져 다시 만들지 않았습니다", path)
    if how == "changed":
        if kept:
            told(kept)
        raise OSError(errno.EBUSY, "그 사이에 저장된 글이 있어 바꾸지 않았습니다" + (". 함께 저장된 다른 글: %s" % kept if kept else ""), path)
    return kept


def generated(path: str, data: bytes, root: str) -> None:
    """KM 이 만들어 내는 파일(태그 지도 같은 것)을 새로 쓴다. 앞 파일은 남긴다."""
    path, root = os.path.realpath(path), os.path.realpath(root) if root else ""
    if not os.path.exists(path) and place(path, data):
        return
    root = root if root and path.startswith(os.path.join(root, "")) else ""
    was = read(path)
    how, kept = swap(path, data, lambda b: True, root)
    if how == "no":
        try:
            how, kept = in_turn(path, data, root)
        except NotPlaced as e:
            if e.errno != errno.EEXIST:      # 있으면 다른 창이 방금 새로 만든 것이다
                raise
    if kept:
        _look(kept, was)
        told(kept)


# ── 명령 글에서 부르는 것 ───────────────────────────────────────────
def same_name(a: str, b: str) -> bool:
    """대소문자나 한글 자모 꼴만 다른 두 이름이 같은 파일을 가리키나 — 그런 이름 바꾸기는 덮을 것이 없다."""
    import unicodedata
    fold = lambda p: unicodedata.normalize("NFC", os.path.join(os.path.realpath(os.path.dirname(os.path.abspath(p))), os.path.basename(p))).casefold()
    try:
        x, y = os.lstat(a), os.lstat(b)
    except OSError:
        return False
    return (x.st_dev, x.st_ino, fold(a)) == (y.st_dev, y.st_ino, fold(b))


def _new_folders(to: str) -> list:
    """to 를 놓으려면 새로 만들어야 하는 폴더들(깊은 것부터)."""
    out, up = [], os.path.dirname(os.path.abspath(to))
    while not os.path.isdir(up):
        out.append(up)
        up = os.path.dirname(up)
    return out


def make(path: str, data: bytes, root: str, reform: str = "") -> bool:
    """새 노트를 만든다 — 그 자리가 비었을 때만 → 만들었나. 정리가 만드는 목차 노트에 쓴다. reform = 정리의 번호(되돌릴 기록)."""
    folders = _new_folders(path)
    with _noted(root, reform, {"do": "new", "path": spot(root, path) if reform else "", "after": digest(data), "made": [spot(root, d) for d in folders] if reform else []}) as done:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        done["ok"] = place(path, data) is not None
    return done["ok"]


def move(vault: str, new: str, to: str, reform: str = "") -> tuple:
    """파일을 그 자리가 비었을 때만 옮긴다 → (0 또는 1, 한 말). 여러 노트를 옮기는 스크립트도 부른다(skills/km-batch-python.md). 대소문자나 자모 꼴만 바꾸는 것도 된다.
    reform = 정리의 번호 — 되돌릴 수 있게 앞뒤를 적는다."""
    twin = same_name(new, to)
    if os.path.lexists(to) and (not twin or os.path.basename(new) == os.path.basename(to)):
        return 1, "이미 있음 — 다른 이름으로"
    if not reform:
        return _move(vault, new, to, twin)
    try:
        data = read(new)
        if data is None or os.path.islink(new):
            raise OSError(errno.ENOENT, "없거나 링크인 파일", new)
        was = digest(data)
        with _noted(vault, reform, {"do": "move", "path": spot(vault, new), "to": spot(vault, to), "before": was, "after": was, "made": [spot(vault, d) for d in _new_folders(to)]}) as done:
            rc, said = _move(vault, new, to, twin)
            done["ok"] = rc == 0
    except OSError as e:
        return 1, "옮기지 못함: %s" % (e.strerror or type(e).__name__)
    return rc, said


def _move(vault: str, new: str, to: str, twin: bool) -> tuple:
    try:
        if twin:
            os.rename(new, to)       # 같은 파일의 이름만 달리 적는다
            return 0, "저장함"
        os.makedirs(os.path.dirname(os.path.abspath(to)), exist_ok=True)
        got = shift(new, to)
        if got is None:              # 덮지 않고 옮기는 길이 없는 디스크 — 있으면 멈추는 꼴로 새로 쓰고, 초안은 남긴다
            data = read(new)
            if data is None:
                raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), new)
            got = place(to, data) is not None
            if got:
                try:
                    told(aside(new, vault, data))
                except OSError:      # 노트는 놓였다. 초안이 제자리에 남을 뿐이다
                    pass
    except OSError as e:
        return 1, "옮기지 못함: %s" % (e.strerror or type(e).__name__)
    return (0, "저장함") if got else (1, "이미 있음 — 다른 이름으로")


def state(data: bytes | None) -> str:
    """문서의 지문 — 없는 것도 하나의 상태다."""
    return "없음" if data is None else digest(data)[:16]


def _renew(vault: str, data: bytes | None, to: str, was) -> int:
    try:
        if not data:
            raise OSError(errno.ENOENT, "새 글이 없거나 비었습니다", to)
        kept = renew(to, data, vault, was)
    except OSError as e:
        print("그대로 둠: %s (%s)" % (to, e.strerror or type(e).__name__))
        return 1
    print("저장: %s" % to)
    if kept:
        print("사본: %s" % kept)
        told(kept)
    return 0


def _text(path):
    """글(바이트) · 없으면 None · 못 읽으면 까닭(글자)."""
    try:
        return read(path)
    except OSError as e:
        return e.strerror or type(e).__name__


def _rows(folder: str, tail: str) -> list:
    """그 번호의 초안마다 (초안, 문서, 초안의 글, 문서의 글)."""
    names = [os.path.join(folder, n) for n in sorted(os.listdir(folder)) if n.endswith(tail)]
    return [(f, f[:-len(tail)], _text(f), _text(f[:-len(tail)])) for f in names]


def _mark(rows: list) -> str:
    """보여 준 문서들과 초안들의 지문 하나."""
    return digest(json.dumps([[os.path.basename(f)] + [digest(t) if isinstance(t, bytes) else t for t in (new, old)] for f, _, new, old in rows]).encode())[:16]


def _show(rows: list) -> None:
    import difflib
    for _, to, new, old in rows:
        print("── %s 달라진 곳(앞 20줄)" % os.path.basename(to))
        if isinstance(new, str) or isinstance(old, str):
            print(" 읽지 못함: %s" % (old if isinstance(old, str) else new))
            continue
        a, b = ((t or b"").decode("utf-8", "replace").splitlines() for t in (old, new))
        lines = (["(문서가 없음 — 새로 만듦)"] if old is None else []) + list(difflib.unified_diff(a, b, lineterm="", n=0))[2:]
        for x in lines[:20] + (["… 외 %d줄" % (len(lines) - 20)] if len(lines) > 20 else []):
            print(" " + x)                  # 앞에 한 칸 — 문서의 글이 아래의 «지문:» 줄로 읽히지 않는다
    if rows:
        print("지문: %s" % _mark(rows))


def drafts(vault: str, folder: str, run: str, yes: str | None, show: bool) -> int:
    """셋업의 초안. «예»는 화면에 보여 준 글에 대한 답이다 — 그 뒤에 문서나 초안이 하나라도 달라졌으면 아무것도 안 바꾸고 다시 보인다."""
    tail = ".%s.new" % run
    rows = _rows(folder, tail) if re.fullmatch(r"[\w-]+", run) else []
    if show:
        _show(rows)
        return 0
    if not rows:
        print("그 번호의 초안이 없습니다: %s" % run)
        return 1
    if yes is not None and yes != _mark(rows):
        print("보여 드린 뒤에 문서나 초안이 달라져 아무것도 바꾸지 않았습니다. 지금은 이렇게 다릅니다")
        _show(rows)
        return 1
    rc = 0
    for new, to, data, old in rows:
        if yes is not None and (isinstance(data, str) or isinstance(old, str)):
            print("그대로 둠: %s (%s)" % (to, old if isinstance(old, str) else data))
            rc = 1                   # 초안은 제자리에 둔다
            continue
        try:                         # 초안을 먼저 옮겨 쥐고, 쥔 것을 본다 — 보고 나서 치우면 그 사이에 고치거나 거둔 초안을 옛 글로 적용한다
            held = aside(new, vault, data if isinstance(data, bytes) else None)
        except OSError as e:
            if yes is None:
                print("초안을 치우지 못했습니다(지워도 됩니다): %s (%s)" % (new, e.strerror or type(e).__name__))
                continue
            print("그 사이에 초안이 달라지거나 없어져 멈췄습니다: %s (%s)" % (new, e.strerror or type(e).__name__))
            rc = 1
            break
        if yes is None:
            told(held)
            continue
        same = False
        with contextlib.suppress(OSError):
            same = _look(held) == data
        if same and not _renew(vault, data, to, old):      # 보여 준 그 글(없던 문서면 없음)일 때만
            told(held)
            if os.path.lexists(new):
                print("초안을 쓰는 사이에 같은 이름으로 저장된 글이 있어 남겨 두었습니다: %s" % new)
                rc = 1
            continue
        rc = 1
        back = _back(held, new)
        if os.path.lexists(held):
            told(held)
            if not back:
                print("초안은 여기에 있습니다: %s" % held)
        if not same:                 # 보여 드린 초안이 아니다 — 여기서 멈추고 남은 것을 다시 보인다
            print("그 사이에 초안이 달라지거나 없어져 멈췄습니다: %s" % new)
            break
    if yes is None:
        print("초안을 치웠습니다. 원래 문서는 그대로입니다")
    elif rc:                         # 못 바꾼 것만 다시 보인다
        _show(_rows(folder, tail))
    return rc


def main(argv=None) -> int:
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="사용자의 파일을 지우거나 덮지 않고 바꾸기 · 놓기")
    sub = ap.add_subparsers(dest="do", required=True)
    sub.add_parser("state").add_argument("--of", required=True)
    for name in ("move", "renew", "drafts"):
        p = sub.add_parser(name)
        p.add_argument("--vault", required=True)
        if name == "drafts":
            p.add_argument("--dir", required=True)
            p.add_argument("--run", required=True)
            yes = p.add_mutually_exclusive_group(required=True)
            yes.add_argument("--show", action="store_true")
            yes.add_argument("--yes", metavar="지문")
            yes.add_argument("--no", action="store_true")
            continue
        p.add_argument("--new", required=True)
        p.add_argument("--to", required=name == "renew")
        if name == "move":
            p.add_argument("--place")
            p.add_argument("--reform", default="")
        else:
            p.add_argument("--was", required=True, metavar="지문")
    a = ap.parse_args(argv)
    if a.do == "state":
        try:
            print("지문: %s" % state(read(a.of)))
            return 0
        except OSError as e:
            print("읽지 못함: %s (%s)" % (a.of, e.strerror or type(e).__name__))
            return 1
    vault = os.path.abspath(os.path.expanduser(a.vault))
    if a.do == "move":
        to = a.to
        if a.place:
            with open(a.place, encoding="utf-8-sig", newline="") as f:
                rel = f.read().rstrip("\n")
            if not rel.strip() or re.search(r"(^|/)\.", rel.replace("\\", "/") if os.name == "nt" else rel) or os.path.isabs(rel):
                print("볼트 밖이나 숨은 자리 — 다시 적기")
                return 1
            to = os.path.join(vault, rel)
        if not to or not to.endswith(".md"):
            print("이름 끝이 .md 가 아님")
            return 1
        rc, said = move(vault, a.new, to, a.reform)
        print(said)
        return rc
    if a.do == "renew":
        try:
            data, was = read(a.new), read(a.to)
        except OSError:
            data = was = None
        if a.was != state(was):
            print("그대로 둠: %s (%s · 지금 지문: %s)" % (a.to, "찍어 둔 때와 달라졌습니다" if a.was else "찍어 둔 지문이 없습니다", state(was)))
            return 1
        return _renew(vault, data, a.to, was)
    return drafts(vault, a.dir, a.run, a.yes, a.show)


if __name__ == "__main__":
    sys.exit(main())
