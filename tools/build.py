# Builds the Canon Room network inside the running TouchDesigner:
#   python3 tools/td.py tools/build.py
# Every part is rebuilt from scratch from the files in src/. MediaPipe and the dev bridge are kept.
#
#   MediaPipe --pose--> body ------------------> room (canon: the room's voice, lines of light, 3D room)
#             --video-> player (cutout) ------->   |
#   sound (instrument or test file) ---------->    +--> controls (window, keys, recording, speakers)
import math

R = op('/project1')
W, H = 1280, 720
PARTS = ['body', 'sound', 'player', 'room', 'controls']
STEP = 200
ROOT = "op('/project1')"


def fresh(name, x, y, comment):
    if R.op(name):
        R.op(name).destroy()
    c = R.create(baseCOMP, name)
    c.nodeX, c.nodeY = x, y
    c.comment = comment
    return c


def node(parent, kind, name, col, row, inputs=(), **pars):
    o = parent.create(kind, name)
    o.nodeX, o.nodeY = col * STEP, row * STEP
    for i, src in enumerate(inputs):
        o.inputConnectors[min(i, len(o.inputConnectors) - 1)].connect(src)
    for k, v in pars.items():
        setattr(o.par, k, v)
    return o


def expr(o, **pars):
    for k, v in pars.items():
        p = getattr(o.par, k)
        p.expr = v
        p.mode = ParMode.EXPRESSION


def source(parent, name, path, col, row):
    d = node(parent, textDAT, name, col, row)
    d.par.file = path
    d.par.syncfile = True
    return d


def every_frame(script_chop):
    script_chop.par.setuppars.pulse()
    script_chop.par.Tick.expr = 'absTime.frame'
    script_chop.par.Tick.mode = ParMode.EXPRESSION


def uniforms(glsl, rows):
    glsl.par.vec = len(rows)
    for i, (name, xyzw) in enumerate(rows):
        getattr(glsl.par, f'vec{i}name').val = name
        for axis, e in zip('xyzw', xyzw):
            expr(glsl, **{f'vec{i}value{axis}': str(e)})


def wire(src, out_name, dst, in_name):
    out = [c for c in src.outputConnectors if c.outOP and c.outOP.name == out_name][0]
    inp = [c for c in dst.inputConnectors if c.inOP and c.inOP.name == in_name][0]
    inp.connect(out)


def table(parent, name, col, row, header, rows):
    t = node(parent, tableDAT, name, col, row)
    t.clear()
    t.appendRow(header)
    for r in rows:
        t.appendRow(['%.4f' % v for v in r])
    return t


def geo(parent, name, col, row, sop_kind, material, **sop_pars):
    """A Geometry COMP holding one SOP."""
    g = node(parent, geometryCOMP, name, col, row)
    for child in list(g.children):
        child.destroy()
    s = g.create(sop_kind, 'shape')
    for k, v in sop_pars.items():
        setattr(s.par, k, v)
    s.render = True
    s.display = True
    g.par.material = material.path
    return g


def instance(g, op_path, **chans):
    g.par.instancing = True
    g.par.instanceop = op_path
    for k, v in chans.items():
        setattr(g.par, 'instance' + k, v)


# ---------------------------------------------------------------- old parts and settings
for name in ['ink', 'picture', 'BODY', 'SOUND', 'VISUAL', 'DEBUG', 'PRESENT'] + PARTS:
    if R.op(name):
        R.op(name).destroy()
speakers_on = R.par.Speakers.eval() if hasattr(R.par, 'Speakers') else True
click_on = R.par.Click.eval() if hasattr(R.par, 'Click') else True
latency = R.par.Latency.eval() if hasattr(R.par, 'Latency') else 0.25
for page in list(R.customPages):
    page.destroy()

page = R.appendCustomPage('Canon Room')
page.appendMenu('Source', label='Sound from')
R.par.Source.menuNames = ['interface', 'microphone', 'file']
R.par.Source.menuLabels = ['Audio interface (input 1)', 'Built-in microphone', 'Test file']
R.par.Source = 'interface'
page.appendFile('Testfile', label='Test file')
R.par.Testfile = 'takes/test_canon.wav'
page.appendFloat('Bpm', label='Tempo (bpm)')
R.par.Bpm = 100
R.par.Bpm.normMin, R.par.Bpm.normMax = 50, 200
page.appendMenu('Delay', label='The room follows after (beats)')
R.par.Delay.menuNames = ['1', '2', '4']
R.par.Delay.menuLabels = ['1 beat', '2 beats', '4 beats (a bar)']
R.par.Delay = '2'
page.appendMenu('Key', label='Key')
R.par.Key.menuNames = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
R.par.Key = 'C'
page.appendMenu('Scale', label='Scale')
R.par.Scale.menuNames = ['major', 'minor']
R.par.Scale = 'major'
for name, label, v in (('Leftsteps', 'Left wall: scale steps', -7), ('Rightsteps', 'Right wall: scale steps', 2),
                       ('Frontsteps', 'Front wall: scale steps', 4)):
    page.appendInt(name, label=label)
    getattr(R.par, name).val = v
    getattr(R.par, name).normMin, getattr(R.par, name).normMax = -9, 9
page.appendFloat('Latency', label='Round trip (s): beat heard to note received')
R.par.Latency = latency
R.par.Latency.normMin, R.par.Latency.normMax = 0.0, 0.4
page.appendToggle('Click', label='Beat click')
R.par.Click = click_on
page.appendMenu('Aim', label='Aim')
R.par.Aim.menuNames = ['auto', 'left', 'right', 'front']
R.par.Aim.menuLabels = ['Instrument direction (camera)', 'Left', 'Right', 'Front']
R.par.Aim = 'auto'
page.appendFloat('Levelgain', label='Loudness gain')
R.par.Levelgain = 5
R.par.Levelgain.normMax = 50
page.appendFloat('Voicelevel', label="The room's voice: volume")
R.par.Voicelevel = 1.0
R.par.Voicelevel.normMax = 2
page.appendFloat('Playerscale', label='Player size')
R.par.Playerscale = 1.0
R.par.Playerscale.normMax = 2
page.appendToggle('Showinfo', label='Show text (H)')
R.par.Showinfo = True
page.appendToggle('Speakers', label='Play to the speakers')
R.par.Speakers = speakers_on

mp = R.op('MediaPipe')
mp.par.externaltox = 'toxes/MediaPipe.tox'
mp.par.Showoverlays = False
for p in ('Detectfacelandmarks', 'Detectgestures', 'Detectobjects', 'Detectfaces',
          'Detectimages', 'Detectimageembeddings', 'Detectsegments'):
    setattr(mp.par, p, False)
mp.par.Detectposes = True
mp.nodeX, mp.nodeY = -600, -150
mp.comment = 'Camera + pose tracking (only poses are switched on)'
for name, y in (('dev_bridge', -500), ('dev_bridge_callbacks', -650)):
    if R.op(name):
        R.op(name).nodeX, R.op(name).nodeY = -600, y
        R.op(name).comment = 'Development only: lets tools/td.py talk to TouchDesigner'

# ---------------------------------------------------------------- body (from Breath Marbling)
B = fresh('body', 0, 150, 'Pose -> swing (left/right), raise (bell up), present')
node(B, inDAT, 'pose', 0, 0)
body = node(B, scriptCHOP, 'body', 1, 0, callbacks=source(B, 'body_callbacks', 'src/body.py', 1, 1))
every_frame(body)
node(B, outCHOP, 'out', 2, 0, [body])

# ---------------------------------------------------------------- sound
S = fresh('sound', 0, 400, 'Instrument (or test file) -> sound, level and note')
live = node(S, audiodeviceinCHOP, 'live', 0, 1, bufferlength=0.03)
devices = list(live.par.device.menuNames)
interface = [m for m in devices if 'Scarlett' in m]
mic = [m for m in devices if 'MacBook' in m or 'Built-in' in m or 'Microphone' in m]
expr(live, device=f"{repr(interface[0] if interface else 'default')} if {ROOT}.par.Source == 'interface' else "
                  f"{repr(mic[0] if mic else 'default')}")
live_in1 = node(S, selectCHOP, 'input_1', 1, 1, [live], channames='chan1')
test = node(S, audiofileinCHOP, 'test_file', 0, 0, playmode='sequential', repeat='on', mono=True)
expr(test, file=f'{ROOT}.par.Testfile', play=f"{ROOT}.par.Source == 'file'")
test_mono = node(S, selectCHOP, 'test_first_channel', 1, 0, [test], channames='*')
pick = node(S, switchCHOP, 'pick_source', 2, 0, [live_in1, test_mono])
expr(pick, index=f"1 if {ROOT}.par.Source == 'file' else 0")
mono = node(S, renameCHOP, 'sound', 3, 0, [pick], renamefrom='*', renameto='audio')

rms = node(S, analyzeCHOP, 'loudness', 4, 0, [mono], function='rmspower')
gain = node(S, mathCHOP, 'loudness_gain', 5, 0, [rms])
expr(gain, gain=f'{ROOT}.par.Levelgain')
lag = node(S, lagCHOP, 'loudness_smooth', 6, 0, [gain], lag1=0.03, lag2=0.25)
lim = node(S, limitCHOP, 'loudness_0_1', 7, 0, [lag], type='clamp', min=0, max=1)
level = node(S, renameCHOP, 'level', 8, 0, [lim], renamefrom='*', renameto='level')
pitch = node(S, scriptCHOP, 'pitch', 4, -1, [mono], callbacks=source(S, 'pitch_callbacks', 'src/pitch.py', 4, -2))
every_frame(pitch)
both = node(S, mergeCHOP, 'level_and_note', 9, 0, [level, pitch])
node(S, outCHOP, 'out', 10, 0, [both])
node(S, outCHOP, 'audio_out', 10, 1, [mono])
# The test file is played to the speakers so it can be heard; a real instrument is not (the
# audio interface's direct monitoring already plays it).
heard = node(S, mathCHOP, 'test_to_speakers', 4, 2, [test_mono])
expr(heard, gain=f"1 if {ROOT}.par.Source == 'file' else 0")
node(S, outCHOP, 'monitor_out', 10, 2, [heard])

# ---------------------------------------------------------------- player (from Breath Marbling)
P = fresh('player', 0, -350, 'Camera with the room removed (background photo, B key)')
cam = node(P, inTOP, 'camera', 0, 0)
photo = node(P, moviefileinTOP, 'background_photo', 0, -1)
node(P, resolutionTOP, 'camera_small', 1, 1, [cam], outputresolution='custom', resolutionw=160, resolutionh=90)
node(P, resolutionTOP, 'photo_small', 1, -2, [photo], outputresolution='custom', resolutionw=160, resolutionh=90)
exe = node(P, executeDAT, 'background_exec', 2, 1, framestart=True, active=True)
exe.par.file = 'src/background.py'
exe.par.syncfile = True
exe.module.use_photo_if_any()
bg_table = node(P, tableDAT, 'background', 2, -2)
bg_table.clear()
for row in (['has_photo', 0], ['gain_r', 1], ['gain_g', 1], ['gain_b', 1]):
    bg_table.appendRow(row)
cut = node(P, glslTOP, 'cutout', 3, 0, [cam, photo],
           pixeldat=source(P, 'cutout_frag', 'src/cutout.frag', 3, 1),
           outputresolution='custom', resolutionw=W, resolutionh=H)
TABLE = "op('background')"
uniforms(cut, [('uKey', (0.07, 0.08, f"float({TABLE}['has_photo', 1])", 0.3)),
               ('uGain', tuple(f"float({TABLE}['gain_{c}', 1])" for c in 'rgb') + (0,))])
node(P, outTOP, 'out', 4, 0, [cut])

# ---------------------------------------------------------------- room
M = fresh('room', 300, 150, "The canon (src/canon.py): the room's voice and the 3D room its lines fly in")
node(M, inCHOP, 'audio', 0, 2)
node(M, inCHOP, 'sound', 0, 1)
node(M, inCHOP, 'body', 0, 0)
player_in = node(M, inTOP, 'player', 0, -3)
source(M, 'canon_py', 'src/canon.py', 1, 4)
source(M, 'colour_py', 'src/colour.py', 3, 4)
engine_py = source(M, 'engine_py', 'src/engine.py', 1, 3)
# The room's voice: the instrument in, the voice out at audio rate (src/voice.py).
voice = node(M, scriptCHOP, 'voice', 1, -1, [M.op('audio')], callbacks=source(M, 'voice_py', 'src/voice.py', 1, -2))
engine = node(M, scriptCHOP, 'engine', 1, 1, [voice, M.op('sound'), M.op('body')], callbacks=engine_py)
every_frame(engine)
zones = node(M, scriptCHOP, 'zones', 2, 2, callbacks=source(M, 'zones_py', 'src/zones.py', 2, 3))
every_frame(zones)

voice_level = node(M, mathCHOP, 'voice_level', 2, -1, [voice])
expr(voice_level, gain=f'{ROOT}.par.Voicelevel')
# The beat click (Click on): one bar on repeat, written by src/engine.py click_track.
# The player always runs (src/engine.py lock_beat listens to it); Click only turns it down.
click = node(M, audiofileinCHOP, 'click', 2, -2, playmode='sequential', repeat='on', mono=True, file='')
click_on = node(M, mathCHOP, 'click_on', 3, -1.5, [click])
expr(click_on, gain=f'1 if {ROOT}.par.Click else 0')
click_l = node(M, renameCHOP, 'click_l', 3, -2, [click_on], renamefrom='*', renameto='l')
click_r = node(M, renameCHOP, 'click_r', 3, -3, [click_on], renamefrom='*', renameto='r')
click_st = node(M, mergeCHOP, 'click_stereo', 4, -2, [click_l, click_r])
heard = node(M, mathCHOP, 'room_sound', 4, -1, [voice_level, click_st], chopop='add')
node(M, outCHOP, 'answers_out', 5, -1, [heard])

# The room is lit by the sound only: the notes and the places they hit (src/room.frag).
source(M, 'shell_py', 'src/shell.py', 4, 4)
lights = node(M, scriptCHOP, 'lights', 3, 2, callbacks=source(M, 'lights_py', 'src/lights.py', 3, 3))
every_frame(lights)
light_pos = node(M, selectCHOP, 'light_positions', 4, 2, [lights], channames='x y z w')
light_col = node(M, selectCHOP, 'light_colours', 4, 1, [lights], channames='r g b a')
vert = source(M, 'room_vert', 'src/room.vert', 6, 4)
frag = source(M, 'room_frag', 'src/room.frag', 7, 4)


def room_mat(name, col, base, lines, alpha, reach, **pars):
    m = node(M, glslMAT, name, col, 3, vdat=vert.path, pdat=frag.path, blending=True,
             srcblend='sa', destblend='one', depthwriting=False, **pars)
    m.par.vec = 5
    m.par.vec0name = 'uLook'
    m.par.vec0valuex, m.par.vec0valuey, m.par.vec0valuez, m.par.vec0valuew = base, 1 if lines else 0, alpha, reach
    m.par.vec1name = 'uAim'
    for axis, zone in zip('xyz', ('left', 'right', 'front')):
        expr(m, **{f'vec1value{axis}': f"op('zones')['aim_{zone}']"})
    m.par.vec2name = 'uCam'
    for axis in 'xyz':
        expr(m, **{f'vec2value{axis}': f"op('camera').par.t{axis}"})
    expr(m, vec2valuew='absTime.seconds')
    m.par.vec3name = 'uBeat'
    for axis, chan in zip('xyzw', ('beat_zone', 'beat_now', 'beat_target', 'beat_alpha')):
        expr(m, **{f'vec3value{axis}': f"op('zones')['{chan}']"})
    m.par.vec4name = 'uTempo'
    for axis, chan in zip('xyz', ('tempo_phase', 'tempo_accent', 'tempo_on')):
        expr(m, **{f'vec4value{axis}': f"op('zones')['{chan}']"})
    m.par.array = 2
    for i, (uname, chop) in enumerate((('uLightPos', light_pos), ('uLightCol', light_col))):
        getattr(m.par, f'array{i}name').val = uname
        getattr(m.par, f'array{i}type').val = 'vec4'
        getattr(m.par, f'array{i}chop').val = chop.path
    return m


surface_mat = room_mat('shell_surface_mat', 6, 0.012, False, 1.0, 1.8)
lines_mat = room_mat('shell_lines_mat', 7, 0.17, True, 0.9, 1.8)
floor_mat = room_mat('floor_mat', 8, 0.08, True, 0.8, 1.9, wireframe='topology')
player_mat = node(M, constantMAT, 'player_picture', 10, 3, colormap=player_in.path, blending=True,
                  srcblend='one', destblend='omsa', depthwriting=False)

# The room: one shell around the player (src/shell.py), drawn as a faint surface and as lines.
for name, part, mat, col in (('shell_surface', 'surface', surface_mat, 6), ('shell_lines', 'lines', lines_mat, 7)):
    g = geo(M, name, col, 2, scriptSOP, mat, callbacks=source(M, 'shell_sop_py', 'src/shell_sop.py', 5, 4).path
            if not M.op('shell_sop_py') else M.op('shell_sop_py').path)
    s = g.op('shape')
    s.par.setuppars.pulse()
    s.par.Part = part
geo(M, 'floor', 8, 2, gridSOP, floor_mat, orient='zx', sizex=14, sizey=14, rows=29, cols=29, tz=-1.0)

# The player, cut out of the camera picture, standing in the middle of the room.
g = geo(M, 'player_plane', 11, 2, rectangleSOP, player_mat, orient='xy', sizex=16 / 9 * 2.6, sizey=2.6,
        ty=1.3, texture='face')
expr(g, scale=f'{ROOT}.par.Playerscale')

# The phrases: each one line of light, a tube drawn on the GPU around the points the engine
# gives (src/strand.vert, src/strand.frag). The engine's channels become a texture, one row per
# channel; each instance of the tube mesh is one line. Drawn additively, so they glow.
STRAND, STRANDS, ROWS = 160, 10, 12          # as src/canon.py STRAND, STRANDS and src/engine.py ROWS
strand_data = node(M, choptoTOP, 'strand_data', 11, 5, chop=engine.path, dataformat='r',
                   format='mono32float', layout='rowscropped')
strand_vert = source(M, 'strand_vert', 'src/strand.vert', 11, 4)
strand_frag = source(M, 'strand_frag', 'src/strand.frag', 12, 4)
strand_mat = node(M, glslMAT, 'strand_mat', 11, 3, vdat=strand_vert.path, pdat=strand_frag.path, blending=True,
                  srcblend='one', destblend='one', depthwriting=False)
uniforms(strand_mat, [('uInfo', (STRAND, ROWS, 'absTime.seconds', 0)),
                      ('uCam', ("op('camera').par.tx", "op('camera').par.ty", "op('camera').par.tz", 'absTime.seconds'))])
strand_mat.par.sampler0name = 'sStrand'
strand_mat.par.sampler0top = strand_data.path
strand_mat.par.sampler0filter = 'nearest'
strand_ids = node(M, patternCHOP, 'strand_ids', 1, 2, length=STRANDS, wavetype='const', amp=0, channelname='id')
notes = node(M, geometryCOMP, 'notes', 2, 1)
for child in list(notes.children):
    child.destroy()
tube = notes.create(gridSOP, 'tube')
tube.par.rows, tube.par.cols = 13, STRAND
tube.render = tube.display = True
notes.par.material = strand_mat.path
instance(notes, strand_ids.path, tx='id', ty='id', tz='id')
note_light = node(M, lightCOMP, 'note_light', 12, 2, tx=1.5, ty=5.0, tz=6.0, cr=1.0, cg=1.0, cb=1.0)

camera = node(M, cameraCOMP, 'camera', 12, 1, tx=0, ty=1.7, tz=7.5, rx=6, fov=72, near=0.1, far=60)
geos = [o for o in M.children if o.OPType == 'geometryCOMP']
render = node(M, renderTOP, 'render', 13, 1, camera=camera.path,
              geometry=' '.join(g.path for g in geos), lights=note_light.path,
              outputresolution='custom', resolutionw=W, resolutionh=H, antialias='aa4', format='rgba16float',
              bgcolorr=0, bgcolorg=0, bgcolorb=0, bgcolora=1)
bloom = node(M, bloomTOP, 'glow', 14, 1, [render], bloomthreshold=0.25, bloomintensity=1.2,
             output='inputplusbloom')
# Float render -> tone curve (src/tonemap.frag), which also adds a faint pool of light behind the room.
tone = node(M, glslTOP, 'tone', 15, 2, [bloom], pixeldat=source(M, 'tonemap_frag', 'src/tonemap.frag', 15, 3).path,
            format='rgba8fixed')
uniforms(tone, [('uExposure', (1.3, 0, 0, 0))])
info = node(M, textTOP, 'info', 14, 0, outputresolution='custom', resolutionw=W, resolutionh=H,
            fontsizex=13, alignx='left', aligny='top', positionx=24, positiony=-20,
            fontcolorr=0.9, fontcolorg=0.9, fontcolorb=0.9, bgalpha=0, linespacing=4)
info.par.font = 'Menlo'
expr(info, text="op('engine_py').module.status_text() if absTime.frame >= 0 else ''")
with_info = node(M, compositeTOP, 'with_info', 15, 0, [info, tone], operand='over')
choose = node(M, switchTOP, 'show_info', 16, 1, [tone, with_info])
expr(choose, index=f'1 if {ROOT}.par.Showinfo else 0')
node(M, outTOP, 'picture_out', 17, 1, [choose])

# ---------------------------------------------------------------- controls
K = fresh('controls', 600, 150, 'Window, speakers, recording (R) and keys (see src/keys.py)')
picture_in = node(K, inTOP, 'picture', 0, 0)
answers_in = node(K, inCHOP, 'answers', 0, -1)
monitor_in = node(K, inCHOP, 'test_file', 0, -2)
instrument_in = node(K, inCHOP, 'instrument', 0, -3)
# answers: the room (l, r). The test file and the instrument are mono: both sides.
def both_sides(src, name, col, row):
    l = node(K, renameCHOP, name + '_l', col, row, [src], renamefrom='*', renameto='l')
    r = node(K, renameCHOP, name + '_r', col, row - 0.5, [src], renamefrom='*', renameto='r')
    return node(K, mergeCHOP, name + '_stereo', col + 1, row, [l, r])


monitor = both_sides(monitor_in, 'test_file', 1, -2)
stereo = node(K, mathCHOP, 'speakers', 3, -1, [answers_in, monitor], chopop='add')
safe = node(K, limitCHOP, 'speakers_no_clip', 4, -1, [stereo], type='clamp', min=-1, max=1)
# The output buffer has to ride over the frames TouchDesigner sometimes takes 50-80 ms to draw
# (with 0.08 s the room's voice broke up). The room is late on purpose anyway, and Latency
# takes the buffer off its delay (src/canon.py Canon.process).
expr(node(K, audiodeviceoutCHOP, 'speakers_out', 5, -1, [safe], bufferlength=0.2), active=f'{ROOT}.par.Speakers')
# The recording gets the instrument and the room.
instrument = both_sides(instrument_in, 'instrument', 1, -4)
rec = node(K, mathCHOP, 'recording_stereo', 3, -3, [instrument, answers_in], chopop='add')
rec_safe = node(K, limitCHOP, 'recording_no_clip', 4, -3, [rec], type='clamp', min=-1, max=1)
win = node(K, windowCOMP, 'window', 1, 1, winop='picture', size='custom', winw=W, winh=H,
           justifyh='center', justifyv='center')
recorder = node(K, moviefileoutTOP, 'recorder', 1, 0, [picture_in], type='movie', videocodec='mjpa',
                file='output.mov', audiochop='recording_no_clip', audiocodec='pcm16', fps=60)
expr(win, title="'Canon Room' + ('  (REC)' if op('recorder').par.record else '')")
node(K, keyboardinDAT, 'keys', 0, 2, callbacks=source(K, 'keys_callbacks', 'src/keys.py', 1, 2))
start = node(K, executeDAT, 'on_open', 0, 3, start=True, active=True)
start.text = '''# When the project opens: use the empty-room photo if there is one, and open the window.
def onStart():
    op('/project1/player/background_exec').module.use_photo_if_any()
    op('/project1/controls/window').par.winopen.pulse()
    return
'''

# ---------------------------------------------------------------- wires between the parts
wire(mp, 'pose', B, 'pose')
wire(mp, 'video', P, 'camera')
wire(S, 'audio_out', M, 'audio')
wire(S, 'out', M, 'sound')
wire(B, 'out', M, 'body')
wire(P, 'out', M, 'player')
wire(M, 'picture_out', K, 'picture')
wire(M, 'answers_out', K, 'answers')
wire(S, 'monitor_out', K, 'test_file')
wire(S, 'audio_out', K, 'instrument')

extras = {extra for name in PARTS for o in R.op(name).children for extra in o.docked}
for extra in extras:
    extra.destroy()

win.par.winopen.pulse()


def broken_expressions():
    bad = {}
    for name in PARTS:
        for o in R.op(name).findChildren():
            for par in o.pars():
                if par.mode == ParMode.EXPRESSION:
                    try:
                        par.eval()
                    except Exception as e:
                        bad[f'{o.path}.{par.name}'] = str(e)[:120]
    return bad


result = {'interface': interface, 'mic': mic,
          'errors': {o.path: o.errors() for n in PARTS for o in R.op(n).findChildren() if o.errors()},
          'expressions': broken_expressions()}
