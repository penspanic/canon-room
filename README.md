# Canon Room

공간조형 기말 프로젝트. 악기로 부는 선율을 방이 몇 박 뒤에 따라 부른다(돌림노래, canon). 따라오는 음정은 악기를 겨눈 벽이 정한다. 기본값은 왼쪽 한 옥타브 아래, 오른쪽 3도 위, 정면 5도 위이고, 조(Key, Scale) 안에서 센다. 방의 목소리는 연주자의 소리를 그대로 음높이만 옮긴 것이다.

화면에서는 분 선율이 빛 줄이 되어 겨눈 벽으로 흘러가고, 들리는 순간 벽에서 음정만큼 옮겨진 줄이 떨어져 나와 사라진다. 방은 소리로만 밝아진다.

Echo Room(`~/dev/private/echo-room`)에서 방, 몸 인식, 빛 줄, 클릭, 지연 보정을 가져왔다.

## 열기

```
./tools/open_td.sh                     # TouchDesigner 로 Canon_Room.toe 열기
python3 tools/td.py tools/build.py     # src/ 로 네트워크 다시 만들기
```

## 키

| 키 | 하는 일 |
|--|--|
| D | 따라오는 박: 1 / 2 / 4 |
| K | 클릭 켜고 끄기 |
| ← → ↑ | 손으로 방향 고정(↑ 는 정면), ↓ 는 카메라(악기 방향)로 되돌림 |
| S | 소리 입력: 오디오 인터페이스 / 내장 마이크 / 시험 파일 |
| X | 지우기 |
| C | 편한 자세 다시 재기 |
| B | 빈 방 사진(5초 뒤), Shift+B 지우기 |
| H | 글자 보이기/숨기기 |
| F | 전체 화면 |
| R | 녹화 시작/정지(output.mov) |

설정(/project1 의 Canon Room 페이지): 템포, 따라오는 박, 조, 벽마다 음계 몇 칸(−7 = 옥타브 아래, 2 = 3도 위, 4 = 5도 위), 왕복 지연(Latency), 방의 목소리 크기.

## 파일

- `src/canon.py` 카논 엔진(음 잡기, 음계 안 음정, 피치 옮기기, 빛 줄). TouchDesigner 없이 돈다.
- `src/voice.py` TD 안에서 악기 소리를 받아 방의 목소리를 오디오로 내보냄(시간 조각 Script CHOP).
- `src/engine.py`, `src/zones.py`, `src/lights.py` TD 안에서 화면과 클릭.
- `src/shell.py` 방 껍질, `src/room.vert`·`room.frag` 방, `src/strand.vert`·`strand.frag` 빛 줄.
- `src/body.py`, `pitch.py`, `background.py`, `cutout.frag`, `colour.py` Breath Marbling 에서 가져옴.
- `tools/try_canon.py` 녹음 파일로 오프라인 실행: `python3 tools/try_canon.py takes/test_take.wav 100 2`
- `tools/sketch_canon.py` 카논이 되는 선율을 찾아 소리 스케치를 만듦, `tools/make_test_canon.py` 그 선율로 시험 파일(`takes/test_canon.wav`).
