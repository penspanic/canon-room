# Runs src/canon.py inside TouchDesigner. Script CHOP /project1/room/engine, cooked every frame.
#   input 0  the room's voice (src/voice.py; taken as an input so it is worked out every frame)
#   input 1  level, note, clear (sound part)
#   input 2  swing, raise, present (body part)
# Outputs the lines of light to draw (Canon.strands): STRAND samples, and for each of STRANDS
# lines the channels s<k>_x y z r cr cg cb a form morph flare seed, read as a texture by
# src/strand.vert (one row per channel, see ROWS). Also keeps the click going, or plays a
# backing set (see BACKING SETS below).
import json
import math
import os
import wave

import numpy as np

ROOT = '/project1'
state = {'core': None, 'last': None, 'click': None}
ROWS = ('x', 'y', 'z', 'r', 'cr', 'cg', 'cb', 'a', 'form', 'morph', 'flare', 'seed')


def core(rate=44100.0):
    c = state['core']
    if c is None:
        canon = op('canon_py').module
        c = canon.Canon(op('mirrors_py').module, op('colour_py').module.note_colour, rate)
        state['core'] = c
    return c


def restart():
    state['core'] = None


def settings(c):
    """The project's parameters, into the canon (every frame)."""
    root = op(ROOT)
    c.bpm = max(root.par.Bpm.eval(), 30)
    c.delay_beats = int(root.par.Delay.eval())
    c.latency = root.par.Latency.eval()
    c.key = op('canon_py').module.KEYS.index(root.par.Key.eval())
    c.scale = root.par.Scale.eval()
    c.steps = {'left': int(root.par.Leftsteps.eval()), 'right': int(root.par.Rightsteps.eval()),
               'front': int(root.par.Frontsteps.eval())}
    c.gain = root.par.Levelgain.eval()
    text = root.par.Chords.eval() if hasattr(root.par, 'Chords') else ''
    if state.get('chords_text') != text:
        state['chords_text'] = text
        state['chords'] = op('canon_py').module.parse_progression(text)
    c.chords = state['chords']
    bs = backing_set(root)
    if bs:
        c.bpm = bs['bpm']
        c.chords = bs['_chords']
        if 'key' in bs:
            c.key = op('canon_py').module.KEYS.index(bs['key'])
        c.scale = bs.get('scale', c.scale)
    c.harmony = root.par.Harmony.eval() if hasattr(root.par, 'Harmony') else 'key'


def onSetupParameters(scriptOp):
    page = scriptOp.appendCustomPage('Engine')
    page.appendFloat('Tick', label='Tick (cook every frame)')
    page.appendPulse('Restart', label='Start over (after editing src/canon.py)')
    return


def onPulse(par):
    if par.name == 'Restart':
        restart()
    return


def write_wav(path, y, rate):
    with wave.open(path, 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(int(rate))
        f.writeframes((np.clip(y, -1, 1) * 32767).astype('<i2').tobytes())


# ------------------------------------------------------------------ BACKING SETS
# A backing set is a folder, Backings/<name>/, holding a recorded accompaniment (any audio file,
# e.g. exported from iReal Pro) and set.json describing it:
#   {"title": "...", "audio": "backing.wav", "bpm": 120, "start": 2.0,
#    "chords": ["Dm7", "G7", "Cmaj7", "Am7"], "key": "C", "scale": "major"}
# start = seconds into the audio where bar 1 beat 1 is (after any count-in); chords = one per
# bar from there, looped (the song's form). With "intro" and "loop": true the intro (count-in)
# plays once, then the audio (whole turns of the form from bar 1) round and round.
# tools/make_set.py makes one. The Set parameter points
# at the folder; Enter starts and stops it. While a set is loaded its tempo, key and chords are
# the room's, and the click and the pad are silent: the beat comes from where the audio is.
def read_set(path):
    if not path:
        return None
    full = path if os.path.isabs(path) else project.folder + '/' + path
    if os.path.isdir(full):
        full = os.path.join(full, 'set.json')
    try:
        with open(full) as f:
            data = json.load(f)
        chords = data['chords']
        text = ' '.join(chords) if isinstance(chords, list) else str(chords)
        data['_chords'] = op('canon_py').module.parse_progression(text)
        data['_audio'] = os.path.join(os.path.dirname(full), data['audio'])
        data['_intro'] = os.path.join(os.path.dirname(full), data['intro']) if data.get('intro') else ''
        data['bpm'] = float(data['bpm'])
        data['start'] = float(data.get('start', 0.0))
        if not os.path.exists(data['_audio']):
            raise FileNotFoundError(data['_audio'])
    except Exception as e:
        state['set_error'] = '%s: %s' % (os.path.basename(path), e)
        return None
    state['set_error'] = None
    return data


def in_project(path):
    """A path inside the project folder, written relative to it, so the saved file opens elsewhere."""
    if path and os.path.isabs(path) and path.startswith(project.folder + '/'):
        return os.path.relpath(path, project.folder)
    return path


def backing_set(root):
    """The loaded backing set, or None. Reloaded when the Set parameter changes."""
    path = root.par.Set.eval().strip() if hasattr(root.par, 'Set') else ''
    if state.get('set_path') != path:
        state['set_path'] = path
        stop_backing()
        state['set'] = read_set(path)
        bs = state['set']
        player, intro = op('backing'), op('backing_intro')
        if player is not None:
            player.par.file = in_project(bs['_audio']) if bs else ''
            player.par.repeat = 'on' if bs and bs.get('loop') else 'off'
        if intro is not None:
            intro.par.file = in_project(bs['_intro']) if bs else ''
    return state.get('set')


def backing_playing():
    return state.get('backing_t0') is not None


def start_backing():
    """From the top: the audio, the running beat (bar 1 at the set's start) and, with Source = Test
    file, the test line (cued to start on bar 1 too)."""
    c, bs = state['core'], state.get('set')
    player = op('backing')
    if c is None or bs is None or player is None:
        return
    now = absTime.seconds
    intro = op('backing_intro')
    if bs['_intro'] and intro is not None:
        # The count-in once, then the audio from bar 1 (a loop goes round from there).
        intro.par.play = True
        intro.par.cuepulse.pulse()
        player.par.play = False
        run("op('%s').par.cuepulse.pulse(); op('%s').par.play = True" % (player.path, player.path),
            delayMilliSeconds=int(bs['start'] * 1000))
    else:
        player.par.play = True
        player.par.cuepulse.pulse()
    state['backing_t0'] = now
    c.origin = now + bs['start']
    c.clear()
    if op(ROOT).par.Source.eval() == 'file':
        test = op(ROOT + '/sound/test_file')
        test.par.play = False
        run("op('%s').par.cuepulse.pulse(); op('%s').par.play = True" % (test.path, test.path),
            delayMilliSeconds=int(bs['start'] * 1000))


def stop_backing():
    for name in ('backing', 'backing_intro'):
        player = op(name)
        if player is not None:
            player.par.play = False
    state['backing_t0'] = None
    if op(ROOT).par.Source.eval() == 'file':
        op(ROOT + '/sound/test_file').par.play = True


def toggle_backing():
    stop_backing() if backing_playing() else start_backing()


def backing_line():
    bs = state.get('set')
    if bs is None:
        err = state.get('set_error')
        return 'backing none%s   (Set: a folder in Backings/)' % ('  (%s)' % err if err else '')
    c = state['core']
    if not backing_playing():
        return 'backing %s   stopped (Enter plays from the top)' % bs.get('title', state['set_path'])
    t = absTime.seconds - state['backing_t0']
    return 'backing %s   %d:%04.1f (Enter stops)' % (bs.get('title', state['set_path']), t // 60, t % 60)


def pad_voicing(root, pcs):
    """MIDI notes for a soft chord: the root low (C2..B2), the rest close above C3..B3."""
    notes = [36 + root]
    for pc in pcs:
        if pc != root:
            notes.append(48 + pc if 48 + pc >= 50 else 60 + pc)
    return sorted(notes)


def pad_bar(notes, seconds, rate):
    t = np.arange(int(round(rate * seconds))) / rate
    y = np.zeros(len(t))
    for i, m in enumerate(notes):
        f = 440.0 * 2 ** ((m - 69) / 12)
        voice = sum(np.sin(2 * np.pi * f * k * t + i) / k ** 2 for k in (1, 2, 3))
        y += voice * (0.07 if i == 0 else 0.045)
    env = np.minimum(np.clip(t / 0.12, 0, 1), np.clip((seconds - t) / 0.25, 0, 1))
    return y * env * (1 + 0.04 * np.sin(2 * np.pi * 0.7 * t))


def click_track(c, now):
    """The click is one turn of the progression (a bar if there is none) written to a file and
    played on repeat, so it keeps exact time whatever the frame rate. Only the first bar's first
    click is loud: that is the downbeat lock_beat listens for, so the running beat's origin is
    the progression's first bar. The chords (Pad) are written the same length and started with it.
    When the tempo or the progression changes, or the engine restarts, both are written again and
    started now."""
    bars = max(len(c.chords), 1)
    key = (id(c), round(c.bpm, 3), tuple(ch[0] for ch in c.chords))
    if state['click'] == key:
        return
    state['click'] = key
    rate = 44100
    beat = 60.0 / c.bpm
    bar_n = int(round(rate * beat * 4))
    track = np.zeros(bar_n * bars)
    t = np.arange(int(rate * 0.05)) / rate
    for b in range(bars):
        for k in range(4):
            hz = 1800.0 if k == 0 else 1200.0
            amp = 0.55 if (k == 0 and b == 0) else (0.44 if k == 0 else 0.4)
            i = b * bar_n + int(round(k * beat * rate))
            y = np.sin(2 * np.pi * hz * t) * np.exp(-t * 90.0) * amp
            track[i:i + len(y)] += y[:len(track) - i]
    pad = np.zeros(bar_n * bars)
    for b, (_, root, pcs) in enumerate(c.chords):
        y = pad_bar(pad_voicing(root, pcs), bar_n / rate, rate)
        pad[b * bar_n:b * bar_n + len(y)] += y[:bar_n]
    os.makedirs(project.folder + '/.cache', exist_ok=True)
    tag = '%d_%x' % (int(c.bpm * 1000), abs(hash(key[2])) % 0xffffff)
    path = '%s/.cache/click_%s.wav' % (project.folder, tag)
    pad_path = '%s/.cache/pad_%s.wav' % (project.folder, tag)
    write_wav(path, track, rate)
    write_wav(pad_path, pad, rate)
    for name, file in (('click', path), ('pad', pad_path)):
        player = op(name)
        if player is None:
            continue
        player.par.file = file
        player.par.play = True
        player.par.cuepulse.pulse()
    c.origin = now                      # until the first downbeat is actually heard (lock_beat)


def lock_beat(c, now):
    """The running beat follows the click as it actually sounds: whenever the bar's first click
    (the loud one) comes out of the player, that moment is a downbeat. Starting a file can take
    a moment, and the frame rate wanders; this keeps the beat, the picture and the click as one."""
    player = op('click')
    if not player.numChans or not player.numSamples:
        return
    x = player[0].numpyArray()
    loud = np.flatnonzero(np.abs(x) > 0.47)
    if not len(loud):
        return
    at = now - (len(x) - 1 - int(loud[0])) / player.rate
    if at - state.get('downbeat', -9.0) > 0.5:
        state['downbeat'] = at
        c.origin = at


def chord_line(c):
    if not c.chords:
        return 'chords  none (the room counts in the key only)'
    now = absTime.seconds
    here = c.chord_at(now)
    bars = '  '.join(('[%s]' % sym) if i == here[0] else sym for i, (sym, _, _) in enumerate(c.chords))
    pad = 'backing set' if state.get('set') else ('on' if op(ROOT).par.Pad.eval() else 'off')
    return 'chords  %s   harmony %s   pad %s' % (bars, c.harmony, pad)


def status_text():
    c = state['core']
    if c is None:
        return ''
    root = op(ROOT)
    now = absTime.seconds
    s = c.status(now)
    canon = op('canon_py').module
    walls = '   '.join('%s: %s' % (z, canon.STEP_NAMES.get(c.steps[z], '%+d steps' % c.steps[z]))
                       for z in canon.ZONES)
    note = canon.KEYS[s['note'] % 12] + str(s['note'] // 12 - 1) if s['note'] is not None else '-'
    lines = [
        'canon  the room follows %d beat%s later (%d bpm), in %s %s' % (
            c.delay_beats, '' if c.delay_beats == 1 else 's', c.bpm, root.par.Key.eval(), c.scale),
        'mirrors %s' % walls,
        'now    bar %d beat %d   playing %s   aim %s (%s)%s' % (
            s['bar'], s['beat'], note, s['aim'], s['interval'],
            '' if root.par.Aim.eval() == 'auto' else '  set by keys'),
        'source %s' % root.par.Source.eval(),
        chord_line(c),
        backing_line(),
        '',
        'Enter backing  M harmony  P pad  D delay 1/2/4  K click  arrows aim (up = raised)  down = camera (face it: the room is quiet)  X clear  H hide',
    ]
    return '\n'.join(lines)


# The player picture is a plane at z = 0 (tools/build.py player_plane): 16:9, PLANE_H high,
# centred at PLANE_Y, scaled by Playerscale. The lines start at the instrument's end on it,
# a little toward the camera so they come out in front of the player.
PLANE_H, PLANE_Y, IN_FRONT = 2.6, 1.3, 0.25


# Tracking the instrument's end without jumps:
#   lost     when the pose drops out for a moment the start stays where it was for HOLD_LOST
#            seconds, then drifts home (STACK) slowly, instead of snapping there and back
#   jump     a sudden far reading (a misdetection) is believed only once it has stayed far for
#            JUMP_HOLD seconds
#   follow   eased toward the reading (FOLLOW seconds), no faster than MAX_SPEED metres a second
HOLD_LOST, HOME_EASE = 1.0, 1.5
JUMP, JUMP_HOLD = 0.5, 0.2
FOLLOW, MAX_SPEED = 0.22, 3.0
follow = {'target': None, 'seen_at': None, 'far_since': None}


def follow_instrument(c, body, root, dt):
    canon = op('canon_py').module
    now = absTime.seconds
    try:
        u, v = body['tip_u'].eval(), body['tip_v'].eval()
    except Exception:
        u = v = -1.0
    target = follow['target']
    if u >= 0 and v >= 0:
        sc = root.par.Playerscale.eval()
        reading = np.array([(u - 0.5) * PLANE_H * 16 / 9 * sc, PLANE_Y + (v - 0.5) * PLANE_H * sc, IN_FRONT])
        if target is None or np.linalg.norm(reading - target) < JUMP:
            target, follow['far_since'] = reading, None
        else:
            if follow['far_since'] is None:
                follow['far_since'] = now
            if now - follow['far_since'] >= JUMP_HOLD:
                target, follow['far_since'] = reading, None
        follow['seen_at'] = now
    elif target is None or follow['seen_at'] is None or now - follow['seen_at'] > HOLD_LOST:
        home = np.array(canon.STACK)
        target = home if target is None else target + (home - target) * (1.0 - math.exp(-dt / HOME_EASE))
    follow['target'] = target
    if dt <= 0:
        c.source = target.copy()
        return
    step = (target - c.source) * (1.0 - math.exp(-dt / FOLLOW))
    d = np.linalg.norm(step)
    if d > MAX_SPEED * dt:
        step *= MAX_SPEED * dt / d
    c.source = c.source + step


def onCook(scriptOp):
    root = op(ROOT)
    body = scriptOp.inputs[2]
    c = core()
    now = absTime.seconds
    dt = 0.0 if state['last'] is None else now - state['last']
    state['last'] = now
    aim = root.par.Aim.eval()
    c.update_aim(body['swing'].eval(), body['raise'].eval(), body['present'].eval(),
                 override=None if aim == 'auto' else aim)
    follow_instrument(c, body, root, dt)
    c.step(now, dt)
    if backing_set(root) is None:
        click_track(c, now)
        lock_beat(c, now)

    canon = op('canon_py').module
    lines = c.strands(now)
    scriptOp.clear()
    scriptOp.isTimeSlice = False
    scriptOp.numSamples = canon.STRAND
    zero = [0.0] * canon.STRAND
    for k in range(canon.STRANDS):
        d = lines[k] if k < len(lines) else None
        for name in ROWS:
            ch = scriptOp.appendChan('s%d_%s' % (k, name))
            if d is None:
                ch.vals = zero
                continue
            if name in ('x', 'y', 'z'):
                v = d['pos'][:, 'xyz'.index(name)]
            elif name == 'r':
                v = d['radius']
            elif name in ('cr', 'cg', 'cb', 'a'):
                v = d['rgba'][:, ('cr', 'cg', 'cb', 'a').index(name)]
            elif name in ('morph', 'flare'):
                v = d[name]
            else:
                ch.vals = [float(d[name])] * canon.STRAND
                continue
            ch.vals = np.asarray(v, dtype=float).tolist()
    return
