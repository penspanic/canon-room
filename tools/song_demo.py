"""Play well-known melodies into the canon room (offline, the real engine in src/canon.py) and
make a video with a title card per song: what to set and where to aim.

  python3 tools/song_demo.py        # .build/songs/demo.mp4
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'tools'))
import canon  # noqa: E402
import colour  # noqa: E402
import mirrors  # noqa: E402
import songs  # noqa: E402
from sketch_canon import RATE, room, tone  # noqa: E402
from try_canon import write  # noqa: E402

OUT = ROOT / '.build' / 'songs'
WALL_NAME = {'left': '왼쪽 벽(3도 아래)', 'right': '오른쪽 벽(3도 위)', 'front': '들어 올림(5도 위)'}
# (song, bpm, delay beats, [(from beat, wall)], what to say on the card). Walls as src/canon.py STEPS.
PROGRAM = [
    ('Twinkle Twinkle (반짝반짝 작은 별)', 96, 4, [(0, 'left')], '왼쪽만 보고 분다'),
    ('Frère Jacques (네 형제/우리 형제)', 112, 4, [(0, 'left'), (12, 'right'), (24, 'front')],
     '어느 벽을 봐도 맞는 곡: 왼쪽 → 오른쪽 → 들어 올림'),
    ('Happy Birthday', 100, 4, [(0, 'left')], '왼쪽만 보고 분다'),
    ('Jingle Bells (후렴)', 120, 1, [(0, 'left'), (32, 'front')], '1박으로 바꾸고: 앞 절 왼쪽, 뒤 절 들어 올림'),
]
FONT = '/System/Library/Fonts/AppleSDGothicNeo.ttc'


def melody(notes, beat, rng):
    end = float(notes[-1][0] + notes[-1][1])
    y = np.zeros(int((end + 0.5) * beat * RATE))
    for s, d, m in notes:
        i = int(float(s) * beat * RATE)
        n = tone(m, float(d) * beat * 0.94, True, rng)
        y[i:i + len(n)] += n[:len(y) - i]
    return y


def run(x, bpm, delay, aims):
    c = canon.Canon(mirrors, colour.note_colour, RATE)
    c.bpm, c.delay_beats, c.latency = bpm, delay, 0.0
    lead = 0.3
    pad = np.concatenate([np.zeros(int(lead * RATE)), x, np.zeros(int((c.delay() + 1.5) * RATE))])
    out = np.zeros(len(pad))
    hop = RATE // 60
    for i in range(0, len(pad) - hop, hop):
        beat = ((i + hop) / RATE - lead) / c.beat()
        c.aim = ([w for b, w in aims if b <= beat + 0.25] or [aims[0][1]])[-1]   # turning just before the note
        out[i:i + hop] = c.process((i + hop) / RATE, pad[i:i + hop])
    return pad, out, c


def card(path, title, lines):
    im = Image.new('RGB', (1280, 720), (10, 11, 16))
    d = ImageDraw.Draw(im)
    d.text((80, 200), title, font=ImageFont.truetype(FONT, 52, index=6), fill=(240, 240, 245))
    for k, t in enumerate(lines):
        d.text((80, 310 + k * 56), t, font=ImageFont.truetype(FONT, 34, index=2), fill=(190, 195, 210))
    im.save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(3)
    parts, cards = [], []
    for k, (song, bpm, delay, aims, how) in enumerate(PROGRAM):
        notes = songs.parse(songs.SONGS[song])
        x = melody(notes, 60 / bpm, rng)
        me, rm, c = run(x, bpm, delay, aims)
        rm = rm + room(rm)
        # The room's voice from the wall it comes off (as src/voice.py pans it).
        wall_at = np.array([[w for b, w in aims if b == 0 or b <= ((i / RATE - 0.3) - c.delay()) / c.beat() + 0.25][-1]
                            for i in range(0, len(rm), 441)])
        pans = {'left': (1.0, 0.35), 'right': (0.35, 1.0), 'front': (0.8, 0.8)}
        gl = np.repeat([pans[w][0] for w in wall_at], 441)[:len(rm)]
        gr = np.repeat([pans[w][1] for w in wall_at], 441)[:len(rm)]
        mix = np.stack([me * 0.7 + rm * gl, me * 0.7 + rm * gr], 1)
        mix *= 0.85 / np.abs(mix).max()
        part = np.concatenate([mix, np.zeros((int(1.2 * RATE), 2))])
        parts.append(part)
        img = OUT / f'card{k}.png'
        turns = ' → '.join(WALL_NAME[w] for b, w in aims)
        card(img, song, [turns, f'{delay}박 뒤에 따라옴,  {bpm} bpm,  C장조', how])
        cards.append((img, len(part) / RATE))
        print(f'{song}: {len(part) / RATE:.1f}s')
    write(OUT / 'demo.wav', np.concatenate(parts), RATE)
    lst = OUT / 'cards.txt'
    lst.write_text(''.join(f"file '{p}'\nduration {s:.3f}\n" for p, s in cards) + f"file '{cards[-1][0]}'\n")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), '-i', str(OUT / 'demo.wav'),
                    '-c:v', 'libx264', '-r', '25', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-shortest',
                    str(OUT / 'demo.mp4')], check=True)
    print(OUT / 'demo.mp4')


if __name__ == '__main__':
    main()
