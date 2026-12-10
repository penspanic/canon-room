"""Write takes/test_phrases.wav: short melodic phrases with rests between them, played by a
simple reed-like synth. Lets the room be tried without an instrument (silence mode).

  python3 tools/make_test_phrases.py
"""
import importlib.util
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('answer', ROOT / 'src' / 'answer.py')
answer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(answer)

RATE = 44100
BEAT = 0.6
# (MIDI note, beats); None = rest. Low, middle and high phrases so all heights are seen.
PHRASES = [
    [(62, .5), (65, .5), (69, .5), (72, 1), (70, .5), (69, 1.5)],
    [(57, 1), (55, .5), (53, .5), (52, .5), (50, 1.5)],
    [(74, .5), (76, .5), (77, .5), (79, .5), (81, 1), (79, .5), (76, 1.5)],
    [(60, .5), (63, .5), (67, .5), (70, .5), (69, .5), (67, .5), (65, 2)],
]
REST = 7.0        # seconds after each phrase: time for the room to answer


def tone(note, seconds):
    t = np.arange(int(RATE * seconds)) / RATE
    hz = 440 * 2 ** ((note - 69) / 12) * (1 + 0.004 * np.sin(2 * np.pi * 5.5 * t) * np.clip(t / 0.3, 0, 1))
    phase = 2 * np.pi * np.cumsum(hz) / RATE
    y = sum(np.sin(k * phase) / k ** 1.3 for k in range(1, 9))
    env = np.minimum(np.clip(t / 0.03, 0, 1), np.clip((seconds - t) / 0.06, 0, 1))
    return y * env * 0.18


def main():
    parts = [np.zeros(int(RATE * 1.0))]
    for phrase in PHRASES:
        for note, beats in phrase:
            parts.append(tone(note, beats * BEAT))
        parts.append(np.zeros(int(RATE * REST)))
    y = np.concatenate(parts)
    path = ROOT / 'takes' / 'test_phrases.wav'
    answer.write_wav(str(path), y, RATE)
    print(path, f'{len(y) / RATE:.1f}s')


if __name__ == '__main__':
    main()
