"""
compare.py
원본 자막과 개선 자막을 비교해서, 바뀐 부분을 보기 쉽게 보여주는 프로그램

사용법:
    python compare.py 원본결과.txt 개선결과.txt [힌트.txt]

보여주는 것:
    1) 힌트 용어가 원본/개선 결과에 각각 몇 번 나왔는지 (차이가 있는 것만)
    2) 실제로 바뀐 부분 예시 (띄어쓰기만 다른 것은 뺌)
"""
import difflib
import re
import sys

RED = "\033[31m"
GREEN = "\033[32m"
BOLD = "\033[1m"
END = "\033[0m"
MAX_EXAMPLES = 12


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


def squash(s):
    """띄어쓰기와 문장부호를 지워요. (띄어쓰기만 다른 변화는 무시하려고)"""
    return re.sub(r"[\s,.?!·]", "", s).lower()


def read_terms(hint_path):
    with open(hint_path, encoding="utf-8") as f:
        text = f.read()
    if ":" in text:
        text = text.split(":", 1)[1]
    return [t.strip() for t in text.split(",") if len(squash(t)) >= 2]


def term_table(before, after, terms):
    b, a = squash(before), squash(after)
    rows = []
    for t in terms:
        key = squash(t)
        nb, na = b.count(key), a.count(key)
        if nb != na:
            rows.append((t, nb, na))
    rows.sort(key=lambda r: r[2] - r[1], reverse=True)
    print(f"{BOLD}[1] PDF 용어가 자막에 나온 횟수{END}")
    print(f"    {'용어':<20}{'원본':>6}{'개선':>6}")
    for t, nb, na in rows[:10]:
        color = GREEN if na > nb else RED
        print(f"    {t:<20}{nb:>6}{color}{na:>6}{END}")
    print()


def changes(before, after, terms):
    bw, aw = before.split(), after.split()
    sm = difflib.SequenceMatcher(None, bw, aw, autojunk=False)
    shown = 0
    keys = [squash(t) for t in terms]
    print(f"{BOLD}[2] PDF 용어로 고쳐진 부분 (원본 → 개선){END}")
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op != "replace":
            continue
        old, new = " ".join(bw[i1:i2]), " ".join(aw[j1:j2])
        if squash(old) == squash(new):  # 띄어쓰기만 다르면 건너뜀
            continue
        if len(bw[i1:i2]) > 3 or len(aw[j1:j2]) > 3:  # 여러 단어가 한꺼번에 바뀐 덩어리는 건너뜀
            continue
        if keys and not any(k in squash(new) and k not in squash(old) for k in keys):
            continue  # 힌트 용어로 고쳐진 것만 보여줌
        print(f"    {RED}{old}{END}  →  {GREEN}{new}{END}")
        shown += 1
        if shown >= MAX_EXAMPLES:
            break
    if shown == 0:
        print("    (바뀐 부분이 없어요)")
    print()


def main():
    if len(sys.argv) < 3:
        print("사용법: python compare.py 원본결과.txt 개선결과.txt [힌트.txt]")
        sys.exit(1)
    before, after = read(sys.argv[1]), read(sys.argv[2])
    terms = read_terms(sys.argv[3]) if len(sys.argv) >= 4 else []
    if terms:
        term_table(before, after, terms)
    changes(before, after, terms)


if __name__ == "__main__":
    main()
