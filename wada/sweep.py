"""Colors for an ordered series of lines: temperature, time, field, scan rate."""
import warnings
from functools import lru_cache

import numpy as np

from . import colormaps, library
from . import aims
from .aims import DISTINCT, DISTINCT_CVD
from .color import contrast, distance, from_hex, hex_to_lab, is_light, lab_to_rgb, look, rgb_to_lab, see_as, to_hex, to_linear
from .compose import cells_of, hexes_of
from .relations import _hue, _hue_gap, families
from .roles import clearance, line_contrast

# Lightness of the end closest to the page, which still has a contrast of 3 with it. That is why a
# heatmap's colormap cannot be used for lines.
NEAR = {"white": .595, "black": .41}
# Lightness of the far end: the mildest that keeps neighbors apart is used. With a center, only
# hue tells the two sides apart, and hue fades in very dark and very pale colors, so they start
# milder and stop earlier.
FAR = {"white": (.30, .22, .15), "black": (.80, .86, .93)}
FAR_CENTER = {"white": (.45, .38, .30, .22), "black": (.56, .65, .74, .80)}
STRONG = .08         # a color chosen for you is at least this strong


def _near(background, page):
    """NEAR for any page: as close to it as the ends above are to white and to black."""
    light = is_light(page)
    if isinstance(background, str) and background in NEAR:
        return NEAR[background], light
    aim = 3.18 if light else 3.37                      # the contrast of NEAR with white and with black
    lo, hi = (0., rgb_to_lab(from_hex(page))[0]) if light else (rgb_to_lab(from_hex(page))[0], 1.)
    for _ in range(30):
        mid = (lo + hi) / 2
        enough = contrast(to_hex(lab_to_rgb([[mid, 0, 0]])[0]), page) >= aim
        lo, hi = (mid, hi) if enough == light else (lo, mid)
    return (lo if light else hi), light


@lru_cache(64)
def _choices(need, hard, seed):
    """Groups to start from, in random order: related colors for one side, opposed for two."""
    strength = lambda g: np.hypot(*hex_to_lab(g)[:, 1:].T).max()
    type, rng = "sequential" if need == 1 else "diverging", np.random.default_rng(seed)
    out = [c.info[type]["groups"] for c in library.combinations.values() if c.info[type]]
    singles = [h for h in library.colors.values() if strength([h]) >= STRONG]
    if need == 1:
        out = [g for g in out if len(families(tuple(g[0]))[0]) == 1] + [[[h]] for h in singles]
    out = [g for g in out if min(map(strength, g)) >= STRONG]
    out = [tuple(map(tuple, out[k])) for k in rng.permutation(len(out))]
    if need == 2 and hard:                              # a heatmap may rule out all of those
        hue = dict(zip(singles, _hue(hex_to_lab(singles))))
        pairs = [(a, b) for a in singles for b in singles if a < b and _hue_gap(hue[a], hue[b]) >= 90]
        out += [tuple(sorted(((a,), (b,)), key=colormaps._warm)) for a, b in (pairs[k] for k in rng.permutation(len(pairs))[:250])]
    return out


@lru_cache(4096)
def _side(group, near, far, center):
    """One group of colors from near the page to far from it, as 256 sRGB colors. For a map with a center it starts at grey, and
    128 colors run up to it and 128 away from it, as either side may be asked for."""
    fade = .9 if center else .8
    lab = colormaps._side(group, min(near, far), max(near, far), (fade, fade), 20)
    lab = lab[::-1] if near > far else lab
    if center:
        lab = colormaps._to_grey(lab, near)
        lab = np.r_[lab[::-1][::2], lab[1::2]]
    return lab_to_rgb(lab).round().astype("uint8")


@lru_cache(4096)
def _ramps(groups, near, ends):
    """The maps of a choice, one for each far end, in sRGB: (ends, 256, 3). They do not depend on the values."""
    if len(groups) == 1:
        return np.array([_side(groups[0], near, far, False) for far in ends])
    return np.array([np.r_[_side(groups[0], near, far, True)[:128], _side(groups[1], near, far, True)[128:]] for far in ends])


def _apart(a, b, colorblind, how=distance):
    """How far apart colors are as thin lines, for the kind of reader that sees them closest; 1 is just enough."""
    views = [[look(rgb_to_lab(see_as(x.astype(float), v)), "line") for x in (a, b)] for v in (aims.VISIONS if colorblind else aims.VISIONS[:1])]
    return np.min([how(*seen) / (DISTINCT if v == "normal" else DISTINCT_CVD) for v, seen in zip(aims.VISIONS, views)], 0)


def _to_nearest(a, b):
    """From each color of `a`, an array of any shape, to the nearest one of the list `b`."""
    if len(b) < 8:
        return np.min([distance(a, c) for c in b], 0)
    from scipy.spatial import cKDTree
    return cKDTree(b).query(a.reshape(-1, 3))[0].reshape(a.shape[:-1])


def _measured(ramps, places, others, page, colorblind, center):
    """Four measures of many maps, (n, 256, 3), at the places that the values have on them: contrast with the page, clearance
    from `others`, the smallest step, and the difference of the two sides. 1 is just enough, and 9 is for what is not asked."""
    once, asked = np.unique(places), np.ones(len(ramps))
    used = ramps[:, once]
    Y, P = to_linear(used.astype(float)) @ [.2126, .7152, .0722], float(to_linear(from_hex(page)) @ [.2126, .7152, .0722])
    seen = ((np.maximum(Y, P) + .05) / (np.minimum(Y, P) + .05)).min(1) / line_contrast(page)
    if len(once) < len(places):
        step = 0 * asked                                  # two values share a shade
    elif len(once) == 1:
        step = asked
    else:                                                 # in order, so one noticeable step is enough
        lab = look(rgb_to_lab(used.astype(float)), "line")
        step = distance(lab[:, 1:], lab[:, :-1]).min(1) / (DISTINCT / 2)
    clear = 9 * asked if others is None else _apart(used, others, colorblind, _to_nearest).min(1)
    sides = _apart(ramps[:, 0], ramps[:, -1], colorblind) if center else 9 * asked
    return np.stack([seen, clear, step, sides], 1)


class Sweep:
    """Gives each value its color: `shade(20)`. See `sweep`.

    colors  the color of each value, in the order you gave them
    bar     for a matching colorbar: plt.colorbar(shade.bar, ax=ax)
    groups  the colors the shades came from
    """

    def __init__(self, values, rgb, groups, norm, center=None):
        from matplotlib.cm import ScalarMappable
        from matplotlib.colors import ListedColormap
        self.cmap, self.norm = ListedColormap(rgb / 255, name="wada_sweep"), norm
        self.cmap.for_lines = center is not None           # check() then asks what lines need, not what a heatmap needs
        self.groups = tuple(map(tuple, groups))
        self.values = tuple(values)
        self.bar = ScalarMappable(norm, self.cmap)
        x = np.asarray(norm(np.array(self.values, float)), float)          # as __call__(), for all values at once
        hexes = [to_hex(c) for c in np.asarray(rgb, float)]
        self.colors = tuple(hexes[k] for k in np.clip((x * 256).astype(int), 0, 255))

    def __call__(self, value):
        if np.ndim(value):
            raise ValueError("a sweep takes one value at a time: [shade(v) for v in values]")
        x = float(self.norm(float(value)))
        if not -1e-9 <= x <= 1 + 1e-9:                  # also catches missing values
            raise ValueError(f"{value!r} is outside this sweep, {self.norm.vmin:g} to {self.norm.vmax:g}")
        return to_hex(np.array(self.cmap(min(max(x, 0.), 1.))[:3]) * 255)

    def __repr__(self):
        return "Sweep(" + ", ".join(f"{v:g}: {c}" for v, c in zip(self.values, self.colors)) + ")"


def sweep(values, *groups, center=None, log=False, avoid=None, background="white", reverse=False,
          colorblind=True, strict=True, seed=0):
    """Shades for lines that belong to ordered values. The color comes from the value itself:

        shade = wada.sweep([10, 20, 40])
        for T in (10, 20, 40):
            plt.plot(x, data[T], color=shade(T), label=f"{T} K")
        plt.colorbar(shade.bar, ax=plt.gca(), label="Temperature (K)")

    values      every value that gets a line, in any order
    groups      the color or colors to start from, as in colormap(); chosen for you if left out.
                With a center, one group for each side, low side first
    center      a meaningful middle, such as 0: it gets a grey that is still easy to see, and
                both sides are scaled equally from it
    log         space the shades by ratio instead of difference
    avoid       a heatmap's colormap, or its name, whose colors no line may share
    background  the page, "white", "black" or any color. High values are darker on a light page
                and lighter on a dark one
    reverse     swap which end is closest to the page
    colorblind, strict    False relaxes the checks, as in colormap()

    Lightness changes steadily, so the order shows without a legend, and no line gets too pale.
    """
    from matplotlib.colors import LogNorm, Normalize
    background = library._page_word(background)
    try:
        v = np.array(sorted({float(x) for x in values}))
    except (TypeError, ValueError):
        raise ValueError("sweep needs a list of numbers; for names, use palette()") from None
    if not len(v) or not np.isfinite(v).all():
        raise ValueError("sweep needs at least one value, and none may be missing")
    if center is not None and not np.isfinite(center):
        raise ValueError(f"center must be a number, not {center}")
    if log and (center is not None or v[0] <= 0):
        raise ValueError("a log scale needs positive values and no center")
    need = 1 if center is None else 2
    groups = [library.get(g) if isinstance(g, int) else g for g in groups]
    if need == 2 and len(groups) == 1 and isinstance(groups[0], library.Combination):
        inside = colormaps.within(groups[0].colors, "diverging")
        groups = list(inside[0]) if inside else groups
    if groups and len(groups) != need:
        raise ValueError(f"give {need} group{'s' * (need > 1)} of colors, not {len(groups)}; "
                         "put colors that belong together in one list")
    if center is not None:
        reach = abs(v - center).max() or 1
        norm = Normalize(center - reach, center + reach)
    elif len(v) == 1:
        norm = Normalize(v[0] - 1, v[0])
    else:
        norm = LogNorm(v[0], v[-1]) if log else Normalize(v[0], v[-1])
    at = np.clip(np.asarray(norm(v), float), 0, 1)
    others, page = cells_of(avoid), library._background(background)
    near, light = _near(background, page)
    ends = (FAR if need == 1 else FAR_CENTER)["white" if light else "black"]

    places = np.minimum((at * 256).astype(int), 255)
    choices = [tuple(tuple(hexes_of(g)) for g in groups)] if groups else _choices(need, others is not None, seed)
    done, tried, size = [], 0, 2
    while tried < len(choices):                           # a few at a time, as the first that is good will do
        maps = np.concatenate([_ramps(g, near, ends) for g in choices[tried:tried + size]])
        done.append(_measured(maps[:, ::-1] if reverse and need == 1 else maps, places, others, page, colorblind, need == 2))
        if (done[-1].min(1) >= 1).any():
            break
        tried, size = tried + size, 4 * size
    got = np.concatenate(done)
    good = got.min(1) >= 1
    if good.any():
        k = int(good.argmax())
    else:                                                 # clear of the heatmap first, then the sides, then the step
        _, clear, step, sides = got.T
        k = max(range(len(got)), key=lambda k: (min(clear[k], 1), min(sides[k], 1), step[k]))
    groups, (_, clear, step, sides) = choices[k // len(ends)], got[k]
    rgb = _ramps(groups, near, ends)[k % len(ends)].astype(float)
    if reverse and need == 1:
        rgb = rgb[::-1]
    if strict:
        if clear < 1:
            warnings.warn("some of these shades also appear in the heatmap. Start from other colors, or mark "
                          "the places on it with numbers too", stacklevel=2)
        if sides < 1:
            warnings.warn("the two sides look alike" + (" to some color-blind readers" if colorblind and
                          clearance([to_hex(rgb[0])], rgb[-1:], False, "line")[0] >= 1 else "") + ". Start from hues "
                          "that every reader can tell apart, such as orange with blue or teal", stacklevel=2)
        if step < 1:
            log_helps = not log and center is None and v[0] > 0 and len(v) > 2 and \
                np.diff(np.log(v)).min() / np.log(v[-1] / v[0]) > np.diff(v).min() / (v[-1] - v[0])
            warnings.warn(f"with {len(v)} lines, some neighboring shades are hard to tell apart. The order still shows; "
                          "add the colorbar or labels" + (", or use log=True to spread them" if log_helps else ""),
                          stacklevel=2)
    return Sweep([x for x in values], rgb, groups, norm, center)
