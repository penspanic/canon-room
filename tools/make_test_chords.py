"""Write takes/test_chords.wav: a line over the progression Dm7 G7 Cmaj7 Am7 (ii V I vi in C), two
turns (8 bars) at 100 bpm, exactly two turns of src/engine.py's click so it stays with the pad
when both loop. Try it with Source = Test file; src/engine.py restarts the click and the pad,
cue the test file at the same moment.

  python3 tools/make_test_chords.py          # 100 bpm: takes/test_chords.wav
  python3 tools/make_test_chords.py 120      # takes/test_chords_120.wav
"""
import sys
import wave
from pathlib import Path

import numpy as np

from sketch_canon import RATE, tone

ROOT = Path(__file__).resolve().parent.parent
BPM = int(sys.argv[1]) if len(sys.argv) > 1 else 100
NAMES = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
# One bar per line (beats after the colon, default 1). '-' is a rest.
LINE = '''D4 F4 A4 C5
    B4 A4:.5 G4:.5 F4 D4
    E4 G4 B4 A4
    C5:2 A4 E4
    F4:.5 E4:.5 D4 A4 C5
    B4 G4 F4 D4
    E4:1.5 D4:.5 C4 G4
    A4:3 -'''


def midi(name):
    return 12 * (int(name[-1]) + 1) + NAMES[name[0]] + name[1:-1].count('#') - name[1:-1].count('b')


def main():
    beat = 60.0 / BPM
    bar_n = int(round(RATE * beat * 4))
    y = np.zeros(bar_n * 8)
    rng = np.random.default_rng(3)
    t = 0.0
    for word in LINE.split():
        name, _, d = word.partition(':')
        d = float(d) if d else 1.0
        if name != '-':
            note = tone(midi(name), d * beat * 0.88, True, rng)
            i = int(round(t * beat * RATE))
            y[i:i + len(note)] += note[:len(y) - i]
        t += d
    y *= 0.8 / max(np.abs(y).max(), 1e-9)
    out = ROOT / 'takes' / ('test_chords.wav' if BPM == 100 else 'test_chords_%d.wav' % BPM)
    with wave.open(str(out), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((y * 32767).astype('<i2').tobytes())
    print(out, len(y) / RATE, 's')


if __name__ == '__main__':
    main()
