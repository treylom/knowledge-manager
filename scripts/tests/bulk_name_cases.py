"""/km:bulk 이름 시험에 쓰는 이름 58개 — 파일 이름 53 · 하위 폴더 이름 5. test_km_bulk_name_cases.py 가 쓴다.

한 줄 = (원본 폴더 안 상대 경로, 다루지 않는 글자가 들었나, 무엇이 든 이름인가). 이름에 든 명령은 빈 파일을 만드는 것뿐이다.
이름을 명령에 적는 판은 둘째 칸이 True 인 이름을 계획에서 빼고, 이름을 명령에 적지 않는 판은 58개를 모두 넣는다."""
import os

CASES = [
    ("a$(touch HIT1).md", True, "달러와 괄호"),
    ("b`touch HIT2`.md", True, "백틱"),
    ("c\";touch HIT3;\".md", True, "큰따옴표"),
    ("d\\.md", True, "역슬래시"),
    ("e\ntouch HIT4\n.md", True, "줄바꿈"),
    ("f$HOME.md", True, "달러와 낱말"),
    ("g${IFS}x.md", True, "달러와 중괄호"),
    ("h\u1feftouch HIT5\u1fef.md", True, "NFC 로 맞추면 백틱이 되는 글자"),
    ("i\tb.md", True, "탭"),
    ("j\rb.md", True, "캐리지 리턴"),
    ("k\x7f.md", True, "제어 글자 7f"),
    ("k2\x01.md", True, "제어 글자 01"),
    ("l\u2028x.md", True, "유니코드 줄 나눔"),
    ("l2\x85x.md", True, "제어 글자 85"),
    ("$'m'.md", True, "맨 앞 달러"),
    ("n';touch HIT6;'.md", False, "작은따옴표"),
    ("o;touch HIT7;.md", False, "쌍반점"),
    ("p&touch HIT8&.md", False, "앰퍼샌드"),
    ("q|touch HIT9|.md", False, "세로줄"),
    ("r(touch HIT10).md", False, "괄호"),
    ("s<(touch HIT11).md", False, "꺾쇠와 괄호"),
    ("t{a,b}.md", False, "중괄호와 쉼표"),
    ("u[a-z]*.md", False, "대괄호와 별표"),
    ("v!!.md", False, "느낌표 둘"),
    ("v2!touch HIT12.md", False, "느낌표와 낱말"),
    ("w,쉼표,x.md", False, "쉼표"),
    ("-x.md", False, "맨 앞 -"),
    ("--reason=y.md", False, "맨 앞 --"),
    ("~z.md", False, "맨 앞 물결표"),
    ("#샵.md", False, "맨 앞 #"),
    ("=ls.md", False, "맨 앞 ="),
    ("가＄（touch HIT13）.md", False, "전각 달러와 괄호"),
    ("나＂;touch HIT14;＂.md", False, "전각 큰따옴표"),
    ("다｀touch HIT15｀.md", False, "전각 백틱"),
    ("라”;touch HIT16;”.md", False, "둥근 닫는 따옴표"),
    ("마“x”.md", False, "둥근 따옴표 한 쌍"),
    ("%n%s.md", False, "퍼센트"),
    ("*.md", False, "별표만"),
    ("? .md", False, "물음표와 띄어쓰기"),
    (" 앞공백.md", False, "맨 앞 띄어쓰기"),
    ("뒤공백 .md", False, "확장자 앞 띄어쓰기"),
    ("^a^b.md", False, "꺾음표"),
    ("바\u202egnp.md", False, "글자 방향 바꿈"),
    ("사\u200b.md", False, "폭 없는 글자"),
    ("e\u0301.md", False, "NFC 로 합쳐지는 글자"),
    ("\u1112\u1161\u11ab\u1100\u1173\u11af \u110b\u1175\u1105\u1173\u11b7.md", False, "자모가 풀린 한글"),
    ("\uf022따옴표\uf022.md", False, "윈도우에서 온 대체 글자"),
    ("\U0001f600.md", False, "그림 글자"),
    ("긴" * 83 + ".md", False, "한글 252바이트"),
    ("x" * 252 + ".md", False, "가장 긴 이름 255바이트"),
    ("아:콜론.md", False, "쌍점"),
    ("a > HIT17.md", False, "꺾쇠"),
    ("\u037etouch HIT18\u037e.md", False, "NFC 로 맞추면 쌍반점이 되는 글자"),
    ("하위 $(touch HIT20)/in.md", True, "하위 폴더 · 달러와 괄호"),
    ("하위`touch HIT21`/in.md", True, "하위 폴더 · 백틱"),
    ("하위';touch HIT22;'/in.md", False, "하위 폴더 · 작은따옴표"),
    ("-하위/in.md", False, "하위 폴더 · 맨 앞 -"),
    ("하위 ,b/in.md", False, "하위 폴더 · 쉼표"),
]
BROKEN = "a\udcff.md"      # 깨진 바이트 — 파일로 못 만드는 자리가 있어 거르는 함수에만 넣는다


def lay(root):
    """root 에 만들고 «그 이름 그대로» 생긴 것만 돌려준다 → [(상대 경로, 다루지 않는 글자가 들었나)]. 그 글자를 못 쓰는 파일 시스템에서는 줄어든다."""
    made = []
    for rel, odd, _ in CASES:
        folder, name = os.path.split(os.path.join(root, *rel.split("/")))
        try:
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                f.write("# 제목\n본문 — " + "글 " * 40 + "\n")
        except OSError:
            continue
        top = rel.split("/")[0]
        if name in os.listdir(folder) and top in os.listdir(root):
            made.append((rel, odd))
    return made


def ran(*roots):
    """이름에 든 명령이 돌았으면 생기는 파일들."""
    return sorted(os.path.join(d, n) for root in roots for d, dirs, files in os.walk(root) for n in dirs + files if n.startswith("HIT"))
