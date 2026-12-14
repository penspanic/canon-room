# The lights on the floor (src/floor.frag). Script CHOP /project1/room/lights, 16 samples:
#   x y z w   position and strength (unused samples have strength 0)
#   r g b     colour
#   a         seconds since a mirror was hit, for its ring (-1 for other lights)
COUNT = 16


def onSetupParameters(scriptOp):
    page = scriptOp.appendCustomPage('Lights')
    page.appendFloat('Tick', label='Tick (cook every frame)')
    return


def onPulse(par):
    return


def onCook(scriptOp):
    c = op('/project1/room/engine_py').module.state['core']
    lights = list(c.lights)[:COUNT] if c else []
    scriptOp.clear()
    scriptOp.numSamples = COUNT
    chans = {name: scriptOp.appendChan(name) for name in ('x', 'y', 'z', 'w', 'r', 'g', 'b', 'a')}
    for i in range(COUNT):
        if i < len(lights):
            pos, col, strength = lights[i][:3]
            ring = lights[i][3] if len(lights[i]) > 3 else -1.0     # seconds since a wall was hit
            values = (pos[0], pos[1], pos[2], strength, col[0], col[1], col[2], ring)
        else:
            values = (0, 0, 0, 0, 0, 0, 0, 0)
        for name, v in zip(('x', 'y', 'z', 'w', 'r', 'g', 'b', 'a'), values):
            chans[name][i] = float(v)
    return
