"""
check.py
정답 용어 목록과 Whisper 결과를 비교해서 용어 정확도를 계산하는 프로그램

사용법:
    python check.py answer1.txt lecture1_result_none.txt lecture1_result_auto_carry.txt

정답 파일(answer1.txt) 쓰는 법 - 한 줄에 "용어 말한횟수":
    세마포어 12
    fork 8
    뮤텍스/mutex 5      <- 맞다고 칠 표기가 여러 개면 / 로 나눠요
"""
import sys


def read_answer(path):
    answer = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.rsplit(maxsplit=1)
            if len(parts) != 2 or not parts[1].isdigit():
                print("이 줄은 형식이 틀렸어요 (용어 횟수):", line)
                continue
            forms = [x.strip().lower() for x in parts[0].split("/")]
            answer.append((parts[0], forms, int(parts[1])))
    return answer


def score(answer, text):
    text = text.lower()
    total = 0
    hit = 0
    detail = []
    for name, forms, said in answer:
        found = sum(text.count(form) for form in forms)
        ok = min(found, said)  # 실제로 말한 횟수보다 많이 세지 않음
        total += said
        hit += ok
        detail.append((name, ok, said))
    return hit, total, detail


def main():
    if len(sys.argv) < 3:
        print("사용법: python check.py 정답.txt 결과1.txt [결과2.txt ...]")
        sys.exit(1)

    answer = read_answer(sys.argv[1])
    results = sys.argv[2:]
    rows = []
    for path in results:
        with open(path, encoding="utf-8") as f:
            hit, total, detail = score(answer, f.read())
        rows.append((path, hit, total, detail))

    print("\n=== 용어별 맞힌 횟수 ===")
    header = "용어".ljust(16) + "".join(r[0][-20:].rjust(22) for r in rows)
    print(header)
    for i, (name, _, said) in enumerate(answer):
        line = f"{name} ({said}번)".ljust(16)
        for r in rows:
            line += f"{r[3][i][1]}/{said}".rjust(22)
        print(line)

    print("\n=== 전체 정확도 ===")
    for path, hit, total, _ in rows:
        pct = round(hit * 100 / total) if total else 0
        print(f"{path}: {total}번 중 {hit}번 맞힘 -> 약 {pct}%")


if __name__ == "__main__":
    main()
