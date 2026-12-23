#!/usr/bin/env python3
"""km_get_images.py — 노트에 넣을 그림을 볼트의 Resources/images/<주제>/ 에 모은다. 그림 주소는 명령에 적지 않고 파일로만 받는다.

  km_get_images.py <images.json 자리> --vault V [--max-mb 20]

images.json = {"folder": "주제 이름", "images": [{"from": "https://…  또는 images.json 옆 파일의 상대 경로", "name": "그림 설명"}, …]}
- 주소는 http · https 만. 내 컴퓨터나 집 · 회사 안쪽을 가리키는 주소는 받지 않고, 옮겨 간 주소(5번까지)도 매번 다시 본다. 환경 변수로 정한 프록시는 그대로 쓴다.
- 한 장에 --max-mb, 한 번에 15장, 모두 80초까지(사이트 이름을 푸는 시간은 빼고). 그림(png · jpg · gif · webp · svg · bmp · avif)이 아니면 저장하지 않는다.
- 파일 이름은 여기서 짓는다(번호-설명.확장자 · 글자와 숫자와 - 만). 이미 있는 파일은 덮어쓰지 않는다.
그림마다 노트에 넣을 한 줄 — «![[Resources/images/…]]» 나 «> 못 받은 그림: 주소 — 까닭». 끝에 «저장 N장 · 못 받은 그림 M장 — 까닭» 한 줄.
exit 0 = 끝까지 봄 · 2 = 시작 못 함(목록 파일이나 볼트가 없음). 표준 라이브러리와 curl 만 쓴다(파이썬 3.9 이상).
"""
import argparse
import collections
import functools
import ipaddress
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import unicodedata
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import getproxies_environment, proxy_bypass_environment

MAX_IMAGES, MAX_HOPS, SECONDS = 15, 5, 80
NAT64 = ipaddress.ip_network("64:ff9b::/96")


class Skip(Exception):
    pass


def too_big(limit):
    return Skip("너무 큼(한 장에 %gMB 까지)" % (limit / (1 << 20)))


def inside(text):
    """밖에서 누구나 볼 수 있는 자리가 아니면 True(이 컴퓨터 · 집이나 회사 안쪽 · 예약된 대역)."""
    ip = ipaddress.ip_address(text.split("%")[0])
    if ip.version == 6:
        ip = ip.ipv4_mapped or ip.sixtofour or (ipaddress.ip_address(int(ip) & 0xFFFFFFFF) if ip in NAT64 else ip)
    return not ip.is_global or ip.is_multicast or getattr(ip, "is_site_local", False)


def by_proxy(scheme, host):
    """curl 이 프록시로 보낼 주소인가 — 그런 망에서는 바깥 이름을 이 컴퓨터가 아니라 프록시가 푼다."""
    env = getproxies_environment()
    if not os.environ.get("http_proxy"):
        env.pop("http", None)  # curl 은 대문자로만 적은 HTTP_PROXY 를 쓰지 않는다
    return bool(env.get(scheme) or env.get("all")) and not proxy_bypass_environment(host)


@functools.lru_cache(None)
def lookup(host, port):
    try:
        return sorted({x[4][0] for x in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)})
    except OSError:
        return []


def check(url):
    """받아도 되는 주소인지 보고 (뜯어서 다시 지은 주소, 본 자리로만 가게 하는 curl 인자)를 돌려준다."""
    try:
        u = urlsplit(url.strip())
        host, port = (u.hostname or "").rstrip("."), u.port or (443 if u.scheme == "https" else 80)
        if ":" not in host:
            host = host.encode("idna").decode("ascii").lower()
        if u.scheme not in ("http", "https") or not host:
            raise Skip("http · https 주소가 아님")
        pin = []
        if ":" in host or re.fullmatch(r"0x[0-9a-f]*|\d+", host.rsplit(".", 1)[-1]):
            ips = [str(ipaddress.ip_address(host))]  # 숫자로 적은 주소는 정식 꼴만
        elif "@" in u.netloc or not re.fullmatch(r"[a-z0-9._-]+", host):
            raise ValueError
        else:
            ips = lookup(host, port)
            pin = ["--resolve", "%s:%d:%s" % (host, port, ",".join("[%s]" % i if ":" in i else i for i in ips))] if ips else []
    except ValueError:
        raise Skip("주소를 읽지 못함")
    if not ips and not by_proxy(u.scheme, host):
        raise Skip("사이트를 찾지 못함")
    if any(inside(i) for i in ips):
        raise Skip("내 컴퓨터나 집 · 회사 안쪽 주소(내려받은 파일로 주면 넣을 수 있음)")
    keep = "/%:!$&'()*+,;=~@?"
    return "%s://%s:%d%s%s" % (u.scheme, "[%s]" % host if ":" in host else host, port, quote(u.path or "/", safe=keep[:-1]),
                               "?" + quote(u.query, safe=keep) if u.query else ""), pin


def fetch(url, limit, until):
    if not shutil.which("curl"):
        raise Skip("이 컴퓨터에 curl 이 없음")
    for _ in range(MAX_HOPS + 1):
        url, pin = check(url)
        left = int(until - time.monotonic())
        if left < 1:
            raise Skip("시간이 모자람(이 그림만 다시 적어 한 번 더)")
        with subprocess.Popen(["curl", "-q", "-g", "-s", "--proto", "=http,https", "--connect-timeout", "10", "--max-time", str(min(30, left)),
                               "-w", "\n%{http_code} %{redirect_url}"] + pin + [url], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as p:
            data = p.stdout.read(limit + 9000)
            if len(data) >= limit + 9000:
                p.kill()
                raise too_big(limit)
        body, _, tail = data.rpartition(b"\n")
        code, _, go = tail.decode("utf-8", "replace").partition(" ")
        if p.returncode:
            raise Skip("받지 못함(이어지지 않거나 끊김)")
        if code in ("301", "302", "303", "307", "308") and go:
            url = urljoin(url, go)
        elif code != "200":
            raise Skip("받지 못함(%s%s)" % (code, " · 로그인이나 권한이 필요함" if code in ("401", "403") else ""))
        elif len(body) > limit:
            raise too_big(limit)
        else:
            return body
    raise Skip("주소가 너무 여러 번 옮겨 감")


def local(base, name, limit):
    full = os.path.realpath(os.path.join(base, name))
    if not full.startswith(os.path.realpath(base) + os.sep) or not os.path.isfile(full):
        raise Skip("images.json 옆에 없는 파일")
    if os.path.getsize(full) > limit:
        raise too_big(limit)
    with open(full, "rb") as fh:
        return fh.read()


def kind(data):
    for mark, ext in ((b"\x89PNG\r\n\x1a\n", ".png"), (b"\xff\xd8\xff", ".jpg"), (b"GIF8", ".gif")):
        if data.startswith(mark):
            return ext
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data[4:12] in (b"ftypavif", b"ftypavis"):
        return ".avif"
    if data[:2] == b"BM" and data[6:10] == bytes(4):
        return ".bmp"
    head = data[:4000].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if head.startswith((b"<svg", b"<?xml", b"<!--", b"<!doctype svg")) and b"<svg" in head and b"<html" not in head:
        return ".svg"
    raise Skip("그림 파일이 아님(로그인이 필요한 주소이거나 다른 종류의 파일)")


def slug(text, other):
    return re.sub(r"[\W_]+", "-", unicodedata.normalize("NFC", str(text or ""))).strip("-")[:60].strip("-") or other


def save(vault, folder, stem, data):
    ext, n = kind(data), 1
    os.makedirs(os.path.join(vault, folder), exist_ok=True)
    while True:
        rel = "%s/%s%s%s" % (folder, stem, "-%d" % n if n > 1 else "", ext)
        try:
            with open(os.path.join(vault, rel), "xb") as fh:
                fh.write(data)
            return rel
        except FileExistsError:
            n += 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="그림 목록 파일을 읽어 볼트에 저장(주소는 파일로만)")
    ap.add_argument("list", help="images.json 의 자리(그림 주소가 아님)")
    ap.add_argument("--vault", required=True)
    ap.add_argument("--max-mb", type=float, default=20)
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    vault, base = os.path.abspath(os.path.expanduser(args.vault)), os.path.dirname(os.path.abspath(args.list))
    try:
        with open(args.list, encoding="utf-8-sig") as fh:
            plan = json.load(fh)
        items = [(str(x["from"]).strip(), x.get("name")) for x in plan["images"]]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        print("시작 못 함: 목록 파일을 읽지 못함. 그림 주소는 명령에 적지 않고, 파일 쓰기 도구로 images.json 에 적은 뒤 그 파일의 자리를 넘긴다", file=sys.stderr)
        return 2
    if not os.path.isdir(vault):
        print("시작 못 함: 볼트 폴더가 없음", file=sys.stderr)
        return 2
    folder, limit, until, missed = "Resources/images/" + slug(plan.get("folder"), "그림"), int(args.max_mb * (1 << 20)), time.monotonic() + SECONDS, collections.Counter()
    for i, (src, name) in enumerate(items, 1):
        src = "https:" + src if src.startswith("//") else src
        try:
            if i > MAX_IMAGES:
                raise Skip("한 번에 %d장까지(이 그림만 다시 적어 한 번 더)" % MAX_IMAGES)
            data = fetch(src, limit, until) if re.match(r"[a-z][a-z0-9+.-]+:", src, re.I) else local(base, src, limit)
            print("%d. ![[%s]]" % (i, save(vault, folder, "%02d-%s" % (i, slug(name, "그림")), data)))
        except (Skip, OSError) as e:
            why = str(e) if isinstance(e, Skip) else e.strerror or "파일을 쓰지 못함"
            missed[why] += 1
            print("%d. > 못 받은 그림: %s — %s" % (i, "".join(c if c.isprintable() else " " for c in src)[:1500], why))
    lost = sum(missed.values())
    print("저장 %d장 · 못 받은 그림 %d장%s" % (len(items) - lost, lost, " — " + " / ".join("%s %d장" % x for x in missed.items()) if lost else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
