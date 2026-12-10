# Keeps the background photo usable for src/cutout.frag. Runs as the Execute DAT
# /project1/player/background_exec.
#
# B saves a photo of the empty room to Background/plate.png (5 seconds after the key, so the
# player can step out and move the chair away). Shift+B deletes it.
# The webcam keeps changing its exposure, so once a second this compares the live camera with
# the photo and writes the brightness ratio (per colour) to the table 'background'.
# Without a photo the cutout shows the whole camera picture.
import os
import numpy as np

PHOTO = 'Background/plate.png'


def photo_path():
    return project.folder + '/' + PHOTO


def small(name):
    """A 160x90 copy of a TOP as a numpy array (rgb)."""
    a = parent().op(name).numpyArray(delayed=False)
    return None if a is None else a[:, :, :3].astype(np.float64)


def write(has_photo, gain):
    t = parent().op('background')
    t['has_photo', 1] = 1 if has_photo else 0
    for i, c in enumerate('rgb'):
        t['gain_' + c, 1] = '%.4f' % gain[i]


def use_photo_if_any():
    """Point the Movie File In at the photo, or at nothing when there is none (no error then)."""
    parent().op('background_photo').par.file = PHOTO if os.path.exists(photo_path()) else ''


def capture():
    os.makedirs(os.path.dirname(photo_path()), exist_ok=True)
    parent().op('camera').save(photo_path())
    use_photo_if_any()
    parent().op('background_photo').par.reloadpulse.pulse()
    run("op('%s').module.measure()" % me.path, delayFrames=10)


def forget():
    if os.path.exists(photo_path()):
        os.remove(photo_path())
    use_photo_if_any()
    measure()


def measure():
    if not os.path.exists(photo_path()):
        write(False, (1, 1, 1))
        return
    cam, photo = small('camera_small'), small('photo_small')
    if cam is None or photo is None or cam.shape != photo.shape:
        return
    # Median ratio over pixels bright enough to measure. The player covers only part of the
    # picture, so the median is decided by the background.
    ok = (cam.max(2) > 0.15) & (photo.max(2) > 0.15)
    if ok.sum() < 300:
        return
    gain = [float(np.clip(np.median(cam[..., c][ok] / photo[..., c][ok]), 0.4, 2.5)) for c in range(3)]
    write(True, gain)


def onFrameStart(frame):
    if frame % 60 == 0:
        measure()
