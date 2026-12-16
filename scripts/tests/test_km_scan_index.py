#!/usr/bin/env python3
"""1단 확장 훑기(LocalVault.scan) 가 로컬 본문 색인에 짓기 때 적어 둔 노트별 값(notes_scan)을 쓰는지 · 값이 디스크와 같은지.

연습 볼트는 임시 폴더에 직접 만든다. 색인은 임시 폴더에만 짓는다. 네트워크 0 · Obsidian 0.

  ⓐ 색인 값으로 지은 훑기 기록 = 디스크에서 다 읽어 지은 기록(BOM · 256KB 넘음 · 해독 실패 · CRLF · 머리말 속 링크 ·
     머리말 끝 줄이 121~199째 줄 · 점 폴더) · 색인 길은 디스크 읽기 0
  ⓑ 짓기 뒤 고친 노트 · 새 노트 · 지운 노트 = 그 노트만 디스크에서 읽고 기록은 디스크와 같음(역링크도 바로 바뀜)
  ⓒ 표가 없는 옛 색인 = 예전처럼 다 읽음(기록 같음)
  ⓓ 링크 모양 · 크기 상한이 검색 쪽 값과 같음(km_search_guard)
  ⓔ resolve = 목록 전체를 넘기던 예전 풀이와 같은 답(같은 이름 둘 · 경로 꼴 · 별칭 꼴 · 없는 이름)
  ⓕ 최근 수정 보강 = 노트 목록 짓는 시간이 시한을 다 써도 목록을 본다(예전엔 한 장도 안 보고 partial(budget))
"""
import importlib.util
import os
import shutil
import sqlite3
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)


def load(name):
    spec = importlib.util.spec_from_file_location("t_scan_" + name, os.path.join(SCRIPTS, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


STAGE = load("km_cli_stage")
FTS = load("km_fts5_ws")
GUARD = load("km_search_guard")


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data.encode("utf-8") if isinstance(data, str) else data)


def make_vault(base):
    v = os.path.join(base, "vault")
    os.makedirs(os.path.join(v, ".obsidian"))
    write(os.path.join(v, "20-개념", "검색-증강.md"),
          "---\ntype: concept\ntags: [검색, rag/hybrid]\nup: \"[[지도]]\"\naliases:\n  - RAG\n---\n# 검색 증강\n"
          "[[임베딩]] 과 [[10-논문/논문-A|A]] 와 [[임베딩#절]]. #메모\n")
    write(os.path.join(v, "20-개념", "임베딩.md"), "---\ntype: concept\ntags:\n  - 검색\n---\n임베딩. [[검색-증강]]\n")
    write(os.path.join(v, "10-논문", "논문-A.md"), "---\r\ntype: paper\r\nstatus: done\r\n---\r\n논문. [[검색-증강]]\r\n")
    write(os.path.join(v, "10-논문", "임베딩.md"), "같은 이름 다른 폴더. [[지도]]\n")
    write(os.path.join(v, "지도.md"), "﻿---\ntype: map\n---\n[[검색-증강]] [[임베딩]] #지도\n")      # BOM
    write(os.path.join(v, "큰.md"), "[[지도]]\n" + "가" * 100000)                                       # 256KB 넘음
    write(os.path.join(v, "깨짐.md"), b"[[\xff\xfe]] [[\xe9\x9d]]\n")                                    # 해독 실패
    long_fm = "---\n" + "".join("k%d: v\n" % i for i in range(150)) + "type: long\n---\n[[지도]] #긴\n"
    write(os.path.join(v, "긴머리말.md"), long_fm)                                                       # 끝 줄 152째
    for n in (198, 199, 200):  # 닫는 줄이 0부터 센 199째까지면 머리말 · 200째부터는 아님 — 색인 쪽 폭 = front_matter 폭
        body = "---\n" + "".join("k%d: v\n" % i for i in range(n - 1)) + "type: edge%d\n---\n[[지도]]\n" % n
        write(os.path.join(v, "경계%d.md" % n), body)
    write(os.path.join(v, ".숨김", "점.md"), "[[지도]]\n")
    return v


class ScanIndex(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="km-scan-index-")
        self.vault = make_vault(self.base)
        self.db = os.path.join(self.base, "idx", "v.db")
        FTS.build_ws_uni_db(self.vault, self.db)

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def vault_obj(self, db=None):
        L = STAGE.LocalVault(self.vault, load("km_wikilink_resolver"), GUARD, FTS)
        L.index_db = db
        L.reads = []
        orig = L.read

        def counted(rel):
            L.reads.append(rel)
            return orig(rel)
        L.read = counted
        return L

    def both(self):
        disk, idx = self.vault_obj(), self.vault_obj(self.db)
        return disk, disk.scan(())["rows"], idx, idx.scan(())["rows"]

    def test_a_rows_equal_and_no_reads(self):
        disk, ra, idx, rb = self.both()
        self.assertEqual(list(ra), list(rb))
        self.assertEqual(ra, rb)
        self.assertEqual(idx.reads, [])
        self.assertNotIn("큰.md", rb)
        self.assertNotIn("깨짐.md", rb)
        self.assertEqual(rb["긴머리말.md"]["fm"].get("type"), "long")
        fm_end = {n: rb["경계%d.md" % n]["fm"].get("type") for n in (198, 199, 200)}
        self.assertEqual(fm_end, {198: "edge198", 199: None, 200: None})   # front_matter 의 200줄 폭과 색인 쪽 폭이 같음
        self.assertEqual(rb["지도.md"]["fm"].get("type"), "map")       # BOM 벗긴 글의 머리말
        self.assertIn("지도", rb["20-개념/검색-증강.md"]["links"])      # 머리말 속 링크
        self.assertEqual(sorted(disk.backlinks("지도.md")), sorted(idx.backlinks("지도.md")))
        self.assertEqual(idx.tag_search("rag"), disk.tag_search("rag"))
        self.assertEqual(idx.prop_search("type", "concept"), disk.prop_search("type", "concept"))

    def test_b_changed_new_deleted(self):
        p = os.path.join(self.vault, "20-개념", "임베딩.md")
        write(p, "---\ntype: concept\n---\n임베딩 고침. [[논문-A]] #새태그\n")
        t = time.time() + 5
        os.utime(p, (t, t))
        write(os.path.join(self.vault, "새.md"), "새 노트 [[논문-A]]\n")
        os.remove(os.path.join(self.vault, "10-논문", "임베딩.md"))
        disk, ra, idx, rb = self.both()
        self.assertEqual(ra, rb)
        self.assertEqual(sorted(idx.reads), sorted(["20-개념/임베딩.md", "새.md"]))
        self.assertEqual(idx.backlinks("10-논문/논문-A.md"), disk.backlinks("10-논문/논문-A.md"))
        self.assertIn("새.md", idx.backlinks("10-논문/논문-A.md"))
        self.assertEqual(idx.tag_search("새태그"), ["20-개념/임베딩.md"])

    def test_c_old_index_without_table(self):
        con = sqlite3.connect(self.db)
        con.execute("DROP TABLE notes_scan")
        con.commit()
        con.close()
        self.assertIsNone(FTS.load_scan_rows(self.db))
        disk, ra, idx, rb = self.both()
        self.assertEqual(ra, rb)
        self.assertEqual(sorted(idx.reads), sorted(disk.reads))

    def test_d_same_rules_as_guard(self):
        self.assertEqual(FTS.SCAN_WIKILINK.pattern, GUARD.WIKILINK.pattern)
        self.assertEqual(FTS.SCAN_MAX_BYTES, GUARD.MAX_BYTES)
        ok, reason, _ = FTS.validate_db(self.db)
        self.assertTrue(ok, reason)

    def test_e_resolve_same_as_full_list(self):
        L = self.vault_obj()
        ps = L.paths()

        def old(name):
            name = STAGE.nfc((name or "").strip())
            r = L.resolver.resolve_wikilink("same", "x.md", name, ps, True)
            if r.get("status") == "resolved":
                return r["source_note"]
            c = r.get("candidates_before") or []
            return sorted(c, key=lambda q: (q.count("/"), q))[0] if c else ""
        names = ["임베딩", "임베딩.md", "10-논문/임베딩", "20-개념/임베딩", "논문-A", "검색-증강|별칭", "검색-증강#절",
                 "지도", "없는", "../지도", "a//지도", "개념/임베딩", "", "큰"]
        self.assertTrue(L._by_name())
        for n in names:
            self.assertEqual(L.resolve(n), old(n), n)
        self.assertEqual(L.resolve("임베딩"), "10-논문/임베딩.md")    # 같은 이름 둘 → 얕은 경로 · 같은 깊이면 경로 차례(예전과 같음)

    def test_f_fresh_budget_excludes_listing(self):
        p = os.path.join(self.vault, "20-개념", "검색-증강.md")
        t = time.time() + 5
        os.utime(p, (t, t))
        L = self.vault_obj()
        res = L.resolver
        real_inv = res.inventory_vault

        def slow(root):
            time.sleep(0.4)
            return real_inv(root)
        res.inventory_vault = slow
        saved = STAGE.FRESH_BUDGET_S
        STAGE.FRESH_BUDGET_S = 0.2
        try:
            o, st = STAGE.Out(), {}
            a = {"vault_mode": "same", "keywords": "임베딩", "query": "임베딩", "tier1_paths": "", "body_fts_db": self.db}
            STAGE.stage_fresh(o, a, st, L, FTS)
        finally:
            STAGE.FRESH_BUDGET_S = saved
            res.inventory_vault = real_inv
        self.assertEqual(st["fresh"], "ok")
        self.assertEqual(st["fresh_paths"], ["20-개념/검색-증강.md"])


if __name__ == "__main__":
    unittest.main()
