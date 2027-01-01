"""Fit a colormap and its limits to the data."""
import warnings
from functools import lru_cache

import numpy as np
from matplotlib.colors import Normalize
from matplotlib.scale import LinearScale

from . import aims, colormaps, library
from .aims import MISSING
from .color import chroma, distance, from_hex, hex_to_lab, lab_to_rgb, look, rgb_to_lab, see_as, to_hex
from .roles import clearance

DECADES = 100        # data spanning more than this, and bunched at the low end, suggest a log scale
IGNORE = 2           # percent of the data at each end that may go beyond the scale, by default ...
FEW = 5              # ... if at least this many values do: a small table is shown whole
SPILL = .5      # warn when values left out by `ignore` reach beyond the scale by half its range or more
CUT = .02            # and when more than this share of the data lies beyond `limits`, without a color of its own
CHOICES = 12         # maps to look through for one that keeps clear of `avoid`


@lru_cache(2)
def _quiet_colors(dark=.3, pale=.9, steps=25):
    """Greys and muted colors to choose from: hex codes and their OKLab values."""
    L, C, H = np.meshgrid(np.linspace(dark, pale, steps), np.linspace(0, .16, 9), np.radians(np.arange(0, 360, 15)), indexing="ij")
    want = np.stack([L, C * np.cos(H), C * np.sin(H)], -1).reshape(-1, 3)
    hexes = [to_hex(c) for c in lab_to_rgb(want).round()]
    shown = distance(hex_to_lab(hexes), want) < .02      # the others do not fit on a screen
    hexes = tuple(dict.fromkeys(h for h, ok in zip(hexes, shown) if ok))
    return hexes, hex_to_lab(list(hexes))


def missing_color(cmap):
    """The quietest color that cannot be taken for one in the map, or else the farthest: grey
    if possible, and about as light as the map."""
    rgb = colormaps._array(cmap)
    hexes, lab = _quiet_colors()
    loud = chroma(lab) + .1 * abs(lab[:, 0] - rgb_to_lab(rgb)[:, 0].mean())
    order = np.argsort(loud)
    for start in range(0, len(order), 64):               # the quietest first, a few at a time
        some = order[start:start + 64]
        far = clearance([hexes[k] for k in some], rgb[::4])      # a quick look; the choice is checked in full
        for k in some[far >= MISSING]:
            if clearance([hexes[k]], rgb)[0] >= MISSING:
                return hexes[k]
    return hexes[clearance(hexes, rgb[::4]).argmax()]


def beyond_colors(cmap, sides=("under", "over"), others=(), background="white", colorblind=True):
    """A quiet color for the values beyond each end of a map: the greyest one, about as light as that end, that cannot be
    taken for a color in the map, for `others`, for the page or for the one at the other end."""
    rgb = colormaps._array(cmap)
    hexes, lab = _quiet_colors(.12, .97, 35)
    others = [from_hex(c) for c in (*others, library._background(background))]
    far = clearance(hexes, rgb[::4], colorblind)
    out = {}
    for side in sides:
        end = rgb_to_lab(rgb[[0 if side == "under" else -1]])[0]
        room = np.minimum(far, clearance(hexes, np.array(others), colorblind))
        loud = np.where(room >= 1, chroma(lab) + .3 * abs(lab[:, 0] - end[0]), np.inf)
        out[side] = next((hexes[k] for k in np.argsort(loud) if loud[k] < np.inf and clearance([hexes[k]], rgb, colorblind)[0] >= 1),
                         hexes[room.argmax()])
        others.append(from_hex(out[side]))
    return out


def _sides(extend, under, over):
    """Which ends get a color of their own, and those that were given."""
    if extend not in (None, "neither", "min", "max", "both"):
        raise ValueError(f'extend is "neither", "min", "max" or "both", not {extend!r}')
    given = {side: library.color(c) for side, c in (("under", under), ("over", over)) if c is not None}
    asked = {"under": extend in ("min", "both"), "over": extend in ("max", "both")}
    if extend is not None and (unused := [s for s in given if not asked[s]]):
        raise ValueError(f"extend={extend!r} leaves no place for {unused[0]}=")
    return [s for s in asked if asked[s] or s in given], given


def _limited(limits, low, high, center, log):
    """The limits of the scale, with those that were given in place of the ones from the data."""
    try:
        bottom, top = limits
    except (TypeError, ValueError):
        raise ValueError(f"limits are two values, such as (-70, 0), or (0, None) to set only the lower one, not {limits!r}") from None
    if center is not None:
        reach = {round(float(abs(v - center)), 12) for v in limits if v is not None}
        if len(reach) > 1 or bottom is not None and bottom >= center or top is not None and top <= center:
            raise ValueError(f"with center={center:g}, both limits must be equally far from it, so that equal strength means equal distance")
        return (center - max(reach), center + max(reach)) if reach else (low, high)
    low, high = low if bottom is None else float(bottom), high if top is None else float(top)
    if not low < high:
        raise ValueError(f"the lower limit, {low:g}, must be below the upper one, {high:g}")
    if log and low <= 0:
        raise ValueError("a log scale needs limits above 0")
    return low, high


class Wrapped(Normalize):                                # not inside a function: a figure with it could not be copied or pickled
    """Values a whole period apart get the same color."""
    def __init__(self, low, period):
        super().__init__(low, low + period)
        self.period = period
        self._scale = LinearScale(None)                 # else a colorbar puts its ticks through __call__, and 200 lands at -160

    def __call__(self, value, clip=None):
        value = np.ma.masked_invalid(value)
        top = value == self.vmax
        out = np.ma.array((value - self.vmin) % self.period / self.period)
        return np.ma.where(top, 1., out)


HUE_APART = 30       # avoid: the map's colors keep at least this many degrees of hue from each color,
                     # as for "different hue" in suggest(), so that none reads as one of them


def _clear_of(cmap, avoid, colorblind):
    """How well the colored part of a map keeps clear of the colors to avoid; 1 is just enough.
    A color counts as one of them if it is close, or if its hue is. Greys and black have no hue to keep
    clear of, so they rule out no map; _lost_on() says where they would be hard to see."""
    from .relations import NEUTRAL, _hue, _hue_gap
    rgb = colormaps._array(cmap)[::8]
    lab = rgb_to_lab(rgb)
    strong = chroma(lab) >= .04
    avoid = np.asarray(avoid)
    avoid = avoid[chroma(rgb_to_lab(avoid)) >= NEUTRAL]
    if not strong.any() or not len(avoid):
        return np.inf
    far = clearance([to_hex(c) for c in rgb[strong]], avoid, colorblind).min()
    theirs = rgb_to_lab(avoid)
    colored = chroma(theirs) >= .04
    if colored.any():
        gap = _hue_gap(_hue(lab[strong])[:, None] % 360, _hue(theirs[colored])[None] % 360)
        far = min(far, gap.min() / HUE_APART)
    return far


@lru_cache(3)
def _ready(type, seed):
    """All ready-made maps of a type for a white page, in the order of colormap(), and their colors as each kind of vision
    sees them, for _all_clear()."""
    from .relations import _hue
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        maps = colormaps.colormap(type, count=len(library.combinations), seed=seed)
    rgb = np.array([colormaps._array(m)[::8] for m in maps])
    lab = rgb_to_lab(rgb)
    flat = np.floor(np.clip(rgb, 0, 255) + .5).reshape(-1, 3)                   # as hex codes give them
    return maps, chroma(lab) >= .04, _hue(lab) % 360, [look(rgb_to_lab(see_as(flat, v))) for v in aims.VISIONS]


def _all_clear(type, seed, avoid, colorblind):
    """_clear_of() for every ready-made map at once."""
    from .relations import NEUTRAL, _hue, _hue_gap
    maps, strong, hue, seen = _ready(type, seed)
    avoid = np.asarray(avoid)
    avoid = avoid[chroma(rgb_to_lab(avoid)) >= NEUTRAL]
    if not len(avoid):
        return maps, np.full(len(maps), np.inf)
    far = np.full(strong.shape, np.inf)
    for v, lab in list(zip(aims.VISIONS, seen))[:None if colorblind else 1]:
        near = distance(lab[:, None], look(rgb_to_lab(see_as(avoid, v)))[None]).min(1)
        far = np.minimum(far, near.reshape(far.shape) / (aims.DISTINCT if v == "normal" else aims.DISTINCT_CVD))
    theirs = rgb_to_lab(avoid)
    colored = chroma(theirs) >= .04
    if colored.any():
        far = np.minimum(far, _hue_gap(hue[..., None], _hue(theirs[colored]) % 360).min(-1) / HUE_APART)
    return maps, np.where(strong, far, np.inf).min(1)


def _lost_on(cmap, avoid, background, colorblind):
    """The colors of `avoid` that some cells of the map are too close to, as text, or ""."""
    from . import sets
    from .compose import _seen
    given = [to_hex(c) for is_map, rgb in _seen(avoid) if not is_map for c in rgb]     # nothing is drawn in a map
    if not given:
        return ""
    cells = np.array([np.array(cmap(a)[:3]) * 255 for a in np.linspace(0, 1, 64)]).round()
    rules = sets._Rules(library._background(background), "any", False, colorblind, cells, by=aims)
    far = rules.singles(np.array([from_hex(h) for h in given]))["unlike the heatmap"]
    lost = [h for h, f in zip(given, far) if f < 1]
    return ", ".join(lost)


def _places(n, type, low=0, high=0, page_first=True):
    """Where along the map the colors of n bins go. They are spread evenly, from half a step off the
    end nearest the page, which keeps the first bin clear of it, out to the far end; around a center
    each side gets its own half, out to its end. The bins next to the center are a full step off the
    middle of the map when a bin holds it, and half a step when the two sides meet there."""
    if type == "diverging":
        at, step = np.full(n, .5), .5 if low + high < n else .25
        if low:
            at[:low] = np.linspace(0, .5 - step / low, low)
        if high:
            at[n - high:] = 1 - np.linspace(0, .5 - step / high, high)[::-1]
        return at
    at = np.linspace(.5 / n, 1, n)
    return at if page_first else 1 - at[::-1]


def _edges(bins, extend=None):
    """The edges of the classes, rising. An infinite first or last one, or `extend`, adds a class for all that
    lies beyond the others."""
    bins = np.asarray(bins, float)
    if bins.ndim == 1 and extend is not None:
        if extend not in ("neither", "min", "max", "both"):
            raise ValueError(f'extend is "neither", "min", "max" or "both", not {extend!r}')
        bins = bins[np.isfinite(bins)]
        bins = np.r_[[-np.inf] * (extend in ("min", "both")), bins, [np.inf] * (extend in ("max", "both"))]
    if bins.ndim != 1 or np.isfinite(bins).sum() < 3 or not (bins[1:] > bins[:-1]).all():
        raise ValueError("bins are the edges of at least two bins, rising, such as [0, 1, 2, 5, 10]")
    return bins


def _middles(edges):
    """The middle of each class; one without an end counts as wide as its neighbor."""
    e = edges.copy()
    if np.isinf(e[0]):
        e[0] = 2 * e[1] - e[2]
    if np.isinf(e[-1]):
        e[-1] = 2 * e[-2] - e[-3]
    return (e[:-1] + e[1:]) / 2


def _at(edges, type, center, page_first):
    """Where along the map the colors of these classes go. Around a center, the side that reaches farther is
    spread evenly over its half, and the other gets the strength that the same distance has there, so that
    a small loss never looks like a large gain."""
    n = len(edges) - 1
    if type == "sequential":
        return _places(n, type, page_first=page_first)
    away = _middles(edges) - center
    away[abs(away) < 1e-9 * abs(away).max()] = 0
    low, high = int((away < 0).sum()), int((away > 0).sum())
    at = _places(n, type, low, high)
    if low and high and not np.isclose(-away[0], away[-1]):
        far = slice(n - high, n) if away[-1] > -away[0] else slice(0, low)
        near = slice(0, low) if away[-1] > -away[0] else slice(n - high, n)
        steps = np.argsort(abs(away[far]))
        strength = np.interp(abs(away[near]), np.r_[0, abs(away[far])[steps]], np.r_[0, abs(at[far] - .5)[steps]])
        at[near] = .5 + np.sign(away[near]) * strength
    return at


def _binned(cmap, bins, type, center, background="white"):
    """A map of one color per bin, and its norm. The colors are spread evenly along the map, so
    that each bin is as distinct as the map allows; see _at. Classes without an end are the colors that
    matplotlib calls under and over. `bins` as from _edges()."""
    from matplotlib.colors import BoundaryNorm, ListedColormap
    if type not in ("sequential", "diverging"):
        raise ValueError("bins work for one-way and two-sided maps, not cycles or borders")
    colors = cmap(_at(bins, type, center, type == "sequential" and _page_first(cmap, background)))
    below, above = np.isinf(bins[0]), np.isinf(bins[-1])
    inner = bins[np.isfinite(bins)]
    out = ListedColormap(colors[int(below):len(colors) - int(above)], name=f"{cmap.name}_{len(inner) - 1}_bins")
    return out.with_extremes(under=colors[0], over=colors[-1]), BoundaryNorm(inner, len(inner) - 1)


def _page_first(cmap, background):
    """Whether the low end of a map is the one nearest the page."""
    from .color import look
    page = look(rgb_to_lab(from_hex(library._background(background))[None]))[0]
    ends = look(rgb_to_lab(np.array([cmap(0.)[:3], cmap(1.)[:3]]) * 255))
    near = np.linalg.norm(ends - page, axis=1)
    return bool(near[0] <= near[1])


def _too_close(cmap, bins, type, center, background, colorblind):
    """None if every bin's color can be told from its neighbors', and around a center from every one
    on the other side; otherwise a warning that names the closest two and how many bins this map holds."""
    n, low, high = len(bins) - 1, 0, 0
    if type == "diverging":
        mid = _middles(bins)
        low, high = int((mid < center).sum()), int((mid > center).sum())
    at = _at(bins, type, center, type == "sequential" and _page_first(cmap, background))
    near, (i, j) = _closest(cmap(at), low, high, background, colorblind)
    if near >= 1:
        return None
    step = 2 if low and low == high else 1          # equal sides lose a bin each
    fits = next((m for m in range(n - step, 1, -step)
                 if _holds(cmap, m, type, background, colorblind, low + high < n)), 2)
    said = lambda k: (f"below {bins[k + 1]:g}" if np.isinf(bins[k]) else f"above {bins[k]:g}" if np.isinf(bins[k + 1])
                      else f"{bins[k]:g} to {bins[k + 1]:g}")
    return (f"bins {said(i)} and {said(j)} get colors too close to tell "
            f"apart; this map holds about {fits} bins that look different, so use fewer, or label the cells")


def _closest(colors, low, high, background, colorblind):
    """The least margin between two bins that must be told apart, and which two: neighbors, as
    lightness puts the others farther apart; and around a center, `low` bins below it and `high` above,
    also any two on opposite sides, which have the same lightness and differ only in hue."""
    from . import sets
    rules = sets._Rules(library._background(background), "any", False, colorblind, None, by=aims)
    rgb = np.array([np.array(c[:3]) * 255 for c in colors]).round()
    margins = np.min(list(rules.pairs(rgb).values()), 0)
    i, j = np.indices(margins.shape)
    n = len(colors)
    margins[~((j == i + 1) | (i < low) & (j >= n - high) & (i < j))] = np.inf
    k = np.unravel_index(margins.argmin(), margins.shape)
    return float(margins[k]), (int(k[0]), int(k[1]))


def _holds(cmap, n, type, background, colorblind, middle=False):
    """Whether n bins, evenly spread, look different on this map; `middle` if one of them holds the center."""
    if type == "diverging":
        low = (n - middle) // 2
        high = n - middle - low
        at = _places(n, type, low, high)
    else:
        low = high = 0
        at = _places(n, type, page_first=_page_first(cmap, background))
    return _closest([cmap(a) for a in at], low, high, background, colorblind)[0] >= 1


def _usual(background):
    """The map for values without a center when no colors are given: lightning. None on a page too grey for it."""
    import matplotlib
    if colormaps._room(background) < colormaps.FULL_RANGE:
        return None
    return matplotlib.colormaps["lightning"]


def heatmap(data, *colors, center=None, period=None, border=None, log=False, ignore=None,
            focus=None, background="white", missing=None, cmap=None, optimize=False, soft=False,
            bins=None, avoid=None, seed=0, colorblind=True, strict=True, extend=None, turns=None,
            limits=None, under=None, over=None):
    """Colormap and limits for `data`, ready for matplotlib:

        im = plt.imshow(z, **wada.heatmap(z))
        plt.colorbar(im)

    For several panels with one scale, give them all in a list, also when their sizes differ:
    look = wada.heatmap([z1, z2, z3]), then imshow(z1, **look), imshow(z2, **look), ...

    The data decides the type of map. Say so when it has
    center      a meaningful middle, such as 0: both sides are scaled equally from it
    period      a cycle, such as 2 * np.pi or 24: the ends of the scale meet. legend(im) draws a color wheel for it
    border      a real border, such as sea level: each side gets its own map and its own scale

    colors      the groups to start from, as in colormap(). Without them, values that have no center, cycle or border get
                the map lightning; seed=1, 2, ... makes other maps. Maps without a center, cycle or border run from
                dark for low values to light for high ones, on every page. For the other way round give a cmap:
                "lightning_r", or colormap("sequential", "Blue").reversed()
    log         a log scale, for positive values that span decades
    ignore      percent of the data at each end that may go beyond the scale, so a few
                extreme values cannot use it up; the colorbar then gets pointed ends. By default
                2, if at least 5 values would go beyond; a small table is shown whole. When one value
                makes up more than half of the data, such as zero where nothing was counted, the percentage
                is of the other values
    bins        edges of fixed classes, such as [0, 1, 2, 5, 10, 20]: one color for each, spread
                evenly along the map, for figures that are read class by class. It warns when two
                classes get colors too close to tell apart, neighbors or, around a center, one on
                each side, and says how many the map holds. Around a center the same distance from it
                has the same strength on both sides, also when one side reaches farther. Values beyond
                the classes get the color of the last one, and it warns; see extend
    limits      the ends of the scale, such as (-70, 0), or (0, None) to set only one; from the data if left out
    extend      "min", "max" or "both" gives all values below the scale, above it or both a color of
                their own, shown as pointed ends on the colorbar: a quiet one that is not in the map. With
                bins it is the next color of the map instead, and an infinite edge does the same:
                bins=[0, 1, 2, 5, np.inf]
    under, over your own colors for the values below and above the scale
    avoid       colors the map must keep clear of, such as party colors or markers: a color, a
                list of colors or a colormap. The map is chosen among several so that its hues keep
                clear of them, and its cells are not taken for them. Greys and black have no hue, so
                they rule out no map. Marks drawn on the map need
                more, to stand out from every cell; it warns when one would not, and check(marks,
                avoid=map) measures it
    focus       (low, high) in data values: the range that gets the strong color
    background  the page: "white", "black" or any color
    missing     color for missing values; by default a quiet one, often grey, that is not in the map.
                "none" leaves them see-through, for a map drawn over land or another layer
    cmap        your own colormap, in any form that check() takes, to get only the limits and the
                missing color
    optimize    with cmap: repair it first, changing it as little as needed to pass the checks,
                as optimize() does; "vivid" also makes its colors stronger
    soft        True keeps the colors as strong as the starting colors, as in colormap()
    turns       with period and a cmap of your own: how often the angle goes round in one period, such as 2 for values
                that repeat after 4 pi, period=4 * np.pi. Found from the map unless given, as in check()
    colorblind, strict    False relaxes the checks, as in colormap(); strict=False also
                silences the advice about the data
    """
    from matplotlib.colors import LogNorm, TwoSlopeNorm
    background = library._page_word(background)
    given = [k for k, v in (("center", center), ("period", period), ("border", border)) if v is not None]
    if len(given) > 1 or log and given:
        raise ValueError(f"choose one of {', '.join(given + ['log'] * log)}")
    if cmap is not None and colors:
        raise ValueError("give either colors or a finished cmap, not both")
    sides, named = _sides(extend, under, over)
    if period is not None and (sides or limits is not None):
        raise ValueError("a cycle has no ends: limits, extend, under and over do not go with period")
    if limits is not None and (bins is not None or ignore is not None):
        raise ValueError(f"give either limits or {'bins' if bins is not None else 'ignore'}, not both")
    if bins is not None and named:                       # a color of its own needs a class of its own
        ends = np.isinf(np.asarray(bins, float)[[0, -1]]) if np.ndim(bins) == 1 and len(bins) else (False, False)
        sides = [s for s, e in zip(("under", "over"), ends) if e or s in sides]
        extend = "both" if len(sides) == 2 else {"under": "min", "over": "max"}[sides[0]]
    if ignore is not None and not 0 <= ignore < 50:
        raise ValueError(f"ignore is a percentage from 0 to 50, not {ignore!r}")
    if isinstance(data, (list, tuple)) and len({np.shape(part) for part in data}) > 1:       # panels of several sizes
        data = np.ma.concatenate([np.ma.asarray(part, float).ravel() for part in data])
    for name, value in (("center", center), ("period", period)):
        if value is not None and not np.isfinite(value):
            raise ValueError(f"{name} must be a number, not {value}")
    if np.ma.asarray(data).dtype.kind in "cSU":
        raise ValueError("heatmap() takes numbers. For complex ones, draw np.abs(z), or np.angle(z) with period=2 * np.pi")
    values = np.ma.masked_invalid(np.ma.asarray(data, float)).compressed()
    if not len(values):
        raise ValueError("the data holds no numbers")
    if log:
        if strict and (values > 0).sum() < len(values):
            warnings.warn("a log scale cannot show zero or negative values; they count as missing", stacklevel=2)
        values = values[values > 0]
        if not len(values):
            raise ValueError("a log scale needs positive values")

    least, most = values.min(), values.max()
    often = np.median(values)                            # a value that more than half of the data has is the median
    others = values[values != often]
    others = others if 0 < len(others) < len(values) / 2 else values
    usual = ignore is None and limits is None
    if ignore is None:
        ignore = IGNORE if len(others) * IGNORE / 100 >= FEW else 0
    low, high = np.percentile(others, [ignore, 100 - ignore])
    low, high = (low, high) if others is values else (min(low, often), max(high, often))
    if low == high:
        low, high = least, most

    def left_out(low, high, below, above):
        """Says when values reach far beyond the scale, against the length of each side of it."""
        far = [f"{least:.4g}, beyond {low:.4g}" for _ in [0] if low - least > SPILL * below] + \
              [f"{most:.4g}, beyond {high:.4g}" for _ in [0] if most - high > SPILL * above]
        if far and usual and strict and ignore and bins is None:
            warnings.warn(f"the scale leaves out the {ignore:g}% most extreme values"
                          f"{' at each end' if center is None else ''}, and they reach "
                          f"{' and '.join(far)}: they get the end colors, with pointed ends on the colorbar. If "
                          "they are what matters, ignore=0 shows the whole range", stacklevel=3)
    if low < high and center is None and period is None and border is None:
        left_out(low, high, high - low, high - low)
    if low == high:                                      # all the same value
        low, high = (low / 2, high * 2) if log else (low - .5, high + .5)
    if limits is not None and center is None:
        low, high = _limited(limits, low, high, None, log)
    if turns is not None and period is None:
        raise ValueError("turns goes with period: heatmap(z, period=4 * np.pi, turns=2, cmap=...) for values that repeat after two turns")
    type = "sequential"
    if center is not None:
        type = "diverging"
        reach = np.percentile(abs(others - center), 100 - ignore) or abs(values - center).max() or .5
        low, high = center - reach, center + reach
        if limits is not None:
            low, high = _limited(limits, low, high, center, log)
            reach = high - center
        left_out(low, high, 1.5 * reach, 1.5 * reach)    # between one side of the scale and both
        norm = Normalize(low, high)
        if strict and (least >= center or most <= center):
            warnings.warn(f"all values are on one side of {center:g}, so half the colors go unused; "
                          "leave out center to use them all", stacklevel=2)
    elif period is not None:
        if cmap is None and turns not in (None, 1):
            raise ValueError(f"the cyclic maps made here go round once. For {turns} turns give a map of your own: cmap=[colors], "
                             "dark to pale and back in each turn, with optimize=True")
        if period <= 0:
            raise ValueError("period must be above 0")
        type = "cyclic"
        start = -period / 2 if least < 0 and least >= -period / 2 * 1.0001 and most <= period / 2 * 1.0001 else 0
        norm = Wrapped(start, period)
        low, high = -np.inf, np.inf
    elif border is not None:
        type = "joined"
        if not least < border < most:
            raise ValueError(f"the border {border:g} is not inside the data, {least:g} to {most:g}")
        if limits is None:
            low, high = min(low, (least + border) / 2), max(high, (most + border) / 2)
        elif not low < border < high:
            raise ValueError(f"the border {border:g} is not inside the limits, {low:g} to {high:g}")
        left_out(low, high, border - low, high - border)
        norm = TwoSlopeNorm(border, low, high)
    elif log:
        norm = LogNorm(low, high)
    else:
        norm = Normalize(low, high)
        if strict and least > 0 and low > 0 and high / low > DECADES and (np.median(values) - low) / (high - low) < .1:
            warnings.warn("most values sit at the low end of a scale that spans decades; "
                          "log=True would show them apart", stacklevel=2)

    if cmap is None:
        if focus is not None:
            if period is not None:
                raise ValueError("focus does not work with a cycle")
            asked, focus = focus, tuple(float(np.clip(f, 0, 1)) for f in norm(np.array(focus, float)))
            if len(focus) != 2 or not focus[0] < focus[1]:
                raise ValueError(f"focus {asked} must be two values within the limits, {norm.vmin:.4g} to {norm.vmax:.4g}, low first")
        if optimize:
            raise ValueError("optimize repairs your own cmap; the maps made here need no repair")
        options = dict(background=background, focus=focus, seed=seed, colorblind=colorblind, strict=strict, soft=soft)
        usual = (_usual(background) if type == "sequential" and not colors and focus is None and not soft and seed == 0
                 else None)
        if avoid is None:
            cmap = colormaps.colormap(type, *colors, **options) if usual is None else usual
        else:
            from .compose import rgb_of
            others = rgb_of(avoid)
            if not colors and strict and (background != "white" or focus is not None or soft):
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    for count in (1, 2, 4):
                        maps = colormaps.colormap(type, count=count, **options)
                        if len(maps) < count or max(_clear_of(m, others, colorblind) for m in maps) >= 1:
                            break
                if max(_clear_of(m, others, colorblind) for m in maps) < 1:
                    maps = colormaps.colormap(type, count=CHOICES, **options)
            else:
                maps = [colormaps.colormap(type, *colors, **options)] if colors else colormaps.colormap(type, count=CHOICES, **options)
            if not colors and type == "sequential":
                maps.append(colormaps.colormap(type, "Neutral Gray", **options))    # when every hue is taken
            far = [_clear_of(m, others, colorblind) for m in maps]
            if usual is not None and (clear := _clear_of(usual, others, colorblind)) >= 1:
                maps, far = [usual, *maps], [clear, *far]
            if not colors and type != "joined" and background == "white" and focus is None and not soft and max(far[:CHOICES]) < 1:
                every, clear = _all_clear(type, seed, others, colorblind)       # further on in the book
                if type == "sequential":
                    clear = np.where(np.isinf(clear), 0, clear)                 # a grey map is there already
                if clear.max() >= 1:
                    k = int(np.argmax(clear >= 1))
                    maps, far = [every[k], *maps], [clear[k], *far]
            chosen = int(np.argmax([min(f, 1) for f in far]))               # the first that keeps clear
            cmap = maps[chosen]
            if strict and max(far) >= 1 and chosen == len(maps) - 1 and not colors and type == "sequential":
                warnings.warn("the colors in `avoid` take every hue a map could use, so this map is grey. A starting "
                              "color gives it a hue, which may then be taken for one of them", stacklevel=2)
            if max(far) < 1 and strict:
                warnings.warn("the map shares colors with `avoid`" + ("; other starting colors may keep clear"
                              if colors else ", whichever map is chosen; give its colors labels or outlines"), stacklevel=2)
            elif strict and (lost := _lost_on(cmap, avoid, background, colorblind)):
                warnings.warn(f"the map's hues keep clear of `avoid`, but {lost} would be hard to see on some of its "
                              "cells, which have nearly the same lightness and color. If they are drawn on the map, "
                              "give them an outline; check(colors, avoid=map) measures it", stacklevel=2)
    else:
        if focus is not None:
            raise ValueError("focus changes the colors, so it cannot be used with a finished cmap")
        if optimize not in (False, True, "vivid"):
            raise ValueError(f'optimize is True, "vivid" or False, not {optimize!r}')
        if optimize:
            cmap = colormaps.optimize(cmap, None if type == "sequential" else type,       # as the map looks
                                      vivid=optimize == "vivid", colorblind=colorblind, strict=strict, turns=turns)
        else:
            cmap = colormaps.as_cmap(cmap).copy()
        if type == "cyclic":
            cmap.turns = colormaps.turns_of(cmap, turns)
            if colorblind and strict and colormaps._flat_ring(colormaps._array(cmap)):
                from .level import QUIET, RING_ALONE
                warnings.warn(RING_ALONE + QUIET, stacklevel=2)
        elif colorblind and strict and colormaps.type_of(colormaps._array(cmap)) == "isoluminant":
            from .level import HUE_ALONE, QUIET
            warnings.warn(HUE_ALONE + QUIET, stacklevel=2)
    ends = None
    if bins is not None:
        bins = _edges(bins, extend)
        if type in ("sequential", "diverging") and strict and (close := _too_close(colormaps.as_cmap(cmap), bins, type, center, background, colorblind)):
            warnings.warn(close, stacklevel=2)
        cmap, norm = _binned(colormaps.as_cmap(cmap), bins, type, center, background)
        low, high = norm.boundaries[0], norm.boundaries[-1]
        ends = bool(np.isinf(bins[0])), bool(np.isinf(bins[-1]))
        beyond = [f"below {low:g}" for _ in [0] if least < low and not ends[0]] + \
                 [f"above {high:g}" for _ in [0] if most > high and not ends[1]]
        if beyond and strict and extend != "neither":
            side = {(True, False): "min", (False, True): "max"}.get((least < low or ends[0], most > high or ends[1]), "both")
            warnings.warn(f"there are values {' and '.join(beyond)}, outside the classes, and they get the color of the "
                          f'nearest class. extend="{side}" gives them a color of their own; extend="neither" keeps it '
                          "this way", stacklevel=2)
    if missing is None:
        from matplotlib.colors import ListedColormap
        missing = missing_color(cmap if not any(ends or ()) else
                                ListedColormap([cmap(-1), *cmap(np.arange(cmap.N)), cmap(cmap.N)]))
    else:
        missing = (0, 0, 0, 0) if isinstance(missing, str) and missing.lower() == "none" else library.color(missing)
    cmap = cmap.with_extremes(bad=missing)
    if bins is None:
        share = {"under": np.mean(values < low), "over": np.mean(values > high)}
        cut = [s for s in share if share[s] > CUT and s not in sides]
        if limits is not None and cut and strict and extend != "neither":
            side = "both" if len({*cut, *sides}) == 2 else {"under": "min", "over": "max"}[cut[0]]
            warnings.warn(f"{' and '.join(f'{share[s]:.0%} of the values are ' + ('below' if s == 'under' else 'above') + ' the limits' for s in cut)}"
                          f', and they get the color of the limit, as if they were just there. extend="{side}" gives them a color of '
                          'their own; extend="neither" keeps it this way', stacklevel=2)
        if free := [s for s in sides if s not in named]:
            taken = [*named.values(), *([] if len(missing) == 4 and not isinstance(missing, str) else [missing])]
            cmap = cmap.with_extremes(**beyond_colors(cmap, free, taken, background, colorblind))
    if named:
        cmap = cmap.with_extremes(**named)
        close = [f"{s}={c}" for s, c in named.items() if clearance([c], colormaps._array(cmap), colorblind)[0] < MISSING]
        if close and strict:
            warnings.warn(f"{' and '.join(close)} can be taken for a color in the map; extend= without it chooses one that cannot", stacklevel=2)
    below, above = (least < low, most > high) if ends is None else (ends[0] or least < low, ends[1] or most > high)
    below, above = below or "under" in sides, above or "over" in sides
    cmap.colorbar_extend = {(0, 0): "neither", (1, 0): "min", (0, 1): "max", (1, 1): "both"}[int(below), int(above)]
    return {"cmap": cmap, "norm": norm}
