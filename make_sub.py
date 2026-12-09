"""
make_sub.py
Whisper로 강의 녹음을 자막으로 바꾸는 프로그램

사용법:
  ① python make_sub.py lecture1.mp3                                 # 힌트 없음 (원본 Whisper)
  ② python make_sub.py lecture1.mp3 lecture1_hint_auto.txt          # 첫 구간에만 힌트 (원본 기본 동작)
  ③ python make_sub.py lecture1.mp3 lecture1_hint_auto.txt --carry  # 모든 구간에 힌트 (제안 방법)
     python make_sub.py lecture1.mp3 lecture1_hint_random.txt --carry  # 무작위 힌트 (비교용)

만들어지는 파일:
  ① lecture1_result_none.srt / .txt
  ② lecture1_result_auto.srt / .txt
  ③ lecture1_result_auto_carry.srt / .txt
"""
import os
import sys
import time

import whisper

MODEL_SIZE = "small"  # 컴퓨터가 너무 느리면 "base"로 바꾸세요


def to_srt_time(sec):
    """초 -> 00:01:23,456 모양으로 바꿔요."""
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    carry = "--carry" in sys.argv
    if not args:
        print("사용법: python make_sub.py 녹음.mp3 [힌트.txt] [--carry]")
        sys.exit(1)

    audio = args[0]
    if not os.path.exists(audio):
        print("녹음 파일을 찾을 수 없어요:", audio)
        sys.exit(1)

    audio_base = os.path.splitext(os.path.basename(audio))[0]
    prompt = None
    out_base = f"{audio_base}_result_none"

    if len(args) >= 2:
        hint_file = args[1]
        if not os.path.exists(hint_file):
            print("힌트 파일을 찾을 수 없어요:", hint_file)
            sys.exit(1)
        with open(hint_file, encoding="utf-8") as f:
            prompt = f.read().strip()
        hint_base = os.path.splitext(os.path.basename(hint_file))[0]
        out_base = hint_base.replace("_hint_", "_result_")
        if carry:
            out_base += "_carry"
        print("힌트:", prompt)
        print("모든 구간에 같은 힌트 반복 (--carry)" if carry else "첫 구간에만 힌트")

    print(f"모델({MODEL_SIZE}) 불러오는 중...")
    model = whisper.load_model(MODEL_SIZE)

    print("받아쓰는 중... 받아쓴 문장이 아래에 한 줄씩 나와요")
    start = time.time()
    result = model.transcribe(audio, language="ko", fp16=False,
                              initial_prompt=prompt,
                              carry_initial_prompt=carry,
                              verbose=True)  # 받아쓴 문장을 시간과 함께 바로바로 화면에 보여줌
    print(f"끝! 걸린 시간: {int(time.time() - start)}초")

    # 자막 파일 (.srt)
    with open(out_base + ".srt", "w", encoding="utf-8") as f:
        for i, seg in enumerate(result["segments"], 1):
            f.write(f"{i}\n{to_srt_time(seg['start'])} --> "
                    f"{to_srt_time(seg['end'])}\n{seg['text'].strip()}\n\n")

    # 글자만 (.txt) - 채점용
    with open(out_base + ".txt", "w", encoding="utf-8") as f:
        f.write(result["text"].strip() + "\n")
    print(f"[저장] {out_base}.srt, {out_base}.txt")


if __name__ == "__main__":
    main()
