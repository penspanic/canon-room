"""Run the canon room on a recording, outside TouchDesigner, and write what you would hear.

  python3 tools/try_canon.py takes/test_take.wav [bpm] [delay beats]

Writes .build/try/<name>_room.wav (the room's voice alone) and <name>_mix.wav (stereo: you on
the left, the room on the right), and checks the room's pitch against what it should be.
The wall changes every 8 seconds: left, right, front.
"""
import math
import sys
import time
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import canon  # noqa: E402
import colour  # noqa: E402
import mirrors  # noqa: E402


def read(path):
    with wave.open(str(path)) as w:
        rate, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
    return (x.reshape(-1, ch).mean(axis=1) if ch > 1 else x), rate


def write(path, y, rate):
    y = np.atleast_2d(y.T).T if y.ndim == 1 else y
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(y.shape[1] if y.ndim > 1 else 1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype('<i2').tobytes())


def main():
    src = Path(sys.argv[1])
    bpm = float(sys.argv[2]) if len(sys.argv) > 2 else 100.0
    beats = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    x, rate = read(src)
    c = canon.Canon(mirrors, colour.note_colour, rate)
    c.bpm, c.delay_beats, c.latency = bpm, beats, 0.0
    hop = rate / 60.0
    out = np.zeros(len(x))
    worst, total = 0.0, 0.0
    checks = []
    for f in range(int(len(x) / hop)):
        a, b = int(f * hop), int((f + 1) * hop)
        now = b / rate
        c.aim = canon.ZONES[int(now // 8) % 3]
        t0 = time.perf_counter()
        out[a:b] = c.process(now, x[a:b])
        c.step(now, 1 / 60)
        lines = c.strands(now)
        dt = time.perf_counter() - t0
        worst, total = max(worst, dt), total + dt
        h = c.history[-1]
        if h['note'] is not None:
            checks.append((now, h['note'] + h['shift']))
    D = c.delay()
    # Pitch of the room's voice, D later, against what it should be.
    good = bad = 0
    for t, want in checks:
        i = int((t + D) * rate)
        seg = out[i - 2048:i]
        if len(seg) < 2048 or np.sqrt(np.mean(seg ** 2)) < 0.004:
            continue
        c.ring = seg.copy()
        hz, clear = c._detect()
        if hz <= 0:
            continue
        got = 69 + 12 * math.log2(hz / 440)
        if abs(((got - want) + 6) % 12 - 6) < 0.5:
            good += 1
        else:
            bad += 1
    name = src.stem
    folder = ROOT / '.build' / 'try'
    folder.mkdir(parents=True, exist_ok=True)
    peak = max(np.max(np.abs(out)), 1e-9)
    write(folder / f'{name}_room.wav', out * 0.8 / peak, rate)
    mix = np.stack([x * 0.8 / np.max(np.abs(x)), out * 0.8 / peak], axis=1)
    write(folder / f'{name}_mix.wav', mix, rate)
    print(f'{len(x) / rate:.1f}s, delay {D:.2f}s, room pitch right {good} / {good + bad} frames, '
          f'slowest frame {worst * 1000:.1f} ms, mean {total / max(f, 1) * 1000:.2f} ms')


if __name__ == '__main__':
    main()
