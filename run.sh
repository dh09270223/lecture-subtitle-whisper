#!/bin/bash
# 강의 PDF + 녹음 -> 용어 힌트 자막 한 번에 만들기
# 사용법: ./run.sh 강의.pdf 녹음.mp3

if [ $# -lt 2 ]; then
    echo "사용법: ./run.sh 강의.pdf 녹음.mp3"
    exit 1
fi

pdf=$1
audio=$2
base=$(basename "$pdf" .pdf)
abase=$(basename "$audio" .mp3)

echo "===== [1/3] PDF에서 핵심 용어 뽑기 ====="
python pick_terms.py "$pdf" || exit 1

echo
echo "===== [2/3] 원본 Whisper (힌트 없음) ====="
python make_sub.py "$audio" || exit 1

echo
echo "===== [3/3] 개선 버전 (PDF 용어 힌트, 모든 구간) ====="
python make_sub.py "$audio" "${base}_hint_auto.txt" --carry || exit 1

echo
echo "===== 결과 비교 (빨강 = 원본, 초록 = 개선) ====="
git --no-pager diff --no-index --word-diff=color \
    "${abase}_result_none.txt" "${base}_result_auto_carry.txt"

echo
echo "자막 파일: ${abase}_result_none.srt (원본), ${base}_result_auto_carry.srt (개선)"
