"""Decide what a set of colors can be used for in a plot.

These are aims for colors that wada chooses, see aims.py; the accent marks are here.
"""
import numpy as np

from . import aims
from .aims import DISTINCT, DISTINCT_CVD
from .color import (VISIONS, chroma, contrast, distance, from_hex, hex_to_lab, is_light, look, pairwise,
                    rgb_to_lab, see_as)
from .colormaps import within

BACKGROUNDS = {"white": "#ffffff", "black": "#000000"}

# Accent pass marks
ACCENT_CHROMA = .12  # the accent is at least this strong
ACCENT_RATIO = 2     # and at least this many times stronger than every other color


# ---------------------------------------------------------------- separate colors

def separation(colors):
    """Distance of the closest pair, for each kind of vision and in greyscale."""
    if len(colors) < 2:                                  # one color has nothing to be apart from
        return dict.fromkeys(VISIONS + ("grey",), np.inf)
    rgb = np.array([from_hex(h) for h in colors])
    i = np.triu_indices(len(colors), 1)
    return {v: round(float(pairwise(look(rgb_to_lab(see_as(rgb, v))))[i].min()), 4)
            for v in VISIONS + ("grey",)}


def clearance(colors, others, colorblind=True, mark=None, by=aims):
    """How far each color is from the nearest of some others, sRGB (n, 3). 1 is just far enough for typical
    vision and, unless `colorblind` is False, for each color-vision deficiency, by the numbers of `by`: aims.py
    or limits.py. `mark` is "line" if both are thin lines."""
    rgb = np.array([from_hex(h) for h in colors])
    seen = lambda c, v: look(rgb_to_lab(see_as(c, v)), mark)
    return np.min([distance(seen(rgb, v)[:, None], seen(others, v)[None]).min(1)
                   / (by.DISTINCT if v == "normal" else by.DISTINCT_CVD)
                   for v in (by.VISIONS if colorblind else by.VISIONS[:1])], axis=0)


def line_contrast(page, by=aims):
    """The least contrast of thin lines and small markers with a page, a hex code."""
    return by.LINE_CONTRAST if is_light(page) else by.LINE_CONTRAST_DARK


def lines_on(colors):
    """Backgrounds on which every color is strong enough for lines and small markers."""
    return [name for name, bg in BACKGROUNDS.items()
            if all(contrast(c, bg) >= line_contrast(bg) for c in colors)]


def accent_of(colors):
    """The one strong color in an otherwise quiet set, or None."""
    if len(colors) < 2:
        return None
    lab = hex_to_lab(colors)
    c = chroma(lab)
    k = int(c.argmax())
    quiet = np.delete(c, k)
    if c[k] < ACCENT_CHROMA or c[k] < ACCENT_RATIO * quiet.max():
        return None
    return colors[k]


# ---------------------------------------------------------------- all together

def _map(colors, type):
    found = within(colors, type)
    return found and {"groups": found[0], "ramp": found[1].astype("uint8").tobytes().hex()}


def describe(colors, maps=True):
    """Everything the library records about one combination. maps=False leaves out its colormaps,
    which take most of the time; a Combination makes them when first asked (see Combination.maps)."""
    sep = separation(colors)
    normal = sep["normal"] >= DISTINCT
    cvd = min(sep[v] for v in VISIONS[1:]) >= DISTINCT_CVD
    return {
        "separation": sep,
        "categorical": normal,
        "colorblind": bool(normal and cvd),
        "lines_on": lines_on(colors),
        "accent": accent_of(colors),
        **({t: _map(colors, t) for t in ("sequential", "diverging", "cyclic")} if maps else {}),
    }
