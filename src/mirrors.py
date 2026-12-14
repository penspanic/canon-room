# The room: three mirrors around the player. Plain numpy (no TouchDesigner), shared by the
# canon (src/canon.py: where a sound meets a mirror) and the build (tools/build.py: where the
# panels stand, and the uniforms that clip each mirror's reflection to its panel).
#
#   left    a tall mirror on the left, turned toward the player     (default: a third below)
#   right   the same on the right                                   (default: a third above)
#   front   a wide mirror high up behind the player, tilted down;   (default: a fifth above)
#           the instrument is raised to aim at it
#
# Each mirror carries a scale ladder: a rung for every note of the key, as high on the glass as
# the note sounds (CENTRE_PITCH at the middle, RUNG metres per semitone). A note arrives on its
# rung, and the room's copy leaves by climbing (or stepping down) the rungs of the interval, one
# step per scale degree: a third is two steps, a fifth four. Degree and scale both come from
# words for a step and a staircase.
#
# Directions: x to the screen's right, y up, z toward the camera. The player stands at x = 0, z = 0.
import numpy as np

STACK = np.array([0.0, 1.25, 2.2])     # where the player's sound starts (as src/canon.py STACK)
CENTRE_PITCH = 69.0                    # the note at the middle of each mirror (A4)
RUNG = 0.085                           # metres along the glass per semitone


def _unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / np.linalg.norm(v)


def _make(centre, width, height, tilt_down=0.0):
    """A panel at centre, facing the player's sound (STACK) horizontally, tilted down by
    tilt_down degrees. Returns its frame: centre, normal (toward the room), up, right, size."""
    c = np.asarray(centre, dtype=np.float64)
    flat = STACK - c
    flat[1] = 0.0
    yaw = np.degrees(np.arctan2(flat[0], flat[2]))       # rotate +z toward the player
    a, b = np.radians(tilt_down), np.radians(yaw)
    # Rectangle in the xy plane facing +z, turned about x by tilt_down then about y by yaw
    # (TouchDesigner's rotate order xyz), as the build places it.
    def turn(v):
        x, y, z = v
        y, z = y * np.cos(a) - z * np.sin(a), y * np.sin(a) + z * np.cos(a)
        x, z = x * np.cos(b) + z * np.sin(b), -x * np.sin(b) + z * np.cos(b)
        return np.array([x, y, z])
    return {'centre': c, 'normal': _unit(turn((0, 0, 1))), 'up': _unit(turn((0, 1, 0))),
            'right': _unit(turn((1, 0, 0))), 'size': (width, height), 'rx': tilt_down, 'ry': yaw}


MIRRORS = {
    'left': _make((-4.7, 2.05, -1.0), 2.4, 3.6),
    'right': _make((4.7, 2.05, -1.0), 2.4, 3.6),
    'front': _make((0.0, 4.75, -3.2), 3.8, 2.3, tilt_down=30.0),
}
TINT = {'left': (1.0, 0.6, 0.3), 'right': (0.35, 0.85, 1.0), 'front': (0.85, 0.6, 1.0)}


def frame(zone):
    return MIRRORS[zone]


def on_glass(zone, pitch):
    """Where a note arrives on the mirror: its rung, at the middle of the panel's width.
    pitch may be an array; the rung is kept inside the panel."""
    m = MIRRORS[zone]
    half = m['size'][1] / 2 - 0.12
    v = np.clip((np.asarray(pitch, dtype=np.float64) - CENTRE_PITCH) * RUNG, -half, half)
    return m['centre'] + np.multiply.outer(v, m['up'])


def hit(origin, direction):
    """The mirror a ray from origin meets first: (point, normal) or None. (Kept for the old
    interface; the canon uses frame and on_glass.)"""
    o, d = np.asarray(origin, float), _unit(direction)
    best = None
    for m in MIRRORS.values():
        den = np.dot(d, m['normal'])
        if abs(den) < 1e-6:
            continue
        t = np.dot(m['centre'] - o, m['normal']) / den
        if t <= 0:
            continue
        p = o + d * t
        q = p - m['centre']
        if abs(np.dot(q, m['right'])) <= m['size'][0] / 2 and abs(np.dot(q, m['up'])) <= m['size'][1] / 2:
            if best is None or t < best[0]:
                best = (t, p, m['normal'])
    return None if best is None else (best[1], best[2])
