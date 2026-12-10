# The colour of the note being played. Runs as the Script CHOP /project1/ink/colour and
# outputs r, g, b, which src/marble.frag uses for new ink and src/picture.frag for the ring.
#
# The colour is chosen in OKLCH, a colour space built so that equal steps look like equal
# steps to the eye (plain HSV does not: greens all look alike, yellow looks much brighter
# than blue).
#   hue        walks around the wheel, HUE_STEP degrees per semitone (HUE_C4 = hue of C4)
#   strength   how colourful, as a share of the most colourful version of that hue a screen
#              can show: STRENGTH_C4 at C4, STRENGTH_OCTAVE more for every octave up
#   lightness  LIGHTNESS for every note, moved part of the way (LIGHTNESS_FREE) toward the
#              lightness where that hue can be most colourful. Red and blue are most
#              colourful when darker, yellow and green when lighter; forcing one lightness
#              on all of them makes red pink and yellow mustard.
import math
from functools import lru_cache

HUE_C4 = 2.0             # OKLCH hue of C4 (degrees)
HUE_STEP = 11.5          # hue change per semitone (degrees)
STRENGTH_C4 = 0.8        # 1 = the most colourful the screen can show
STRENGTH_OCTAVE = 0.1    # added for every octave up
LIGHTNESS = 0.75
LIGHTNESS_FREE = 0.5     # 0 = every note equally light, 1 = each hue at its own best lightness

# OKLab -> linear sRGB (Bjorn Ottosson, https://bottosson.github.io/posts/oklab/)
def oklab_to_linear(L, a, b):
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def to_screen(c):
    """Linear light -> the sRGB values a TOP shows."""
    c = min(max(c, 0.0), 1.0)
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def fits(rgb):
    return all(-1e-4 <= x <= 1.0001 for x in rgb)


def linear(lightness, chroma, hue_degrees):
    h = math.radians(hue_degrees)
    return oklab_to_linear(lightness, chroma * math.cos(h), chroma * math.sin(h))


@lru_cache(maxsize=4096)
def max_chroma(lightness, hue_degrees):
    """The most colourful this hue can be at this lightness on screen."""
    lo, hi = 0.0, 0.4
    for _ in range(20):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if fits(linear(lightness, mid, hue_degrees)) else (lo, mid)
    return lo


@lru_cache(maxsize=4096)
def best_lightness(hue_degrees):
    """The lightness at which this hue can be most colourful."""
    return max((max_chroma(L / 100.0, hue_degrees), L / 100.0) for L in range(30, 99))[1]


def note_colour(note):
    semitones = note - 60.0                               # from C4
    hue = round((HUE_C4 + semitones * HUE_STEP) % 360.0)
    lightness = round(LIGHTNESS + (best_lightness(hue) - LIGHTNESS) * LIGHTNESS_FREE, 3)
    strength = min(max(STRENGTH_C4 + semitones / 12.0 * STRENGTH_OCTAVE, 0.0), 1.0)
    chroma = max_chroma(lightness, hue) * strength
    return tuple(to_screen(x) for x in linear(lightness, chroma, hue))


def onSetupParameters(scriptOp):
    page = scriptOp.appendCustomPage('Colour')
    page.appendFloat('Tick', label='Tick (cook every frame)')
    return


def onPulse(par):
    return


def onCook(scriptOp):
    note = op('sound')['note']        # 'sound' = this part's In CHOP
    rgb = note_colour(note.eval() if note is not None else 60.0)
    scriptOp.clear()
    scriptOp.numSamples = 1
    for name, value in zip('rgb', rgb):
        scriptOp.appendChan(name)[0] = value
    return
