"""Maps of one lightness, called isoluminant: only the hue follows the values, and color strength a little.

They suit a value that is laid over something else that needs the lightness, such as the shading of a surface, and broad
shapes. Fine detail is seen by lightness, so they show it only faintly, and in grey print they show nothing.

They are not for color-blind readers, and are not tested for them. Without lightness, a reader with red-green blindness sees
only how blue or yellow a color is. On a screen the best map of this kind gives them 1.15 times the least that check() asks
for, and viridis gives them 2.4 times. Asking for that little would leave everyone else with two pale hues.
"""
from itertools import product

import numpy as np

from .color import chroma, distance, hex_to_lab, lab_to_rgb, look, rgb_to_lab, strongest
from .limits import VISIONS

SEEN = VISIONS[:1]                  # whom the map is made and judged for
HUE_ALONE = ("this map shows values by hue alone, at one lightness, so color-blind readers may not be able to read it. "
             "If your figure should work for everyone, choose a sequential map, such as \"azurite\" or \"fjord\"")
RING_ALONE = HUE_ALONE.replace("a sequential map, such as \"azurite\" or \"fjord\"", "a cyclic map with dark and pale colors, such as \"anemone\"")
QUIET = ". colorblind=False hides this warning"

FINE = 361                          # places along the path before it is spaced
FULL = .97                          # share of the strongest color that a screen can show at this lightness and hue
LOUD = 30                           # colorfulness, as in LOUDEST of colormaps.py
TRIED = (65, 60, 70, 55, 75, 80, 50)            # lightness, L*, in the order of our preference
SOFT = (0, .25, .5)                 # how much color strength the middle gives up, if the steps are not even without it
VIOLETS, GOLDS = (270, 295), (50, 80)           # hues in OKLab, in degrees, from which colormap() chooses: through pink,
BLUES, GREENS, YELLOWS = (240, 270), (140, 200), (80, 106)              # or through green
ALIKE = .05                         # two chosen maps differ by at least this much on average, in look() units


def _built(ab, L, soft, spaced=True, loud=None):
    """(N, 3) sRGB of one lightness along a path through color, (FINE, 2). `spaced` False leaves every color in its place."""
    from .colormaps import N, _colorful, _smooth
    h, C = np.unwrap(np.arctan2(ab[:, 1], ab[:, 0])), np.hypot(*ab.T)
    lab = lambda C: np.c_[np.full(FINE, L), C * np.cos(h), C * np.sin(h)]
    C = np.minimum(C, FULL * strongest(np.full(FINE, L), h))
    if loud:
        for _ in range(3):
            C = C * np.minimum(1, loud / np.maximum(_colorful(lab(C)), 1e-6))
    C = _smooth(np.c_[C, C], 14)[:, 0] * (1 - soft * np.sin(np.linspace(0, np.pi, FINE)) ** 2)
    path, at = lab(C), np.linspace(0, FINE - 1, N)
    if spaced:
        seen = rgb_to_lab(lab_to_rgb(path))
        s = distance(seen[1:], seen[:-1])
        s = s / max(s.sum(), 1e-9)
        s = np.convolve(np.pad(s, 15, "edge"), np.ones(31) / 31, "valid") + 1e-9
        at = np.interp(np.linspace(0, 1, N), np.r_[0, np.cumsum(s)] / s.sum(), np.arange(FINE))
    return lab_to_rgb(np.stack([np.interp(at, np.arange(FINE), path[:, i]) for i in range(3)], 1)).round()


def _least(rgb):
    """The least margin of the rules for such a map."""
    from .colormaps import _judged
    return min(w[-1] for w in _judged(rgb, "isoluminant", SEEN).values())


def make(colors, lightness=None):
    """(sRGB map, the rules it breaks): through the hues of these colors, in the order given, by the shorter way around
    the color circle. The first that passes, or else the closest."""
    from .colormaps import _broken
    lab = hex_to_lab(colors)
    if len(colors) < 2 or chroma(lab).min() < .03:
        raise ValueError("an isoluminant map changes only in hue, so it needs at least two colors with a hue, in their "
                         'order from low to high, such as colormap("isoluminant", ["Violet", "Golden Yellow"])')
    h = np.interp(np.linspace(0, len(lab) - 1, FINE), np.arange(len(lab)), np.unwrap(np.arctan2(lab[:, 2], lab[:, 1])))
    best = None
    for L, soft in product(TRIED if lightness is None else (lightness,), SOFT):
        rgb = _built(np.c_[np.cos(h), np.sin(h)], L / 100, soft, loud=LOUD)
        least = _least(rgb)
        if best is None or least > best[0]:
            best = least, rgb
        if least >= 1:
            break
    return best[1], _broken(best[1], "isoluminant", SEEN)


def choose(count, lightness=None, seed=0):
    """Up to `count` such maps from two or three of Wada's colors, no two alike: [(groups, sRGB map, [])]."""
    from . import library
    hexes = [str(h) for h in library.colors.values()]
    lab = hex_to_lab(hexes)
    hue = np.degrees(np.arctan2(lab[:, 2], lab[:, 1])) % 360
    of = lambda *ranges: list(product(*([h for h, x, c in zip(hexes, hue, chroma(lab)) if low <= x <= high and c > .06] for low, high in ranges)))
    ways, rng, out = [of(VIOLETS, GOLDS), of(BLUES, GREENS, YELLOWS)], np.random.default_rng(seed), []
    ways = [[w[k] for k in rng.permutation(len(w))] for w in ways]
    for k in range(12 * count + 12):
        way = ways[(k + seed) % 2]                          # by turns, so that both kinds are among them
        if k // 2 >= len(way):
            continue
        colors = way[k // 2]
        rgb, broken = make(colors, TRIED[k // 2 % 4] if lightness is None else lightness)       # few differ in hue alone
        seen = look(rgb_to_lab(rgb))
        if not broken and all(np.linalg.norm(seen - look(rgb_to_lab(r)), axis=1).mean() >= ALIKE for _, r, _ in out):
            out.append(((colors,), rgb, []))
            if len(out) == count:
                break
    return out


def repair(lab):
    """(sRGB map, the rules it breaks, what was done): the map of one lightness that is closest to this one."""
    from .colormaps import _broken, _resample
    ab, own, best = _resample(lab, FINE)[:, 1:], float(lab[:, 0].mean()), None
    for off, soft, spaced in product((0, -.05, .05, -.1, .1), SOFT, (False, True)):
        if .3 <= own + off <= .9 or not off:
            rgb = _built(ab, own + off, soft, spaced)
            key = min(_least(rgb), 1), -float(distance(rgb_to_lab(rgb), lab).mean())
            if best is None or key > best[0]:
                best = key, rgb, (own + off, soft, spaced)
    L, soft, spaced = best[2]
    said = [f"lightness {L:.2f} throughout"] + ["spaced more evenly"] * spaced + ["colors softer in the middle"] * bool(soft)
    return best[1], _broken(best[1], "isoluminant", SEEN), said
