"""Make a backing set: Backings/<name>/ with the accompaniment's audio and set.json (tempo, where
bar 1 starts, the chords one per bar). TouchDesigner loads the folder (Set parameter) and Enter
plays it from the top; see src/engine.py BACKING SETS.

From a recording (e.g. iReal Pro: Share > Export as Audio, the chart's form played a number of
times; any count-in goes before bar 1):

  python3 tools/make_set.py ii-v-i-vi --audio ~/Downloads/song.m4a --bpm 120 \
      --chords "Dm7 G7 Cmaj7 Am7" --countin 1 --title "ii V I vi, medium swing"

  --countin N    bars of count-in before bar 1 (or --start SECONDS for an exact place)
  --key, --scale the key the room counts in (default C major)

--loop: the count-in plays once, then the form goes round and round (Enter stops it).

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
    ap.add_argument('--audio', required=True)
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
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(Path(a.audio).expanduser()), '-ar', str(RATE),
                    '-ac', '2', str(audio)], check=True)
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
