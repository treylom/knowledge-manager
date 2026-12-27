#!/usr/bin/env python3
"""km_index.py — `/km:index` 의 얇은 껍데기: 로컬 본문 색인(SQLite FTS5)을 보고(status)·다시 짓고(rebuild)·뺄 폴더를 정하고(exclude)·그 색인으로 찾는다(search).

모든 일은 곁 대본 `km_fts5_ws.py` 의 재료(validate_db · build_ws_uni_db · normalize_exclude_dirs ·
format_status_lines · format_build_lines · default_db_path)로 한다 — 색인 꼴·자리·뺄 폴더 저장은 그 대본 그대로다.
Obsidian 앱·CLI 를 부르지 않고, 모델도 부르지 않는다. 표준 라이브러리만.

    km_index.py status  [--vault DIR] [--config km-config.json] [--format lines|json]
    km_index.py rebuild [--vault DIR] [--config …] [--format …]
    km_index.py exclude [list | add DIR… | remove DIR… | clear] [--vault DIR] [--config …]
    km_index.py search  --from ask.txt [--vault DIR] [--config …] [--format …]

볼트 찾는 순서: `--vault` → `--config` 로 준 파일들(앞에서부터) → 현재 폴더 `km-config.json` 의
`storage.obsidian.vaultPath`(/km:search 가 읽는 것과 같은 값). 셋 다 없으면 다른 폴더에 셋업한 자리(km_where.py)를 본다 —
status · search 는 아는 볼트가 하나뿐이면 그것을 쓰고, 그 밖에는 자리들을 알려 주며 rc 3.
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

search = 질문 한 줄(파일로만 받음 · 명령에 적지 않음)을 km_fts5_ws.search_ws_uni 에 그대로 넘긴다 — 순위 셈은 여기 없다. 색인 파일만 읽고 볼트를 훑지 않는다.
색인이 없으면 rebuild 를 권하고 끝낸다(rc 0 · 새로 짓지 않음). 어느 폴더를 빼야 하는지 모르면 노트를 하나도 내지 않는다(rc 2).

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
        if not p or not where().present(p, True):
            continue
        try:
            v = config().at(config().read_config(p), "storage", "obsidian", "vaultPath")
        except (OSError, ValueError, RecursionError):
            print("설정 파일을 읽지 못함: %s" % p, file=sys.stderr)
            continue
        if isinstance(v, str) and v.strip():
            return where().named(p), p
    return "", ""


def resolve(args):
    """→ (볼트 절대 경로, 어디서 왔나) · 못 찾으면 ("", "")."""
    if args.vault:
        return where().full(args.vault), "--vault"
    cands = list(args.config or []) + [os.path.join(os.getcwd(), "km-config.json")]
    v, src = vault_from_config(cands)
    if not v and args.action in ("status", "search"):  # 읽기만 하는 둘 — 아는 볼트가 하나뿐이면 그것을 본다(찍는 줄에 볼트가 나온다)
        v, src = where().only_vault(where().elsewhere())
    return (where().full(v), src) if v else ("", "")


def where():
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import km_where
    return km_where


def config():
    where()
    import km_config
    return km_config


def db_for(fts, vault):
    env = os.environ.get("KM_BODY_FTS_DB", "").strip()
    return where().full(env) if env else fts.default_db_path(vault)


def current_excludes(fts, db, vault):
    """→ (적힌 그대로의 뺀 폴더 = 볼트 km-config.json search.excludeDirs ∪ 색인 목록, 모르는 까닭) — 검색 대본과 같은 함수(km_fts5_ws.exclude_state)."""
    return fts.exclude_state(vault, db, links=False)


def migrate_to_config(fts, vault, have, was):
    """옛 판처럼 색인에만 목록이 있으면(설정에 그 칸이 없음 · 비워 둔 [] 은 있는 것) 설정으로 옮겨 적는다 → (알림 한 줄 또는 "", 그 뒤 설정에 적혀 있는 것).

    was = have 를 정하기 앞에 읽은 written_exclude_dirs — 그 뒤에 누가 그 칸을 적었거나 비웠으면 안 적는다."""
    if was is not None or not have:
        return "", was
    data, _w = fts._read_vault_config(fts.vault_config_path(vault))
    search = (data or {}).get("search")
    if isinstance(search, dict) and "excludeDirs" in search:
        return "", was
    err = fts.save_config_exclude_dirs(vault, have, None)
    if err:
        return "- 뺄 폴더 목록을 설정에 옮겨 적지 못함: %s" % err, was
    return "- 뺄 폴더 목록을 %s (search.excludeDirs)에 옮겨 적음 — 이제 색인이 없어도 지켜짐" % fts.vault_config_path(vault), have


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


def do_search(fts, vault, db, ask, fmt):
    """색인으로 찾기 — 순위는 km_fts5_ws.py query 와 같다(같은 함수 · 같은 개수)."""
    skip, why = fts.exclude_state(vault, db)
    ok, reason, meta = fts.validate_db(db)
    if why or not ok:
        said = "어느 폴더를 빼야 하는지 몰라 노트를 보여 주지 않습니다: " + why if why else "색인 파일이 없습니다 — /km:index rebuild 로 먼저 만드세요" if reason == "missing" \
            else "색인을 읽지 못합니다(%s) — /km:index status 로 확인하세요" % reason
        print(json.dumps({"error": said, "db_path": db, "hits": []}, ensure_ascii=False) if fmt == "json" else said)
        return 2 if why or reason != "missing" else 0
    hits = fts.search_ws_uni(db, ask, top_k=10, excludes=skip)
    if fmt == "json":
        print(json.dumps({"db_path": db, "hits": [{"note": p, "score": s, "heading": h, "text": x} for p, s, h, x in hits]}, ensure_ascii=False, indent=2))
        return 0
    flat = lambda s: "".join(c if c.isprintable() else " " for c in s)
    built = fts.index_built_at(db, meta)[0]
    print("로컬 본문 색인에서 %d개를 찾았습니다(맞는 차례)" % len(hits) if hits else "로컬 본문 색인에서 맞는 노트를 찾지 못했습니다 — 낱말을 바꿔 다시 찾아 보세요")
    print("- 볼트: %s · 노트 %s개 · 마지막으로 지은 시각 %s" % (flat(vault), meta.get("note_count", "?"), time.strftime("%Y-%m-%d %H:%M", time.localtime(built)) if built else "모름"))
    for i, (path, _score, heading, text) in enumerate(hits, 1):
        print("%d. %s%s" % (i, flat(path), " § " + flat(heading) if heading else ""))
        if text:
            print("   " + flat(text))
    return 0


def do_build(fts, vault, db, excludes, fmt, head="", why="", put_aside=False, only_ours=False, was=...):
    if why:  # 다 넣고 지으면 뺀 폴더가 색인에 들어간다
        why = "어느 폴더를 빼야 하는지 모릅니다. 고친 뒤 다시 하세요: " + why
        print(json.dumps({"error": why, "db_path": db}, ensure_ascii=False) if fmt == "json" else "색인 만들기 실패: " + why)
        return 2
    try:
        for n in range(3):
            try:
                meta = fts.build_ws_uni_db(vault, db_path=db, exclude_dirs=excludes, put_aside=put_aside, only_ours=only_ours, was=was)
                break
            except fts.ExcludesChanged:   # 다른 창이 뺄 폴더를 바꿨다 — 그 목록으로 다시
                now = fts.written_exclude_dirs(vault)
                if n == 2 or not isinstance(now, list):
                    raise
                left = [] if was is None else [d for d in excludes if fts.fold_path(d) not in {fts.fold_path(w) for w in was if isinstance(w, str)}]   # 색인에만 있던 것
                excludes, was = fts.merge_exclude_dirs(now, left), now
    except (OSError, RuntimeError, ValueError) as exc:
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


def asked(again):
    """기다리는 부탁 → ("auto" 저절로 · "" 사람이 시킴, 그 볼트)."""
    who, _, vault = text_of(again).partition("\n")
    return who, vault.strip()


def text_of(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, ValueError):
        return ""


def start_background(vault, db, auto):
    """auto = 저장한 뒤에 저절로 친 것(--if-exists) — 뒤에서 짓는 쪽에도 넘긴다: 색인을 새로 만들지도 옆에 남기지도 않는다."""
    lock, again, log = refresh_paths(db)
    os.makedirs(os.path.dirname(db), exist_ok=True)
    with where().locked(db):   # 보고 · 부탁을 남기거나 자리를 잡는 것을 한 번에 — 짓는 쪽이 막 끝내는 사이에 남긴 부탁이 사라지지 않는다
        if lock_alive(lock):
            theirs = text_of(lock).partition("\n")[2].strip()
            if theirs and not where().same_folder(theirs, vault):
                print("INDEX_REFRESH=skip(busy) — 이 자리(%s)에 다른 볼트(%s)의 색인을 짓는 중이라 짓지 않습니다. KM_BODY_FTS_DB 를 비우거나 새 파일의 경로로 바꾸세요" % (db, theirs))
                return 0 if auto else 2
            if not auto or not os.path.exists(again):   # 사람이 시킨 것이 하나라도 있으면 그쪽을 따른다
                with open(again, "w", encoding="utf-8") as f:
                    f.write("%s\n%s\n" % ("auto" if auto else "", vault))
            print("INDEX_REFRESH=queued — 이미 색인을 새로 고치는 중이라 끝나면 한 번 더 고칩니다")
            return 0
        _unlink(lock)  # 없거나 죽은 잠금
        if not where().same_folder(asked(again)[1], vault):   # 짓다 끊긴 쪽이 남긴 부탁은 이 볼트의 것일 때만 이어받는다
            _unlink(again)
        with open(lock, "x", encoding="utf-8") as f:
            f.write("\n%s\n" % vault)   # 켠 쪽이 pid 를 적을 때까지 잠금 안이다 — 짓는 쪽은 그 뒤에야 끝낼 수 있다
        cmd = [sys.executable, "-I", "-B", os.path.abspath(__file__), "rebuild", "--vault", vault, "--worker", *(["--if-exists"] if auto else [])]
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
            f.write("%d %d\n%s\n" % (p.pid, int(time.time()), vault))
    print("INDEX_REFRESH=started — 로컬 본문 색인을 뒤에서 새로 고칩니다(기다릴 필요 없음 · 로그 %s)" % log)
    return 0


def not_auto(fts, vault, db):
    """저절로 하는 새로 고침이 손대면 안 되는 때 → 한 줄(색인이 없음 · 못 읽음 · 이 볼트의 것이라고 안 적힘) · 해도 되면 ""."""
    theirs = "색인을 둘 폴더를 열 수 없습니다: %s" % db if where().lost(db) else fts.other_vault(db, vault)
    if theirs:
        return "INDEX_REFRESH=skip(unusable) — " + theirs
    ok, reason, _meta = fts.validate_db(db)
    if ok:
        return ""
    if reason == "missing":
        return "INDEX_REFRESH=skip(missing) — 로컬 본문 색인이 없어 건너뜀(만들려면 /km:index rebuild)"
    return "INDEX_REFRESH=skip(%s) — 색인을 읽지 못해 건너뜀(/km:index status 로 확인)" % reason


def run_worker(fts, vault, db, auto=False):
    lock, again, _log = refresh_paths(db)
    rc, more = 0, True
    with where().locked(db):   # 켠 쪽이 다 적은 뒤에
        mine = text_of(lock)

    def leave():   # 오래 걸려 다른 쪽이 넘겨받은 자리면 그대로 둔다
        if text_of(lock) == mine:
            _unlink(lock)
    try:
        for n in range(WORKER_ROUNDS):
            with where().locked(db):
                if os.path.exists(again):   # 켜는 사이에 온 부탁까지 함께 — 하나라도 사람이 시켰으면 사람이 시킨 것
                    auto = asked(again)[0] == "auto" and (auto or n > 0)
                    _unlink(again)
            skip = not_auto(fts, vault, db) if auto else ""
            if skip:
                print(skip)
            else:
                was = fts.written_exclude_dirs(vault)
                have, why = current_excludes(fts, db, vault)
                rc = do_build(fts, vault, db, have, "lines", why=why, put_aside=not auto, only_ours=auto, was=was)
            with where().locked(db):
                more = n + 1 < WORKER_ROUNDS and os.path.exists(again)
                if not more:   # 부탁이 없는 것을 보고 자리를 비우는 것을 한 번에
                    leave()
                    break
    finally:
        if more:
            leave()
    return rc


def main(argv=None):
    ap = argparse.ArgumentParser(description="/km:index — 로컬 본문 색인(SQLite) 상태·다시 짓기·뺄 폴더")
    ap.add_argument("action", choices=("status", "rebuild", "exclude", "search"))
    ap.add_argument("rest", nargs="*", help="exclude 뒤: list | add DIR… | remove DIR… | clear")
    ap.add_argument("--vault", default="")
    ap.add_argument("--config", action="append", default=None, help="km-config.json 자리(여러 번 · 앞에서부터)")
    ap.add_argument("--from", dest="ask", default="", metavar="FILE", help="search: 질문 한 줄을 적은 파일")
    ap.add_argument("--format", choices=("lines", "json"), default="lines")
    ap.add_argument("--if-exists", action="store_true", help="rebuild: 색인이 이미 있을 때만")
    ap.add_argument("--background", action="store_true", help="rebuild: 뒤에서 짓고 곧바로 돌아옴")
    ap.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if (args.if_exists or args.background or args.worker) and args.action != "rebuild":
        ap.error("--if-exists · --background 는 rebuild 에만 붙습니다")
    if bool(args.ask) != (args.action == "search") or args.action == "search" and args.rest:
        ap.error("질문은 파일에 한 줄로 적어 search --from <파일> 로 줍니다(다른 하위 명령에는 안 붙음)")
    if args.ask:
        try:
            with open(args.ask, encoding="utf-8-sig") as f:
                ask = " ".join(f.read(20000).split())
        except (OSError, ValueError) as exc:
            ap.error("질문 파일을 읽지 못함: %s" % exc)
        if not ask:
            ap.error("질문 파일이 비어 있습니다")

    vault, src = resolve(args)
    if not vault:
        print("볼트 경로를 모릅니다 — /km:setup 으로 km-config.json 을 만들거나 --vault <볼트 폴더> 를 주세요")
        for line in where().lines(where().elsewhere()):
            print("- 셋업한 자리: " + line)
        return 3
    if not os.path.isdir(vault):
        print("볼트 폴더가 없습니다: %s (%s 에서 읽음)" % (vault, src))
        return 3
    fts = load_fts()
    db = db_for(fts, vault)
    theirs = "색인을 둘 폴더를 열 수 없습니다: %s" % db if where().lost(db) else fts.other_vault(db, vault)
    build = args.action == "rebuild" and not args.if_exists or args.action == "exclude" and args.rest[:1] not in ([], ["list"])   # 사람이 짓기를 직접 시켰다
    if theirs and build and fts.whose_index(db, vault)[0] == "unmarked":   # 옆에 남기고 새로 짓는다
        if args.background:
            print("- 어느 볼트의 것인지 적혀 있지 않은 앞 색인은 %s.before-<지은 때> 로 옆에 남깁니다" % db)
        theirs = ""
    if args.if_exists and not args.worker:
        skip = not_auto(fts, vault, db)
        if skip:   # 저장한 뒤에 저절로 치는 줄 — 저장은 잘됐다
            print(skip)
            return 0
    if theirs and not args.if_exists and (build or args.action != "exclude"):   # 무엇도 만들거나 고치기 전에. 뺄 폴더 목록은 말한다 — 그래프를 짓는 쪽이 그 답으로 폴더를 뺀다
        print(json.dumps({"error": theirs, "db_path": db}, ensure_ascii=False) if args.format == "json" else theirs)
        return 2

    if args.action == "search":
        return do_search(fts, vault, db, ask, args.format)

    if args.action == "status":
        if args.rest:
            ap.error("status 뒤에는 낱말을 받지 않습니다")
        return do_status(fts, vault, db, args.format)

    if args.action == "rebuild":
        if args.rest:
            ap.error("rebuild 뒤에는 낱말을 받지 않습니다(뺄 폴더는 exclude add)")
        if args.worker:
            return run_worker(fts, vault, db, args.if_exists)
        if args.background:
            try:
                return start_background(vault, db, args.if_exists)
            except OSError as exc:   # 폴더에 못 씀 · 잠금을 오래 못 잡음
                print("INDEX_REFRESH=error — 뒤에서 짓기를 못 띄움: %s" % exc)
                return 2
        was = fts.written_exclude_dirs(vault)
        have, why = current_excludes(fts, db, vault)
        note, was = migrate_to_config(fts, vault, have, was)
        if note and args.format != "json":
            print(note)
        return do_build(fts, vault, db, have, args.format, why=why, put_aside=not args.if_exists, only_ours=args.if_exists, was=was)

    # exclude
    sub = args.rest[0] if args.rest else "list"
    dirs = args.rest[1:]
    was = fts.written_exclude_dirs(vault)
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
    if new or where().present(cfg_path):
        err = fts.save_config_exclude_dirs(vault, new, was)
        if err:
            print("뺄 폴더를 바꾸지 못함(설정 저장 실패 · 색인도 그대로): %s" % err)
            return 2
        was = new
    head = "뺄 폴더 바꿈: %s → %s · 저장 %s · 바뀐 목록으로 색인을 다시 지음" % (
        " · ".join(d + "/" for d in have) or "없음", " · ".join(d + "/" for d in new) or "없음", cfg_path)
    if sub == "remove":
        gone = [d for d in asked if fts.fold_path(d) not in names(have)]
        if gone:
            head += "\n- 원래 빼 두지 않았던 폴더: " + " · ".join(d + "/" for d in gone)
    return do_build(fts, vault, db, new, args.format, head=head, put_aside=True, was=was)


if __name__ == "__main__":
    raise SystemExit(main())
