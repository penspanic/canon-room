# Keyboard. Runs as /project1/controls/keys_callbacks.
#   D         delay: 1, 2 or 4 beats
#   K         beat click on / off
#   arrows    aim by hand: left / right wall, up = the front horn; down = back to the camera
#   S         sound from: interface, microphone, test file
#   X         clear everything in the air
#   C         measure the relaxed posture again
#   B         photograph the empty room in 5 seconds (step out); Shift+B forgets it
#   H         show / hide the text
#   F         fill the screen / back to a window
#   R         start / stop recording to output.mov
ROOT = '/project1'


def engine():
    return op(ROOT + '/room/engine_py').module


def onKey(dat, key, character, alt, lAlt, rAlt, ctrl, lCtrl, rCtrl, shift, lShift, rShift, state, time, cmd, lCmd, rCmd):
    if not state:
        return
    root = op(ROOT)
    k = key.lower()
    core = engine().state['core']
    if k == 'd':
        names = root.par.Delay.menuNames
        root.par.Delay = names[(names.index(root.par.Delay.eval()) + 1) % len(names)]
    elif k == 'k':
        root.par.Click = not root.par.Click.eval()
    elif k in ('left', 'right'):
        root.par.Aim = k
    elif k == 'up':
        root.par.Aim = 'front'
    elif k == 'down':
        root.par.Aim = 'auto'
    elif k == 's':
        names = root.par.Source.menuNames
        root.par.Source = names[(names.index(root.par.Source.eval()) + 1) % len(names)]
    elif k == 'x' and core:
        core.clear()
    elif k == 'c':
        op(ROOT + '/body/body').par.Calibrate.pulse()
    elif k == 'b':
        background = op(ROOT + '/player/background_exec')
        if shift:
            background.module.forget()
        else:
            run("op('%s').module.capture()" % background.path, delayFrames=300)
    elif k == 'h':
        root.par.Showinfo = not root.par.Showinfo.eval()
    elif k == 'r':
        recorder = op(ROOT + '/controls/recorder')
        recorder.par.record = not recorder.par.record.eval()
    elif k == 'f':
        window = op(ROOT + '/controls/window')
        window.par.size = 'automatic' if window.par.size.eval() == 'fill' else 'fill'
        window.par.winopen.pulse()
    return


def onShortcut(dat, shortcutName, time):
    return
