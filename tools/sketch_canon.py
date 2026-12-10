"""Sketch of the canon room (idea 5): what is played comes back a little later from the wall
faced, moved by that wall's interval within the key, so playing makes a canon. The leader line
here is searched so that it works against its own follower; the follower is synthesized from
the score (in the room it would be the player's own sound, pitch-shifted).

  python3 tools/sketch_canon.py
"""
import json
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '.build' / 'canon'
RATE = 44100
BEAT = 0.6
SCALE = [0, 2, 4, 5, 7, 9, 11]          # C major
DELAY = 2                                # beats the room's voice comes after
WALLS = {'left': -7, 'right': 2}         # scale steps: an octave below, a third above
NAMES = {'left': '옥타브 아래', 'right': '3도 위'}
RHYTHMS = [[1, 1, 1, 1], [.5, .5, 1, 1, 1], [1, .5, .5, 2], [2, 1, 1], [1, 1, .5, .5, 1],
           [.5, .5, .5, .5, 2], [1.5, .5, 1, 1]]
CONSONANT = {0: 1.0, 3: 1.0, 4: 1.0, 7: 0.8, 8: 0.9, 9: 0.9, 5: 0.2}


def midi(deg):
    return 60 + 12 * (deg // 7) + SCALE[deg % 7]


def search(bars, step, rng, first=0, last=0):
    """A line (scale degrees) of bars 4/4 bars whose canon at step scale steps, DELAY beats
    later, keeps consonant: annealing over pitches with a fixed rhythm."""
    rhythm = [d for _ in range(bars) for d in RHYTHMS[rng.integers(len(RHYTHMS))]]
    rhythm[-1] = max(rhythm[-1], 2)
    total = sum(rhythm)
    starts = np.concatenate([[0], np.cumsum(rhythm)[:-1]])
    n = len(rhythm)

    def at(deg, t):
        k = np.searchsorted(starts, t, side='right') - 1
        return deg[k]

    def cost(deg):
        c = 0.0
        for t in np.arange(DELAY, total, 0.5):
            a, b = midi(at(deg, t)), midi(at(deg, t - DELAY) + step)
            iv = abs(a - b) % 12
            w = 2.0 if t % 1 == 0 else 1.0
            c += w * (1 - CONSONANT.get(iv, -0.6))
            if a == b:
                c += 1.5                                   # not the same note
        d = np.diff(deg)
        c += 0.6 * np.sum(np.abs(d) > 2) + 2.0 * np.sum(np.abs(d) > 4) + 0.8 * np.sum(d == 0)
        c -= 0.35 * np.sum(np.abs(d) == 1)                     # a singing line moves by step
        c += 1.2 * np.sum(deg[2:] == deg[:-2])                 # no back-and-forth
        c += 0.8 * max(0, 5 - (deg.max() - deg.min()))          # use some range
        turns = np.sum(np.diff(np.sign(d[d != 0])) != 0) if np.any(d) else 0
        c += 0.5 * max(0, turns - len(deg) / 2.5)               # long arcs, not zigzag
        c += 3 * (deg[0] != first) + 3 * (deg[-1] % 7 != last % 7)
        return c

    deg = np.array([first + int(x) for x in np.cumsum(rng.integers(-1, 2, n))])
    deg = np.clip(deg, -3, 8)
    best, bc = deg.copy(), cost(deg)
    cur, cc = deg.copy(), bc
    for it in range(20000):
        T = 2.0 * (1 - it / 20000) + 0.02
        nxt = cur.copy()
        k = rng.integers(n)
        nxt[k] = np.clip(nxt[k] + rng.choice([-2, -1, 1, 2]), -3, 8)
        nc = cost(nxt)
        if nc < cc or rng.random() < np.exp((cc - nc) / T):
            cur, cc = nxt, nc
            if cc < bc:
                best, bc = cur.copy(), cc
    return [(float(s), float(r), int(d)) for s, r, d in zip(starts, rhythm, best)], bc


def tone(m, seconds, bright, rng):
    t = np.arange(int(RATE * seconds)) / RATE
    f = 440.0 * 2 ** ((m - 69) / 12) * (1 + 0.005 * np.sin(2 * np.pi * 5.2 * t) * np.clip((t - 0.25) / 0.4, 0, 1))
    ph = 2 * np.pi * np.cumsum(f) / RATE
    y = sum(np.sin(k * ph) * (1.0 / k ** (1.1 if bright else 1.8)) * (1.0 if k % 2 else 0.55) for k in range(1, 12))
    breath = np.convolve(rng.standard_normal(len(t)), np.ones(8) / 8, 'same') * (0.05 if bright else 0.02)
    att = 0.04 if bright else 0.07
    env = np.minimum(np.clip(t / att, 0, 1), np.clip((seconds - t) / 0.07, 0, 1))
    return (y * 0.16 + breath * np.clip(1 - t / 0.15, 0.3, 1)) * env


def room(y, seconds=1.6, seed=5):
    rng = np.random.default_rng(seed)
    n = int(RATE * seconds)
    ir = rng.standard_normal(n) * np.exp(-np.arange(n) / RATE * 6.9 / seconds)
    ir[0] = 0
    out = np.fft.irfft(np.fft.rfft(y, len(y) + n) * np.fft.rfft(ir, len(y) + n))[:len(y)]
    return out / (np.sqrt(np.mean(out ** 2)) + 1e-9) * np.sqrt(np.mean(y ** 2)) * 0.35


def main():
    rng = np.random.default_rng(11)
    # Sections: (wall, bars). The last one turns from left to right half way.
    plan = [('left', 4), ('right', 4), ('turn', 4)]
    notes, follow, aims, captions = [], [], [], []
    t0 = 0.0
    for wall, bars in plan:
        steps = WALLS['left'] if wall in ('left', 'turn') else WALLS['right']
        if wall == 'turn':
            # first two bars to the left, then the right: search each half for its interval
            a, _ = search(2, WALLS['left'], rng, first=4, last=0)
            b, _ = search(2, WALLS['right'], rng, first=0, last=0)
            line = a + [(s + 8, r, d) for s, r, d in b]
            aims += [(t0, 'left'), (t0 + 8, 'right')]
            captions.append((t0, '선율 도중에 왼쪽에서 오른쪽으로 돌면, 따라오는 성부의 음정이 바뀐다'))
        else:
            line, c = search(bars, steps, rng, first=0, last=0)
            aims.append((t0, wall))
            captions.append((t0, '%s 벽을 보고 분다: 방이 %d박 뒤에 %s로 따라온다' % (
                '왼쪽' if wall == 'left' else '오른쪽', DELAY, NAMES[wall])))
        for s, r, d in line:
            notes.append((t0 + s, r, d))
        t0 += bars * 4 + 2                                   # two beats of rest between
    total = t0 + DELAY + 2
    aim_at = lambda t: [w for b, w in aims if b <= t][-1]
    for s, r, d in notes:
        wall = aim_at(s)
        follow.append((s + DELAY, r, d + WALLS[wall], wall))
    n = int(total * BEAT * RATE)
    lead = np.zeros(n)
    fol = {'left': np.zeros(n), 'right': np.zeros(n)}
    for s, r, d in notes:
        i = int(s * BEAT * RATE)
        y = tone(midi(d), r * BEAT, True, rng)
        lead[i:i + len(y)] += y[:n - i]
    for s, r, d, wall in follow:
        i = int(s * BEAT * RATE)
        y = tone(midi(d), r * BEAT, False, rng) * 0.8
        fol[wall][i:i + len(y)] += y[:n - i]
    for w in fol:
        fol[w] = fol[w] + room(fol[w])
    # Stereo: the player in the middle, the room's voice from the wall it comes off.
    L = lead * 0.75 + fol['left'] * 0.95 + fol['right'] * 0.25
    R = lead * 0.75 + fol['left'] * 0.25 + fol['right'] * 0.95
    mix = np.stack([L, R], 1)
    mix *= 0.89 / np.max(np.abs(mix))
    with wave.open(str(OUT / 'canon.wav'), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())
    solo = lead * 0.89 / np.max(np.abs(lead))
    with wave.open(str(OUT / 'alone.wav'), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes((solo * 32767).astype(np.int16).tobytes())
    json.dump({'lead': [(s * BEAT, r * BEAT, midi(d)) for s, r, d in notes],
               'follow': [(s * BEAT, r * BEAT, midi(d), w) for s, r, d, w in follow],
               'aims': [(b * BEAT, w) for b, w in aims], 'captions': [(b * BEAT, c) for b, c in captions],
               'seconds': n / RATE, 'beat': BEAT}, open(OUT / 'track.json', 'w'))
    print(f'{n / RATE:.1f}s, {len(notes)} notes')


if __name__ == '__main__':
    main()
