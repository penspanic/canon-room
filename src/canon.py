# The canon room. Plain Python + numpy (no TouchDesigner), so it can be run on a recording
# outside TouchDesigner (tools/try_canon.py). Inside TouchDesigner, src/voice.py feeds it the
# instrument's sound and plays what it returns; src/engine.py draws it.
#
# What the player plays comes back DELAY beats later from the wall the instrument pointed at
# when it was played, moved by that wall's interval inside the key: the room sings a second
# voice of a canon. Default walls: left an octave below, right a third above, front a fifth
# above (scale steps, STEPS). The interval is counted in the key (Key, Scale): in C major a
# third above C is E, above D is F. Each note keeps the player's own sound, intonation and
# vibrato; it is moved by a whole number of semitones.
#
# Sound: a pitch-synchronous grain shifter (Shifter). The room's voice is late anyway, so it can
# look ahead: a note's attack is moved by the note's interval, not the silence's before it.
#
# Picture: what is played streams out from in front of the player to the wall, arriving there
# when it is heard again; it leaves the wall moved up or down by the interval and fades.
import math

import numpy as np

KEYS = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
SCALES = {'major': [0, 2, 4, 5, 7, 9, 11], 'minor': [0, 2, 3, 5, 7, 8, 10]}
STEPS = {'left': -7, 'right': 2, 'front': 4}     # scale steps each wall moves a note by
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

STACK = np.array([0.0, 1.25, 2.2])     # in front of the player, where the line starts
ZONES = ('left', 'right', 'front')
AIM_DIR = {'left': np.array([-1.0, 0.1, -0.85]),
           'right': np.array([1.0, 0.1, -0.85]),
           'front': np.array([0.0, 0.75, -1.0])}
ZONE_TINT = {'left': np.array([1.0, 0.62, 0.3]),
             'right': np.array([0.35, 0.9, 1.0]),
             'front': np.array([0.8, 0.6, 1.0])}
FORM = {'left': 1, 'right': 2, 'front': 3}   # the line's form when it leaves the wall (strand.vert)

STRAND = 160            # points along each line
STRANDS = 10            # lines drawn at once
SEMITONE = 1.0 / 15     # metres of height per semitone
RADIUS = (0.035, 0.1)   # the line's radius: quiet .. loud
GAP = 0.18              # seconds of silence that end one line and start the next
RETURN = 2.4            # seconds a line takes to leave the wall and fade
OUT_DIST = 2.6          # metres it travels away from the wall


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
        self.aim = 'front'
        self.aim_strength = {z: 0.0 for z in ZONES}
        self.flash = {z: 0.0 for z in ZONES}
        self.lights = []
        self.origin = None                  # a downbeat of the running beat (the click)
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

    def update_aim(self, swing, lift, present, override=None):
        if override:
            self.aim = override
        elif present > 0.5:
            if lift > 0.5:
                self.aim = 'front'
            elif swing < -0.3:
                self.aim = 'left'
            elif swing > 0.3:
                self.aim = 'right'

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
        if self.note is not None:
            shift = interval(self.note, self.steps[wall], self.key, self.scale)
            self.last_shift, self.last_note_at = shift, now
        elif now - getattr(self, 'last_note_at', -9) < BEHIND:
            shift = self.last_shift                       # a note's release keeps its interval
        else:
            shift = 0
        level = min(rms * self.gain, 1.0)
        self.level = level
        t_end = now
        self.history.append({'t': t_end - n / self.rate, 't1': t_end, 'voiced': self.note is not None and rms > GATE,
                             'pitch': pitch if pitch is not None else (self.note or 60), 'level': level,
                             'wall': wall, 'shift': shift, 'note': self.note})
        keep = now - (self.delay() + RETURN + 2.0)
        while self.history and self.history[0]['t1'] < keep:
            self.history.pop(0)
        period = self.rate / (hz if voiced else DEFAULT_HZ)
        out = self.shifter.feed(samples, period, 2 ** (shift / 12.0))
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
            if h['voiced'] and h['t'] + D <= now < h['t1'] + D + 0.05:
                self.flash[h['wall']] = max(self.flash[h['wall']], 0.6 + 0.6 * h['level'])

    def _colours(self, notes):
        """note_colour for many notes at once (a table in quarter semitones)."""
        if not hasattr(self, '_table'):
            self._grid = np.arange(24.0, 108.0, 0.25)
            self._table = np.array([self.note_colour(float(n)) for n in self._grid])
        return np.column_stack([np.interp(notes, self._grid, self._table[:, k]) for k in range(3)])

    def _wall(self, zone):
        if not hasattr(self, '_walls'):
            self._walls = {}
        if zone not in self._walls:
            self._walls[zone] = self._find_wall(zone)
        return self._walls[zone]

    def _find_wall(self, zone):
        hit = self.shell.hit(STACK, AIM_DIR[zone])
        if hit is None:
            d = AIM_DIR[zone] / np.linalg.norm(AIM_DIR[zone])
            return STACK + d * 4, -d
        return hit

    def _runs(self, now):
        """Stretches of sound, split at silences: lists of history entries."""
        runs, cur, quiet = [], [], 0.0
        for h in self.history:
            if h['voiced']:
                if cur and h['t'] - cur[-1]['t1'] > GAP:
                    runs.append(cur)
                    cur = []
                cur.append(h)
        if cur:
            runs.append(cur)
        return runs

    def strands(self, now):
        """The lines to draw (see src/strand.vert): what is on its way to a wall, and what has
        left it. Also refreshes self.lights."""
        D = self.delay()
        out, lights = [], []
        walls = {z: self._wall(z) for z in ZONES}
        for run in self._runs(now):
            t = np.array([h['t'] for h in run] + [run[-1]['t1']])
            tm = (t[:-1] + t[1:]) / 2
            pitch = np.array([h['note'] if h['note'] is not None else h['pitch'] for h in run], dtype=float)
            level = np.array([h['level'] for h in run])
            shift = np.array([h['shift'] for h in run], dtype=float)
            wall = run[-1]['wall']
            # ---- on its way: the part played less than D ago
            ts = np.linspace(tm[0], tm[-1], STRAND)
            u = (now - ts) / D                                  # 0 just played .. 1 heard from the wall
            p = np.interp(ts, tm, pitch)
            lv = np.interp(ts, tm, level)
            sh = np.interp(ts, tm, shift)
            wi = np.array([ZONES.index(h['wall']) for h in run])[np.minimum(np.searchsorted(tm, ts), len(run) - 1)]
            hit = np.array([walls[z][0] for z in ZONES])[wi]
            normal = np.array([walls[z][1] for z in ZONES])[wi]
            col = self._colours(p)
            going = u < 1.0
            if going.any():
                start = STACK + np.column_stack([np.zeros(STRAND), (p - 64) * SEMITONE, np.zeros(STRAND)])
                end = hit + normal * 0.15 + np.column_stack([np.zeros(STRAND), (p - 64) * SEMITONE * 0.6, np.zeros(STRAND)])
                uu = np.clip(u, 0, 1)
                e = uu ** 1.6
                pos = lerp(start, end, e[:, None]) + np.outer(np.sin(math.pi * uu), [0.0, 0.35, 0.0])
                a = np.where(going & (u >= 0), 1.0, 0.0)
                radius = (RADIUS[0] + (RADIUS[1] - RADIUS[0]) * lv) * a
                flare = 0.6 * np.exp(-np.maximum(now - ts, 0) * 4.0)
                out.append({'pos': pos, 'radius': radius, 'rgba': np.column_stack([col, a]),
                            'form': 0, 'morph': np.zeros(STRAND), 'flare': flare, 'seed': (tm[0] * 0.37) % 1.0})
                head = int(np.argmax(np.where(going, ts, -1)))
                lights.append((pos[head], col[head], 0.45 * lv[head]))
            # ---- the room's copy: heard from the wall, moving away and fading
            back = (u >= 1.0) & (u < 1.0 + RETURN / D)
            if back.any():
                v = np.clip((now - ts - D) / RETURN, 0, 1)
                q = p + sh
                start = hit + normal * 0.15 + np.column_stack([np.zeros(STRAND), (p - 64) * SEMITONE * 0.6, np.zeros(STRAND)])
                dirn = normal + np.array([0.0, 0.15, 0.0])
                end = start + dirn * OUT_DIST + np.column_stack([np.zeros(STRAND), (q - p) * SEMITONE * 1.6, np.zeros(STRAND)])
                pos = lerp(start, end, smooth(v)[:, None] ** 0.7)
                a = np.where(back, (1 - v) ** 1.3, 0.0)
                qc = self._colours(q)
                tint = np.array([ZONE_TINT[z] for z in ZONES])[wi]
                colour = qc * 0.75 + tint * 0.25
                radius = (RADIUS[0] + (RADIUS[1] - RADIUS[0]) * lv) * np.where(back, 1.0, 0.0) * (1 + 0.3 * v)
                flare = np.where(back, 1.2 * np.exp(-v * 6.0), 0.0)
                out.append({'pos': pos, 'radius': radius, 'rgba': np.column_stack([colour, a]),
                            'form': FORM[wall], 'morph': np.clip(v * 3, 0, 1), 'flare': flare,
                            'seed': (tm[0] * 0.53) % 1.0})
                k = int(np.argmin(np.where(back, v, 9)))
                lights.append((hit[k] + normal[k] * 0.3, colour[k], 1.2 * lv[k] * (1 - v[k])))
        for z in ZONES:
            if self.flash[z] > 0.02:
                hit, normal = walls[z]
                lights.append((hit + normal * 0.25, ZONE_TINT[z], self.flash[z], 0.0))
        self.lights = lights
        return out[-STRANDS:]

    def status(self, now):
        n, _, in_bar = self.tempo(now)
        return {'aim': self.aim, 'interval': STEP_NAMES.get(self.steps[self.aim], '%+d steps' % self.steps[self.aim]),
                'note': self.note, 'bar': n // 4 + 1, 'beat': in_bar + 1}
