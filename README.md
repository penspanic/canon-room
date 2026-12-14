# Canon Room

공간조형 기말 프로젝트. 악기로 부는 선율을 방이 몇 박 뒤에 따라 부른다(돌림노래, canon). 따라오는 음정은 악기를 겨눈 벽이 정한다. 기본값은 왼쪽 3도 아래, 오른쪽 3도 위, 정면(악기를 들어 올림) 5도 위이고, 조(Key, Scale) 안에서 센다. 방의 목소리는 연주자의 소리를 그대로 음높이만 옮긴 것이다.

방은 거울 세 개다(왼쪽, 오른쪽, 위). 거울마다 음계 사다리가 새겨져 있다: 조의 음마다 가로 눈금이 그 음 높이에 있다(음도 degree 와 음계 scale 은 모두 계단·사다리에서 온 말). 분 소리는 흰 구슬 줄이 되어 앞으로 나간다. 거울을 겨누면 거울로 날아가 들리는 순간 그 음의 눈금에 닿고, 방의 소리는 거울 색의 굵은 줄이 되어 음정만큼 계단을 한 칸씩 오르거나 내려가며 돌아 나온다. 거울 유리에도 그 계단이 켜진다. 정면(카메라)을 보고 불면 줄은 카메라 쪽으로 날아가 사라지고 돌아오지 않는다. 거울에는 줄과 바닥이 실제로 비친다. 바닥은 4박을 센다.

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
| Enter | 반주 세트 처음부터 재생/정지 (Space 는 TD 편집 화면에서 타임라인 정지라 쓰지 않음) |
| P | 코드 화음(Pad) 켜기/끄기 |
| M | 코드 맞춤 방식 바꾸기: avoid → chord → key |
| R | 녹화 시작/정지. `Recordings/take_날짜_시각.mov`, 글자 없는 화면 + 악기 소리 + 방 소리 |

코드 진행: 설정의 Chords 에 한 마디에 하나씩 코드를 적는다(기본 `Dm7 G7 Cmaj7 Am7`, 2-5-1-6, 반복). Dm, G7, Cmaj7, Am7, F#m7b5, Bb, Csus4, C/E 처럼 적는다. 방의 음은 들리는 순간(몇 박 뒤)의 코드에 맞춘다. Harmony 로 맞추는 정도를 고른다: avoid(기본, 코드 구성음의 반음 위에 떨어지는 음만 가장 가까운 구성음으로 옮김), chord(모든 음을 가장 가까운 구성음으로), key(코드 무시, 조 안에서만 셈). Pad(P 키)는 진행을 부드러운 화음으로 깔아 준다. 거울 사다리에서는 지금 코드의 구성음 눈금이 길고 굵게 밝다. 시험용 선율은 `python3 tools/make_test_chords.py` 로 만든다(`takes/test_chords.wav`).

반주 세트: 녹음된 반주 음원과 그 박자·코드 정보를 한 폴더에 묶은 것이다. `Backings/<이름>/` 에 음원(`backing.wav`, git 밖)과 `set.json`(제목, bpm, 1마디 1박이 시작하는 초 `start`, 마디마다 코드 `chords`, 조)이 있다. 설정의 Set 에 폴더를 지정하고 Enter 를 누르면 처음부터 재생된다. 세트가 지정돼 있으면 템포, 조, 코드는 세트의 것을 쓰고, 클릭과 Pad 는 꺼진다. 박자는 음원 재생 위치를 따른다. Source 가 Test file 이면 시험 선율도 1마디에 맞춰 같이 시작한다. 세트를 비우면 예전처럼 클릭과 Pad 로 돈다.

볼륨: `/project1` 의 Mix 페이지에서 맞춘다. Backing(반주), The room's voice(방이 따라 부르는 소리), Instrument(녹음에 들어가는 악기, 스피커에는 안 나감), Speakers: all(스피커 전체). 1 이 원래 크기다. 스피커와 녹음 출력은 -1 dB 리미터를 지나므로 합이 커져도 찢어지지 않지만, 리미터가 계속 눌리면 소리가 납작해지니 반주를 0.4~0.6 쯤에 두고 맞춘다.

녹음(R)에서는 방 소리(반주, 방의 목소리)를 설정의 Latency 만큼 늦춰서 넣는다(`src/rec_delay.py`). 연주자는 스피커 버퍼를 지나 들리는 반주에 맞춰 불고, 그 소리가 다시 입력 버퍼를 지나 들어오므로, 그대로 섞으면 악기가 왕복 지연만큼 늦게 들린다. 녹화에서 악기가 아직 앞서거나 늦으면 Latency 를 조금씩 바꿔 맞춘다(방의 목소리 타이밍도 같이 움직인다).

세트 만들기(iReal Pro 에서 오디오로 내보낸 파일 등, 카운트인 1마디):

```
python3 tools/make_set.py ii-v-i-vi --audio ~/Downloads/song.m4a --bpm 120 --chords "Dm7 G7 Cmaj7 Am7" --countin 1 --title "ii V I vi, medium swing"
```

녹음 없이 시험용 세트(여기서 만든 단순한 반주): `python3 tools/make_set.py test-251 --placeholder 32 --bpm 100 --countin 1 --chords "Dm7 G7 Cmaj7 Am7"`.

설정(/project1 의 Canon Room 페이지): 템포, 따라오는 박, 조, 벽마다 음계 몇 칸(−2 = 3도 아래, 2 = 3도 위, 4 = 5도 위, −7 = 옥타브 아래), 왕복 지연(Latency), 방의 목소리 크기.

## 파일

- `src/canon.py` 카논 엔진(음 잡기, 음계 안 음정, 피치 옮기기, 빛 줄). TouchDesigner 없이 돈다.
- `src/voice.py` TD 안에서 악기 소리를 받아 방의 목소리를 오디오로 내보냄(시간 조각 Script CHOP).
- `src/engine.py`, `src/zones.py`, `src/lights.py` TD 안에서 화면과 클릭.
- `src/mirrors.py` 거울 자리와 사다리 눈금, `src/mirror.vert`·`mirror.frag` 거울 유리·사다리·계단, `src/room.vert`·`floor.frag` 바닥(박 세기, 거울 속 바닥), `src/strand.vert`·`strand.frag` 소리 줄(거울 속 반사 포함).
- `src/shell.py` 예전 방 껍질. 오프라인 도구(`tools/try_canon.py`, `tools/song_demo.py`)만 쓴다.
- 바꾸기 전 버전(곡면 벽): `Backup/v1-before-redesign/` (git 밖).
- `src/body.py`, `pitch.py`, `background.py`, `cutout.frag`, `colour.py` Breath Marbling 에서 가져옴.
- `tools/try_canon.py` 녹음 파일로 오프라인 실행: `python3 tools/try_canon.py takes/test_take.wav 100 2`
- `tools/sketch_canon.py` 카논이 되는 선율을 찾아 소리 스케치를 만듦, `tools/make_test_canon.py` 그 선율로 시험 파일(`takes/test_canon.wav`).
