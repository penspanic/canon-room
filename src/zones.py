# What the room's materials read each frame. Script CHOP /project1/room/zones.
#   aim_*      how much the instrument points at each mirror (smoothed)
#   flash_*    the room's voice is coming from that mirror
#   rung_*     the marks on its glass: the note landing, the note sung back, strength (src/mirror.frag)
#   chord_mask the chord sounding now, 12 bits (bit k = pitch class k)
#   tempo_*    the running beat for the floor: phase in the beat, first beat of the bar, on, beat 0..3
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
    chord = c.chord_at(absTime.seconds) if c else None
    scriptOp.appendChan('chord_mask')[0] = float(sum(1 << pc for pc in chord[3])) if chord else 0.0
    if c:
        _, phase, in_bar = c.tempo(absTime.seconds)
        values = (phase, 1.0 if in_bar == 0 else 0.0, 1.0, in_bar)
    else:
        values = (0.0, 0.0, 0.0, 0.0)
    for name, v in zip(('tempo_phase', 'tempo_accent', 'tempo_on', 'tempo_beat'), values):
        scriptOp.appendChan(name)[0] = float(v)
    return
