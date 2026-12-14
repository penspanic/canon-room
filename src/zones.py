# How strongly each mirror lights up: aim_* = the instrument points there (smoothed), flash_* =
# the room's voice is coming from it, rung_* = the stairs on its glass (src/mirror.frag). beat_* = a wall counting beats (unused here: zone -1).
# tempo_* = the running beat (the floor counts it): phase, first beat of the bar, on, beat in bar 0..3.
# Script CHOP /project1/room/zones; the room's materials read it.
def onSetupParameters(scriptOp):
    page = scriptOp.appendCustomPage('Zones')
    page.appendFloat('Tick', label='Tick (cook every frame)')
    return


def onPulse(par):
    return


def onCook(scriptOp):
    c = op('/project1/room/engine_py').module.state['core']
    scriptOp.clear()
    scriptOp.numSamples = 1
    for zone in ('left', 'right', 'front'):
        scriptOp.appendChan('aim_' + zone)[0] = c.aim_strength[zone] if c else 0.0
        scriptOp.appendChan('flash_' + zone)[0] = c.flash[zone] if c else 0.0
        rung = c.rungs[zone] if c else (0.0, 0.0, 0.0, 0.0)
        for name, v in zip(('from', 'to', 'strength'), rung[:3]):
            scriptOp.appendChan('rung_%s_%s' % (name, zone))[0] = float(v)
    # The chord sounding now, as 12 bits (bit k = pitch class k), for the mirrors' rungs.
    chord = c.chord_at(absTime.seconds) if c else None
    scriptOp.appendChan('chord_mask')[0] = float(sum(1 << pc for pc in chord[3])) if chord else 0.0
    clock = getattr(c, 'clock', None) if c else None
    values = (('left', 'right', 'front').index(clock[0]), clock[1], clock[2], clock[3]) if clock else (-1, 0, 1, 0)
    for name, v in zip(('beat_zone', 'beat_now', 'beat_target', 'beat_alpha'), values):
        scriptOp.appendChan(name)[0] = float(v)
    # The running beat: phase 0..1 through the beat, 1 on the bar's first beat, 1 in beats mode, beat in bar.
    if c and c.mode == 'beats':
        _, phase, in_bar = c.tempo(absTime.seconds)
        values = (phase, 1.0 if in_bar == 0 else 0.0, 1.0, in_bar)
    else:
        values = (0.0, 0.0, 0.0, 0.0)
    for name, v in zip(('tempo_phase', 'tempo_accent', 'tempo_on', 'tempo_beat'), values):
        scriptOp.appendChan(name)[0] = float(v)
    return
