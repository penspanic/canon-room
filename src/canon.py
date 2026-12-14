# The canon room. Plain Python + numpy (no TouchDesigner), so it can be run on a recording
# outside TouchDesigner (tools/try_canon.py). Inside TouchDesigner, src/voice.py feeds it the
# instrument's sound and plays what it returns; src/engine.py draws it.
#
# What the player plays comes back DELAY beats later from the wall the instrument pointed at
# when it was played, moved by that wall's interval inside the key: the room sings a second
# voice of a canon. Default walls: left a third below, right a third above, front a fifth
# above (scale steps, STEPS). The interval is counted in the key (Key, Scale): in C major a
# third above C is E, above D is F. Each note keeps the player's own sound, intonation and
# vibrato; it is moved by a whole number of semitones. Facing the camera (no wall) the room
# stays quiet, so the player can also play alone.
#
# Sound: a pitch-synchronous grain shifter (Shifter). The room's voice is late anyway, so it can
# look ahead: a note's attack is moved by the note's interval, not the silence's before it.
#
# Picture (the room is src/mirrors.py: three mirrors, each with a scale ladder on the glass):
#   going    what is played streams out from in front of the player as a pale string of beads.
#            Aimed at a mirror it flies there and touches the glass on its note's rung just when
#            the room sings it back; facing the camera it flies toward the camera and fades.
#   back     the room's copy leaves the mirror as a solid line in the mirror's colour, climbing
#            or stepping down the interval one scale degree at a time, and fades.
# The mirrors show real reflections of both (src/strand.vert), and the ladder on the glass lights
# the steps the note takes (src/mirror.frag, from Canon.rungs).
import math

import numpy as np

KEYS = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
SCALES = {'major': [0, 2, 4, 5, 7, 9, 11], 'minor': [0, 2, 3, 5, 7, 8, 10]}
STEPS = {'left': -2, 'right': 2, 'front': 4}     # scale steps each wall moves a note by
STEP_NAMES = {-7: 'an octave below', -5: 'a sixth below', -4: 'a fifth below', -2: 'a third below',
              0: 'in unison', 2: 'a third above', 4: 'a fifth above', 5: 'a sixth above', 7: 'an octave above'}

WINDOW = 2048           # samples the pitch is measured over
CLEAR = 0.8             # clarity above which a pitch counts
GATE = 0.004            # RMS below which the player is silent
HOLD = 0.6              # semitones the pitch must leave the note by to change note...
HOLD_FRAMES = 2         # ...for this many blocks
AHEAD = 0.08            # seconds a note's interval reaches back over the sound before it (attack)
BEHIND = 0.2            # seconds it stays over the sound after it (release)
DEFAULT_HZ = 160.0      # grain period for sound without pitch
FADE = 0.03             # seconds the room's ear opens or shuts in when the aim comes or goes

# Aiming (src/body.py swing and raise). Each wall is entered past ON and left only below OFF,
# so a wobble at the edge does not flip it.
RAISE_ON, RAISE_OFF = 0.6, 0.4     # 0.6 = hands 0.15 shoulder widths above neutral (src/body.py RAISE_SPAN 0.25), measured 12-14
SIDE_ON, SIDE_OFF = 0.25, 0.12
# Raised past SIDE_LIFT_FROM, a side needs a bigger turn: at the raise threshold (0.7) about 1.9x.
# Below it the raise is only the tracking's wobble in a level posture and changes nothing.
SIDE_LIFT, SIDE_LIFT_FROM = 1.5, 0.4

STACK = np.array([0.0, 1.25, 2.2])     # in front of the player, where the line starts
ZONES = ('left', 'right', 'front')
AIM_DIR = {'left': np.array([-1.0, 0.1, -0.85]),
           'right': np.array([1.0, 0.1, -0.85]),
           'front': np.array([0.0, 0.75, -1.0])}
ZONE_TINT = {'left': np.array([1.0, 0.6, 0.3]),
             'right': np.array([0.35, 0.85, 1.0]),
             'front': np.array([0.85, 0.6, 1.0])}
GOING, BACK = 0, 1      # the line's form (src/strand.vert): on its way out, or the room's copy
SOLO_TIME = 2.2         # seconds a line played toward the camera takes to fly off and fade
SOLO_DIR = np.array([0.0, 0.9, 2.2])   # where it goes in that time: forward (toward the camera) and up
CLIMB = 0.55            # share of the way back spent climbing the interval's steps
GOING_THIN = 0.55       # the going line is thinner than the room's copy

STRAND = 160            # points along each line
STRANDS = 10            # lines drawn at once
SEMITONE = 1.0 / 15     # metres of height per semitone
RADIUS = (0.035, 0.1)   # the line's radius: quiet .. loud
GAP = 0.18              # seconds of silence that end one line and start the next
RETURN = 2.6            # seconds a line takes to leave the mirror and fade
OUT_DIST = 2.8          # metres it travels away from the mirror
RUNG_UP = 0.15          # metres the room's copy rises per semitone as it flies back (the glass uses 0.085)


def smooth(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3 - 2 * u)


def lerp(a, b, u):
    return a + (b - a) * u


def scale_pitch(degree, key, scale):
    """The pitch (semitones above C4 = 60) of a scale degree counted from the key's tonic
    nearest above C4 (degree 0 = tonic in octave 4)."""
    s = SCALES[scale]
    return 60 + key + 12 * (degree // 7) + s[degree % 7]


def interval(note, steps, key, scale):
    """Semitones that move note (a whole MIDI note) by steps scale steps in the key. A note
    outside the scale is moved like the scale note just below it."""
    s = SCALES[scale]
    rel = note - 60 - key
    octave, pc = divmod(rel, 12)
    below = max(i for i, p in enumerate(s) if p <= pc)
    degree = octave * 7 + below
    off = pc - s[below]
    return scale_pitch(degree + steps, key, scale) + off - note


# ------------------------------------------------------------------ chords
# A progression is written as chord symbols, one per bar, looped: "Dm7 G7 Cmaj7 Am7".
# Qualities: intervals in semitones above the root.
QUALITIES = {'': (0, 4, 7), 'maj': (0, 4, 7), 'm': (0, 3, 7), 'min': (0, 3, 7), 'dim': (0, 3, 6),
             'aug': (0, 4, 8), '+': (0, 4, 8), 'sus2': (0, 2, 7), 'sus4': (0, 5, 7), 'sus': (0, 5, 7),
             '6': (0, 4, 7, 9), 'm6': (0, 3, 7, 9), '7': (0, 4, 7, 10), 'maj7': (0, 4, 7, 11),
             'M7': (0, 4, 7, 11), 'm7': (0, 3, 7, 10), 'm7b5': (0, 3, 6, 10), 'dim7': (0, 3, 6, 9),
             '7sus4': (0, 5, 7, 10), 'add9': (0, 2, 4, 7), '9': (0, 2, 4, 7, 10), 'maj9': (0, 2, 4, 7, 11),
             'm9': (0, 2, 3, 7, 10)}
LETTERS = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
HARMONY = ('avoid', 'chord', 'key')   # see Canon.fit


def parse_chord(symbol):
    """'Dm7' -> (root pitch class, pitch classes of the chord). None if it is not a chord."""
    symbol = symbol.strip()
    if not symbol or symbol[0].upper() not in LETTERS:
        return None
    root, rest = LETTERS[symbol[0].upper()], symbol[1:]
    while rest[:1] in ('#', 'b') and not rest.startswith('b5'):
        root += 1 if rest[0] == '#' else -1
        rest = rest[1:]
    rest = rest.split('/')[0]
    if rest not in QUALITIES:
        return None
    return root % 12, tuple(sorted({(root + i) % 12 for i in QUALITIES[rest]}))


def parse_progression(text):
    """'Dm7 G7 Cmaj7 Am7' (or with | between bars) -> list of (symbol, root, pitch classes)."""
    out = []
    for word in text.replace('|', ' ').replace(',', ' ').split():
        chord = parse_chord(word)
        if chord:
            out.append((word, chord[0], chord[1]))
    return out


def fit_to_chord(note, shift, steps, pcs, harmony):
    """The room's copy of note, moved by shift semitones (scale steps), fitted to the chord that
    sounds when it is heard (pcs: its pitch classes):
      key    as counted in the key, nothing more
      avoid  a copy a half step above a chord tone (the classic clash: F over C, C over G7) moves
             to the nearest chord tone; everything else stays as counted
      chord  every copy moves to the nearest chord tone (never onto the played note itself)
    Ties go the way the wall counts (up for a third above). Returns the new shift."""
    if not pcs or harmony == 'key' or note is None:
        return shift
    target = note + shift
    if harmony == 'avoid' and not any((target - c) % 12 == 1 for c in pcs):
        return shift
    if harmony == 'avoid' or harmony == 'chord':
        if harmony == 'chord' and target % 12 in pcs and target != note:
            return shift
        way = 1 if steps >= 0 else -1
        best = None
        for d in range(0, 7):
            for cand in (target + d * way, target - d * way):
                if cand % 12 in pcs and (cand != note or steps == 0):
                    best = cand
                    break
            if best is not None:
                break
        return shift if best is None else best - note
    return shift


class Shifter:
    """Streaming pitch shifter with a fixed delay. Every block of input comes back as a block of
    the same length, `delay` samples later, each part moved by its ratio. Grains two periods
    long are taken at pitch marks one period apart and laid down at the new period, resampled
    (the formants move with the pitch; an octave down sounds like a bigger instrument)."""

    def __init__(self, delay, hold):
        self.delay = int(delay)
        self.hold = int(hold)       # newest samples left alone, so their ratio can still change
        self.x = np.zeros(0)        # input kept, from absolute sample x0
        self.x0 = 0
        self.n_in = 0               # samples received
        self.y = np.zeros(0)        # output being laid down, from absolute sample y0
        self.y0 = self.delay
        self.n_out = 0              # samples returned
        self.next = None            # output position (absolute) of the next grain's centre
        self.mark = None            # input position of the last grain taken
        self.plan = []              # (start, end, period, ratio) per stretch of input

    def feed(self, block, period, ratio):
        """block: new input samples. period, ratio: for this block (ratio may be revised later
        by revise() while it is still ahead of the output)."""
        n = len(block)
        self.plan.append([self.n_in, self.n_in + n, float(period), float(ratio)])
        self.x = np.concatenate([self.x, block])
        self.n_in += n
        if self.next is None:
            self.next = self.delay
            self.mark = 0.0
        self._lay()
        out = self._take(n)
        self._trim()
        return out

    def _at(self, pos):
        for start, end, period, ratio in reversed(self.plan):
            if start <= pos < end:
                return period, ratio
        return self.plan[-1][2], self.plan[-1][3]

    def _lay(self):
        """Lay down every grain whose input is all here."""
        while True:
            src = self.next - self.delay                    # the input moment this grain stands for
            period, ratio = self._at(max(src, 0))
            # The grain's input mark: whole periods on from the last, nearest to src.
            k = round((src - self.mark) / period)
            mark = self.mark + max(k, 0) * period
            half_out = period / ratio
            if mark + period + 2 > self.n_in - self.hold:
                return
            v = np.arange(-int(half_out), int(half_out) + 1)
            pos = mark + v * ratio
            seg = np.interp(pos - self.x0, np.arange(len(self.x)), self.x, left=0.0, right=0.0)
            w = 0.5 * (1 + np.cos(np.pi * v / half_out))
            at = int(round(self.next)) + v
            need = at[-1] + 1 - self.y0
            if need > len(self.y):
                self.y = np.concatenate([self.y, np.zeros(need - len(self.y) + 4096)])
            i = at - self.y0
            ok = i >= 0
            np.add.at(self.y, i[ok], (seg * w)[ok])
            self.mark = mark
            self.next += half_out

    def _take(self, n):
        out = np.zeros(n)
        a = self.n_out - self.y0
        if a + n > 0:
            lo = max(a, 0)
            hi = min(a + n, len(self.y))
            if hi > lo:
                out[lo - a:hi - a] = self.y[lo:hi]
        self.n_out += n
        return out

    def _trim(self):
        keep_in = int(min(self.mark, self.n_in) - 4096)
        if keep_in - self.x0 > 44100:
            cut = keep_in - self.x0
            self.x = self.x[cut:]
            self.x0 += cut
        cut = self.n_out - self.y0
        if cut > 44100:
            self.y = self.y[cut:]
            self.y0 += cut
        while len(self.plan) > 2 and self.plan[1][1] < self.mark - 8192:
            self.plan.pop(0)


class Canon:
    def __init__(self, shell, note_colour, rate=44100.0):
        self.shell = shell
        self.note_colour = note_colour
        self.rate = rate
        self.bpm = 100.0
        self.delay_beats = 2
        self.latency = 0.25                 # seconds: sound out (buffer) + sound in; taken off the delay
        self.key = 0
        self.scale = 'major'
        self.steps = dict(STEPS)
        self.gain = 5.0
        self.aim = None                 # None: facing the camera, the room is quiet
        self.open = 0.0                 # how far the room listens now (fades with the aim)
        self.aim_strength = {z: 0.0 for z in ZONES}
        self.flash = {z: 0.0 for z in ZONES}
        self.lights = []
        self.rungs = {z: (0.0, 0.0, 0.0, 0.0) for z in ZONES}   # per mirror: from, to, strength, climb 0..1
        self._steps_cache = {}
        self.origin = None                  # a downbeat of the running beat (the click)
        self.source = STACK.copy()          # where the lines start: the instrument's end (src/engine.py)
        self.chords = []                    # the progression: (symbol, root, pitch classes) per bar, looped
        self.harmony = 'avoid'              # how copies fit the chord (fit_to_chord)
        self.mode = 'beats'                 # (for the click and the room's pulse)
        self.shifter = None
        self.ring = np.zeros(WINDOW)
        self.note = None                    # the note being played (whole MIDI note) or None
        self.leave = 0
        self.history = []                   # per block: dict t, voiced, pitch, level, wall, shift
        self.level = 0.0
        self.frames = 0

    # ------------------------------------------------------------------ settings
    def beat(self):
        return 60.0 / self.bpm

    def delay(self):
        """Seconds between a note leaving the instrument and the room's copy reaching the ear."""
        return self.delay_beats * self.beat()

    def tempo(self, now):
        if self.origin is None:
            self.origin = now
        pos = (now - self.origin) / self.beat()
        n = math.floor(pos)
        return n, pos - n, n % 4

    def chord_at(self, t):
        """The chord sounding at time t: (index in the progression, symbol, root, pitch classes) or None.
        The progression starts on the running beat's origin (src/engine.py makes the click as long
        as the progression, so the origin is its first bar)."""
        if not self.chords:
            return None
        if self.origin is None:
            self.origin = t
        bar = math.floor((t - self.origin) / self.beat() / 4)
        i = bar % len(self.chords)
        return (i,) + tuple(self.chords[i])

    def fit(self, note, steps, heard_at):
        """Semitones the room moves note when aimed at a wall of `steps`, for the copy heard then."""
        shift = interval(note, steps, self.key, self.scale)
        chord = self.chord_at(heard_at)
        return fit_to_chord(note, shift, steps, chord[3] if chord else None, self.harmony)

    def update_aim(self, swing, lift, present, override=None):
        """The wall the instrument points at, or None (facing the camera, or nobody there)."""
        if override:
            self.aim = None if override == 'none' else override
            return
        if present <= 0.5:
            self.aim = None
            return
        a = self.aim
        # The higher the instrument is raised, the further it has to turn to count as a side.
        harder = 1.0 + SIDE_LIFT * max(lift - SIDE_LIFT_FROM, 0.0)
        if lift > (RAISE_OFF if a == 'front' else RAISE_ON):
            self.aim = 'front'
        elif swing < -(SIDE_OFF if a == 'left' else SIDE_ON) * harder:
            self.aim = 'left'
        elif swing > (SIDE_OFF if a == 'right' else SIDE_ON) * harder:
            self.aim = 'right'
        else:
            self.aim = None

    def clear(self):
        self.history = []

    # ------------------------------------------------------------------ sound
    def process(self, now, samples):
        """This block of the instrument's sound in; the room's voice for the same moment out."""
        samples = np.asarray(samples, dtype=np.float64)
        n = len(samples)
        out_delay = max(self.delay() - self.latency, AHEAD * 2)
        want = int(out_delay * self.rate)
        if self.shifter is None or abs(self.shifter.delay - want) > 32:
            self.shifter = Shifter(want, int(AHEAD * 1.5 * self.rate))
            self.history = []
        if n == 0:
            return samples
        self.ring = np.concatenate([self.ring, samples])[-WINDOW:]
        rms = math.sqrt(float(np.mean(samples ** 2)))
        hz, clear = self._detect()
        voiced = rms > GATE and hz > 0 and clear > CLEAR
        pitch = 69 + 12 * math.log2(hz / 440.0) if voiced else None
        self._follow(pitch)
        wall = self.aim
        if self.note is not None and wall is not None:
            shift = self.fit(self.note, self.steps[wall], now + self.delay())
            self.last_shift, self.last_note_at = shift, now
        elif wall is not None and now - getattr(self, 'last_note_at', -9) < BEHIND:
            shift = self.last_shift                       # a note's release keeps its interval
        else:
            shift = 0
        level = min(rms * self.gain, 1.0)
        self.level = level
        t_end = now
        self.history.append({'t': t_end - n / self.rate, 't1': t_end,
                             'voiced': self.note is not None and rms > GATE,
                             'pitch': pitch if pitch is not None else (self.note or 60), 'level': level,
                             'wall': wall, 'shift': shift, 'note': self.note})
        keep = now - (self.delay() + RETURN + 2.0)
        while self.history and self.history[0]['t1'] < keep:
            self.history.pop(0)
        period = self.rate / (hz if voiced else DEFAULT_HZ)
        # Only what is played toward a wall comes back: the room's ear opens and shuts smoothly.
        target = 1.0 if wall is not None else 0.0
        step = 1.0 / (FADE * self.rate)
        ramp = np.clip(self.open + np.sign(target - self.open) * step * np.arange(1, n + 1),
                       min(self.open, target), max(self.open, target))
        self.open = float(ramp[-1])
        out = self.shifter.feed(samples * ramp, period, 2 ** (shift / 12.0))
        self._revise()
        return out

    def _detect(self):
        x = self.ring - self.ring.mean()
        if np.dot(x, x) < 1e-7:
            return 0.0, 0.0
        spec = np.fft.rfft(x, 2 * len(x))
        acf = np.fft.irfft(spec * np.conj(spec))[:len(x)]
        sq = np.cumsum(x * x)
        n = len(x)
        tau = np.arange(n)
        m = sq[n - 1 - tau] + (sq[-1] - np.concatenate(([0.0], sq[:-1])))
        nsdf = 2.0 * acf / np.maximum(m, 1e-12)
        lo, hi = max(int(self.rate / 1600), 2), min(int(self.rate / 70), n // 2)
        seg = nsdf[lo:hi]
        best = float(seg.max())
        if best < CLEAR:
            return 0.0, best
        peaks = np.flatnonzero((seg[1:-1] > seg[:-2]) & (seg[1:-1] >= seg[2:]) & (seg[1:-1] >= 0.9 * best)) + 1
        if peaks.size == 0:
            return 0.0, best
        t = int(peaks[0]) + lo
        a, b, c = nsdf[t - 1], nsdf[t], nsdf[t + 1]
        d = a - 2.0 * b + c
        period = t + (0.5 * (a - c) / d if d != 0 else 0.0)
        return self.rate / period, float(b)

    def _follow(self, pitch):
        """The note being played: changes only when the pitch has clearly left it."""
        if pitch is None:
            self.leave += 1
            if self.leave >= 3:
                self.note = None
            return
        near = int(round(pitch))
        if self.note is None:
            self.note = near
            self.leave = 0
        elif abs(pitch - self.note) > HOLD:
            self.leave += 1
            if self.leave >= HOLD_FRAMES:
                self.note = near
                self.leave = 0
        else:
            self.leave = 0

    def _revise(self):
        """The room's voice is late, so a block's ratio can still be changed after it came in
        (Shifter.hold): sound without a note just before a note (its attack) takes the note's
        interval."""
        sh, hist = self.shifter, self.history
        k = min(len(sh.plan), len(hist))
        if k < 2 or hist[-1]['note'] is None:
            return
        ratio = 2 ** (hist[-1]['shift'] / 12.0)
        t = hist[-1]['t']
        for i in range(2, k + 1):
            blk, h = sh.plan[-i], hist[-i]
            if h['note'] is not None or t - h['t'] > AHEAD or blk[0] < sh.mark:
                break
            blk[3] = ratio

    # ------------------------------------------------------------------ picture
    def step(self, now, dt):
        """Once a frame: the walls' light."""
        for z in ZONES:
            target = 1.0 if z == self.aim else 0.0
            self.aim_strength[z] += (target - self.aim_strength[z]) * min(dt * 6.0, 1.0)
            self.flash[z] = self.flash[z] * math.exp(-dt * 3.0) if self.flash[z] > 0.01 else 0.0
        D = self.delay()
        for h in self.history:
            if h['voiced'] and h['wall'] is not None and h['t'] + D <= now < h['t1'] + D + 0.05:
                self.flash[h['wall']] = max(self.flash[h['wall']], 0.6 + 0.6 * h['level'])

    def _colours(self, notes):
        """note_colour for many notes at once (a table in quarter semitones)."""
        if not hasattr(self, '_table'):
            self._grid = np.arange(24.0, 108.0, 0.25)
            self._table = np.array([self.note_colour(float(n)) for n in self._grid])
        return np.column_stack([np.interp(notes, self._grid, self._table[:, k]) for k in range(3)])

    def _frame(self, zone):
        """The mirror (src/mirrors.py frame) or, with the old shell, a stand-in frame."""
        if hasattr(self.shell, 'frame'):
            return self.shell.frame(zone)
        if not hasattr(self, '_walls'):
            self._walls = {}
        if zone not in self._walls:
            hit = self.shell.hit(STACK, AIM_DIR[zone])
            if hit is None:
                d = AIM_DIR[zone] / np.linalg.norm(AIM_DIR[zone])
                hit = (STACK + d * 4, -d)
            self._walls[zone] = {'centre': hit[0], 'normal': hit[1], 'up': np.array([0.0, 1.0, 0.0])}
        return self._walls[zone]

    def _on_glass(self, zone, pitch):
        if hasattr(self.shell, 'on_glass'):
            return self.shell.on_glass(zone, pitch)
        f = self._frame(zone)
        return f['centre'] + np.multiply.outer((np.asarray(pitch, float) - 64) * SEMITONE * 0.6, f['up'])

    def _runs(self, now):
        """Stretches of sound, split at silences and where the aim changes: lists of history entries."""
        runs, cur = [], []
        for h in self.history:
            if h['voiced']:
                if cur and (h['t'] - cur[-1]['t1'] > GAP or h['wall'] != cur[-1]['wall']):
                    runs.append(cur)
                    cur = []
                cur.append(h)
        if cur:
            runs.append(cur)
        return runs

    def _ladder(self, note, steps):
        """Semitones from note to each scale degree on the way to steps degrees away (0, .., steps)."""
        key = (int(note), steps, self.key, self.scale)
        if key not in self._steps_cache:
            sign = 1 if steps >= 0 else -1
            self._steps_cache[key] = np.array([interval(int(note), sign * k, self.key, self.scale)
                                               for k in range(abs(steps) + 1)], dtype=float)
        return self._steps_cache[key]

    def _climb(self, notes, steps, u):
        """Height in semitones above each note after climbing u (0..1) of the way: one step per scale
        degree, each a tread (still) then a riser (quick)."""
        n = abs(steps)
        if n == 0:
            return np.zeros(len(notes))
        k = np.clip(u, 0, 1) * n
        i = np.minimum(np.floor(k).astype(int), n - 1)
        rise = smooth((k - i - 0.45) / 0.45)
        out = np.empty(len(notes))
        for note in np.unique(notes):
            sel = notes == note
            lad = self._ladder(note, steps)
            out[sel] = lad[i[sel]] + (lad[i[sel] + 1] - lad[i[sel]]) * rise[sel]
        return out

    def strands(self, now):
        """The lines to draw (see src/strand.vert): what is on its way, and what has come back.
        Also refreshes self.lights and self.rungs."""
        D = self.delay()
        out, lights = [], []
        rungs = {z: (0.0, 0.0, 0.0, 0.0) for z in ZONES}
        for run in self._runs(now):
            wall = run[0]['wall']
            t = np.array([h['t'] for h in run] + [run[-1]['t1']])
            tm = (t[:-1] + t[1:]) / 2
            pitch = np.array([h['note'] if h['note'] is not None else h['pitch'] for h in run], dtype=float)
            level = np.array([h['level'] for h in run])
            shifts = np.array([h['shift'] for h in run], dtype=float)
            ts = np.linspace(tm[0], tm[-1], STRAND)
            p = np.interp(ts, tm, pitch)
            lv = np.interp(ts, tm, level)
            col = self._colours(p)
            start = self.source + np.column_stack([np.zeros(STRAND), (p - 64) * SEMITONE * 0.3, np.zeros(STRAND)])
            radius_of = RADIUS[0] + (RADIUS[1] - RADIUS[0]) * lv
            seed = (tm[0] * 0.37) % 1.0

            if wall is None:
                # ---- played toward the camera: flies off toward it and fades
                u = (now - ts) / SOLO_TIME
                live = (u >= 0) & (u < 1)
                if live.any():
                    uu = np.clip(u, 0, 1)
                    pos = start + np.outer(uu ** 0.8, SOLO_DIR) + np.outer(np.sin(uu * 3.0 + seed * 6.3) * uu, [0.35, 0.0, 0.0])
                    a = np.where(live, (1 - uu) ** 1.5, 0.0)
                    out.append({'pos': pos, 'radius': radius_of * GOING_THIN * (1 - 0.6 * uu) * np.where(live, 1.0, 0.0),
                                'rgba': np.column_stack([col, a]),
                                'form': GOING, 'morph': uu, 'flare': 0.6 * np.exp(-np.maximum(now - ts, 0) * 4.0),
                                'seed': seed})
                    head = int(np.argmax(np.where(live, ts, -1)))
                    lights.append((pos[head], col[head], 0.35 * lv[head] * a[head]))
                continue

            f = self._frame(wall)
            normal = f['normal']
            steps = self.steps[wall]
            arrive = self._on_glass(wall, p) + normal * 0.08
            u = (now - ts) / D                                  # 0 just played .. 1 heard from the mirror
            # ---- on its way: the part played less than D ago
            going = (u >= 0) & (u < 1.0)
            if going.any():
                uu = np.clip(u, 0, 1)
                e = uu ** 1.4
                pos = lerp(start, arrive, e[:, None]) + np.outer(np.sin(math.pi * uu), [0.0, 0.3, 0.0])
                a = np.where(going, 1.0, 0.0)
                out.append({'pos': pos, 'radius': radius_of * GOING_THIN * a, 'rgba': np.column_stack([col, a]),
                            'form': GOING, 'morph': uu, 'flare': 0.6 * np.exp(-np.maximum(now - ts, 0) * 4.0),
                            'seed': seed})
                head = int(np.argmax(np.where(going, ts, -1)))
                lights.append((pos[head], col[head], 0.45 * lv[head]))
            # ---- the room's copy: leaves the glass climbing the interval, then fades
            back = (u >= 1.0) & (u < 1.0 + RETURN / D)
            if back.any():
                v = np.clip((now - ts - D) / RETURN, 0, 1)
                notes = np.round(p)
                climb = self._climb(notes, steps, v / CLIMB)
                # The copy as actually sung (fitted to the chord, src fit_to_chord) may end a step
                # off the scale's count: slide the difference in as it climbs.
                counted = self._climb(notes, steps, np.ones(STRAND))
                sung = np.interp(ts, tm, shifts)
                climb = climb + (sung - counted) * smooth(v / CLIMB)
                q = p + sung
                out_dir = normal + np.array([0.0, 0.1, 0.0])
                pos = (arrive + np.outer(smooth(v) ** 0.8 * OUT_DIST, out_dir)
                       + np.outer(climb * RUNG_UP, [0.0, 1.0, 0.0]))
                a = np.where(back, (1 - v) ** 1.2, 0.0)
                colour = self._colours(p + climb) * 0.3 + ZONE_TINT[wall] * 0.7
                radius = radius_of * np.where(back, 1.0, 0.0) * (0.8 + 0.6 * smooth(v * 3))
                flare = np.where(back, 0.4 * np.exp(-v * 6.0), 0.0)
                out.append({'pos': pos, 'radius': radius, 'rgba': np.column_stack([colour, a]),
                            'form': BACK, 'morph': v, 'flare': flare, 'seed': (tm[0] * 0.53) % 1.0})
                k = int(np.argmin(np.where(back, v, 9)))
                lights.append((arrive[k] + normal * 0.3, colour[k], 1.2 * lv[k] * (1 - v[k])))
                strength = float((1 - v[k]) ** 0.7) * float(min(1.0, 0.4 + lv[k] * 2))
                if strength > rungs[wall][2]:
                    rungs[wall] = (float(p[k]), float(q[k]), strength, float(min(v[k] / CLIMB, 1.0)))
            # The note about to arrive lights its rung a little ahead.
            soon = going & (u > 0.75)
            if soon.any():
                k = int(np.argmax(np.where(soon, u, -1)))
                if rungs[wall][2] < 0.3:
                    rungs[wall] = (float(p[k]), float(p[k]), 0.3 * float((u[k] - 0.75) / 0.25), 0.0)
        # Aiming at a mirror while playing: its stairs show where the note being played will go.
        if self.aim is not None and self.note is not None and rungs[self.aim][2] < 0.35:
            to = self.note + self.fit(self.note, self.steps[self.aim], now + self.delay())
            rungs[self.aim] = (float(self.note), float(to), 0.35, 0.0)
        for z in ZONES:
            if self.flash[z] > 0.02:
                f = self._frame(z)
                lights.append((f['centre'] + f['normal'] * 0.4, ZONE_TINT[z], self.flash[z], 0.0))
        self.lights = lights
        self.rungs = rungs
        return out[-STRANDS:]

    def status(self, now):
        n, _, in_bar = self.tempo(now)
        steps = self.steps.get(self.aim)
        return {'aim': self.aim or 'camera',
                'interval': 'the room is quiet' if steps is None else STEP_NAMES.get(steps, '%+d steps' % steps),
                'note': self.note, 'bar': n // 4 + 1, 'beat': in_bar + 1}
