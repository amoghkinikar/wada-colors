"""Several colormaps in one, each for its own range of values: wada.join({0: "hearth", 850: "snowline", 2200: None})."""
import warnings

import numpy as np
from matplotlib.colors import ListedColormap, Normalize

from . import colormaps, limits
from .color import rgb_to_lab

N = 1024             # colors of a joined map: also a narrow part keeps enough of them


class Parts(Normalize):                                  # not inside a function: a figure with it could not be copied or pickled
    """A scale that is straight within each part. `borders` are the values where the parts begin and end, and `places`
    the same on the colorbar, from 0 to 1."""
    def __init__(self, borders, places):
        super().__init__(borders[0], borders[-1])
        self.borders, self.places = list(borders), list(places)

    def __call__(self, value, clip=None):
        value = np.ma.masked_invalid(np.ma.asarray(value, float))
        # one step below 0 and above 1 outside the limits, so that a map with colors of its own there shows them
        return np.ma.array(np.interp(value.filled(self.vmin), self.borders, self.places, -.01, 1.01), mask=value.mask)

    def inverse(self, place):
        return np.interp(place, self.places, self.borders)


def _piece(part, n):
    """The colors of one part: a map, or a stretch of one as (map, from, to)."""
    start, end = 0., 1.
    if isinstance(part, tuple) and len(part) == 3 and all(isinstance(x, (int, float)) for x in part[1:]):
        part, start, end = part
        if not (0 <= start <= 1 and 0 <= end <= 1) or abs(end - start) < .02:
            raise ValueError(f"a stretch of a map goes from one place on it to another, between 0 and 1, such as "
                             f"('hearth', .2, 1), not {start:g} to {end:g}")
    cmap = colormaps.as_cmap(part)
    return cmap, cmap(np.linspace(start, end, n))[:, :3]


def judged(rgb, places, visions):
    """The rules for a map of several parts. Lightness and rate are judged in each part. The whole map is judged for
    places that look alike: neighbors may flow into one another, but no color may come back further away."""
    at, out = np.linspace(0, 1, len(rgb)), {}
    for a, b in zip(places, places[1:]):
        rows = rgb[(at >= a) & (at <= b)]
        L = rgb_to_lab(colormaps._resample(rows, 65))[:, 0]
        for rule, w in (("lightness direction", colormaps._direction(L, 1, 1)), ("even rate", colormaps._rate(rows, "sequential"))):
            w = *(float(a + x * (b - a)) for x in w[:-1]), w[-1]
            out[rule] = colormaps._worse(out.get(rule, w), w)
    return out | colormaps._distinct(rgb, "sequential", visions)


def join_at(parts, widths=None, strict=True):
    """The look of a map whose parts begin at the values that are the keys of `parts`: see wada.join()."""
    borders = [float(v) for v in parts]
    maps = list(parts.values())
    if len(maps) < 2 or maps[-1] is not None or any(m is None for m in maps[:-1]) or not np.all(np.diff(borders) > 0):
        raise ValueError("give the value where each map begins, from low to high, and None where the last one ends: "
                         'join({-450: "mammatus", 0: "grove", 2200: None})')
    maps = maps[:-1]
    widths = np.ones(len(maps)) if widths is None else np.asarray(widths, float)
    if widths.shape != (len(maps),) or not np.all(widths > 0):
        raise ValueError(f"widths is one number above 0 for each of the {len(maps)} maps, such as {[1] * len(maps)}")
    counts = np.maximum(np.diff(np.round(np.r_[0, np.cumsum(widths)] / widths.sum() * N).astype(int)), 2)
    places = np.r_[0, np.cumsum(counts)] / counts.sum()
    pieces = [_piece(m, n) for m, n in zip(maps, counts)]
    cmap = ListedColormap(np.vstack([rgb for _, rgb in pieces]), name="_".join(m.name for m, _ in pieces))
    cmap.places, cmap.joined, cmap.type = places.tolist(), tuple(m for m, _ in pieces), "parts"
    norm = Parts(borders, places)
    report = colormaps.check(cmap)
    cmap.broken = tuple(rule for rule, ok in report.items() if not ok)
    if strict and cmap.broken:
        warnings.warn(_said(report, norm, borders), stacklevel=3)
    return {"cmap": cmap, "norm": norm}


def _said(report, norm, borders):
    """What fails, with values of the data in place of places on the map."""
    short = lambda x: f"{float(f'{x:.3g}'):.6g}"                             # 1390, not 1.39e+03
    said, alike = [], {rule: w for rule, w in report.worst.items() if rule.startswith("distinct") and not report[rule]}
    if alike:
        one, other = (short(norm.inverse(x)) for x in min(alike.values(), key=lambda w: w[-1])[:2])
        who = "" if "distinct, normal" in alike else " to color-blind readers"
        said.append(f"values near {one} and near {other} look alike{who}. Use another map for one of them, or a stretch "
                    'of it, such as ("hearth", .3, 1)')
    for rule in ("lightness direction", "even rate"):
        if not report[rule]:
            value = norm.inverse(report.worst[rule][0])
            part = max(0, np.searchsorted(borders, value, "right") - 1)
            said.append(f"the map from {borders[part]:g} on breaks the rule \"{rule}\" near {short(value)}: wada.optimize() repairs a map")
    return "; ".join(said)
