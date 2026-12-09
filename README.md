# 강의자료 맞춤 자막 생성기 (Whisper + 강의 PDF 용어 힌트)

강의 녹음을 Whisper로 받아쓸 때 **전문용어가 틀리는 문제**를, 강의 PDF에서 자동으로 뽑은 핵심 용어를 힌트로 넣어 줄이는 프로젝트입니다.

| 원본 Whisper | 이 프로젝트 |
|---|---|
| kNN → "K&N", K-Means → "K-민지" | PDF에서 뽑은 용어를 힌트로 넣어 교정 |
| 함수 → "암수", 비선형 함수 → "B선형 암수" | 함수, 비선형 함수 |

## 참고 코드
- **openai/whisper** — OpenAI의 음성 인식 모델
- 저장소 / 다운로드: https://github.com/openai/whisper
- 이 프로젝트는 Whisper 코드를 그대로 사용하고, 그 앞단에 **PDF 용어 추출 + 힌트 생성** 기능을 추가했습니다.

## 개선한 점
1. **강의 PDF → 핵심 용어 자동 추출** (`pick_terms.py`)
   - 사용자가 용어를 직접 입력하지 않아도 PDF만 넣으면 힌트가 만들어집니다.
2. **PPT로 만든 PDF의 띄어쓰기 복원**
   - PPT PDF는 띄어쓰기가 "글자 사이 간격"으로만 저장되어 글자가 다 붙어서 나옵니다(예: `비지도학습에대해`).
   - 글자 하나하나의 위치를 보고, 간격이 글자 크기의 15%보다 크면 띄어쓰기를 넣습니다.
3. **용어 우선순위 규칙 + 길이 제한 맞추기**
   - Whisper 힌트는 약 223토큰까지만 들어가므로, 점수가 높은 용어부터 200토큰까지 채웁니다.
4. **모든 구간에 힌트 적용**
   - Whisper는 기본적으로 힌트를 첫 30초 구간에만 씁니다. `carry_initial_prompt` 옵션으로 모든 구간에 같은 힌트를 넣습니다.
5. **명령어 한 줄 실행 + 결과 비교** (`run.sh`)
   - PDF와 녹음만 주면 용어 추출 → 원본/개선 자막 생성 → 바뀐 단어를 색으로 비교까지 한 번에 합니다.
6. **용어 정확도 채점 도구** (`check.py`)

## 동작 원리

```
강의 PDF ──► ① 글자 꺼내기 (PyMuPDF) ──► ② 띄어쓰기 복원 ──► ③ 단어 후보 찾기 (정규식)
        ──► ④ 조사 떼기 · 흔한 말 빼기 ──► ⑤ 점수 매기기 ──► ⑥ 200토큰까지 채우기 ──► 힌트 파일
녹음 + 힌트 파일 ──► Whisper (모든 30초 구간에 힌트) ──► 자막 (.srt) + 글자 (.txt)
```

| 단계 | 내용 | 사용한 것 |
|---|---|---|
| ① 글자 꺼내기 | PDF 안에 저장된 글자와 글자 위치를 읽음 (OCR 아님) | PyMuPDF (`fitz`) |
| ② 띄어쓰기 복원 | 글자 사이 간격 > 글자 크기 × 15% 이면 띄어쓰기 | 직접 구현 |
| ③ 단어 후보 | 한글 2글자 이상, 영어 단어(`K-Means`처럼 하이픈 포함), 인터넷 주소 제거 | `re` |
| ④ 정리 | 조사 떼기(`세마포어를` → `세마포어`), 흔한 말·동사 모양 제외 | 직접 만든 목록 |
| ⑤ 점수 | 등장 횟수 + 슬라이드 제목이면 +3, 영어 용어 ×1.5, 2점 미만 제외 | `collections.Counter` |
| ⑥ 채우기 | 점수 높은 순으로 200토큰까지 | Whisper 토크나이저 |

## 설치 (Ubuntu)

```bash
sudo apt update
sudo apt install -y ffmpeg git python3-pip python3-venv
git clone https://github.com/dh09270223/lecture-subtitle-whisper.git
cd lecture-subtitle-whisper
python3 -m venv venv
source venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -U -r requirements.txt
chmod +x run.sh
```

## 사용법

### 한 번에 실행
```bash
./run.sh 강의.pdf 녹음.mp3
```
→ 용어 추출, 원본 자막, 개선 자막을 만들고 바뀐 단어를 색으로 보여줍니다 (빨강 = 원본, 초록 = 개선).

### 하나씩 실행
```bash
python pick_terms.py 강의.pdf                               # 강의_hint_auto.txt 생성
python make_sub.py 녹음.mp3                                 # 원본 (힌트 없음)
python make_sub.py 녹음.mp3 강의_hint_auto.txt --carry       # 개선 (모든 구간에 힌트)
python check.py 정답.txt 녹음_result_none.txt 강의_result_auto_carry.txt   # 정확도 비교
```

- 녹음이 m4a면 먼저 변환: `ffmpeg -i 녹음.m4a 녹음.mp3`
- 용어가 왜 빠졌는지 확인: `python pick_terms.py 강의.pdf --check 단어`

## 실험 결과

강의에서 실제로 말한 전문용어 횟수로 정답 목록을 만들고, 결과 글에서 맞게 적힌 횟수를 셌습니다 (Whisper small 모델).

| 강의 | 길이 | 채점 용어 수 | 힌트 없음 (원본) | PDF 용어 힌트 (개선) |
|---|---|---|---|---|
| 신경망 (멀티레이어 퍼셉트론) | 10분 | 124번 | 67% | **92%** |
| 무기화학 (분자 대칭) | 18분 | 190번 | 63% | **79%** |

용어별 예시 (신경망 강의)

| 용어 | 원본 | 개선 |
|---|---|---|
| 함수 | 5/24 ("암수") | 24/24 |
| 비선형 함수 | 0/4 ("B선형 암수") | 4/4 |
| 항등함수 | 2/5 | 5/5 |
| 가중치 | 2/4 ("가정치") | 4/4 |

## 한계
- 스캔한 그림 PDF는 읽을 수 없습니다 (OCR을 쓰지 않음).
- PDF에 없는 말은 고칠 수 없습니다 (예: 경사하강법 → "경사학왕법").
- **과잉 교정:** Oa, C2 같은 짧은 기호가 힌트에 있으면 다른 단어가 깨질 수 있습니다 (예: 오비탈 → "1sOv").
- 수식은 힌트로 사용하지 않습니다.

## 파일 구성
| 파일 | 역할 |
|---|---|
| `pick_terms.py` | 강의 PDF → 핵심 용어 힌트 파일 |
| `make_sub.py` | 녹음 → 자막(.srt)과 글자(.txt) |
| `check.py` | 정답 용어 목록으로 정확도 채점 |
| `run.sh` | 전체 과정을 명령어 한 줄로 실행 + 결과 비교 |
| `requirements.txt` | 필요한 파이썬 라이브러리 |
