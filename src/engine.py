# Runs src/canon.py inside TouchDesigner. Script CHOP /project1/room/engine, cooked every frame.
#   input 0  the room's voice (src/voice.py; taken as an input so it is worked out every frame)
#   input 1  level, note, clear (sound part)
#   input 2  swing, raise, present (body part)
# Outputs the lines of light to draw (Canon.strands): STRAND samples, and for each of STRANDS
# lines the channels s<k>_x y z r cr cg cb a form morph flare seed, read as a texture by
# src/strand.vert (one row per channel, see ROWS). Also keeps the click going.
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
        c = canon.Canon(op('shell_py').module, op('colour_py').module.note_colour, rate)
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


def click_track(c, now):
    """The click is one bar written to a file and played on repeat, so it keeps exact time
    whatever the frame rate. When the tempo changes, or the engine restarts, the bar is written
    again and started now, and that moment is the running beat's downbeat."""
    key = (id(c), round(c.bpm, 3))
    if state['click'] == key:
        return
    state['click'] = key
    rate = 44100
    beat = 60.0 / c.bpm
    bar = np.zeros(int(round(rate * beat * 4)))
    t = np.arange(int(rate * 0.05)) / rate
    for k in range(4):
        hz = 1800.0 if k == 0 else 1200.0
        i = int(round(k * beat * rate))
        y = np.sin(2 * np.pi * hz * t) * np.exp(-t * 90.0) * (0.55 if k == 0 else 0.4)
        bar[i:i + len(y)] += y[:len(bar) - i]
    os.makedirs(project.folder + '/.cache', exist_ok=True)
    path = '%s/.cache/click_%d.wav' % (project.folder, int(c.bpm * 1000))
    write_wav(path, bar, rate)
    player = op('click')
    player.par.file = path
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
        'walls  %s' % walls,
        'now    bar %d beat %d   playing %s   aim %s (%s)%s' % (
            s['bar'], s['beat'], note, s['aim'], s['interval'],
            '' if root.par.Aim.eval() == 'auto' else '  set by keys'),
        'source %s' % root.par.Source.eval(),
        '',
        'D delay 1/2/4  K click  arrows aim (up = front, down = camera)  X clear  H hide',
    ]
    return '\n'.join(lines)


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
    c.step(now, dt)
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
