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
# Rebuilding remakes the recorder, which cuts a take short: not while R is recording.
_rec = op('/project1/controls/recorder')
if _rec is not None and _rec.par.record.eval():
    raise RuntimeError('recording in progress (R): stop it before rebuilding')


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
chords = R.par.Chords.eval() if hasattr(R.par, 'Chords') else 'Dm7 G7 Cmaj7 Am7'
harmony = R.par.Harmony.eval() if hasattr(R.par, 'Harmony') else 'avoid'
pad_on = R.par.Pad.eval() if hasattr(R.par, 'Pad') else True
backing_path = R.par.Set.eval() if hasattr(R.par, 'Set') else 'Backings/test-251'
backing_level = R.par.Backinglevel.eval() if hasattr(R.par, 'Backinglevel') else 0.5
voice_volume = R.par.Voicelevel.eval() if hasattr(R.par, 'Voicelevel') else 1.0
instrument_level = R.par.Instrumentlevel.eval() if hasattr(R.par, 'Instrumentlevel') else 1.0
master_level = R.par.Masterlevel.eval() if hasattr(R.par, 'Masterlevel') else 1.0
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
for name, label, v in (('Leftsteps', 'Left wall: scale steps', -2), ('Rightsteps', 'Right wall: scale steps', 2),
                       ('Frontsteps', 'Front wall: scale steps', 4)):
    page.appendInt(name, label=label)
    getattr(R.par, name).val = v
    getattr(R.par, name).normMin, getattr(R.par, name).normMax = -9, 9
# The progression, one chord per bar, looped (src/canon.py parse_progression): change it here.
page.appendStr('Chords', label='Chords, one per bar (e.g. Dm7 G7 Cmaj7 Am7)')
R.par.Chords = chords
page.appendMenu('Harmony', label="Fit the room's notes to the chord")
R.par.Harmony.menuNames = ['avoid', 'chord', 'key']
R.par.Harmony.menuLabels = ['Avoid clashes (move a note a half step above a chord tone)',
                            'Chord tones only', 'Key only (ignore the chords)']
R.par.Harmony = harmony
page.appendToggle('Pad', label='Play the chords (pad, P)')
R.par.Pad = pad_on
# A backing set: a folder in Backings/ with the audio and set.json (src/engine.py BACKING SETS).
page.appendFolder('Set', label='Backing set (folder in Backings/, Enter plays)')
R.par.Set = backing_path
page.appendFloat('Latency', label='Round trip (s): beat heard to note received')
R.par.Latency = latency
R.par.Latency.normMin, R.par.Latency.normMax = 0.0, 0.4
page.appendToggle('Click', label='Beat click')
R.par.Click = click_on
page.appendMenu('Aim', label='Aim')
R.par.Aim.menuNames = ['auto', 'left', 'right', 'front', 'none']
R.par.Aim.menuLabels = ['Instrument direction (camera)', 'Left', 'Right', 'Raised (front)', 'Nowhere (the room is quiet)']
R.par.Aim = 'auto'
page.appendFloat('Levelgain', label='Loudness gain')
R.par.Levelgain = 5
R.par.Levelgain.normMax = 50
page.appendFloat('Playerscale', label='Player size')
R.par.Playerscale = 1.0
R.par.Playerscale.normMax = 2
page.appendToggle('Showinfo', label='Show text (H)')
# The balance (all gains, 1 = as recorded). Speakers: backing + the room's voice (+ click, pad,
# test file), through a limiter. The instrument is heard in the room as it is, so Instrument only
# sets how loud it is in the recording (R) next to the speakers' mix.
mix = R.appendCustomPage('Mix')
for name, label, v in (('Backinglevel', 'Backing', backing_level),
                       ('Voicelevel', "The room's voice (the copies)", voice_volume),
                       ('Instrumentlevel', 'Instrument (recording only)', instrument_level),
                       ('Masterlevel', 'Speakers: all', master_level)):
    mix.appendFloat(name, label=label)
    getattr(R.par, name).val = v
    getattr(R.par, name).normMax = 2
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
raw = node(P, glslTOP, 'mask', 3, 0, [cam, photo],
           pixeldat=source(P, 'cutout_mask_frag', 'src/cutout_mask.frag', 3, 1),
           outputresolution='custom', resolutionw=W, resolutionh=H, format='r8fixed')
TABLE = "op('background')"
# uKey.w 0.45: the player's shadow on the screen (up to 45% darker than the photo) is room.
uniforms(raw, [('uKey', (0.07, 0.08, f"float({TABLE}['has_photo', 1])", 0.45)),
               ('uGain', tuple(f"float({TABLE}['gain_{c}', 1])" for c in 'rgb') + (0,))])
soft = node(P, blurTOP, 'mask_blur', 4, 0, [raw], size=7, extend='hold')
cut = node(P, glslTOP, 'cutout', 5, 0, [cam, soft],
           pixeldat=source(P, 'cutout_frag', 'src/cutout.frag', 5, 1),
           outputresolution='custom', resolutionw=W, resolutionh=H)
node(P, outTOP, 'out', 6, 0, [cut])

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
expr(click_on, gain=f"1 if {ROOT}.par.Click and not op('engine_py').module.state.get('set') else 0")
click_l = node(M, renameCHOP, 'click_l', 3, -2, [click_on], renamefrom='*', renameto='l')
click_r = node(M, renameCHOP, 'click_r', 3, -3, [click_on], renamefrom='*', renameto='r')
click_st = node(M, mergeCHOP, 'click_stereo', 4, -2, [click_l, click_r])
# The chords (Pad on): the progression written by src/engine.py click_track, started with the click.
pad = node(M, audiofileinCHOP, 'pad', 2, -4, playmode='sequential', repeat='on', mono=True, file='')
pad_on = node(M, mathCHOP, 'pad_on', 3, -4, [pad])
expr(pad_on, gain=f"1 if {ROOT}.par.Pad and not op('engine_py').module.state.get('set') else 0")
pad_l = node(M, renameCHOP, 'pad_l', 3, -4.5, [pad_on], renamefrom='*', renameto='l')
pad_r = node(M, renameCHOP, 'pad_r', 3, -5, [pad_on], renamefrom='*', renameto='r')
pad_st = node(M, mergeCHOP, 'pad_stereo', 4, -4, [pad_l, pad_r])
# The backing set's audio (src/engine.py start_backing), in stereo as recorded (tools/make_set.py
# writes two channels), at the room's rate.
backing = node(M, audiofileinCHOP, 'backing', 2, -6, playmode='sequential', repeat='off', mono=False, file='',
               play=False)
backing_intro = node(M, audiofileinCHOP, 'backing_intro', 2, -7, playmode='sequential', repeat='off', mono=False,
                     file='', play=False)
backing_both = node(M, mathCHOP, 'backing_both', 2.5, -6, [backing, backing_intro], chopop='add')
backing_rate = node(M, resampleCHOP, 'backing_rate', 3, -6, [backing_both], method='rate', rate=44100)
backing_on = node(M, mathCHOP, 'backing_on', 4, -6, [backing_rate])
expr(backing_on, gain=f'{ROOT}.par.Backinglevel')
backing_st = node(M, renameCHOP, 'backing_stereo', 5, -6, [backing_on], renamefrom='chan1 chan2', renameto='l r')
heard = node(M, mathCHOP, 'room_sound', 4, -1, [voice_level, click_st, pad_st, backing_st], chopop='add')
node(M, outCHOP, 'answers_out', 5, -1, [heard])

# The floor is lit by the sound and counts the beat (src/floor.frag).
mirrors_py = source(M, 'mirrors_py', 'src/mirrors.py', 4, 4)
lights = node(M, scriptCHOP, 'lights', 3, 2, callbacks=source(M, 'lights_py', 'src/lights.py', 3, 3))
every_frame(lights)
light_pos = node(M, selectCHOP, 'light_positions', 4, 2, [lights], channames='x y z w')
light_col = node(M, selectCHOP, 'light_colours', 4, 1, [lights], channames='r g b a')
vert = source(M, 'room_vert', 'src/room.vert', 6, 4)
floor_frag = source(M, 'floor_frag', 'src/floor.frag', 8, 4)


def room_mat(name, col, base, lines, alpha, reach, pdat, **pars):
    m = node(M, glslMAT, name, col, 3, vdat=vert.path, pdat=pdat.path, blending=True,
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
    for axis, chan in zip('xyzw', ('tempo_phase', 'tempo_accent', 'tempo_on', 'tempo_beat')):
        expr(m, **{f'vec4value{axis}': f"op('zones')['{chan}']"})
    m.par.array = 2
    for i, (uname, chop) in enumerate((('uLightPos', light_pos), ('uLightCol', light_col))):
        getattr(m.par, f'array{i}name').val = uname
        getattr(m.par, f'array{i}type').val = 'vec4'
        getattr(m.par, f'array{i}chop').val = chop.path
    return m


# The floor counts the beat (src/floor.frag): drawn solid, its grid lines are drawn by the shader.
floor_mat = room_mat('floor_mat', 8, 0.08, True, 0.8, 1.9, pdat=floor_frag)
floor_mat.par.vec = 9
for i, (name, xyzw) in enumerate((('uMirrorP', (0, 0, 0, 0)), ('uMirrorN', (0, 0, 1, 0)), ('uMirrorU', (0, 1, 0, 0)),
                                   ('uMirrorR', (1, 0, 0, 0)))):
    getattr(floor_mat.par, f'vec{5 + i}name').val = name
    for axis, v in zip('xyzw', xyzw):
        getattr(floor_mat.par, f'vec{5 + i}value{axis}').val = v
# The player writes depth where the cutout is solid, and is drawn first (draw priority), so the
# lines that pass behind the player are hidden and the ones in front glow over the player.
player_mat = node(M, constantMAT, 'player_picture', 10, 3, colormap=player_in.path, blending=True,
                  srcblend='one', destblend='omsa', depthwriting=True, alphatest=True, alphathreshold=0.5)

# The room: three mirrors (src/mirrors.py), each a panel drawn by src/mirror.frag, with its
# interval written under it. What they reflect is drawn by the lines' reflections (below).
import importlib.util
_spec = importlib.util.spec_from_file_location('mirrors_build', project.folder + '/src/mirrors.py')
MIR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MIR)
mirror_vert = source(M, 'mirror_vert', 'src/mirror.vert', 6, 4)
mirror_frag = source(M, 'mirror_frag', 'src/mirror.frag', 7, 4)
KEY_INDEX = "op('canon_py').module.KEYS.index(%s.par.Key.eval())" % ROOT
STEP_PAR = {'left': 'Leftsteps', 'right': 'Rightsteps', 'front': 'Frontsteps'}
STEP_WORDS = ("{-7: 'OCTAVE BELOW', -6: '7TH BELOW', -5: '6TH BELOW', -4: '5TH BELOW', -3: '4TH BELOW', "
              "-2: '3RD BELOW', -1: '2ND BELOW', 0: 'UNISON', 1: '2ND ABOVE', 2: '3RD ABOVE', 3: '4TH ABOVE', "
              "4: '5TH ABOVE', 5: '6TH ABOVE', 6: '7TH ABOVE', 7: 'OCTAVE ABOVE'}")
for k, zone in enumerate(('left', 'right', 'front')):
    m = MIR.MIRRORS[zone]
    hw, hh = m['size'][0] / 2, m['size'][1] / 2
    mat = node(M, glslMAT, 'mirror_%s_mat' % zone, 6 + k, 6, vdat=mirror_vert.path, pdat=mirror_frag.path,
               blending=True, srcblend='one', destblend='one', depthwriting=False, cullface='neither')
    steps = "%s.par.%s" % (ROOT, STEP_PAR[zone])
    uniforms(mat, [('uSize', (hw, hh, 'absTime.seconds', KEY_INDEX)),
                   ('uState', ("op('zones')['aim_%s']" % zone, "op('zones')['flash_%s']" % zone,
                               "1 if %s.par.Scale.eval() == 'minor' else 0" % ROOT, steps)),
                   ('uRung', tuple("op('zones')['rung_%s_%s']" % (n, zone) for n in ('from', 'to', 'strength'))
                    + ("op('zones')['chord_mask']",)),
                   ('uTint', MIR.TINT[zone] + (1,)),
                   ('uCam', ("op('camera').par.tx", "op('camera').par.ty", "op('camera').par.tz", 0))])
    g = geo(M, 'mirror_' + zone, 6 + k, 5, rectangleSOP, mat, orient='xy', sizex=m['size'][0], sizey=m['size'][1],
            texture='face')
    g.par.tx, g.par.ty, g.par.tz = (float(v) for v in m['centre'])
    g.par.rx, g.par.ry = float(m['rx']), float(m['ry'])
    # The interval, under the mirror (over it for the high one).
    label = node(M, textTOP, 'label_%s' % zone, 6 + k, 8, outputresolution='custom', resolutionw=512, resolutionh=128,
                 fontsizex=54, alignx='center', aligny='center', bgalpha=0, fontcolorr=1, fontcolorg=1, fontcolorb=1,
                 trackingx=6, bold=True)
    label.par.font = 'Avenir Next'
    expr(label, text="%s.get(int(%s), '%%+d STEPS' %% int(%s))" % (STEP_WORDS, steps, steps))
    label_mat = node(M, constantMAT, 'label_%s_mat' % zone, 6 + k, 7, colormap=label.path, blending=True,
                     srcblend='sa', destblend='one', depthwriting=False,
                     colorr=MIR.TINT[zone][0], colorg=MIR.TINT[zone][1], colorb=MIR.TINT[zone][2])
    side = -1 if zone != 'front' else 1
    at = m['centre'] + m['up'] * side * (hh + 0.32)
    lg = geo(M, 'label_' + zone, 6 + k, 9, rectangleSOP, label_mat, orient='xy', sizex=1.6, sizey=0.4, texture='face')
    lg.par.tx, lg.par.ty, lg.par.tz = (float(v) for v in at)
    lg.par.rx, lg.par.ry = float(m['rx']), float(m['ry'])
geo(M, 'floor', 8, 2, gridSOP, floor_mat, orient='zx', sizex=14, sizey=14, rows=29, cols=29, tz=-1.0)
# The floor seen in each mirror (src/room.vert reflects it, src/floor.frag clips it to the panel).
for k, zone in enumerate(('left', 'right', 'front')):
    m = MIR.MIRRORS[zone]
    fm = room_mat('floor_in_%s_mat' % zone, 9 + k, 0.08, True, 0.8, 1.9, pdat=floor_frag, cullface='neither')
    fm.par.vec = 9
    rows = (('uMirrorP', tuple(float(v) for v in m['centre']) + (1,)), ('uMirrorN', tuple(float(v) for v in m['normal']) + (0,)),
            ('uMirrorU', tuple(float(v) for v in m['up']) + (m['size'][1] / 2,)),
            ('uMirrorR', tuple(float(v) for v in m['right']) + (m['size'][0] / 2,)))
    for i, (name, xyzw) in enumerate(rows):
        getattr(fm.par, f'vec{5 + i}name').val = name
        for axis, v in zip('xyzw', xyzw):
            getattr(fm.par, f'vec{5 + i}value{axis}').val = v
    geo(M, 'floor_in_' + zone, 9 + k, 2, gridSOP, fm, orient='zx', sizex=14, sizey=14, rows=29, cols=29, tz=-1.0)

# The player, cut out of the camera picture, standing in the middle of the room.
g = geo(M, 'player_plane', 11, 2, rectangleSOP, player_mat, orient='xy', sizex=16 / 9 * 2.6, sizey=2.6,
        ty=1.3, texture='face')
g.par.drawpriority = 10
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
uniforms(strand_mat, [('uInfo', (STRAND, ROWS, 'absTime.seconds', 0)),
                      ('uCam', ("op('camera').par.tx", "op('camera').par.ty", "op('camera').par.tz", 'absTime.seconds')),
                      ('uMirrorP', (0, 0, 0, 0)), ('uMirrorN', (0, 0, 1, 0)), ('uMirrorU', (0, 1, 0, 0)),
                      ('uMirrorR', (1, 0, 0, 0))])
# Each mirror shows the lines reflected in it (src/strand.vert reflects, src/strand.frag keeps what
# is seen through the panel).
for k, zone in enumerate(('left', 'right', 'front')):
    m = MIR.MIRRORS[zone]
    mm = node(M, glslMAT, 'strand_mirror_%s' % zone, 13 + k, 3, vdat=strand_vert.path, pdat=strand_frag.path,
              blending=True, srcblend='one', destblend='one', depthwriting=False, cullface='neither')
    uniforms(mm, [('uInfo', (STRAND, ROWS, 'absTime.seconds', 0)),
                  ('uCam', ("op('camera').par.tx", "op('camera').par.ty", "op('camera').par.tz", 'absTime.seconds')),
                  ('uMirrorP', tuple(float(v) for v in m['centre']) + (1,)),
                  ('uMirrorN', tuple(float(v) for v in m['normal']) + (0,)),
                  ('uMirrorU', tuple(float(v) for v in m['up']) + (m['size'][1] / 2,)),
                  ('uMirrorR', tuple(float(v) for v in m['right']) + (m['size'][0] / 2,))])
    mm.par.sampler0name = 'sStrand'
    mm.par.sampler0top = strand_data.path
    mm.par.sampler0filter = 'nearest'
    mg = node(M, geometryCOMP, 'notes_in_' + zone, 13 + k, 1)
    for child in list(mg.children):
        child.destroy()
    mt = mg.create(gridSOP, 'tube')
    mt.par.rows, mt.par.cols = 13, STRAND
    mt.render = mt.display = True
    mg.par.material = mm.path
    instance(mg, strand_ids.path, tx='id', ty='id', tz='id')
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
# The HUD (src/hud.py words, src/hud.frag shapes): the chord now and the progression with the
# bar's beats top left, tempo / key / harmony / backing top right, the aim at the bottom.
hud = source(M, 'hud_py', 'src/hud.py', 13, -2)
HUD = "op('hud_py').module"
HX, HSLOT_Y, HSLOT_W, HSLOT_H, HGAP, HSLOTS = 32, 156, 84, 34, 8, 8   # as src/hud.py


def hud_text(name, col, row, size, text, alignx='left', aligny='top', x=0, y=0, alpha=1.0, bold=False, track=0):
    t = node(M, textTOP, name, col, row, outputresolution='custom', resolutionw=W, resolutionh=H,
             fontsizex=size, alignx=alignx, aligny=aligny, positionx=x, positiony=y, bgalpha=0,
             fontcolorr=1, fontcolorg=1, fontcolorb=1, fontalpha=alpha, bold=bold, trackingx=track)
    t.par.font = 'Avenir Next'
    expr(t, text=text)
    return t


shapes = node(M, glslTOP, 'hud_shapes', 13, -1, pixeldat=source(M, 'hud_frag', 'src/hud.frag', 12, -1).path,
              outputresolution='custom', resolutionw=W, resolutionh=H, format='rgba8fixed')
uniforms(shapes, [('uSlots', (f"{HUD}.num('n')", f"{HUD}.num('cur')", f"{HUD}.num('beat')", f"{HUD}.num('phase')")),
                  ('uGeom', (HX, HSLOT_Y, HSLOT_W, HSLOT_H)),
                  ('uGap', (HGAP, f"{HUD}.num('pill')", 0, 0)),
                  ('uAim', (f"{HUD}.num('tint_r')", f"{HUD}.num('tint_g')", f"{HUD}.num('tint_b')",
                            f"{HUD}.num('aim_on')"))])
layers = [
    hud_text('hud_chord', 12, 0, 60, f"{HUD}.text('chord')", x=HX - 4, y=-26, bold=True),
    hud_text('hud_next', 12, 1, 14, f"{HUD}.text('next')", x=HX, y=-112, alpha=0.6, track=3),
    hud_text('hud_bpm', 13, 0, 30, f"{HUD}.text('bpm')", alignx='right', x=-32, y=-28, bold=True, track=2),
    hud_text('hud_lines', 13, 1, 13, f"{HUD}.text('line1') + '\\n' + {HUD}.text('line2') + '\\n' + {HUD}.text('line3')",
             alignx='right', x=-32, y=-76, alpha=0.7, track=2),
    hud_text('hud_aim', 14, 1, 15, f"{HUD}.text('aim')", alignx='center', aligny='center', y=-(H / 2 - 40),
             bold=True, track=4),
    hud_text('hud_keys', 14, 2, 10, "'ENTER BACKING   M HARMONY   D DELAY   ARROWS AIM   H HIDE'",
             alignx='center', aligny='bottom', y=6, alpha=0.3, track=2),
]
for i in range(HSLOTS):
    layers.append(hud_text('hud_slot%d' % i, 15, i - 4, 15, f"{HUD}.slot({i})", alignx='center', aligny='center',
                           x=HX + i * (HSLOT_W + HGAP) + HSLOT_W / 2 - W / 2, y=H / 2 - (HSLOT_Y + HSLOT_H / 2 - 2),
                           bold=True))
    expr(layers[-1], fontalpha=f"{HUD}.slot_alpha({i})")
with_info = node(M, compositeTOP, 'with_info', 16, 0, layers + [shapes, tone], operand='over')
choose = node(M, switchTOP, 'show_info', 17, 1, [tone, with_info])
expr(choose, index=f'1 if {ROOT}.par.Showinfo else 0')
node(M, outTOP, 'picture_out', 18, 1, [choose])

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
master = node(K, mathCHOP, 'speakers_level', 3.5, -1, [stereo])
expr(master, gain=f'{ROOT}.par.Masterlevel')
# A limiter keeps peaks (a normalised backing + the room's voice) under full scale without the
# hard clip's crackle; the clamp after it only catches what slips through.
limiter = node(K, audiodynamicsCHOP, 'speakers_limiter', 4, -0.5, [master], enablelimiter=True,
               thresholdlimiter=-1)
safe = node(K, limitCHOP, 'speakers_no_clip', 4, -1, [limiter], type='clamp', min=-1, max=1)
# The output buffer has to ride over the frames TouchDesigner sometimes takes 50-80 ms to draw
# (with 0.08 s the room's voice broke up). The room is late on purpose anyway, and Latency
# takes the buffer off its delay (src/canon.py Canon.process).
out = node(K, audiodeviceoutCHOP, 'speakers_out', 5, -1, [safe], bufferlength=0.2)
expr(out, active=f'{ROOT}.par.Speakers')
# The audio interface by name: 'default' binds to whatever the Mac's output was when TD started.
out_interface = [m for m in out.par.device.menuNames if 'Scarlett' in m]
out.par.device = out_interface[0] if out_interface else 'default'
# The recording gets the instrument and the room.
instrument = both_sides(instrument_in, 'instrument', 1, -4)
instrument_level = node(K, mathCHOP, 'instrument_level', 2.5, -4, [instrument])
expr(instrument_level, gain=f'{ROOT}.par.Instrumentlevel')
# The room held back one round trip (Latency) so the instrument lands on the beat it was played
# with (src/rec_delay.py says why).
room_late = node(K, scriptCHOP, 'room_late', 2.5, -2.5, [answers_in],
                 callbacks=source(K, 'room_late_py', 'src/rec_delay.py', 2.5, -2))
every_frame(room_late)
rec = node(K, mathCHOP, 'recording_stereo', 3, -3, [instrument_level, room_late], chopop='add')
rec_limiter = node(K, audiodynamicsCHOP, 'recording_limiter', 3.5, -3.5, [rec], enablelimiter=True,
                   thresholdlimiter=-1)
rec_safe = node(K, limitCHOP, 'recording_no_clip', 4, -3, [rec_limiter], type='clamp', min=-1, max=1)
win = node(K, windowCOMP, 'window', 1, 1, winop='picture', size='custom', winw=W, winh=H,
           justifyh='center', justifyv='center')
# The recording is the picture without the text (src/keys.py R names each take by the time).
clean = node(K, selectTOP, 'picture_clean', 0, 0.5, top='../room/tone')
recorder = node(K, moviefileoutTOP, 'recorder', 1, 0, [clean], type='movie', videocodec='mjpa',
                file='Recordings/take.mov', audiochop='recording_no_clip', audiocodec='pcm16', fps=60)
expr(win, title="'Canon Room' + ('  (REC)' if op('recorder').par.record else '')")
node(K, keyboardinDAT, 'keys', 0, 2, callbacks=source(K, 'keys_callbacks', 'src/keys.py', 1, 2))
start = node(K, executeDAT, 'on_open', 0, 3, start=True, active=True)
start.text = '''# When the project opens: use the empty-room photo if there is one, open the window, and pick
# the USB webcam. MediaPipe fills its camera menu only after its page loads, in whatever order the
# cameras come, so the saved choice does not survive a restart; look for it by name for a while.
WEBCAM = 'ABKO'


def pick_webcam(tries):
    par = op('/project1/MediaPipe').par.Webcam
    names = [n for n, label in zip(par.menuNames, par.menuLabels) if WEBCAM in label]
    if names:
        if par.eval() != names[0]:
            par.val = names[0]
        return
    if tries > 0:
        run("op('%s').module.pick_webcam(%d)" % (me.path, tries - 1), delayFrames=60)


def onStart():
    op('/project1/player/background_exec').module.use_photo_if_any()
    op('/project1/controls/window').par.winopen.pulse()
    pick_webcam(30)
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
