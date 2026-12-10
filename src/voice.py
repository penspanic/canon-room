# The room's voice, in TouchDesigner. Script CHOP /project1/room/voice: input 0 is the
# instrument's sound (time-sliced); it outputs the same number of samples of the room's voice
# (src/canon.py Canon.process), channels l and r, placed toward the wall it comes from.
import numpy as np

PAN = {'left': (1.0, 0.35), 'right': (0.35, 1.0), 'front': (0.8, 0.8)}
state = {'frame': None, 'out': None, 'pan': np.array([0.8, 0.8])}


def onSetupParameters(scriptOp):
    return


def onPulse(par):
    return


def onCook(scriptOp):
    engine = op('/project1/room/engine_py').module
    audio = scriptOp.inputs[0] if scriptOp.inputs else None
    rate = audio.rate if audio is not None and audio.numSamples else 44100.0
    c = engine.core(rate)
    if state['frame'] != absTime.frame:            # the same slice can be asked for twice a frame
        state['frame'] = absTime.frame
        x = audio[0].numpyArray() if audio is not None and audio.numChans else np.zeros(0)
        engine.settings(c)
        y = c.process(absTime.seconds, x)
        # Pan toward the wall the sound now leaving the room came from (smoothly).
        h = c.history
        wall = None
        D = c.delay() - c.latency
        for e in reversed(h):
            if e['t'] <= absTime.seconds - D:
                wall = e['wall']
                break
        target = np.array(PAN.get(wall, (0.8, 0.8)))
        state['pan'] += (target - state['pan']) * 0.2
        state['out'] = (y * state['pan'][0], y * state['pan'][1])
    left, right = state['out']
    scriptOp.clear()
    scriptOp.isTimeSlice = True
    scriptOp.rate = rate
    scriptOp.numSamples = len(left)
    if audio is not None:
        scriptOp.start = audio.start              # the same stretch of time as the input, so it lines up
    scriptOp.appendChan('l').vals = left.tolist()
    scriptOp.appendChan('r').vals = right.tolist()
    return
