# Canon Room

Canon for one wind player and a room. TouchDesigner, MediaPipe.

공간조형 기말 프로젝트. 악기로 부는 선율을 방이 몇 박 뒤에 따라 부른다(카논, canon). 따라오는 음정은 악기를 겨눈 거울이 정한다. 기본값은 왼쪽 3도 아래, 오른쪽 3도 위, 위(악기를 들어 올림) 5도 위이고, 조 안에서 센다. 방의 목소리는 연주자의 소리를 그대로 음높이만 옮긴 것이다.

- 구조와 계산: [docs/구조.md](docs/구조.md)
- 제출본 안내(zip 안 README): [docs/README-제출.md](docs/README-제출.md)

## 열기

```
tools/open_td.sh                       # TouchDesigner 로 Canon_Room.toe 열기 (개발용 브리지가 뜰 때까지 기다림)
python3 tools/td.py tools/build.py     # src/ 로 네트워크 다시 만들기
```

## 실행 파일

`.toe` 와 `MediaPipe.tox` 는 git 에 없다. [Releases](https://github.com/penspanic/canon-room/releases) 의 `Canon_Room.zip` 을 풀고 `Canon_Room.toe` 를 연다. 반주 음원은 들어 있지 않으니 아래 "반주 세트 만들기"로 만든다. 음원이 없어도 S 키(시험 선율)로 방의 소리를 들을 수 있다.

```
python3 tools/package.py --release     # .submission/Canon_Room.zip (반주 음원 제외)
python3 tools/package.py 학번_이름      # 과제 제출용 zip (반주 음원 포함)
```

TOE 에서 개발용 브리지를 빼고, MediaPipe.tox, src/, 반주 세트, 시험 선율, 빈 Background/ 와 Recordings/, README 와 구조.md 를 담는다. 빈 방 사진은 넣지 않는다.

## 반주 세트 만들기

iReal Pro 에서 오디오로 내보낸 파일(카운트인 1마디 포함)로:

```
python3 tools/make_set.py ii-v-i-vi --audio ~/Downloads/song.wav --bpm 120 --chords "Dm7 G7 Cmaj7 Am7" --countin 1 --loop --title "ii V I vi"
```

음원(wav)은 git 에 넣지 않는다. `set.json` 과 iReal Pro 차트 링크(`ireal-chart.txt`)만 넣는다.

## 라이선스

MIT ([LICENSE](LICENSE)). `MediaPipe.tox` 는 [torinmb/mediapipe-touchdesigner](https://github.com/torinmb/mediapipe-touchdesigner) (MIT). 반주는 iReal Pro 에서 만든 것으로, 음원은 배포하지 않는다.
