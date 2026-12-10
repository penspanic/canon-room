# Reads the MediaPipe pose and turns the player's posture into two numbers.
# Runs as the Script CHOP /project1/body/body.
#
#   swing   -1..1  which way the instrument points: -1 = to the screen's left, +1 = to the right
#   raise    0..1  how far the bell is raised toward the camera
#   present  0 / 1 whether a player is seen
#
# The instrument runs from the mouth through both hands, so the line from the mouth to the
# centre of the hands is its direction. Raising the bell brings the hands up toward the mouth.
# How low the hands sit in a relaxed posture differs per person, so it is measured for 1.5 s
# when the player appears (and again when C is pressed).
import json
import math

MOUTH = (9, 10)                 # MediaPipe pose landmarks: mouth corners
SHOULDERS = (11, 12)
HANDS = (15, 16, 19, 20)        # wrists and index knuckles of both hands
ASPECT = 16 / 9                 # the camera picture is 16:9; x is scaled so angles are true

SWING_RANGE = math.radians(26)  # swinging this far reaches the side of the picture
SWING_DEAD = math.radians(3)    # wobbles smaller than this are ignored
CALIBRATE_SECONDS = 1.5
LOST_SECONDS = 0.8              # the player counts as gone after this long unseen
SMOOTH_SECONDS = 0.1


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def point(landmarks, i):
    p = landmarks[i]
    return p['x'] * ASPECT, p['y'], p.get('visibility', 1.0)


def centre(points):
    return sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points)


def read_pose(landmarks):
    """Mouth, hands centre and shoulder width, or None when the upper body is not clearly seen.
    hands is None when the hands are out of the picture."""
    mouth = [point(landmarks, i) for i in MOUTH]
    shoulders = [point(landmarks, i) for i in SHOULDERS]
    if min(p[2] for p in mouth + shoulders) < 0.4:
        return None
    width = math.dist(shoulders[0][:2], shoulders[1][:2])
    if width < 0.15:            # too small to be a person in front of the camera
        return None
    hands = [p for p in (point(landmarks, i) for i in HANDS) if p[2] > 0.3]
    return {'mouth': centre(mouth), 'hands': centre(hands) if hands else None, 'width': width}


def to_uv(p):
    """Image point (x in aspect units, y down) to TouchDesigner uv (v up)."""
    return p[0] / ASPECT, 1.0 - p[1]


class Body:
    def __init__(self):
        self.relaxed_drop = None    # how far below the mouth the hands sit when relaxed
        self.samples = []
        self.started = 0.0
        self.last_seen = -100.0
        self.pose = None
        self.out = {'swing': 0.0, 'raise': 0.0, 'present': 0.0}

    def calibrate(self):
        self.relaxed_drop = None
        self.samples = []

    def update(self, landmarks, now, dt):
        pose = read_pose(landmarks) if landmarks else None
        self.pose = pose
        target = dict(self.out)       # when nothing is seen, keep the last values
        if pose:
            if now - self.last_seen > 3.0:
                self.calibrate()      # someone (re)appeared: measure their relaxed posture again
            self.last_seen = now
            target['present'] = 1.0
        elif now - self.last_seen > LOST_SECONDS:
            target['present'] = 0.0
            target['raise'] = 0.0

        if pose and pose['hands']:
            dx = pose['hands'][0] - pose['mouth'][0]
            dy = pose['hands'][1] - pose['mouth'][1]
            drop = dy / pose['width']   # divided by shoulder width, so distance to camera does not matter

            if self.relaxed_drop is None:
                if not self.samples:
                    self.started = now
                self.samples.append(drop)
                if now - self.started >= CALIBRATE_SECONDS:
                    self.relaxed_drop = max(sum(self.samples) / len(self.samples), 0.2)

            # 0 rad = pointing straight down; positive = toward the screen's right.
            angle = math.atan2(dx, dy)
            angle = math.copysign(max(abs(angle) - SWING_DEAD, 0.0), angle)
            target['swing'] = clamp(angle / SWING_RANGE, -1.0, 1.0)
            if self.relaxed_drop:
                target['raise'] = clamp((self.relaxed_drop - drop) / (0.55 * self.relaxed_drop), 0.0, 1.0)

        # Smooth every value so the picture does not jitter with the pose tracking.
        a = 1.0 - math.exp(-dt / SMOOTH_SECONDS) if dt > 0 else 1.0
        for key in self.out:
            self.out[key] += (target[key] - self.out[key]) * a
        return self.out


body = Body()
last_time = [None]


def onSetupParameters(scriptOp):
    page = scriptOp.appendCustomPage('Body')
    page.appendPulse('Calibrate', label='Measure the relaxed posture again')
    # MediaPipe gives a new pose only ~20 times a second. Tick is set to absTime.frame,
    # so this CHOP cooks every frame and the smoothing runs at 60 Hz.
    page.appendFloat('Tick', label='Tick (cook every frame)')
    return


def onPulse(par):
    if par.name == 'Calibrate':
        body.calibrate()
    return


def onCook(scriptOp):
    try:
        # 'pose' is the In DAT of this part, wired from MediaPipe's pose output.
        poses = json.loads(op('pose').text)['poseResults']['landmarks']
        landmarks = poses[0] if poses else None
    except Exception:
        landmarks = None
    now = absTime.seconds
    dt = 0.0 if last_time[0] is None else now - last_time[0]
    last_time[0] = now
    out = body.update(landmarks, now, dt)

    scriptOp.clear()
    scriptOp.numSamples = 1
    for key, value in out.items():
        scriptOp.appendChan(key)[0] = value
    scriptOp.appendChan('calibrating')[0] = 1.0 if body.pose and body.pose['hands'] and body.relaxed_drop is None else 0.0
    # Where the mouth and hands were seen this frame (uv), for the H overlay. -1 = not seen.
    for name in ('mouth', 'hands'):
        seen = body.pose[name] if body.pose else None
        u, v = to_uv(seen) if seen else (-1.0, -1.0)
        scriptOp.appendChan(name + '_u')[0] = u
        scriptOp.appendChan(name + '_v')[0] = v
    return
