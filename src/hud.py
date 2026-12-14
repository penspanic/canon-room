# The HUD over the room (Text DAT /project1/room/hud_py): what the player needs at a glance.
#   top left    the chord now (large), the next one, the progression as a row of slots (the one
#               playing lit) and the bar's beats under them (src/hud.frag draws the shapes)
#   top right   tempo, key, how late the room follows, how it fits the chords, the backing
#   bottom      where the instrument points and what the room does with it
# The Text TOPs and src/hud.frag read text(name) and num(name); everything is worked out once a
# frame from the engine (src/engine.py) here. Layout numbers are pixels on the 1280 x 720 picture.
ROOT = '/project1'
X0, SLOT_Y, SLOT_W, SLOT_H, SLOT_GAP, MAX_SLOTS = 32, 156, 84, 34, 8, 8
HARMONY_WORDS = {'avoid': 'AVOID CLASHES', 'chord': 'CHORD TONES ONLY', 'key': 'KEY ONLY'}
ZONE_WORDS = {'left': 'LEFT MIRROR', 'right': 'RIGHT MIRROR', 'front': 'HIGH MIRROR'}
STEP_WORDS = {-7: 'OCTAVE BELOW', -5: '6TH BELOW', -4: '5TH BELOW', -2: '3RD BELOW', 0: 'UNISON',
              2: '3RD ABOVE', 4: '5TH ABOVE', 5: '6TH ABOVE', 7: 'OCTAVE ABOVE'}   # as the walls' labels
_cache = {'frame': None, 'data': None}


def slot_x(i):
    """Centre of slot i, as an offset from the picture's centre (Text TOP align center)."""
    return X0 + i * (SLOT_W + SLOT_GAP) + SLOT_W / 2 - 640


def _data():
    if _cache['frame'] == absTime.frame:
        return _cache['data']
    eng = op(ROOT + '/room/engine_py').module
    canon = op(ROOT + '/room/canon_py').module
    c = eng.state['core']
    root = op(ROOT)
    d = {'chord': '', 'next': '', 'slots': [], 'cur': -1, 'beat': 0, 'phase': 0.0, 'bpm': '', 'line1': '',
         'line2': '', 'line3': '', 'aim': '', 'aim_zone': -1, 'aim_on': 0.0, 'tint': (1, 1, 1)}
    if c is not None:
        now = absTime.seconds
        n, phase, in_bar = c.tempo(now)
        d['beat'], d['phase'] = in_bar, phase
        here = c.chord_at(now)
        if here:
            i = here[0]
            d['chord'] = here[1]
            d['next'] = 'NEXT   ' + c.chords[(i + 1) % len(c.chords)][0]
            d['slots'] = [sym for sym, _, _ in c.chords][:MAX_SLOTS]
            d['cur'] = i if i < MAX_SLOTS else -1
        else:
            d['chord'] = canon.KEYS[c.key]
            d['next'] = 'NO CHORDS: THE KEY ONLY'
        d['bpm'] = '%d BPM' % round(c.bpm)
        d['line1'] = '%s %s     ROOM FOLLOWS %d BEAT%s LATER' % (
            canon.KEYS[c.key], c.scale.upper(), c.delay_beats, '' if c.delay_beats == 1 else 'S')
        d['line2'] = 'HARMONY   %s' % HARMONY_WORDS.get(c.harmony, c.harmony.upper())
        bs = eng.state.get('set')
        if bs is None:
            d['line3'] = 'CLICK %s     PAD %s' % ('ON' if root.par.Click.eval() else 'OFF',
                                                 'ON' if root.par.Pad.eval() else 'OFF')
        elif eng.backing_playing():
            t = now - eng.state['backing_t0']
            name = bs.get('title', '').split('(')[0].strip().rstrip(',').upper()   # the part before any note
            d['line3'] = 'BACKING   %s   %d:%02d' % (name, t // 60, t % 60)
        else:
            d['line3'] = 'BACKING   PRESS ENTER TO START'
        if c.aim is None:
            d['aim'] = 'FACING THE CAMERA   \u00b7   THE ROOM IS QUIET'
        else:
            steps = c.steps[c.aim]
            d['aim'] = '%s   \u00b7   %s' % (ZONE_WORDS[c.aim], STEP_WORDS.get(steps, '%+d STEPS' % steps))
            d['aim_zone'] = canon.ZONES.index(c.aim)
            d['tint'] = tuple(float(v) for v in canon.ZONE_TINT[c.aim])
        d['aim_on'] = max(c.aim_strength.values()) if c.aim else 0.0
    _cache['frame'], _cache['data'] = absTime.frame, d
    return d


def text(name):
    return str(_data()[name])


def slot(i):
    s = _data()['slots']
    return s[i] if i < len(s) else ''


def slot_alpha(i):
    d = _data()
    return 0.0 if i >= len(d['slots']) else (1.0 if i == d['cur'] else 0.55)


def num(name):
    d = _data()
    if name == 'pill':
        # the aim pill's width: the words (src/hud.py hud_aim, 15 pt with tracking) and a margin
        return 70.0 + 15.0 * len(d['aim'])
    if name == 'n':
        return float(len(d['slots']))
    if name in ('tint_r', 'tint_g', 'tint_b'):
        return d['tint']['rgb'.index(name[-1])]
    return float(d[name])
