# Canon Room

Canon for one wind player and a room. TouchDesigner, MediaPipe.

관악기로 부는 선율을 방이 몇 박 뒤에 다른 음정으로 다시 분다(카논, canon). 음정은 악기를 겨눈 거울이 정한다. 방의 목소리는 연주 소리를 그대로 두고 음높이만 옮긴 것이다. 공간조형 기말 프로젝트.

![위에서 본 방과 거울별 음정](docs/images/concept.svg)

```mermaid
flowchart LR
  cam["웹캠"] --> pose["MediaPipe 포즈"] --> aim["악기 방향<br/>어느 거울?"]
  inst["악기 소리<br/>오디오 인터페이스"] --> pitch["음높이"]
  backing["반주 세트<br/>iReal Pro"] --> canon
  aim --> canon["카논 엔진<br/>음계 칸 수, 코드 맞춤, 몇 박 지연"]
  pitch --> canon
  canon --> voice["방의 목소리<br/>스피커"]
  canon --> view["3D 방 화면<br/>거울, 빛 줄"]
```

구조와 계산은 [docs/구조.md](docs/구조.md) 에 그림으로 정리했다.

## 실행

`.toe` 와 `MediaPipe.tox` 는 git 에 없다. [Releases](https://github.com/penspanic/canon-room/releases) 의 `Canon_Room.zip` 을 풀고 `Canon_Room.toe` 를 연다.

| 준비 | 내용 |
|--|--|
| TouchDesigner | 2025.32460 에서 만들었다 |
| 웹캠 | 연주자 상반신이 보이게 |
| 오디오 인터페이스 | 악기를 입력 1 에. 없으면 내장 마이크 |
| 흰 스크린 | 연주자 뒤. 연주자만 잘라 낼 때 쓴다 |

```mermaid
flowchart LR
  a["Canon_Room.toe 열기"] --> b["B: 5초 안에 화면 밖으로<br/>빈 방 사진"]
  b --> c["악기를 들고 1.5초<br/>기준 자세 측정"]
  c --> d["Enter: 반주 시작"]
  d --> e["불기"]
```

반주 음원은 Releases 에 들어 있지 않다. 아래 "반주 세트"로 만든다. 음원이 없어도 S 키(시험 선율)와 ← → ↑ 키로 방의 소리를 들을 수 있다.

키와 조절값: [docs/구조.md](docs/구조.md#키와-조절값)

## 개발

```
tools/open_td.sh                       # Canon_Room.toe 열기 (개발용 브리지가 뜰 때까지 기다림)
python3 tools/td.py tools/build.py     # src/ 로 네트워크 다시 만들기
python3 tools/package.py --release     # .submission/Canon_Room.zip (반주 음원 제외)
```

`src/` 의 파일은 TD 의 Text DAT 가 따라가므로 저장하면 바로 반영된다.

## 반주 세트

iReal Pro 에서 오디오로 내보낸 파일(카운트인 1마디 포함)로:

```
python3 tools/make_set.py ii-v-i-vi --audio ~/Downloads/song.wav --bpm 120 --chords "Dm7 G7 Cmaj7 Am7" --countin 1 --loop --title "ii V I vi"
```

git 에는 `set.json` 과 iReal Pro 차트 링크(`ireal-chart.txt`)만 넣는다.

## 라이선스

MIT ([LICENSE](LICENSE)). `MediaPipe.tox` 는 [torinmb/mediapipe-touchdesigner](https://github.com/torinmb/mediapipe-touchdesigner) (MIT). 반주는 iReal Pro 에서 만든 것으로, 음원은 배포하지 않는다.
