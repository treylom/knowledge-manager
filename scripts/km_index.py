#!/usr/bin/env python3
"""km_index.py — `/km:index` 의 얇은 껍데기: 로컬 본문 색인(SQLite FTS5)을 보고(status)·다시 짓고(rebuild)·뺄 폴더를 정한다(exclude).

모든 일은 곁 대본 `km_fts5_ws.py` 의 재료(validate_db · build_ws_uni_db · normalize_exclude_dirs ·
format_status_lines · format_build_lines · default_db_path)로 한다 — 색인 꼴·자리·뺄 폴더 저장은 그 대본 그대로다.
Obsidian 앱·CLI 를 부르지 않고, 모델도 부르지 않는다. 표준 라이브러리만.

    km_index.py status  [--vault DIR] [--config km-config.json] [--format lines|json]
    km_index.py rebuild [--vault DIR] [--config …] [--format …]
    km_index.py exclude [list | add DIR… | remove DIR… | clear] [--vault DIR] [--config …]

볼트 찾는 순서: `--vault` → `--config` 로 준 파일들(앞에서부터) → 현재 폴더 `km-config.json` 의
`storage.obsidian.vaultPath`(/km:search 가 읽는 것과 같은 값). 셋 다 없으면 rc 3 과 안내 한 줄.
색인 파일 자리: 환경값 `KM_BODY_FTS_DB` → 없으면 `km_fts5_ws.default_db_path(볼트)` — `/km:search` 의
Tier 2 대본(`km_cli_stage.py` stage_fts)이 찾는 자리와 같다.

뺄 폴더 목록은 따로 파일을 두지 않고 색인 안 `db_meta.exclude_dirs` 에 둔다(빌드가 이미 적는 자리).
그래서 rebuild 는 지난번 뺀 폴더를 그대로 다시 빼고, exclude add/remove/clear 는 바뀐 목록으로 곧바로 다시 짓는다
(목록과 색인이 어긋날 틈이 없다 · 5,000 노트 합성 볼트에서 짓기 1.0초 실측 — 결과 파일 참조).

저장 명령 끝 자동 갱신(④ · 친절 명세 §3-1 «완료 뒤 백그라운드 자동 갱신»):
    km_index.py rebuild --if-exists --background --vault DIR
  --if-exists  = 색인이 이미 있을 때만 다시 짓는다(없으면 `INDEX_REFRESH=skip(missing)` 한 줄 · 사용자가 만들지 않은
                 색인을 저장 명령이 새로 만들지 않는다 — 처음 만들기는 /km:setup 질문이나 /km:index rebuild).
  --background = 뒤에서 짓고 곧바로 돌아온다(`INDEX_REFRESH=started` · 로그 = 색인 파일 옆 `.refresh.log`).
                 이미 짓는 중이면(잠금 `.refresh.lock` 이 살아 있음) `.refresh.again` 표시만 남기고
                 `INDEX_REFRESH=queued` — 짓던 쪽이 끝난 뒤 한 번 더 짓는다(최대 3회 연달아). 30분 넘은 잠금·죽은 pid 는 넘겨받는다.

rc: 0 = 됨(건너뜀·뒤로 넘김 포함) · 2 = 짓기·읽기 실패(이유 한 줄) · 3 = 볼트를 모름.
"""
import argparse
import importlib.util
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LOCK_STALE_S = 1800
WORKER_ROUNDS = 3


def load_fts():
    spec = importlib.util.spec_from_file_location("km_fts5_ws", os.path.join(HERE, "km_fts5_ws.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def vault_from_config(paths):
    """km-config.json 후보에서 storage.obsidian.vaultPath 를 읽는다(처음 읽힌 값)."""
    for p in paths:
        if not p or not os.path.isfile(p):
            continue
        try:
            with open(p, encoding="utf-8") as f:
                cfg = json.load(f)
        except (OSError, ValueError):
            continue
        v = (((cfg or {}).get("storage") or {}).get("obsidian") or {}).get("vaultPath")
        if isinstance(v, str) and v.strip():
            return os.path.expanduser(v.strip()), p
    return "", ""


def resolve(args):
    """→ (볼트 절대 경로, 어디서 왔나) · 못 찾으면 ("", "")."""
    if args.vault:
        return os.path.abspath(os.path.expanduser(args.vault)), "--vault"
    cands = list(args.config or []) + [os.path.join(os.getcwd(), "km-config.json")]
    v, src = vault_from_config(cands)
    return (os.path.abspath(v), src) if v else ("", "")


def db_for(fts, vault):
    env = os.environ.get("KM_BODY_FTS_DB", "").strip()
    return os.path.abspath(os.path.expanduser(env)) if env else fts.default_db_path(vault)


def current_excludes(fts, db):
    ok, _reason, meta = fts.validate_db(db)
    if not ok or not meta.get("exclude_dirs"):
        return []
    try:
        got = json.loads(meta["exclude_dirs"])
    except ValueError:
        return []
    return [d for d in got if isinstance(d, str)]


# km_fts5_ws 자체 CLI 의 하위 명령 이름은 build 라 그 대본의 안내 글은 «build» 를 가리킨다 — /km:index 사용자에게는
# 이 명령의 낱말(rebuild)로 바꿔 보여 준다(글자만 · 판정·값은 그대로).
_FTS_WORDS = (("build 를 먼저 치세요", "/km:index rebuild 로 먼저 만드세요"),
              ("build 를 다시 치세요", "/km:index rebuild 로 다시 만드세요"))


def index_words(text):
    for a, b in _FTS_WORDS:
        text = text.replace(a, b)
    return text


def do_status(fts, vault, db, fmt):
    ok_fts, info = fts.check_fts5_available()
    ok, reason, meta = fts.validate_db(db)
    out = {
        "fts5_available": ok_fts, "sqlite_info": info, "db_path": db, "db_exists": os.path.isfile(db),
        "valid": ok, "reason": reason, "vault": vault,
        "meta": {k: v for k, v in meta.items() if k != "config_json"},
    }
    if fmt == "json":
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(index_words(fts.format_status_lines(out)))
        print("- 볼트: " + vault)
        if not out["db_exists"]:
            print("→ /km:index rebuild 로 만들 수 있습니다(모델 호출 없음 · Obsidian 안 띄움)")
    return 0


def do_build(fts, vault, db, excludes, fmt, head=""):
    try:
        meta = fts.build_ws_uni_db(vault, db_path=db, exclude_dirs=excludes)
    except (FileExistsError, IsADirectoryError, FileNotFoundError, RuntimeError, ValueError) as exc:
        if fmt == "json":
            print(json.dumps({"error": str(exc), "db_path": db}, ensure_ascii=False))
        else:
            print("색인 만들기 실패: %s" % exc)
        return 2
    if fmt == "json":
        print(json.dumps(meta, ensure_ascii=False, indent=2))
    else:
        if head:
            print(head)
        print(fts.format_build_lines(meta))
    return 0


def refresh_paths(db):
    return db + ".refresh.lock", db + ".refresh.again", db + ".refresh.log"


def _unlink(p):
    try:
        os.unlink(p)
    except FileNotFoundError:
        pass


def lock_alive(lock):
    """잠금이 살아 있나 — 없음·30분 넘음·pid 죽음 = 아님. pid 를 아직 못 적은 새 잠금 = 살아 있음."""
    try:
        age = time.time() - os.stat(lock).st_mtime
    except FileNotFoundError:
        return False
    if age > LOCK_STALE_S:
        return False
    if os.name == "nt":  # 윈도에서 os.kill(pid, 0) 은 살았나 보기가 아니라 끄기다 — 나이로만 본다
        return True
    try:
        with open(lock, encoding="utf-8") as f:
            pid = int(f.read().split()[0])
    except (OSError, ValueError, IndexError):
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def start_background(vault, db):
    lock, again, log = refresh_paths(db)
    os.makedirs(os.path.dirname(db), exist_ok=True)
    if lock_alive(lock):
        open(again, "w").close()
        print("INDEX_REFRESH=queued — 이미 색인을 새로 고치는 중이라 끝나면 한 번 더 고칩니다")
        return 0
    _unlink(lock)  # 없거나 죽은 잠금
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:  # 그 사이 다른 쪽이 잡음
        open(again, "w").close()
        print("INDEX_REFRESH=queued — 이미 색인을 새로 고치는 중이라 끝나면 한 번 더 고칩니다")
        return 0
    os.close(fd)
    cmd = [sys.executable, "-I", "-B", os.path.abspath(__file__), "rebuild", "--vault", vault, "--worker"]
    kw = {"stdin": subprocess.DEVNULL, "stderr": subprocess.STDOUT, "close_fds": True, "cwd": os.path.dirname(db)}
    if os.name == "nt":
        kw["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        kw["start_new_session"] = True
    try:
        with open(log, "w", encoding="utf-8") as lf:
            p = subprocess.Popen(cmd, stdout=lf, **kw)
    except OSError as exc:
        _unlink(lock)
        print("INDEX_REFRESH=error — 뒤에서 짓기를 못 띄움: %s" % exc)
        return 2
    with open(lock, "w", encoding="utf-8") as f:
        f.write("%d %d\n" % (p.pid, int(time.time())))
    print("INDEX_REFRESH=started — 로컬 본문 색인을 뒤에서 새로 고칩니다(기다릴 필요 없음 · 로그 %s)" % log)
    return 0


def run_worker(fts, vault, db):
    lock, again, _log = refresh_paths(db)
    rc = 0
    try:
        for _ in range(WORKER_ROUNDS):
            _unlink(again)
            rc = do_build(fts, vault, db, current_excludes(fts, db), "lines")
            if not os.path.exists(again):
                break
    finally:
        _unlink(lock)
    return rc


def main(argv=None):
    ap = argparse.ArgumentParser(description="/km:index — 로컬 본문 색인(SQLite) 상태·다시 짓기·뺄 폴더")
    ap.add_argument("action", choices=("status", "rebuild", "exclude"))
    ap.add_argument("rest", nargs="*", help="exclude 뒤: list | add DIR… | remove DIR… | clear")
    ap.add_argument("--vault", default="")
    ap.add_argument("--config", action="append", default=None, help="km-config.json 자리(여러 번 · 앞에서부터)")
    ap.add_argument("--format", choices=("lines", "json"), default="lines")
    ap.add_argument("--if-exists", action="store_true", help="rebuild: 색인이 이미 있을 때만")
    ap.add_argument("--background", action="store_true", help="rebuild: 뒤에서 짓고 곧바로 돌아옴")
    ap.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if (args.if_exists or args.background or args.worker) and args.action != "rebuild":
        ap.error("--if-exists · --background 는 rebuild 에만 붙습니다")

    vault, src = resolve(args)
    if not vault:
        print("볼트 경로를 모릅니다 — /km:setup 으로 km-config.json 을 만들거나 --vault <볼트 폴더> 를 주세요")
        return 3
    if not os.path.isdir(vault):
        print("볼트 폴더가 없습니다: %s (%s 에서 읽음)" % (vault, src))
        return 3
    fts = load_fts()
    db = db_for(fts, vault)

    if args.action == "status":
        if args.rest:
            ap.error("status 뒤에는 낱말을 받지 않습니다")
        return do_status(fts, vault, db, args.format)

    if args.action == "rebuild":
        if args.rest:
            ap.error("rebuild 뒤에는 낱말을 받지 않습니다(뺄 폴더는 exclude add)")
        if args.worker:
            return run_worker(fts, vault, db)
        if args.if_exists:
            ok, reason, _meta = fts.validate_db(db)
            if not ok:
                if reason == "missing":
                    print("INDEX_REFRESH=skip(missing) — 로컬 본문 색인이 없어 건너뜀(만들려면 /km:index rebuild)")
                else:
                    print("INDEX_REFRESH=skip(%s) — 색인을 읽지 못해 건너뜀(/km:index status 로 확인)" % reason)
                return 0
        if args.background:
            return start_background(vault, db)
        return do_build(fts, vault, db, current_excludes(fts, db), args.format)

    # exclude
    sub = args.rest[0] if args.rest else "list"
    dirs = args.rest[1:]
    have = current_excludes(fts, db)
    if sub == "list":
        if dirs:
            ap.error("exclude list 뒤에는 낱말을 받지 않습니다")
        exists = os.path.isfile(db)
        if args.format == "json":
            print(json.dumps({"exclude_dirs": have, "db_path": db, "db_exists": exists}, ensure_ascii=False))
        elif not exists:
            print("색인이 아직 없습니다 — 뺄 폴더는 /km:index exclude add <폴더> 로 정하면 그 자리에서 색인을 짓습니다")
        else:
            print("색인에서 뺀 폴더: " + (" · ".join(d + "/" for d in have) if have else "없음"))
        return 0
    if sub not in ("add", "remove", "clear"):
        ap.error("exclude 뒤에는 list · add · remove · clear 가운데 하나")
    if sub in ("add", "remove") and not dirs:
        ap.error("exclude %s 뒤에 볼트 기준 폴더를 하나 이상 주세요" % sub)
    if sub == "clear" and dirs:
        ap.error("exclude clear 뒤에는 낱말을 받지 않습니다")
    try:
        asked = fts.normalize_exclude_dirs(dirs)
    except ValueError as exc:
        print("색인 만들기 실패: %s" % exc)
        return 2
    if sub == "add":
        new = have + [d for d in asked if d not in have]
    elif sub == "remove":
        new = [d for d in have if d not in asked]
    else:
        new = []
    head = "뺄 폴더 바꿈: %s → %s · 바뀐 목록으로 색인을 다시 지음" % (
        " · ".join(d + "/" for d in have) or "없음", " · ".join(d + "/" for d in new) or "없음")
    if sub == "remove":
        gone = [d for d in asked if d not in have]
        if gone:
            head += "\n- 원래 빼 두지 않았던 폴더: " + " · ".join(d + "/" for d in gone)
    return do_build(fts, vault, db, new, args.format, head=head)


if __name__ == "__main__":
    raise SystemExit(main())
