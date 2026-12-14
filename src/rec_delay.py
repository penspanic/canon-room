# The room's sound, late for the recording. Script CHOP /project1/controls/room_late: input 0 is
# the room (backing, the room's voice, click, pad: l and r, time-sliced); it outputs the same,
# Latency seconds (/project1 Canon Room page) later.
#
# Why: the player hears the room through the speakers' buffer and plays along with what they
# hear, and their instrument then comes in through the input's buffer. So in the recording the
# instrument lands one round trip (Latency) behind the backing it was played with. Holding the
# room back by that much puts them together again, as the player heard them. (TouchDesigner's
# Delay CHOP held back 0.18 s more than asked, measured 12-14, so this counts samples itself.)
import numpy as np

ROOT = '/project1'
state = {'buf': None, 'delay': None, 'frame': None, 'out': None}


def onSetupParameters(scriptOp):
    page = scriptOp.appendCustomPage('Delay')
    page.appendFloat('Tick', label='Tick (cook every frame)')
    return


def onPulse(par):
    return


def onCook(scriptOp):
    src = scriptOp.inputs[0] if scriptOp.inputs else None
    rate = src.rate if src is not None and src.numSamples else 44100.0
    if state['frame'] != absTime.frame:            # the same slice can be asked for twice a frame
        state['frame'] = absTime.frame
        if src is not None and src.numChans >= 2:
            x = np.stack([src[0].numpyArray(), src[1].numpyArray()]).astype(np.float64)
        else:
            x = np.zeros((2, src.numSamples if src is not None else 0))
        d = int(round(op(ROOT).par.Latency.eval() * rate))
        if state['delay'] != d or state['buf'] is None:
            state['delay'] = d
            state['buf'] = np.zeros((2, d))          # start (or restart) with that much silence
        buf = np.concatenate([state['buf'], x], axis=1)
        n = x.shape[1]
        state['out'], state['buf'] = buf[:, :n], buf[:, n:]
    out = state['out']
    scriptOp.clear()
    scriptOp.isTimeSlice = True
    scriptOp.rate = rate
    scriptOp.numSamples = out.shape[1]
    if src is not None:
        scriptOp.start = src.start
    scriptOp.appendChan('l').vals = out[0].tolist()
    scriptOp.appendChan('r').vals = out[1].tolist()
    return
