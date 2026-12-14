"""Make a backing set: Backings/<name>/ with the accompaniment's audio and set.json (tempo, where
bar 1 starts, the chords one per bar). TouchDesigner loads the folder (Set parameter) and Space
plays it from the top; see src/engine.py BACKING SETS.

From a recording (e.g. iReal Pro: Share > Export as Audio, the chart's form played a number of
times; any count-in goes before bar 1):

  python3 tools/make_set.py ii-v-i-vi --audio ~/Downloads/song.m4a --bpm 120 \
      --chords "Dm7 G7 Cmaj7 Am7" --countin 1 --title "ii V I vi, medium swing"

  --countin N    bars of count-in before bar 1 (or --start SECONDS for an exact place)
  --key, --scale the key the room counts in (default C major)

--loop: the count-in plays once, then the form goes round and round (Space stops it).

A placeholder to try the pipeline without a recording (simple comping, bass and ride, made here):

  python3 tools/make_set.py test-251 --placeholder 32 --bpm 100 --chords "Dm7 G7 Cmaj7 Am7"

The audio is converted to 44.1 kHz wav (backing.wav, not in git); set.json is in git.
"""
import argparse
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import canon  # noqa: E402

RATE = 44100


def placeholder(chords, bars, bpm, countin):
    """Comping on 2 and 4, a walking-ish bass (root, fifth) and a ride, swung. Only for trying sets."""
    beat = 60.0 / bpm
    n_bar = int(round(RATE * beat * 4))
    y = np.zeros(n_bar * (bars + countin))
    rng = np.random.default_rng(1)

    def note(m, seconds, amp, harm):
        t = np.arange(int(RATE * seconds)) / RATE
        f = 440.0 * 2 ** ((m - 69) / 12)
        v = sum(np.sin(2 * np.pi * f * k * t) / k ** harm for k in range(1, 6))
        return v * amp * np.exp(-t * 3.0) * np.clip(t / 0.01, 0, 1)

    def put(i, x):
        y[i:i + len(x)] += x[:len(y) - i]

    def tick(i, amp, hz=900.0):
        t = np.arange(int(RATE * 0.03)) / RATE
        put(i, np.sin(2 * np.pi * hz * t) * np.exp(-t * 120) * amp)

    for b in range(countin):
        for k in range(4):
            tick(b * n_bar + int(k * beat * RATE), 0.5 if k == 0 else 0.35)
    for b in range(bars):
        _, root, pcs = chords[b % len(chords)]
        at = (countin + b) * n_bar
        for k in (1, 3):                      # comp on 2 and 4
            for pc in pcs:
                put(at + int(k * beat * RATE), note(52 + (pc - 4) % 12, beat * 0.7, 0.05, 2.0))   # E3..D#4
        fifth = (root + 7) % 12
        for k, pc in enumerate((root, fifth, root, fifth)):   # bass, quarter notes
            put(at + int(k * beat * RATE), note(36 + pc, beat * 0.9, 0.16, 3.0))
        for k in range(4):                    # ride: ding, ding-a (swung eighths)
            for off in ((0.0,) if k % 2 == 0 else (0.0, 2 / 3)):
                i = at + int((k + off) * beat * RATE)
                t = np.arange(int(RATE * 0.25)) / RATE
                put(i, rng.standard_normal(len(t)) * np.exp(-t * 18) * 0.03)
    return y * (0.8 / max(np.abs(y).max(), 1e-9))


def read_wav(path):
    with wave.open(str(path)) as f:
        ch, n = f.getnchannels(), f.getnframes()
        x = np.frombuffer(f.readframes(n), '<i2').astype(np.float64) / 32768
    return x.reshape(-1, ch)


def write_wav(path, x):
    with wave.open(str(path), 'wb') as f:
        f.setnchannels(x.shape[1])
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())


def make_loop(audio, out, start, form_seconds, fade=0.25):
    """intro.wav = everything before bar 1 (the count-in), loop.wav = whole turns of the form from
    bar 1, as many as the recording holds with a little to spare. The loop's first moments are
    faded over from what the recording plays right after its last bar (the next turn's start,
    with the last bar's cymbals still ringing), so going round sounds like the recording going on."""
    x = read_wav(audio)
    a = int(round(start * RATE))
    form = int(round(form_seconds * RATE))
    f = int(fade * RATE)
    turns = (len(x) - a - f) // form
    if turns < 1:
        sys.exit('the recording holds less than one turn of the form after bar 1')
    b = a + turns * form
    body = x[a:b].copy()
    w = np.linspace(0.0, 1.0, f)[:, None]
    body[:f] = x[b:b + f] * (1 - w) + x[a:a + f] * w
    write_wav(out / 'intro.wav', x[:a])
    write_wav(out / 'loop.wav', body)
    print('loop: %d turns of the form, %.1f s' % (turns, turns * form / RATE))
    return {'intro': 'intro.wav', 'audio': 'loop.wav', 'loop': True}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('name')
    ap.add_argument('--audio')
    ap.add_argument('--placeholder', type=int, metavar='BARS')
    ap.add_argument('--bpm', type=float, required=True)
    ap.add_argument('--chords', required=True, help='one per bar, e.g. "Dm7 G7 Cmaj7 Am7"')
    ap.add_argument('--countin', type=float, default=0, help='bars before bar 1')
    ap.add_argument('--start', type=float, help='seconds before bar 1 (instead of --countin)')
    ap.add_argument('--key', default='C')
    ap.add_argument('--scale', default='major')
    ap.add_argument('--title')
    ap.add_argument('--loop', action='store_true',
                    help='play the count-in once, then the form round and round (intro.wav + loop.wav)')
    a = ap.parse_args()

    chords = canon.parse_progression(a.chords)
    bad = [w for w in a.chords.replace('|', ' ').split() if canon.parse_chord(w) is None]
    if bad or not chords:
        sys.exit('not chords: %s' % ' '.join(bad))
    out = ROOT / 'Backings' / a.name
    out.mkdir(parents=True, exist_ok=True)
    audio = out / 'backing.wav'
    if a.placeholder:
        y = placeholder(chords, a.placeholder, a.bpm, int(a.countin))
        with wave.open(str(audio), 'wb') as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(RATE)
            f.writeframes((y * 32767).astype('<i2').tobytes())
    elif a.audio:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(Path(a.audio).expanduser()), '-ar', str(RATE),
                        '-ac', '2', str(audio)], check=True)
    else:
        sys.exit('give --audio FILE or --placeholder BARS')
    start = a.start if a.start is not None else a.countin * 4 * 60.0 / a.bpm
    data = {'title': a.title or a.name, 'audio': audio.name, 'bpm': a.bpm, 'start': round(start, 4),
            'chords': [w for w, _, _ in chords], 'key': a.key, 'scale': a.scale}
    if a.loop:
        data.update(make_loop(audio, out, start, len(chords) * 4 * 60.0 / a.bpm))
    (out / 'set.json').write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    with wave.open(str(audio)) as f:
        seconds = f.getnframes() / f.getframerate()
    print('%s  %.1f s, %.1f bars after bar 1' % (out, seconds, (seconds - start) / (4 * 60.0 / a.bpm)))


if __name__ == '__main__':
    main()
