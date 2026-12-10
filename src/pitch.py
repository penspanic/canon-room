# Finds the note being played. Runs as the Script CHOP /project1/sound/pitch.
# Its input is the instrument sound. Each frame it adds that frame's samples to a short buffer
# (2048 samples, about 43 ms) and finds the period with the normalised square difference
# function (McLeod pitch method). Outputs:
#   note    MIDI note number (60 = C4), kept after the sound stops
#   hz      frequency, 0 when there is no clear pitch
#   clear   how periodic the sound is, 0..1 (low for breath noise and silence)
import math
import numpy as np

WINDOW = 2048
MIN_HZ, MAX_HZ = 70.0, 1600.0
CLEAR_MIN = 0.75          # below this the sound has no clear pitch
NEW_NOTE = 0.6            # a jump larger than this (semitones) is a new note, taken at once

state = {'buf': np.zeros(WINDOW), 'note': 60.0, 'hz': 0.0, 'clear': 0.0}


def detect(x, rate):
    """(hz, clarity) of a mono buffer, or (0, clarity) when there is no clear pitch."""
    x = x - x.mean()
    n = len(x)
    if np.dot(x, x) < 1e-7:
        return 0.0, 0.0
    spec = np.fft.rfft(x, 2 * n)
    acf = np.fft.irfft(spec * np.conj(spec))[:n]
    sq = np.cumsum(x * x)
    tau = np.arange(n)
    m = sq[n - 1 - tau] + (sq[-1] - np.concatenate(([0.0], sq[:-1])))
    nsdf = 2.0 * acf / np.maximum(m, 1e-12)

    lo = max(int(rate / MAX_HZ), 2)
    hi = min(int(rate / MIN_HZ), n // 2)
    seg = nsdf[lo:hi]
    best = float(seg.max())
    if best < CLEAR_MIN:
        return 0.0, best
    # The first peak close to the best one is the fundamental (later peaks are multiples of it).
    peaks = np.flatnonzero((seg[1:-1] > seg[:-2]) & (seg[1:-1] >= seg[2:]) & (seg[1:-1] >= 0.9 * best)) + 1
    if peaks.size == 0:
        return 0.0, best
    t = int(peaks[0]) + lo
    a, b, c = nsdf[t - 1], nsdf[t], nsdf[t + 1]
    d = a - 2.0 * b + c
    period = t + (0.5 * (a - c) / d if d != 0 else 0.0)
    return rate / period, float(b)


def onSetupParameters(scriptOp):
    page = scriptOp.appendCustomPage('Pitch')
    page.appendFloat('Tick', label='Tick (cook every frame)')
    return


def onPulse(par):
    return


def onCook(scriptOp):
    scriptOp.clear()
    inp = scriptOp.inputs[0] if scriptOp.inputs else None
    if inp is not None and inp.numChans and inp.numSamples:
        new = inp[0].numpyArray().astype(np.float64)[-WINDOW:]
        buf = state['buf']
        state['buf'] = np.concatenate([buf[len(new):], new])
        hz, clear = detect(state['buf'], inp.rate)
        state['clear'] += (clear - state['clear']) * 0.3
        state['hz'] = hz
        if hz > 0:
            note = 69.0 + 12.0 * math.log2(hz / 440.0)
            if abs(note - state['note']) > NEW_NOTE:
                state['note'] = note
            else:
                state['note'] += (note - state['note']) * 0.3
    scriptOp.isTimeSlice = False      # one value per frame, not a slice of audio samples
    scriptOp.numSamples = 1
    for name in ('note', 'hz', 'clear'):
        scriptOp.appendChan(name)[0] = state[name]
    return
