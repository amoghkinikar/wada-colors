"""Palettes that many readers know, for palette(..., style="tab10"). The first is where palette() starts for fills.

Three of them pass check() as they were published. In Observable 10 and tab10, some pairs look alike to color-blind readers. As few of
their colors as possible were changed for this, by optimize(fewest=True), and the new cyan of tab10 was then moved back toward the old one.
All of them also pass as lines and points, but for the yellow of Okabe-Ito, which is too pale for those.
"""
import numpy as np

from . import limits
from .chosen import _by_hue
from .color import from_hex, hex_to_lab
from .roles import clearance

POPULAR = {     # in the order of the source, but for Okabe-Ito, which starts with black there, and for the teal of Observable 10, which comes
                # one place earlier here: three groups are then much further apart for color-blind readers
    "observable": ("#4269d0", "#efb118", "#5ab097", "#ff725c", "#3ca951", "#ff8ab7", "#af70ff", "#97bbf5", "#9c6b4e", "#777c88"),
    "tab10": ("#1f77b4", "#e66400", "#2ca02c", "#bc000b", "#aa74e9", "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#20c1e5"),
    "okabe-ito": ("#0072b2", "#e69f00", "#009e73", "#d55e00", "#56b4e9", "#cc79a7", "#f0e442", "#000000"),
    "tol": ("#4477aa", "#ee6677", "#228833", "#ccbb44", "#66ccee", "#aa3377", "#bbbbbb"),
    "petroff": ("#3f90da", "#ffa90e", "#bd1f01", "#94a4a2", "#832db6", "#a96b59", "#e76300", "#b9ac70", "#717581", "#92dadd")}
USUAL = "observable"
CHANGED = {     # {new color: the published one}
    "observable": {"#5ab097": "#6cc5b0", "#af70ff": "#a463f2", "#777c88": "#9498a0"},
    "tab10": {"#e66400": "#ff7f0e", "#bc000b": "#d62728", "#aa74e9": "#9467bd", "#20c1e5": "#17becf"}}
SOURCES = {
    "observable": "https://observablehq.com/blog/crafting-data-colors",
    "tab10": "https://matplotlib.org/stable/users/prev_whats_new/dflt_style_changes.html",
    "okabe-ito": "https://jfly.uni-koeln.de/color/",
    "tol": "https://sronpersonalpages.nl/~pault/",
    "petroff": "https://arxiv.org/abs/2107.02270"}
OTHER_NAMES = {"observable10": "observable", "okabeito": "okabe-ito", "okabe": "okabe-ito", "tolbright": "tol", "bright": "tol",
               "petroff10": "petroff"}


def read(style):
    """The name of a style as it is written here, "wada", or None."""
    if style is None:
        return None
    plain = "".join(c for c in str(style).casefold() if c.isalnum())
    name = OTHER_NAMES.get(plain, plain)
    if name not in (*POPULAR, "wada"):
        raise ValueError(f"style is one of {', '.join(map(repr, POPULAR))} or 'wada', not {style!r}. For other known palettes, "
                         "wada.optimize(\"Set2\", use=\"areas\") gives a version that passes the checks")
    return name


def fitting(style, uses, page, *, beside=(), above=None, contrast_=None, avoid=None, colorblind=True, greys=True):
    """The colors of a palette that can be used here, in its order.

    uses        what they are for: each color passes for all of these
    beside      colors in use that must look different, hex codes
    above       whether a color may be used, such as whether it stands out more than a quiet grey
    greys       False leaves its greys out, as beside a quiet grey"""
    from .sets import _rules
    hexes = POPULAR[style]
    rgb, ok = np.array([from_hex(h) for h in hexes]), np.ones(len(hexes), bool)
    for use in uses:
        rules = _rules(page, use, False, colorblind, avoid, contrast_, None, len(hexes), by=limits)
        for margin in rules.singles(rgb, report=False).values():
            ok &= margin >= 1
    if beside:
        ok &= clearance(list(hexes), np.array([from_hex(h) for h in beside]), colorblind, by=limits) >= 1
    lab = hex_to_lab(list(hexes))
    ok &= greys | (np.hypot(lab[:, 1], lab[:, 2]) >= GREY)
    return [h for h, fits in zip(hexes, ok) if fits and (above is None or above(h))]


GREY = .035          # weaker colors are greys: all that are called so in the five palettes
HUE = 20             # degrees. Hues that are closer have one name, as a rule


def give(colors, count, hues=None, beside=()):
    """(`count` of the colors, the others), with those that must have a certain hue in their places, or None if they do not suffice.
    A second blue beside a blue in use comes only if nothing else is left."""
    new = [c for c in colors if not any(_same_hue(c, b) for b in beside)]
    for some in (new, colors):
        if len(some) >= count and (mine := _by_hue(some, count, hues or {})):
            return mine, [c for c in some if c not in mine]
    return None


def _same_hue(a, b):
    (_, *a), (_, *b) = hex_to_lab([a, b])
    turn = abs(np.arctan2(a[1], a[0]) - np.arctan2(b[1], b[0])) % (2 * np.pi)
    return min(np.hypot(*a), np.hypot(*b)) >= GREY and min(turn, 2 * np.pi - turn) < np.radians(HUE)
