"""
pick_terms.py
강의 PDF에서 핵심 용어를 뽑아서 Whisper 힌트(initial_prompt) 파일을 만드는 프로그램

사용법:
    python pick_terms.py lecture1.pdf
    python pick_terms.py lecture1.pdf --check 단어   # 그 단어가 왜 힌트에 들어갔는지/안 들어갔는지 확인

만들어지는 파일:
    lecture1_hint_auto.txt    <- 내 규칙(점수 순서)으로 고른 용어
    lecture1_hint_random.txt  <- 같은 후보를 무작위 순서로 고른 것 (비교용)
    lecture1_scores.txt       <- 전체 후보의 순위와 점수
"""
import os
import re
import sys
import random
from collections import Counter

try:
    import pymupdf as fitz  # PyMuPDF: PDF에서 글자를 꺼내는 라이브러리 (새 버전 이름)
except ImportError:
    import fitz  # 예전 버전 PyMuPDF
from whisper.tokenizer import get_tokenizer

# Whisper 힌트는 최대 약 223토큰까지만 들어가요. 여유 있게 200으로 잡아요.
TOKEN_LIMIT = 200
PREFIX = "강의 용어: "
GAP_RATIO = 0.15                 # 글자 사이가 글자 크기의 15%보다 벌어지면 띄어쓰기로 봄
# 이렇게 끝나는 한글 단어는 용어가 아니라고 보고 뺌 (것인지, 이해하기, 위해서, 일때, 학습이나 ...)
DROP_ENDINGS = ("인지", "하기", "해서", "위해", "일때", "이나", "에서", "적인", "얼마")
MIN_SCORE = 2                   # 점수가 이것보다 낮으면 후보에서 뺌
VERB_END = set("다면며하운줌림야고게")  # 이 글자로 끝나면 동사/꾸미는 말로 보고 뺌 (새로운, 정해줌 등)

# 한국어 단어 끝에 붙는 조사/어미 (긴 것부터 검사)
JOSA = ["으로써", "으로서", "에서는", "에게서", "이라는", "이라고", "입니다",
        "으로", "에서", "에게", "까지", "부터", "보다", "처럼", "이라", "라는",
        "라고", "하는", "하고", "하여", "해서", "된다", "한다", "이다", "에는",
        "은", "는", "이", "가", "을", "를", "의", "에", "와", "과", "도",
        "만", "로", "란", "들"]

# 용어가 아닌 흔한 단어 (필요하면 직접 추가하세요)
STOP_KO = set("""
다음 경우 사용 방법 위해 대한 같은 있는 없는 하는 그리고 또는 예제 예시 정리 내용
설명 결과 다른 모든 각각 이때 여기 그림 목차 개요 학습 목표 강의 페이지 수업 교수
문제 해결 필요 가능 이상 이하 기본 일반 주요 관련 정의 특징 종류 과정 시간 처리
때문 통해 따라 대해 그러나 하지만 만약 경우에 어떤 이런 그런 무엇 언제 어디 우리
하나 두개 다시 가장 사이 시간 별로 본인 요약 개수 이것 상황 질문 준비 많이 얼마나 무엇 중에서 공간 먼저 이후 이전 아래 위의 다음과 같이 있다 없다 된다 한다 이다
""".split())

STOP_EN = set("""
the and of to in a an is are be for on with by as this that it or from at if
not no can will do does was were has have had but so we you they he she its
int char void return include main printf null true false else while static
""".split())


# 떼어도 안전한 조사 (단어 끝이 이 글자인 명사는 거의 없음)
SAFE_JOSA = {"으로써", "으로서", "에서는", "에게서", "이라는", "이라고", "입니다",
             "으로", "에서", "에게", "까지", "부터", "보다", "처럼", "이라", "라는",
             "라고", "에는", "을", "를", "의", "은", "는", "에"}


def strip_josa(word, vocab):
    """'세마포어를' -> '세마포어' 처럼 조사를 떼요."""
    for j in JOSA:
        if word.endswith(j) and len(word) > len(j):
            base = word[:-len(j)]
            if j in SAFE_JOSA:
                # '개수를' -> '개수' (안전한 조사는 2글자만 남아도 뗌)
                # '값을' -> '값' 처럼 1글자만 남으면 용어가 아니라고 보고 버림
                return base if len(base) >= 2 else ""
            # '도', '이', '가' 같은 조사는 단어 일부일 수도 있음 ('비지도', '속도')
            # -> 뗀 결과가 문서에 따로 나오거나 3글자 이상일 때만 뗌
            if len(base) >= 2 and (base in vocab or base in STOP_KO or len(base) >= 3):
                return base
    return word


def page_text_with_spaces(page):
    """
    PPT에서 만든 PDF는 띄어쓰기가 '빈칸 글자'가 아니라 '글자 사이 간격'으로만
    저장된 경우가 많아요. 그러면 '비지도학습에대해학습'처럼 다 붙어서 나와요.
    그래서 글자 하나하나의 위치를 보고, 사이가 벌어져 있으면 띄어쓰기를 넣어요.
    """
    lines_out = []
    d = page.get_text("rawdict")
    for block in d["blocks"]:
        if block.get("type") != 0:  # 그림 블록은 건너뜀
            continue
        for line in block["lines"]:
            s = ""
            prev_x1 = None
            for span in line["spans"]:
                gap_limit = span["size"] * GAP_RATIO
                for ch in span["chars"]:
                    c = ch["c"]
                    x0, x1 = ch["bbox"][0], ch["bbox"][2]
                    if c.isspace():
                        if s and not s.endswith(" "):
                            s += " "
                    else:
                        if (prev_x1 is not None and x0 - prev_x1 > gap_limit
                                and s and not s.endswith(" ")):
                            s += " "
                        s += c
                    prev_x1 = x1
            if s.strip():
                lines_out.append(s.strip())
    return "\n".join(lines_out)


def read_pdf(path):
    """PDF를 페이지별 글자로 읽어요."""
    doc = fitz.open(path)
    pages = [page_text_with_spaces(page) for page in doc]
    doc.close()
    return pages


def find_words(text):
    """글자에서 단어 후보를 꺼내요. (한글 2글자 이상, 영어 2글자 이상)"""
    # 인터넷 주소(https://..., www...)는 용어가 아니라서 먼저 지움
    text = re.sub(r"(https?://|www\.)\S+", " ", text)
    # 영어는 'K-Means', 'k-NN'처럼 하이픈(-)으로 이어진 것도 한 단어로 봄
    words = re.findall(r"[A-Za-z][A-Za-z0-9_]*(?:-[A-Za-z0-9_]+)*|[가-힣]{2,}", text)
    return [w for w in words if len(w) >= 2]


def score_terms(pages):
    """
    ★ 용어 우선순위 규칙 ★
    점수 = 등장 횟수
          + 슬라이드 제목에 나오면 페이지마다 +3
          x 영어 용어면 1.5배 (Whisper가 한글로 바꿔 적기 쉬워서)
    """
    all_text = "\n".join(pages)
    raw_words = find_words(all_text)
    vocab = set(raw_words)

    def normalize(w):
        if re.match(r"[A-Za-z]", w):
            return w  # 영어는 그대로
        return strip_josa(w, vocab)

    # 1) 등장 횟수
    counts = Counter()
    english_forms = {}  # 영어는 대소문자 무시하고 합침 (Fork, fork -> fork)
    for w in raw_words:
        n = normalize(w)
        if not n:
            continue
        key = n.lower() if re.match(r"[A-Za-z]", n) else n
        english_forms.setdefault(key, Counter())[n] += 1
        counts[key] += 1

    # 2) 슬라이드 제목 보너스 (각 페이지의 첫 줄을 제목으로 봄)
    title_bonus = Counter()
    for page in pages:
        lines = [l.strip() for l in page.splitlines() if l.strip()]
        if not lines:
            continue
        for w in find_words(lines[0]):
            n = normalize(w)
            if not n:
                continue
            key = n.lower() if re.match(r"[A-Za-z]", n) else n
            title_bonus[key] += 3

    # 3) 점수 계산 + 흔한 단어 빼기
    scores = {}
    dropped = {}  # 빠진 단어와 이유 (--check 로 확인할 때 씀)
    for key, c in counts.items():
        if key in STOP_KO or key in STOP_EN:
            dropped[key] = "흔한 단어 목록(STOP)에 있어서 뺌"
            continue
        # '호출한다', '사용하면' 같은 동사 모양은 용어가 아니라서 뺌
        if re.match(r"[가-힣]", key) and (key[-1] in VERB_END or key.endswith(DROP_ENDINGS)):
            dropped[key] = "동사 모양이라서 뺌"
            continue
        s = c + title_bonus[key]
        if s < MIN_SCORE:
            dropped[key] = f"점수가 {s}점이라 기준({MIN_SCORE}점)보다 낮아서 뺌"
            continue  # 딱 한 번만 나온 단어는 힌트 자리만 차지해서 뺌
        is_english = bool(re.match(r"[a-z]", key))
        if is_english:
            s *= 1.5
        # 화면에 보여줄 이름: 가장 많이 쓰인 모양 (예: Semaphore)
        shown = english_forms[key].most_common(1)[0][0]
        scores[shown] = s
    return scores, dropped, normalize


def fill_prompt(words, tokenizer):
    """토큰 한도(200)가 찰 때까지 순서대로 용어를 넣어요."""
    chosen = []
    for w in words:
        test = PREFIX + ", ".join(chosen + [w])
        if len(tokenizer.encode(" " + test)) <= TOKEN_LIMIT:
            chosen.append(w)
    return chosen


def main():
    if len(sys.argv) < 2:
        print("사용법: python pick_terms.py 강의.pdf")
        sys.exit(1)

    pdf_path = sys.argv[1]
    if not os.path.exists(pdf_path):
        print("파일을 찾을 수 없어요:", pdf_path)
        sys.exit(1)

    base = os.path.splitext(os.path.basename(pdf_path))[0]
    tokenizer = get_tokenizer(multilingual=True)

    pages = read_pdf(pdf_path)
    scores, dropped, normalize = score_terms(pages)
    if not scores:
        print("PDF에서 글자를 못 찾았어요. (스캔한 이미지 PDF일 수 있어요)")
        sys.exit(1)

    # 내 규칙: 점수 높은 순서
    ranked = sorted(scores, key=lambda w: scores[w], reverse=True)
    auto = fill_prompt(ranked, tokenizer)

    # 비교용: 같은 후보에서 무작위 순서 (seed 고정 -> 매번 같은 결과)
    shuffled = ranked[:]
    random.Random(0).shuffle(shuffled)
    rand = fill_prompt(shuffled, tokenizer)

    for name, words in [("auto", auto), ("random", rand)]:
        out = f"{base}_hint_{name}.txt"
        with open(out, "w", encoding="utf-8") as f:
            f.write(PREFIX + ", ".join(words))
        print(f"[저장] {out}  ({len(words)}개 용어)")

    print("\n점수 상위 10개:")
    for i, w in enumerate(ranked[:10], 1):
        print(f"{i:2d}. {w}  (점수 {scores[w]:.0f})")

    # 전체 점수표 저장
    with open(f"{base}_scores.txt", "w", encoding="utf-8") as f:
        for i, w in enumerate(ranked, 1):
            mark = "O" if w in auto else "-"
            f.write(f"{i}\t{w}\t{scores[w]:.1f}\t힌트에 {mark}\n")
    print(f"\n[저장] {base}_scores.txt  (전체 {len(ranked)}개 후보의 순위와 점수)")

    # --check 단어 : 그 단어가 왜 힌트에 들어갔는지/안 들어갔는지 알려줌
    if "--check" in sys.argv:
        i = sys.argv.index("--check")
        if i + 1 < len(sys.argv):
            check_word(sys.argv[i + 1], pages, scores, dropped, normalize,
                       ranked, auto)


def check_word(target, pages, scores, dropped, normalize, ranked, auto):
    print(f"\n=== '{target}' 검사 ===")
    found = Counter(w for p in pages for w in find_words(p) if target in w)
    if not found:
        print("PDF에서 이 글자를 아예 못 찾았어요.")
        return
    print("PDF에서 찾은 모양:", ", ".join(f"{w}({c}번)" for w, c in found.items()))
    for w in found:
        n = normalize(w)
        if not n:
            print(f"  {w} -> 조사를 떼면 1글자만 남아서 뺌")
            continue
        key = n.lower() if re.match(r"[A-Za-z]", n) else n
        shown = next((x for x in scores if x.lower() == key.lower()), None)
        if shown:
            rank = ranked.index(shown) + 1
            state = "들어감" if shown in auto else "자리(토큰 한도)가 모자라서 못 들어감"
            print(f"  {w} -> '{shown}': {rank}등, 점수 {scores[shown]:.1f}, 힌트에 {state}")
        else:
            print(f"  {w} -> '{key}': {dropped.get(key, '알 수 없음')}")


if __name__ == "__main__":
    main()
