#!/usr/bin/env python3
"""test_km_get_images.py — 저장이 그림을 받는 대본(km_get_images.py). 이 컴퓨터의 작은 시험 서버로만 돈다(밖으로 나가지 않음 · 모델 0).

  python3 -I -B scripts/tests/test_km_get_images.py

보는 것: 받는 주소와 안 받는 주소 · 옮겨 간 주소도 다시 보는가 · 크기와 시간 한도 · 그림이 아닌 응답 · 파일 이름을 대본이 짓는가 ·
이미 있는 파일을 덮어쓰지 않는가 · 주소에 든 글자가 그대로 가고 명령으로 돌지 않는가 · 목록 파일이 없거나 틀렸을 때."""
import contextlib
import http.server
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "km_get_images.py")
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 40


def load():
    spec = importlib.util.spec_from_file_location("km_get_images", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Pages(http.server.BaseHTTPRequestHandler):
    seen = []

    def do_GET(self):
        self.seen.append(self.path)
        port = self.server.server_address[1]
        go = {"/moved": "/a.png", "/round": "/round", "/to-inner": "http://inner.example:%d/a.png" % port, "/to-file": "file:///etc/hosts"}.get(self.path)
        if go:
            self.send_response(302)
            self.send_header("Location", go)
            self.end_headers()
            return
        body = {"/page": b"<!doctype html><html><svg></svg></html>", "/big.png": PNG + b"\0" * 3000000, "/edge.png": PNG + b"\0" * ((2 << 20) - len(PNG) + 1), "/logo.svg": b"<?xml version='1.0'?>\n<svg xmlns='http://www.w3.org/2000/svg'/>",
                "/empty.png": b""}.get(self.path, PNG)
        if self.path == "/slow.png":
            time.sleep(4)
        with contextlib.suppress(OSError):
            self.send_response({"/gone.png": 404, "/login.png": 403}.get(self.path, 200))
            self.end_headers()
            self.wfile.write(body)

    def log_message(self, *args):
        pass


class Images(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pages)
        cls.server.daemon_threads = True
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.at = "http://img.example:%d" % cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="km-get-images-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.vault, self.save, self.cwd = (os.path.join(self.tmp, n) for n in ("내 볼트", "save", "일"))
        for d in (self.vault, self.save, self.cwd):
            os.makedirs(d)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.cwd)
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for k in [k for k in os.environ if k.lower().endswith("_proxy")]:
            del os.environ[k]
        self.mod = load()
        self.real_inside = self.mod.inside
        # 시험 서버가 이 컴퓨터에 있으므로 그 자리 하나만 «밖»으로 친다. 이름 풀이도 여기서 정한다.
        self.mod.inside = lambda ip: ip != "127.0.0.1" and self.real_inside(ip)
        self.mod.lookup = lambda host, port: {"img.example": ["127.0.0.1"], "inner.example": ["10.0.0.5"], "both.example": ["127.0.0.1", "10.0.0.5"]}.get(host, [])
        Pages.seen.clear()

    def run_list(self, *images, folder="그래프 검색", extra=()):
        path = os.path.join(self.save, "images.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"folder": folder, "images": [{"from": a, "name": b} for a, b in images]}, f, ensure_ascii=False)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = self.mod.main([path, "--vault", self.vault, *extra])
        self.assertEqual(rc, 0)
        return out.getvalue().splitlines()

    def kept(self):
        return sorted(os.path.relpath(os.path.join(d, n), self.vault) for d, _, files in os.walk(self.vault) for n in files)

    def test_saves_and_names(self):
        with open(os.path.join(self.save, "from-pdf.png"), "wb") as f:
            f.write(PNG + b"pdf")
        got = self.run_list((self.at + "/a.png", "챗봇 vs 에이전트: $(1)"), ("from-pdf.png", "다섯/개념\n"), (self.at + "/logo.svg", ""), (self.at + "/moved", "옮겨 감"))
        where = "Resources/images/그래프-검색/"
        names = [where + n for n in ("01-챗봇-vs-에이전트-1.png", "02-다섯-개념.png", "03-그림.svg", "04-옮겨-감.png")]
        self.assertEqual(got, ["%d. ![[%s]]" % (i, n) for i, n in enumerate(names, 1)] + ["저장 4장 · 못 받은 그림 0장"])
        self.assertEqual(self.kept(), names)
        with open(os.path.join(self.vault, names[1]), "rb") as f:
            self.assertEqual(f.read(), PNG + b"pdf")
        # 다시 돌려도 있던 파일은 그대로 두고 다른 이름으로
        self.assertEqual(self.run_list((self.at + "/a.png", "챗봇 vs 에이전트: $(1)"))[0], "1. ![[%s01-챗봇-vs-에이전트-1-2.png]]" % where)
        self.assertEqual(len(self.kept()), 5)

    def test_not_an_image_too_big_gone_slow(self):
        self.mod.SECONDS = 3
        got = self.run_list(*[(self.at + p, "x") for p in ("/page", "/empty.png", "/gone.png", "/login.png", "/big.png", "/edge.png", "/round", "/slow.png", "/a.png")], extra=("--max-mb", "2"))
        no, big, late = "그림 파일이 아님(로그인이 필요한 주소이거나 다른 종류의 파일)", "너무 큼(한 장에 2MB 까지)", "시간이 모자람(이 그림만 다시 적어 한 번 더)"
        self.assertEqual([x.split(" — ", 1)[-1] for x in got[:-1]], [no, no, "받지 못함(404)", "받지 못함(403 · 로그인이나 권한이 필요함)", big, big, "주소가 너무 여러 번 옮겨 감", "받지 못함(이어지지 않거나 끊김)", late])
        # 노트에 그대로 넣을 줄에는 주소가, 끝 줄에는 까닭마다 몇 장인지가 남는다
        self.assertEqual(got[2], "3. > 못 받은 그림: %s/gone.png — 받지 못함(404)" % self.at)
        self.assertTrue(got[-1].startswith("저장 0장 · 못 받은 그림 9장 — %s 2장 / 받지 못함(404) 1장 / " % no), got[-1])
        self.assertEqual(self.kept(), [])

    def test_only_outside_web_addresses(self):
        port = self.server.server_address[1]
        near = "내 컴퓨터나 집 · 회사 안쪽 주소(내려받은 파일로 주면 넣을 수 있음)"
        for url, why in [(self.at + "/to-inner", near), ("http://inner.example:%d/a.png" % port, near), ("http://both.example:%d/a.png" % port, near),
                         ("http://10.0.0.5/a.png", near), ("http://[::1]:%d/a.png" % port, near), ("http://169.254.169.254/a.png", near),
                         (self.at + "/to-file", "http · https 주소가 아님"), ("file:///etc/hosts", "http · https 주소가 아님"), ("ftp://img.example/a.png", "http · https 주소가 아님"),
                         ("http:///a.png", "http · https 주소가 아님"), ("http://127.1/a.png", "주소를 읽지 못함"), ("http://2130706433/a.png", "주소를 읽지 못함"),
                         ("http://0x7f000001/a.png", "주소를 읽지 못함"), ("http://img.example@10.0.0.5/a.png", near), ("http://me@img.example/a.png", "주소를 읽지 못함"),
                         ("http://img.example:99999/a.png", "주소를 읽지 못함"), ("http://no-such.example/a.png", "사이트를 찾지 못함")]:
            with self.subTest(url=url):
                self.assertEqual(self.run_list((url, "x")), ["1. > 못 받은 그림: %s — %s" % (url, why), "저장 0장 · 못 받은 그림 1장 — %s 1장" % why])
        self.assertEqual(self.run_list(("//inner.example/a.png", "x"))[0], "1. > 못 받은 그림: https://inner.example/a.png — " + near)
        self.assertEqual(sorted(set(Pages.seen)), ["/to-file", "/to-inner"])  # 안쪽으로는 한 번도 가지 않음
        self.assertEqual(self.kept(), [])

    def test_which_places_are_inside(self):
        for ip in ("127.0.0.1", "0.0.0.0", "10.1.2.3", "172.16.0.1", "192.168.0.1", "169.254.1.1", "100.64.0.1", "224.0.0.1", "240.0.0.1", "255.255.255.255",
                   "::", "::1", "fe80::1", "fe80::1%en0", "fc00::1", "fec0::1", "ff02::1", "::ffff:10.0.0.1", "64:ff9b::a00:1", "2002:a00:1::"):
            self.assertTrue(self.real_inside(ip), ip)
        for ip in ("1.1.1.1", "8.8.8.8", "2606:4700:4700::1111", "::ffff:8.8.8.8", "64:ff9b::808:808"):
            self.assertFalse(self.real_inside(ip), ip)

    def test_letters_in_an_address_go_as_they_are(self):
        odd = ["/그림 하나.png", "/image?id=3", "/it's.png", "/a'; touch HIT1; '.png", "/$(touch HIT2).png", "/`touch HIT3`.png", "/a\";touch HIT4;\".png", "/[1-3]{a,b}.png", "/-o HIT5.png", "/a.png?x=1&y=$HOME;touch HIT6"]
        got = self.run_list(*[(self.at + p, "x") for p in odd])
        self.assertEqual(got[-1], "저장 %d장 · 못 받은 그림 0장" % len(odd), got)
        self.assertEqual(len(Pages.seen), len(odd), Pages.seen)  # [1-3] 을 여러 주소로 풀지 않음
        from urllib.parse import unquote
        self.assertEqual([unquote(p) for p in Pages.seen], odd)
        signed = "/a.png?X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential=AB%2F20261222%2Fus-west-2%2Fs3%2Faws4_request&X-Amz-SignedHeaders=host&x-id=GetObject"
        self.run_list((self.at + signed, "x"))
        self.assertEqual(Pages.seen[-1], signed)  # 서명이 든 주소는 이미 바꿔 적은 글자까지 그대로
        self.assertEqual(os.listdir(self.cwd), [])

    def test_local_files_only_beside_the_list(self):
        with open(os.path.join(self.tmp, "밖.png"), "wb") as f:
            f.write(PNG)
        os.symlink(os.path.join(self.tmp, "밖.png"), os.path.join(self.save, "link.png"))
        got = self.run_list(("../밖.png", "x"), (os.path.join(self.tmp, "밖.png"), "x"), ("link.png", "x"), ("없음.png", "x"), ("images.json", "x"))
        self.assertEqual([x.split(" — ", 1)[-1].split("(")[0] for x in got[:-1]], ["images.json 옆에 없는 파일"] * 4 + ["그림 파일이 아님"])
        self.assertEqual(self.kept(), [])

    def test_at_most_fifteen_at_once(self):
        got = self.run_list(*[(self.at + "/a.png", str(i)) for i in range(17)])
        why = "한 번에 15장까지(이 그림만 다시 적어 한 번 더)"
        self.assertEqual(got[-3:], ["%d. > 못 받은 그림: %s/a.png — %s" % (i, self.at, why) for i in (16, 17)] + ["저장 15장 · 못 받은 그림 2장 — %s 2장" % why])

    def test_through_a_proxy(self):
        """바깥 이름을 프록시만 풀 수 있는 망 — 환경 변수의 프록시로 받는다. 안쪽 주소는 그때도 받지 않는다."""
        out = "http://outside.example/a.png"
        self.assertIn("사이트를 찾지 못함", self.run_list((out, "x"))[0])
        os.environ["http_proxy"] = "http://127.0.0.1:%d" % self.server.server_address[1]
        self.assertTrue(self.run_list((out, "x"))[0].startswith("1. ![["))
        self.assertEqual(Pages.seen, [out])
        self.assertIn("회사 안쪽 주소", self.run_list(("http://inner.example/a.png", "x"))[0])
        os.environ["no_proxy"] = "outside.example"
        self.assertIn("사이트를 찾지 못함", self.run_list((out, "x"))[0])
        del os.environ["no_proxy"]
        if os.name == "posix":  # curl 이 안 쓰는 대문자 HTTP_PROXY 만 있으면 프록시가 없는 것과 같다
            os.environ["HTTP_PROXY"] = os.environ.pop("http_proxy")
            self.assertIn("사이트를 찾지 못함", self.run_list((out, "x"))[0])
        self.assertEqual(len(Pages.seen), 1)

    def test_without_curl(self):
        os.environ["PATH"] = self.cwd
        self.assertEqual(self.run_list((self.at + "/a.png", "x")), ["1. > 못 받은 그림: %s/a.png — 이 컴퓨터에 curl 이 없음" % self.at, "저장 0장 · 못 받은 그림 1장 — 이 컴퓨터에 curl 이 없음 1장"])

    def test_cannot_start(self):
        bad = os.path.join(self.save, "bad.json")
        for text in (None, "", "{", "[]", '{"images": [{"name": "x"}]}', '{"images": "x"}'):
            if text is not None:
                with open(bad, "w", encoding="utf-8") as f:
                    f.write(text)
            r = subprocess.run([sys.executable, "-I", "-B", SCRIPT, bad, "--vault", self.vault], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual((r.returncode, r.stdout), (2, ""), text)
            self.assertIn("파일 쓰기 도구로 images.json 에 적은 뒤", r.stderr)
        # 주소를 명령에 바로 적으면 받지 않고 적는 법을 알려 준다
        r = subprocess.run([sys.executable, "-I", "-B", SCRIPT, self.at + "/a.png", "--vault", self.vault], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(Pages.seen, [])
        with open(bad, "w", encoding="utf-8") as f:
            f.write('{"images": []}')
        r = subprocess.run([sys.executable, "-I", "-B", SCRIPT, bad, "--vault", os.path.join(self.tmp, "없는 볼트")], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual((r.returncode, "볼트 폴더가 없음" in r.stderr), (2, True))


if __name__ == "__main__":
    unittest.main()
