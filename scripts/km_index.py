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

뺄 폴더 목록의 정본 = 볼트 안 `km-config.json` 의 `search.excludeDirs`(볼트와 함께 다님 — 캐시를 지우거나 새 기기·새 HOME
이어도 목록이 남는다). 색인 안 `db_meta.exclude_dirs` 에도 같은 목록을 적고, 읽을 때는 둘을 합친다(어느 쪽이든 있으면 뺌).
exclude add/remove/clear 는 설정과 색인을 둘 다 고치고 곧바로 다시 짓는다 · rebuild 는 지난번 뺀 폴더를 그대로 다시 빼고,
옛 판처럼 색인에만 목록이 있으면(설정에 키가 없음) 그 목록을 설정으로 옮겨 적는다. 설정 쓰기 = 다른 키 그대로 · 임시 파일 →
바꿔치기 · 못 읽는 설정 파일은 덮어쓰지 않는다(어느 폴더를 빼야 하는지 모르면 exclude 도 rebuild 도 까닭 한 줄과 rc 2 —
색인이 있어도 같다. 그 뒤에 정한 폴더가 색인에는 없을 수 있다). 폴더 이름은 대소문자·NFC·NFD 가 달라도 같은 폴더로 견준다(km_fts5_ws.fold_path).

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
            with open(p, encoding="utf-8-sig") as f:
                cfg = json.load(f)
        except (OSError, ValueError):
            print("설정 파일을 읽지 못함: %s" % p, file=sys.stderr)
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


def current_excludes(fts, db, vault):
    """→ (적힌 그대로의 뺀 폴더 = 볼트 km-config.json search.excludeDirs ∪ 색인 목록, 모르는 까닭) — 검색 대본과 같은 함수(km_fts5_ws.exclude_state)."""
    return fts.exclude_state(vault, db, links=False)


def migrate_to_config(fts, vault, have):
    """옛 판처럼 색인에만 목록이 있으면(설정에 키 없음) 설정으로 옮겨 적는다 → 알림 한 줄 또는 ""."""
    cfg, warn = fts.config_exclude_dirs(vault)
    if warn or not have:
        return ""
    data, _w = fts._read_vault_config(fts.vault_config_path(vault))
    search = (data or {}).get("search")
    if isinstance(search, dict) and "excludeDirs" in search:
        return ""
    err = fts.save_config_exclude_dirs(vault, have)
    if err:
        return "- 뺄 폴더 목록을 설정에 옮겨 적지 못함: %s" % err
    return "- 뺄 폴더 목록을 %s (search.excludeDirs)에 옮겨 적음 — 이제 색인이 없어도 지켜짐" % fts.vault_config_path(vault)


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
        tell_absent(fts, vault)
        if not out["db_exists"]:
            print("→ /km:index rebuild 로 만들 수 있습니다(모델 호출 없음 · Obsidian 안 띄움)")
    return 0


def do_build(fts, vault, db, excludes, fmt, head="", why=""):
    if why:  # 다 넣고 지으면 뺀 폴더가 색인에 들어간다
        why = "어느 폴더를 빼야 하는지 모릅니다. 고친 뒤 다시 하세요: " + why
        print(json.dumps({"error": why, "db_path": db}, ensure_ascii=False) if fmt == "json" else "색인 만들기 실패: " + why)
        return 2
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
        tell_absent(fts, vault)
    return 0


def tell_absent(fts, vault):
    """설정에 적힌 뺄 폴더 가운데 볼트에 없는 것을 한 줄로 — 막지는 않는다(지웠거나 앞으로 만들 폴더일 수 있음)."""
    rows = fts.absent_exclude_lines(vault)
    if rows:
        print("- 볼트에 없는 뺄 폴더 %d줄: %s — 이름을 잘못 적었는지 보세요(%s)" % (len(rows), " · ".join(rows), fts.vault_config_path(vault)))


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
            have, why = current_excludes(fts, db, vault)
            rc = do_build(fts, vault, db, have, "lines", why=why)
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
        have, why = current_excludes(fts, db, vault)
        note = migrate_to_config(fts, vault, have)
        if note and args.format != "json":
            print(note)
        return do_build(fts, vault, db, have, args.format, why=why)

    # exclude
    sub = args.rest[0] if args.rest else "list"
    dirs = args.rest[1:]
    have, why = current_excludes(fts, db, vault)
    cfg_path = fts.vault_config_path(vault)
    if sub == "list":
        if dirs:
            ap.error("exclude list 뒤에는 낱말을 받지 않습니다")
        exists = os.path.isfile(db)
        have = fts.with_link_targets(have, vault)  # 링크인 폴더는 실제 폴더까지 — 검색과 검색 서버가 빼는 그대로
        if args.format == "json":
            out = {"exclude_dirs": have, "db_path": db, "db_exists": exists, "config_path": cfg_path,
                   "config_exclude_dirs": fts.config_exclude_dirs(vault)[0], "index_exclude_dirs": fts.read_exclude_dirs(db)}
            if why:  # 어느 폴더를 빼야 하는지 모를 때만 있는 두 칸
                out.update(config_warning=why, unknown=True)
            print(json.dumps(out, ensure_ascii=False))
        else:
            print("색인에서 뺀 폴더: " + ("알 수 없음 — " + why if why else " · ".join(d + "/" for d in have) if have else "없음"))
            print("- 목록 저장 자리: %s (search.excludeDirs)" % cfg_path)
            tell_absent(fts, vault)
            if not exists:
                print("- 로컬 본문 색인은 아직 없습니다(없어도 검색은 위 목록대로 뺌) — 만들려면 /km:index rebuild")
        return 0
    if sub not in ("add", "remove", "clear"):
        ap.error("exclude 뒤에는 list · add · remove · clear 가운데 하나")
    if sub in ("add", "remove") and not dirs:
        ap.error("exclude %s 뒤에 볼트 기준 폴더를 하나 이상 주세요" % sub)
    if sub == "clear" and dirs:
        ap.error("exclude clear 뒤에는 낱말을 받지 않습니다")
    if why and sub != "clear":  # 지금 목록을 모르면 거기에 더하거나 뺄 수 없다(clear 는 목록을 비우는 것이라 된다 — 파일을 읽을 수 있을 때만)
        print("뺄 폴더를 바꾸지 못함 — 지금 목록을 알 수 없습니다: %s" % why)
        return 2
    try:
        asked = fts.normalize_exclude_dirs(dirs, vault)
    except ValueError as exc:
        print("뺄 폴더를 바꾸지 못함: %s" % exc)
        return 2
    names = lambda dirs: {fts.fold_path(d) for d in dirs}  # 같은 폴더인지는 검색·색인과 같은 규칙으로
    if sub == "add":
        new = fts.merge_exclude_dirs(have, asked)
    elif sub == "remove":
        new = [d for d in have if fts.fold_path(d) not in names(asked)]
    else:
        new = []
    if new or os.path.lexists(cfg_path):
        err = fts.save_config_exclude_dirs(vault, new)
        if err:
            print("뺄 폴더를 바꾸지 못함(설정 저장 실패 · 색인도 그대로): %s" % err)
            return 2
    head = "뺄 폴더 바꿈: %s → %s · 저장 %s · 바뀐 목록으로 색인을 다시 지음" % (
        " · ".join(d + "/" for d in have) or "없음", " · ".join(d + "/" for d in new) or "없음", cfg_path)
    if sub == "remove":
        gone = [d for d in asked if fts.fold_path(d) not in names(have)]
        if gone:
            head += "\n- 원래 빼 두지 않았던 폴더: " + " · ".join(d + "/" for d in gone)
    return do_build(fts, vault, db, new, args.format, head=head)


if __name__ == "__main__":
    raise SystemExit(main())
