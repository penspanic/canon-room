# The room: one continuous shell around the player whose sides have different shapes, so a
# sound thrown at each side reflects differently. Plain numpy (no TouchDesigner).
#
#   left   pleated: the wall is folded into narrow vertical facets. A sound bounces from facet
#          to facet and comes back several times (echoes).
#   right  concave: the wall bulges outward into a smooth dish. A concave mirror turns what it
#          reflects around (the image passes through its focus), so the phrase comes back
#          reversed.
#   front  horn: the far wall bends up into a vault that narrows to an opening at the top. A
#          sound goes up the narrowing horn and comes back higher, ringing long.
#
# The shell is a sphere around CENTRE, pushed in and out by these three shapes. It is open
# toward the camera. Directions: azimuth 0 = the far wall (-z), -90 = screen left (-x),
# +90 = screen right (+x); elevation 0 = level, 90 = straight up.
import math
import numpy as np

CENTRE = np.array([0.0, 1.3, -0.6])
BASE = 4.4
AZ = (-128.0, 128.0)
EL = (-18.0, 84.0)
ZONE_DIR = {'left': (-70.0, 8.0), 'right': (70.0, 8.0), 'front': (0.0, 40.0)}
ZONE_WIDTH = {'left': 36.0, 'right': 36.0, 'front': 38.0}
PLEAT_DEG = 11.0         # width of one fold of the pleated wall
PLEAT_DEPTH = 1.35
DISH_DEPTH = 2.6
HORN_RISE = 4.4          # how far the horn's top is pulled up
HORN_NARROW = 0.85       # how much the horn's top is narrowed (0..1)


def direction(az, el):
    a, e = np.radians(az), np.radians(el)
    return np.stack([np.sin(a) * np.cos(e), np.sin(e), -np.cos(a) * np.cos(e)], axis=-1)


def angle_between(az, el, zone):
    d = direction(az, el)
    z = direction(*ZONE_DIR[zone])
    return np.degrees(np.arccos(np.clip((d * z).sum(-1), -1, 1)))


def weight(az, el, zone):
    return np.exp(-(angle_between(az, el, zone) / ZONE_WIDTH[zone]) ** 2)


def surface(az, el):
    """Points on the shell for arrays of azimuth and elevation (degrees)."""
    az = np.asarray(az, dtype=np.float64)
    el = np.asarray(el, dtype=np.float64)
    wl, wr, wf = (weight(az, el, z) for z in ('left', 'right', 'front'))
    tri = 2.0 * np.abs(((az / PLEAT_DEG) % 2.0) - 1.0) - 1.0          # -1..1 sawtooth of folds
    r = BASE + PLEAT_DEPTH * wl * tri + DISH_DEPTH * wr * (1 - (angle_between(az, el, 'right') / 45.0) ** 2).clip(0)
    p = CENTRE + direction(az, el) * r[..., None] * np.array([1.12, 1.0, 1.0])
    # Horn: toward the front and up, pull the wall in and lift it.
    up = np.clip(el / 84.0, 0, 1)
    h = wf * up
    p[..., 0] = p[..., 0] * (1 - HORN_NARROW * h)
    p[..., 1] = p[..., 1] + HORN_RISE * h * up
    p[..., 1] = np.maximum(p[..., 1], 0.0)       # nothing below the floor
    return p


def grid(n_az=200, n_el=68):
    az = np.linspace(*AZ, n_az)
    el = np.linspace(*EL, n_el)
    A, E = np.meshgrid(az, el)               # rows = elevation, columns = azimuth
    return A, E, surface(A, E)


def triangles(P):
    """Two triangles per grid cell of P (rows x cols x 3) -> (n, 3, 3)."""
    a, b = P[:-1, :-1], P[:-1, 1:]
    c, d = P[1:, :-1], P[1:, 1:]
    t1 = np.stack([a, b, d], axis=-2).reshape(-1, 3, 3)
    t2 = np.stack([a, d, c], axis=-2).reshape(-1, 3, 3)
    return np.concatenate([t1, t2])


_cache = {}


def mesh():
    if 'tris' not in _cache:
        A, E, P = grid()
        _cache['grid'] = (A, E, P)
        _cache['tris'] = triangles(P)
    return _cache['tris']


def hit(origin, direction_):
    """Where a ray from origin meets the shell: (point, inward normal) or None."""
    tris = mesh()
    o = np.asarray(origin, dtype=np.float64)
    d = np.asarray(direction_, dtype=np.float64)
    d = d / np.linalg.norm(d)
    v0, v1, v2 = tris[:, 0], tris[:, 1], tris[:, 2]
    e1, e2 = v1 - v0, v2 - v0
    h = np.cross(d, e2)
    a = (e1 * h).sum(-1)
    ok = np.abs(a) > 1e-9
    f = np.where(ok, 1.0 / np.where(ok, a, 1), 0)
    s = o - v0
    u = f * (s * h).sum(-1)
    q = np.cross(s, e1)
    v = f * (q * d).sum(-1)
    t = f * (e2 * q).sum(-1)
    good = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-4)
    if not good.any():
        return None
    i = np.argmin(np.where(good, t, np.inf))
    n = np.cross(e1[i], e2[i])
    n = n / np.linalg.norm(n)
    if np.dot(n, d) > 0:
        n = -n                               # face the inside
    return o + d * t[i], n


def zone_of(az, el):
    w = {z: float(weight(np.array(az), np.array(el), z)) for z in ZONE_DIR}
    return max(w, key=w.get)


def write_obj(surface_path, lines_path, every_az=4, every_el=4):
    """The shell as a triangle mesh, and as lines (rings of equal elevation and meridians)."""
    A, E, P = grid()
    rows, cols = P.shape[:2]
    with open(surface_path, 'w') as f:
        for p in P.reshape(-1, 3):
            f.write('v %.4f %.4f %.4f\n' % tuple(p))
        idx = np.arange(rows * cols).reshape(rows, cols) + 1
        for r in range(rows - 1):
            for c in range(cols - 1):
                f.write('f %d %d %d %d\n' % (idx[r, c], idx[r + 1, c], idx[r + 1, c + 1], idx[r, c + 1]))
    with open(lines_path, 'w') as f:
        for p in P.reshape(-1, 3):
            f.write('v %.4f %.4f %.4f\n' % tuple(p))
        idx = np.arange(rows * cols).reshape(rows, cols) + 1
        for r in range(0, rows, every_el):
            f.write('l ' + ' '.join(str(i) for i in idx[r]) + '\n')
        for c in range(0, cols, every_az):
            f.write('l ' + ' '.join(str(i) for i in idx[:, c]) + '\n')


if __name__ == '__main__':
    import sys
    import time
    t0 = time.perf_counter()
    mesh()
    print('mesh %d triangles in %.0f ms' % (len(mesh()), (time.perf_counter() - t0) * 1000))
    for name, d in (('left', (-1, 0.15, -0.2)), ('right', (1, 0.15, -0.2)), ('front', (0, 0.9, -1))):
        t0 = time.perf_counter()
        p, n = hit(CENTRE + np.array([0, -0.3, 2.0]), d)
        print('%-5s hit %s normal %s (%.1f ms)' % (name, np.round(p, 2), np.round(n, 2), (time.perf_counter() - t0) * 1000))
    if len(sys.argv) > 2:
        write_obj(sys.argv[1], sys.argv[2])
