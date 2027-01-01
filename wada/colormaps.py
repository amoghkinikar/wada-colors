"""Colormaps for heatmaps, guided by groups of colors.

A group sets the hues. Lightness changes at a steady rate and runs on to a proper dark and
pale end, so that equal steps in the data look equal. Five types:

sequential  one group                how much
diverging   two groups, meeting in a neutral middle    above or below a reference
cyclic      the same, with ends that also meet         angle, phase, time of day
joined      two one-way maps with a jump between them  a real border, such as sea and land
isoluminant one group, hue alone, at one lightness     a value laid over shading; see level.py

check() judges any map by what a reader needs, see limits.py. The maps made here aim higher, see aims.py.
"""
from difflib import get_close_matches
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path

import numpy as np

from . import aims
from .aims import BACK, BACK_RELATED, FULL_RANGE, STALL, TRUE, natural
from .color import (chroma, distance, from_hex, hex_to_lab, lab_to_rgb, rgb_to_cam, rgb_to_lab, see_as,
                    strongest)
from .limits import ALIKE, FASTEST, JUMP, LEVEL, LIGHT_RANGE, MIDDLE, NEUTRAL, SEAM, SLOWEST, UNSEEN, VISIONS

TYPES = ("sequential", "diverging", "cyclic", "joined", "isoluminant")
FLAT = .1            # a map with less lightness than this, and more color, is meant to be isoluminant

# A repaired map should not draw rings that the data do not have. Rings come from a hue that rushes, from a sharp turn
# in color and from a stretch that fades to grey and comes back. Good maps stay near or below these
RINGS = 45, 45, .04  # degrees the hue may turn within a fifth of the map, see _rush(); degrees the path through color
                     # may turn from one sixteenth of the map to the next; and how far color strength may fall below
                     # what the map has on both sides of a place
MIDDLE_FADE = .2     # color fades toward the middle of a two-sided map over this part of the map on each side
WAVE = 10            # how widely the lightness of a cyclic map is rounded where it turns, in 256ths of a turn: a sharp
                     # turn is a false line in a field of angles
# What a repair costs, besides how far the colors moved from place to place, on average
HUE_COST = .01       # each degree of hue, so that a map keeps its hues and moves in lightness first
LOST_COST = 3        # color strength that is gone at a lightness
STRAIGHT = .5        # _bend() of a map whose lightness counts as straight already
UNEVEN_STEP = 1.49   # _linear(): the largest part of a map over the average; the guide says at most 1.5 for the named maps
RING_COST = .2       # _rings(): with more, a rainbow gives up its colors to be smooth; with less, it keeps false edges
FADE = .15           # lightness over which a side fades to grey
N = 256
# Color strength. Common good maps reach a CAM16 colorfulness of 25 to 40 and fade toward the pale end.
VIVID = .85          # share of the strongest chroma a screen can show at each lightness and hue
LOUDEST = (32, 28, 24, 20)   # colorfulness limits, tried in turn until every check passes
PALE = .35           # lightness over which color fades toward white
TURNS = (0, 25, -25, 50, -50)  # degrees a side's hue may turn toward its dark or its pale end
REACH = .4           # lightness over which a turn builds up
TURN_COST = .1       # colorfulness a turn must add per degree: hues turn only where the screen
                     # cannot show the own hue strongly, such as dark yellow, which turns olive
OWN = (.05, .06)     # how much a starting color's chroma may drop or rise where the map passes it
EVEN = tuple(k / 100 for k in range(70, 0, -4))     # spacing: the share of color difference, the rest is
                     # lightness. The first that keeps lightness from stalling


# ---------------------------------------------------------------- making the path

def _smooth(y, width):
    k = np.exp(-.5 * (np.arange(-3 * width, 3 * width + 1) / width) ** 2)
    p = 3 * width
    y = np.vstack([2 * y[0] - y[p:0:-1], y, 2 * y[-1] - y[-2:-p - 2:-1]])     # keeps the ends
    return np.stack([np.convolve(y[:, i], k / k.sum(), "valid") for i in range(y.shape[1])], 1)


def _smooth_ring(y, width):
    """As _smooth(), for the colors around a circle."""
    k = np.exp(-.5 * (np.arange(-3 * width, 3 * width + 1) / width) ** 2)
    y = np.concatenate([y[-3 * width:], y, y[:3 * width]])
    return np.stack([np.convolve(y[:, i], k / k.sum(), "valid") for i in range(y.shape[1])], 1)


def _side(colors, dark, light, fade, width):
    """From dark to light through a group of colors, as lab, with perfectly steady lightness.
    `fade` is the share of color strength left at the dark and the light end."""
    lab = hex_to_lab(colors)
    lab = lab[lab[:, 0].argsort()]
    stops = []                                  # colors of about the same lightness count as one
    for c in lab:
        if stops and c[0] - stops[-1][0][0] < .06:
            stops[-1].append(c)
        else:
            stops.append([c])
    stops = [np.mean(s, 0) for s in stops]
    L, ab = [s[0] for s in stops], [s[1:] for s in stops]
    if L[0] > dark + .02:
        ab.insert(0, ab[0] * (fade[0] + (1 - fade[0]) * max(0, 1 - (L[0] - dark) / .35)))
        L.insert(0, dark)
    if L[-1] < light - .02:
        ab.append(ab[-1] * (fade[1] + (1 - fade[1]) * max(0, 1 - (light - L[-1]) / .15) / 2))
        L.append(light)
    t = np.linspace(dark, light, N)
    path = np.stack([np.interp(t, L, [c[i] for c in ab]) for i in (0, 1)], 1)
    return np.c_[t, _smooth(path, width)]


def _stops(colors):
    """Colors sorted by lightness; those of about the same lightness count as one."""
    lab = hex_to_lab(colors)
    lab = lab[lab[:, 0].argsort()]
    stops = []
    for c in lab:
        if stops and c[0] - stops[-1][0][0] < .06:
            stops[-1].append(c)
        else:
            stops.append([c])
    return np.array([np.mean(s, 0) for s in stops])


def _colorful(lab):
    return np.hypot(*rgb_to_cam(lab_to_rgb(lab))[..., 1:].T)


def _vivid_side(colors, dark, light, loudest, turn=(0, 0), width=14):
    """From dark to light through a group of colors, with steady lightness and strong color: a share
    of what the screen can show at each lightness and hue, up to a colorfulness of `loudest`. The hue
    passes through the group's colors and turns by `turn` degrees toward the dark and the pale end.
    Kept, as a search for a partner group builds the same side of the given group again each time."""
    try:
        out = _vivid_side_kept(tuple(colors), dark, light, loudest, tuple(turn), width)
    except TypeError:                                   # colors that cannot be kept, such as arrays
        return _vivid_side_new(colors, dark, light, loudest, turn, width)
    return None if out is None else out.copy()        # callers change sides in place


@lru_cache(maxsize=2048)
def _vivid_side_kept(colors, dark, light, loudest, turn, width):
    return _vivid_side_new(colors, dark, light, loudest, turn, width)


def _vivid_side_new(colors, dark, light, loudest, turn=(0, 0), width=14):
    stops = _stops(colors)
    stops = stops[chroma(stops) >= .03]                 # greys have no hue
    if not len(stops):
        return None
    t = np.linspace(dark, light, N)
    L, h = stops[:, 0], np.unwrap(np.arctan2(stops[:, 2], stops[:, 1]))
    hue = (np.interp(t, L, h) + np.radians(turn[0]) * np.clip((L[0] - t) / REACH, 0, 1)
           + np.radians(turn[1]) * np.clip((t - L[-1]) / REACH, 0, 1))
    C = VIVID * strongest(t, hue) * np.clip((1 - t) / PALE, 0, 1) ** .7
    for _ in range(2):
        C *= np.minimum(1, loudest / np.maximum(_colorful(np.c_[t, C * np.cos(hue), C * np.sin(hue)]), 1e-6))
    for c in hex_to_lab(colors):                        # the map passes close to each color
        far = .4 * abs(t - c[0])
        C = np.clip(C, chroma(c) - OWN[0] - far, chroma(c) + OWN[1] + far)
    C, hue = _smooth(np.c_[C, hue], width).T
    return np.c_[t, C * np.cos(hue), C * np.sin(hue)]


def _start(L):
    """Where a cyclic map is repaired from: its own start if that is about its darkest or its palest place, else its
    darkest place. A circle has no start of its own."""
    return 0 if min(L[0] - L.min(), L.max() - L[0]) < .02 else int(L[:-1].argmin())


def _turned(x, k):
    """The same cyclic map, started k places further on."""
    if not k:
        return x
    x = np.roll(x[:-1], -k, 0)
    return np.vstack([x, x[:1]])


def _places(margins, by):
    """Margins of a turned map, with their places on the map as it was."""
    return {k: (*sorted((x + by) % 1 for x in w[:-1]), w[-1]) for k, w in margins.items()}


def _cuts(lab, type):
    """The parts of a map that are walked evenly: (first, last) index of each."""
    n = len(lab)
    if type == "joined":
        return [(0, n // 2 - 1), (n // 2, n - 1)]
    if type == "sequential":
        return [(0, n - 1)]
    c = int(abs(lab[:, 0] - lab[0, 0]).argmax())
    return [(0, c), (c, n - 1)]


def _even(lab, type, n=N, least=STALL):
    """The same colors in the same order, placed so that equal steps look equal: by CAM16-UCS color
    difference with a share of EVEN, and by lightness with the rest. Where color changes fast, as from
    orange to pink, spacing by color alone makes lightness stall; the share of color is then lowered until
    lightness keeps at least `least` of its average rate."""
    cam = rgb_to_cam(lab_to_rgb(lab))
    cuts = _cuts(lab, type)
    best = None
    for w in EVEN:
        out = _spaced(lab, cam, cuts, type, w, n)
        seen = rgb_to_lab(lab_to_rgb(out).round())              # as on a screen, which is what check() judges
        slowest = min(aims.slowest(seen[a:b + 1, 0]) for a, b in _cuts(seen, type))
        if best is None or slowest > best[0] + .02:
            best = slowest, out
        if slowest >= least:
            break
    return best[1]


def _spaced(lab, cam, cuts, type, w, n):
    out = []
    for k, (a, b) in enumerate(cuts):
        size = n // len(cuts) + (k < n % len(cuts)) + (k > 0 and type in ("diverging", "cyclic"))
        d = distance(cam[a + 1:b + 1], cam[a:b]) + 1e-9
        l = abs(np.diff(cam[a:b + 1, 0])) + 1e-9
        v = np.r_[0, np.cumsum(w * d / d.sum() + (1 - w) * l / l.sum())]
        at = np.interp(np.linspace(0, v[-1], size), v, np.arange(a, b + 1))
        part = np.stack([np.interp(at, np.arange(len(lab)), lab[:, i]) for i in range(3)], 1)
        out.append(part[1:] if k > 0 and type in ("diverging", "cyclic") else part)
    return np.concatenate(out)


def _to_grey(side, at):
    """Let a side lose its color over the last bit of lightness before `at`."""
    side[:, 1:] *= np.clip(abs(side[:, 0] - at) / FADE, 0, 1)[:, None]
    return side


def _resample(lab, n=N):
    i = np.linspace(0, len(lab) - 1, n)
    return np.stack([np.interp(i, np.arange(len(lab)), lab[:, j]) for j in range(3)], 1)


def _aim(lab, focus):
    """Full color strength inside `focus`, a range from 0 to 1, and quiet elsewhere."""
    t = np.linspace(0, 1, len(lab))
    outside = np.maximum(focus[0] - t, t - focus[1])
    lab[:, 1:] *= (1 - .75 * np.clip(outside / .2 + .25, 0, 1))[:, None]
    return lab


def path(groups, type, background="white", focus=None, width=14, strength=1, loudest=None, turns=None, spaced=True, span=None):
    """The map as an (N, 3) lab array. See `colormap` for the meaning of each argument. With
    `loudest`, a colorfulness limit, the colors are strong and each group's hue turns by
    `turns[k]` degrees toward its dark and pale end; without, they are as strong as the group's. `span` is the
    lightness of a one-way map, (darkest, palest), instead of nearly all there is."""
    from . import library
    white = background == "white" or background != "black" and library._light(background)
    turns = turns or [(0, 0)] * len(groups)
    page = hex_to_lab([library._background(background)])[0, 0]
    # The end nearest the page stops short of it, as .96 does on white: on a grey page the lowest
    # values (or a diverging map's middle) are never lighter than the page, so they never look like holes
    near = (lambda L: min(L, page - .04)) if white else (lambda L: max(L, page + .04))

    def side(k, dark, light, fade):
        if loudest:
            out = _vivid_side(groups[k], dark, light, loudest, turns[k], width)
            if out is not None:
                return out
        return _side(groups[k], dark, light, fade, width)

    if type == "sequential":
        dark, light = span or ((.15, near(.96)) if white else (near(.15), .96))
        lab = side(0, dark, light, (.45, .12))                  # from dark to light on every page
    elif type == "joined":
        lab = np.r_[side(0, .15, .88, (.6, .4))[::2], side(1, .30, .96, (.8, .1))[::2]]
    elif type == "diverging" and white:
        middle = near(.96)                                      # each side keeps its length on white,
        end = max(.15, min(.25, middle - .71))                  # as far as the dark end allows
        a, b = (_to_grey(side(k, end, middle, (.75, 0)), middle) for k in (0, 1))
        lab = np.r_[a, b[::-1][1:]]
    elif type == "diverging":
        middle = near(.12)                                      # and on black
        end = min(.96, max(.85, middle + .73))
        a, b = (_to_grey(side(k, middle, end, (0, .6)), middle) for k in (0, 1))
        lab = np.r_[a[::-1], b[1:]]
    else:
        a, b = (_to_grey(_to_grey(side(k, .2, .95, (1, 0)), .2), .95) for k in (0, 1))
        lab = np.r_[a[::-1], b[1:]] if white else np.r_[a, b[::-1][1:]]
    if not spaced:
        return lab * [1, strength, strength]
    lab = _even(lab * [1, strength, strength], type)
    return _aim(lab, focus) if focus else lab


# ---------------------------------------------------------------- the rules of check(); their numbers are in limits.py

def _extremes(L, unseen=UNSEEN):
    """Where lightness reverses, as indices, and the largest step back that is too small to count, with
    its index. Steps back of up to `unseen` are invisible."""
    turns, way, ext, at, back, where = [], 0, L[0], 0, 0., 0
    for i, v in enumerate(L):
        d = v - ext
        if way == 0:
            if abs(d) > unseen:
                way, ext, at = np.sign(d), v, i
        elif d * way > 0:
            ext, at = v, i
        elif d * way < -unseen:
            turns.append(at)
            way, ext, at = -way, v, i
        elif -d * way > back:
            back, where = -d * way, i
    return turns, at, back, where


def _turns(L, unseen=UNSEEN):
    """Where lightness reverses, from 0 to 1."""
    return [at / (len(L) - 1) for at in _extremes(L, unseen)[0]]


def _direction(L, least, most, unseen=UNSEEN):
    """(place, margin) of the rule that lightness goes one way, then the other, `least` to `most` times
    in all. Too many: `unseen` over the largest stretch that must be smoothed away, smallest first, to be
    left with `most`, at the turn where it starts. Too few: the largest step back over `unseen`, so a map
    with no turn at all gets 0. Right: `unseen` over the largest step back."""
    turns, last, back, where = _extremes(L, unseen)
    ends = [0, *turns, last]
    place = lambda i: i / (len(L) - 1)
    worst = None
    while len(ends) - 1 > most:
        sizes = abs(np.diff(np.asarray(L)[ends]))
        inside = range(1, len(sizes) - 1) if len(sizes) - 2 >= least else ()    # this joins its neighbors
        k = min((0, len(sizes) - 1, *inside), key=lambda k: sizes[k])
        if worst is None or sizes[k] > worst[0]:
            worst = sizes[k], ends[max(k, 1)]
        ends = ends[1:] if k == 0 else ends[:-1] if k == len(sizes) - 1 else ends[:k] + ends[k + 2:]
    if worst:
        return place(worst[1]), unseen / worst[0]
    if len(ends) - 1 < least:
        return place(where), back / unseen
    return place(where), _over(unseen, back)


def _over(limit, measured):
    """A margin for a rule that allows at most `limit`: infinite when nothing, or under a thousandth of the
    limit, was measured."""
    return limit / measured if measured > limit / 1000 else np.inf


def _middle(lab, unseen=UNSEEN):
    """Where the middle of a two-sided map is, from 0 to 1: lightness turns once, near the middle, and the color is
    nearly grey there, which tells such a map from a rainbow. None for any other map."""
    t = _turns(lab[:, 0], unseen)
    if len(t) != 1 or not abs(t[0] - .5) < MIDDLE:
        return None
    return t[0] if chroma(lab[int(t[0] * (len(lab) - 1) + .5)]) < NEUTRAL else None


def _pick(rgb, n):
    return rgb[np.linspace(0, len(rgb) - 1, n).round().astype(int)]


def _steps(lab):
    return distance(lab[1:], lab[:-1])


def _rate(rgb, type):
    """(place, margin) of the rule that color changes at an even rate: a sixteenth of the map that is too fast looks
    like an edge, and an eighth that is too slow like a ring. The slow one is measured along the path, as a map may turn
    there."""
    lab = rgb_to_lab(rgb)
    n = len(lab) - 1
    ring = lambda x, more: np.concatenate([x, x[:more]]) if type == "cyclic" else x
    w = max(1, n // 16)
    fast = ring(lab[:-1], w + 1) if type == "cyclic" else lab
    fast = distance(fast[w:], fast[:-w])
    e = max(1, n // 8)
    steps = _steps(lab)
    slow = np.convolve(ring(steps, e - 1), np.ones(e) / e, "valid")
    if not steps.mean() > 0:
        return .5, 0.
    i, k = int(fast.argmax()), int(slow.argmin())
    return min((((i + w / 2) / n) % 1, float(FASTEST * fast.mean() / fast[i])),
               (((k + e / 2) / n) % 1, float(slow[k] / steps.mean() / SLOWEST)), key=lambda r: r[1])


def _distinct(rgb, type, visions, middle=None):
    """{rule: (place, place, margin)}: which two places of a map, a fifth of it apart or more, look most alike to each
    kind of vision. Around the `middle` of a two-sided map both sides are pale, or dark, so one of the two must be that
    far from it. 41 places are compared. Which ones they are makes a small difference, so the best of several choices
    counts."""
    n = len(rgb) - 1
    at = np.linspace(0, n, 41).round().astype(int)
    if type == "cyclic":
        at = at + np.arange(-(-n // 40))[:, None]
        at = np.where(at > n, at - n, at)
    else:
        at = np.array([at, n - at[::-1]])
    i, j = np.triu_indices(41, 8)
    if type == "cyclic":
        keep = 40 - (j - i) >= 8                                # the short way round
        i, j = i[keep], j[keep]
    elif middle is not None:
        keep = np.maximum(middle * 40 - i, j - middle * 40) >= 8
        i, j = i[keep], j[keep]
    out = {}
    for v in visions:
        seen = rgb_to_lab(see_as(rgb, v))
        far = distance(seen[at[:, i]], seen[at[:, j]])
        row = int(far.min(1).argmax())
        k = int(far[row].argmin())
        out[f"distinct, {v}"] = *(float(x) for x in sorted((at[row, i[k]] / n, at[row, j[k]] / n))), float(far[row, k] / ALIKE)
    return out


def type_of(rgb):
    """The type a map looks like: cyclic, isoluminant, diverging or sequential."""
    lab = rgb_to_lab(_resample(rgb, 65))
    if distance(lab[0], lab[-1]) < SEAM and np.ptp(lab, axis=0).max() > .1:
        return "cyclic"
    if np.ptp(lab[:, 0]) < FLAT < np.ptp(lab, axis=0).max():
        return "isoluminant"
    return "diverging" if _middle(lab) is not None else "sequential"


def _flat_ring(rgb):
    """Whether a cyclic map has one lightness all round, as `ceedee`. Like an isoluminant map, it is judged for typical vision only."""
    return bool(np.ptp(rgb_to_lab(_resample(rgb, 65))[:, 0]) <= LEVEL)


def _passed(margins):
    return {k: bool(w[-1] >= 1) for k, w in margins.items()}


def _broken(rgb, type, visions=VISIONS, turns=1):
    """The rules that a map breaks."""
    return [rule for rule, ok in _passed(_judged(rgb, type, visions, turns)).items() if not ok]


def _judged(rgb, type=None, visions=VISIONS, turns=1):
    """{rule: (place, margin) or (place, place, margin)} for a finished map, (n, 3) sRGB: where on the map, from 0 to 1,
    each rule is met least well, and what was measured there divided by its limit. 1 is just enough."""
    type = type or type_of(rgb)
    if turns > 1:
        return _judged_turns(rgb, turns, visions)
    if flat := type == "cyclic" and _flat_ring(rgb):
        visions = visions[:1]
    if type == "joined":
        sides = zip((rgb[:len(rgb) // 2], rgb[len(rgb) // 2:]), _side_types(rgb))
        return _both(*(_judged(side, t, visions) for side, t in sides)) | _border(rgb, visions)
    if type == "cyclic" and (k := int(rgb_to_lab(rgb)[:-1, 0].argmin())):       # from its darkest place
        out = _places(_judged(_turned(rgb, k), type, visions), k / (len(rgb) - 1))
        return out | {"no seam": (0., 1., _over(SEAM, float(distance(*rgb_to_lab(rgb[[0, -1]])))))}
    lab, out, middle = rgb_to_lab(_resample(rgb, 65)), {}, None
    L = lab[:, 0]
    if type == "isoluminant":
        visions = visions[:1]                               # color-blind readers see too little of any such map; see level.py
        out["constant lightness"] = *sorted((int(L.argmin()) / 64, int(L.argmax()) / 64)), _over(LEVEL, float(np.ptp(L)))
    elif type == "cyclic":
        if flat:
            out["constant lightness"] = *sorted((int(L.argmin()) / 64, int(L.argmax()) / 64)), _over(LEVEL, float(np.ptp(L)))
        else:
            place, margin = _direction(np.tile(L[:-1], 2), 0, 5)    # at most one dark and one light place
            out["lightness direction"] = place * 127 / 64 % 1, margin
        out["no seam"] = 0., 1., _over(SEAM, float(distance(lab[0], lab[-1])))
    else:
        out["lightness range"] = *sorted((int(L.argmin()) / 64, int(L.argmax()) / 64)), float(np.ptp(L) / LIGHT_RANGE)
        out["lightness direction"] = _direction(L, 1, 1) if type == "sequential" else _direction(L, 2, 2)
        if type == "diverging":
            if len(t := _turns(L)) == 1:
                middle = t[0]
                out["lightness direction"] = _worse(out["lightness direction"], (middle, _over(MIDDLE, abs(middle - .5))))
            place = .5 if middle is None else middle
            out["neutral middle"] = place, _over(NEUTRAL, float(chroma(lab[int(place * 64 + .5)])))
    out["even rate"] = _rate(rgb, type)
    return out | _distinct(rgb, type, visions, middle)


MOST_TURNS = 6
SAME_ENDS = .2          # several turns: they meet at about the same lightness; hsv has three waves that do not
MEET = .125             # several turns: how near the place where they all meet, in turns, two places may look alike


def turns_of(cmap, turns=None):
    """How many turns one cycle of a map makes: `turns` if given, else the map's own `turns`, else what its lightness
    says. A map of two turns, for values that repeat after 4 pi, gets light and dark twice, evenly."""
    if turns is None:
        turns = getattr(cmap, "turns", None)
    if turns is not None:
        if isinstance(turns, bool) or not isinstance(turns, (int, float, np.number)) or not 1 <= turns <= MOST_TURNS or turns != int(turns):
            raise ValueError(f"turns is how often the angle goes round in one cycle of the map, 1 to {MOST_TURNS}, not {turns!r}")
        return int(turns)
    lab = rgb_to_lab(_array(cmap, 241))                         # 240 steps: as many for each turn of 2, 3 or 4
    if distance(lab[0], lab[-1]) > SEAM or _once(lab[:-1, 0]):
        return 1
    for n in (2, 3, 4):
        for k in _meetings(lab, n):
            each = _turned(lab, k)[:-1, 0].reshape(n, -1)
            if all(map(_once, each)) and np.ptp(each[:, 0]) < SAME_ENDS:
                return n
    return 1


def _once(L):
    """Whether the lightness around a circle makes one clear wave, dark to pale and back."""
    L = np.roll(L, -int(L.argmin()))
    return bool(np.ptp(L) >= LIGHT_RANGE and _direction(np.tile(L, 2), 4, 5, aims.UNSEEN)[1] >= 1)


def _meetings(lab, turns):
    """The two places in a turn where the turns of a cycle may follow on each other: where they are darkest, such as a
    shared black, and where they are palest."""
    L = lab[:-1, 0].reshape(turns, -1).mean(0)
    return int(L.argmin()), int(L.argmax())


def _judged_turns(rgb, turns, visions=VISIONS):
    """As _judged(), for a cycle of several turns. The better of the two places where they may meet counts, as a circle
    has no start of its own."""
    dark, pale = _meetings(rgb_to_lab(rgb), turns)
    worst, out = lambda margins: min(w[-1] for w in margins.values()), _judged_from(dark, rgb, turns, visions)
    return out if worst(out) >= 1 else max(out, _judged_from(pale, rgb, turns, visions), key=worst)


def _judged_from(k, rgb, turns, visions=VISIONS):
    """The margins of a cycle of several turns that meet at the place `k`: each turn as a map of its own, by the one
    that meets a rule least well, and no color may be taken for one elsewhere on the cycle, but near the place where all
    turns meet. A turn that ends in the color it starts with is a circle; one that ends in another color is only
    two-sided."""
    whole, out = len(rgb) - 1, {}
    ring, n = _turned(rgb, k), whole // turns
    for i in range(turns):
        part = ring[i * n:(i + 1) * n + 1]
        closed = distance(*rgb_to_lab(part[[0, -1]])) < ALIKE
        if closed:
            part = np.vstack([part[:-1], part[:1]])
        margins = _judged(part, "cyclic" if closed else "diverging", visions)
        margins.pop("neutral middle", None)                             # the middle of a turn is no middle value
        for rule, w in margins.items():
            w = *sorted(((i + x) / turns + k / whole) % 1 for x in w[:-1]), w[-1]
            out[rule] = _worse(out.get(rule, w), w)
    out["no seam"] = 0., 1., _over(SEAM, float(distance(*rgb_to_lab(rgb[[0, -1]]))))
    at = (np.arange(40) * n / 40).round().astype(int)                   # the same 40 places in each turn, either way
    at = np.array([(np.arange(turns)[:, None] * n + a).ravel() for a in (at, (n - at[-np.arange(40)]) % n)])
    t = np.arange(40 * turns) / 40                                      # in turns
    i, j = np.triu_indices(len(t), 1)
    edge = np.minimum(t % 1, 1 - t % 1)
    use = (np.minimum(t[j] - t[i], turns - t[j] + t[i]) >= 8 / 40 - 1e-9) & (np.maximum(edge[i], edge[j]) >= MEET)
    i, j = i[use], j[use]
    for v in visions:
        seen = rgb_to_lab(see_as(ring, v))
        far = distance(seen[at[:, i]], seen[at[:, j]])
        row = int(far.min(1).argmax())
        m = int(far[row].argmin())
        out[f"distinct, {v}"] = *sorted(float((t[x[m]] / turns + k / whole) % 1) for x in (i, j)), float(far[row, m] / ALIKE)
    return out


def _side_types(rgb):
    """What the two sides of a joined map are: loops, whose ends meet, or one-way maps."""
    half = len(rgb) // 2
    return tuple("cyclic" if type_of(side) == "cyclic" else "sequential" for side in (rgb[:half], rgb[half:]))


def _border(rgb, visions):
    """The rules about the two sides of a joined map: the border between them shows, unless one is a loop, which has no
    value next to the other map's, and no color of one can be taken for one of the other."""
    half, out = len(rgb) // 2, {}
    if "cyclic" not in _side_types(rgb):
        out["clear border"] = .5, min(float(distance(*rgb_to_lab(see_as(rgb[half - 1:half + 1], v)))) for v in visions) / JUMP
    low, high = _resample(rgb[:half], 21), _resample(rgb[half:], 21)
    far = np.min([distance(rgb_to_lab(see_as(low, v))[:, None], rgb_to_lab(see_as(high, v))[None]) for v in visions], 0)
    i, j = np.unravel_index(far.argmin(), far.shape)
    return out | {"sides differ": (int(i) / 40, .5 + int(j) / 40, float(far[i, j] / ALIKE))}


def _both(one, other):
    """The rules of the two sides of a joined map, each by the side that meets it least well."""
    one, other = {k: _moved(w, 0) for k, w in one.items()}, {k: _moved(w, .5) for k, w in other.items()}
    return {k: _worse(one.get(k, other.get(k)), other.get(k, one.get(k))) for k in one | other}


def _worse(a, b):
    return a if a[-1] <= b[-1] else b


def _moved(w, start):
    """A place on one half of a map as one on the whole of it."""
    return *(start + x / 2 for x in w[:-1]), w[-1]


def _rows(table):
    """Colors from a table of numbers, 0 to 1 or 0 to 255, as (n, 3) from 0 to 1."""
    table = np.asarray(table, float)
    if table.ndim != 2 or table.shape[1] not in (3, 4) or len(table) < 2:
        raise ValueError("a colormap made of numbers needs one row of red, green and blue per color")
    if not np.isfinite(table).all() or table.min() < 0 or table.max() > 255:
        raise ValueError("the colors of a colormap must be numbers from 0 to 1, or from 0 to 255")
    return table[:, :3] / (255 if table.max() > 1 else 1)


def _color(c):
    """Red, green and blue from 0 to 1 of one color in any form; see library.color()."""
    from . import library
    return tuple(from_hex(library.color(c)) / 255)


def as_cmap(source):
    """A matplotlib colormap from anything that describes one: a colormap, its name, a list of
    colors, a table of numbers, or a text file with such a table. Colors in a list are blended."""
    import matplotlib as mpl
    from matplotlib.colors import Colormap, LinearSegmentedColormap
    if isinstance(source, Colormap):
        return source
    name = "colormap"
    if isinstance(source, (str, Path)):
        if isinstance(source, str) and source in set(mpl.colormaps):
            return mpl.colormaps[source]
        file = Path(source)
        if not file.is_file():
            near = get_close_matches(str(source), list(mpl.colormaps), 3)
            raise ValueError(f"no colormap or file called {str(source)!r}"
                             + (f". Did you mean {' or '.join(near)}?" if near else ".")
                             + " If it comes from another package, import that first or pass the colormap itself")
        name = file.stem
        try:
            source = np.loadtxt(file, delimiter="," if "," in file.read_text(encoding="utf-8") else None, ndmin=2)
        except ValueError:
            raise ValueError(f"{file} is not a plain table of red, green and blue") from None
    if not hasattr(source, "__len__"):
        raise ValueError(f"a colormap is a name, a file, a list of colors or a colormap of matplotlib, not {source!r}")
    if isinstance(source, np.ndarray) or len(source) and not any(isinstance(c, str) for c in source):
        rows = _rows(source)
    else:
        rows = [_color(c) for c in source]
    if len(rows) < 2:
        raise ValueError("a colormap needs at least two colors")
    return LinearSegmentedColormap.from_list(name, rows, N=max(N, len(rows)))


def _array(cmap, n=N):
    return as_cmap(cmap)(np.linspace(0, 1, n))[:, :3] * 255


def _array_of(cmap, turns):
    """The colors of a map, with as many for each of its turns as a map of one turn has."""
    return _array(cmap, turns * (N - 1) + 1)


PICTURES = {".svg", ".pdf", ".eps", ".png", ".jpg", ".jpeg", ".tif", ".tiff"}
SET_OPTIONS = {"background": "white", "use": "any", "grey": False, "avoid": None, "keep": (), "hue": 20,
               "contrast": None, "touching": None, "families": None, "fewest": False}


def _set_options(given):
    if bad := [k for k, v in given.items() if v != SET_OPTIONS[k]]:
        raise ValueError(f"{bad[0]} is for a set of colors, not a colormap. For separate colors, pass "
                         "a dict {name: color} or type=\"categorical\"")


def check(cmap, type=None, *, background=None, use="any", grey=False, avoid=None, colorblind=True,
          contrast=None, touching=None, names=None, turns=None):
    """Test any colormap, a set of separate colors, or a finished figure. Returns {rule: passed}.

    Takes a matplotlib colormap or its name, also from another package, a list of colors, a
    table of red, green and blue (0 to 1 or 0 to 255), or a text file with such a table.
    A map is not judged against a page, so `background` changes nothing for it.

    "joined" maps must be named, as they look like faulty ones: check(m, "joined"). Those that wada made are known,
    also from heatmap(border=) and join().
    Each half is judged by itself, as a loop where its ends meet, and "sides differ" asks that no color of one
    half can be taken for one of the other.
    The shades of sweep(center=) color lines, so they stay milder than a heatmap. For them, "sides differ" asks that the
    two ends can be told apart, in place of the rules about the range of lightness and about distinct colors.
    A cyclic map may make several turns, for values that repeat after 4 pi, say: dark to pale and back twice.
    `turns` says how many; without it, `m.turns` does if you have set that, else it is seen from the lightness.
    Each turn is judged as a cyclic map of its own, and no color of one turn may be taken for one of another,
    but next to the place where they all meet, such as a shared black.
    The result also has `worst`: for each rule, where on the map it is met least well, from 0 to 1, and
    the margin there: {"distinct, deutan": (first, second, margin), "even rate": (place, margin), ...}. 1 is
    just enough, and infinite means that nothing counts against the map.

    A set of separate colors is a dict {name: color}, a short matplotlib list such as "tab10", a
    Combination, or a list with type="categorical". Every two colors must be apart for typical vision
    and, unless colorblind=False, for readers who confuse red and green. These options add rules, as in
    optimize(): background (white if not given), use, grey, contrast and avoid. `use` and `contrast` can
    also differ between the colors, as {name: value, "rest": value}, so that one check covers fills, small
    marks and text together: use={"Ours, held": "areas", "Muted": "text", "rest": "lines"}. Colors are not
    compared where their shape tells them apart: text is compared with other text only, and use="guides",
    for axes, gridlines and borders, with nothing.
    The result also has `worst`: for each rule, the closest pair or weakest color and its margin,
    which is what was measured divided by the limit (wada.LIMITS): 1 is just enough, 2 twice the
    limit. `failures` has all that fail, not only the worst: {rule: [(first, second, margin), ...]}.
    Also `lightness` (L*, 0 to 100) and `contrast` with the page. A see-through color, such as "#d93a2f80" or
    ("#d93a2f", .5), is judged as it looks on the page.

    `touching` is for many groups, of which only some lie next to each other: the pairs that do, as for
    palette(), or the palette itself. Only these need the full distance; other pairs may come closer, to
    half of it, as long as they are not alike. Colors that are not in it stay clear of all.
    `names` is for a figure: {name: color}, or a palette, so that the report says "Treg" where the figure only
    knows "#1c4286". Labels of the figure come first, and a palette in `touching` gives its names too.

    A matplotlib figure is checked whole: the colormaps of its images, and every color in it, each judged as
    what it is drawn as (text, lines and small markers as lines, fills and bars as areas), as it shows on the
    page of its plot. Colors must be apart where they meet: in one plot, with its insets and the second axis of
    twinx(), and in one legend. The band around a line, or another see-through copy of a color, belongs to that
    color and only has to be seen on the page. Lines that a colorbar explains, as with sweep(), are not compared.
    A mark on a map or a picture is judged by the cells beneath it: at most a fifth of it may look like them, and
    a marker's edge or a halo (patheffects.withStroke) stands out for the mark it surrounds. A label on a bar or
    another fill, or in a cell of a table, is read against that fill. Grey cells only have to be seen on the page. The page and the uses come from the figure; grey, colorblind, contrast
    and touching apply, and contrast= can ask more of text than 4.5:1, not less. `background` is the page behind a
    see-through figure, and is not used behind one with a color of its own. `colors` lists what was read, without
    the labels on fills. Text on a map's cells is left to text_color(). It warns when separate colors shown as an
    image, such as a bar of groups beside a heatmap, look like colors of another map in the figure.
    """
    from matplotlib.figure import Figure
    from . import sets
    from .preview import needs_figure
    needs_figure("check", cmap)
    if isinstance(cmap, (str, Path)) and Path(cmap).suffix.lower() in PICTURES:
        raise ValueError(f"check() reads the colors of a matplotlib figure, not of a finished file such as {Path(cmap).name}: "
                         "check(fig) before you save it, or look at preview('figure.png')")
    if isinstance(cmap, Figure):
        from .preview import check_figure
        return check_figure(cmap, grey, colorblind, contrast, background, touching, names)
    if sets.is_set(cmap, type):
        return sets.check_set(cmap, "white" if background is None else background, use, grey, avoid, colorblind, contrast,
                              touching)
    _set_options({"use": use, "grey": grey, "avoid": avoid, "contrast": contrast, "touching": touching})
    if type not in (None, *TYPES):
        raise ValueError(f"type must be one of {', '.join(TYPES)}, not {type!r}")
    if isinstance(cmap, (str, Path)):           # a name or a file: the map itself knows whether it is joined or has a highlight
        cmap = as_cmap(cmap)
    rgb = _array(cmap)
    inserted = getattr(cmap, "inserted", None)
    if type is None and hasattr(cmap, "places"):            # from join({value: map})
        from .parts import judged
        return _reported(judged(_array(cmap, cmap.N), cmap.places, VISIONS if colorblind else VISIONS[:1]), "parts")
    lines = type is None and getattr(cmap, "for_lines", False)
    type = type or ("joined" if _is_joined(cmap) else "cyclic" if turns else type_of(_array(cmap.base) if inserted else rgb))
    if type != "cyclic" and turns:
        raise ValueError(f'turns is for cyclic maps, not for type="{type}"')
    turns = turns_of(cmap, turns) if type == "cyclic" else 1
    rgb = _array_of(cmap, turns) if turns > 1 else rgb
    visions = VISIONS if colorblind else VISIONS[:1]
    margins = _judged(rgb, type, visions, turns)
    if inserted:                    # a highlight, from insert(): it is meant to begin abruptly
        from .insert import _seen
        around = _array_of(cmap.base, turns) if turns > 1 else _array(cmap.base)
        margins |= {"even rate": _judged(around, type, visions, turns)["even rate"]} | _seen(around, rgb, inserted, visions)
    if lines:                       # from sweep(center=)
        from .sweep import _apart
        margins = {rule: w for rule, w in margins.items() if rule != "lightness range" and not rule.startswith("distinct")}
        margins["sides differ"] = 0., 1., float(_apart(rgb[:1], rgb[-1:], colorblind)[0])
    return _reported(margins, type, turns)


def _is_joined(cmap):
    """Whether wada made this map with a border in it, by join(), colormap("joined") or heatmap(border=)."""
    return hasattr(cmap, "parts") or getattr(cmap, "type", None) == "joined"


def _reported(margins, type, turns=1):
    out = MapCheck(_passed(margins))
    out.worst = {rule: (*(round(float(x), 3) for x in w[:-1]), _rounded(float(w[-1]))) for rule, w in margins.items()}
    out.type, out.turns = type, turns
    return out


class MapCheck(dict):
    """{rule: passed} for a colormap, with the numbers behind it:

    worst       {rule: (place, margin)}, or (place, place, margin) for a rule about two places: where on the
                map the rule is met least well, from 0 to 1, and the margin, so w[-1] is always the margin;
                1 is just enough. It is infinite when nothing counts against the map, as for a rule that
                does not apply
    type        what the map was judged as: sequential, diverging, cyclic, joined,
                isoluminant or parts, for maps joined at values
    turns       how many turns a cyclic map was judged to make; 1 for all others
    """

    def __repr__(self):
        return "\n".join([f"{'pass' if ok else 'FAIL'}  {rule}{_where(self.worst[rule])}"
                          for rule, ok in self.items()] +
                         [f"type: {self.type}" + (f", {self.turns} turns" if self.turns > 1 else "")] +
                         ["note: values are shown by hue alone, so color-blind readers may not be able to read this map"] * ("constant lightness" in self))


def _rounded(margin):
    """To three decimals, but never up to 1 for a rule that fails."""
    return round(margin, 3) if margin >= 1 else min(round(margin, 3), .999)


def _where(w):
    """The place on a map and the margin of a rule, for its line in a report; nothing if infinite."""
    return f": at {' and '.join(f'{x:.2f}' for x in w[:-1])} of the map, {w[-1]:.2f}" if np.isfinite(w[-1]) else ""


# ---------------------------------------------------------------- repairing maps from elsewhere

def _rush(lab, part=.2, full=.1):
    """The most degrees the hue turns within `part` of a map: in full where the color has a chroma of `full`, less
    where it is weaker, and not at all near grey, where a turn is not seen."""
    C, h = chroma(lab), np.arctan2(lab[:, 2], lab[:, 1])
    turn = np.degrees(abs((np.diff(h) + np.pi) % (2 * np.pi) - np.pi))
    seen = np.minimum(1, np.minimum(C[1:], C[:-1]) / full)
    so_far = np.r_[0, np.cumsum(turn * np.where(seen < .3, 0, seen))]
    k = int(part * len(lab))
    return float((so_far[k:] - so_far[:-k]).max())


def _rings(lab, type):
    """How much a map draws rings on smooth data: 0 for none, else how far it goes beyond the limits in RINGS in all,
    each as a share of its limit. The way around a circle has to turn through more hues, so there the rush is not
    counted."""
    n, k, out = len(lab), len(lab) // 16, 0
    if type == "cyclic":
        lab = _turned(lab, _start(lab[:, 0]))
    for a, b in _cuts(lab, type):
        side = lab[a:b + 1]
        if len(side) < 3 * k:
            continue
        C = chroma(side)
        dip = float((np.minimum(np.maximum.accumulate(C), np.maximum.accumulate(C[::-1])[::-1]) - C).max())
        step = (side[k:] - side[:-k]) * [1, 2, 2]                 # as look() weighs lightness and color
        step /= np.maximum(np.linalg.norm(step, axis=1), 1e-9)[:, None]
        turn = float(np.degrees(np.arccos(np.clip((step[:-k] * step[k:]).sum(1), -1, 1))).max())
        rush = 0 if type == "cyclic" else _rush(side, min(.9, .2 * n / len(side)))
        out += sum(max(0, x / most - 1) for x, most in zip((rush, turn, dip), RINGS))
    return out


def _lost(original, lab):
    """Color strength, in look units, that the original has at a lightness and the repair no longer
    offers anywhere near that lightness, on average."""
    near = np.abs(original[:, 0, None] - lab[None, :, 0]) < .02
    return 2 * float(np.maximum(chroma(original) - np.where(near, chroma(lab)[None], 0).max(1), 0).mean())


def _hue_drift(a, b):
    """Degrees between the hues at the same places of two maps, on average, as far as both have color there."""
    C = np.minimum(chroma(a), chroma(b))
    h = np.degrees(np.arctan2(a[:, 2], a[:, 1]) - np.arctan2(b[:, 2], b[:, 1]))
    return float((abs((h + 180) % 360 - 180) * C).sum() / max(C.sum(), 1e-9))


def _narrow(lab, share):
    """The hues brought closer together around the map's main hue, by `share`. Not for a map that passes through grey:
    it changes hue there."""
    C, h = chroma(lab), np.unwrap(np.arctan2(lab[:, 2], lab[:, 1]))
    keep = C > .02
    if C[len(C) // 10:-len(C) // 10].min() < .03:
        return lab
    h = np.interp(np.arange(len(lab)), np.flatnonzero(keep), h[keep])
    main = np.average(h, weights=C + 1e-6)
    h = main + share * (h - main)
    return np.c_[lab[:, 0], C * np.cos(h), C * np.sin(h)]


def _livelier(lab, loudest):
    """Each color at least as strong as a map made here would have it, with the same hue."""
    C, h = chroma(lab), np.arctan2(lab[:, 2], lab[:, 1])
    L = lab[:, 0]
    want = VIVID * strongest(L, h) * np.clip((1 - L) / PALE, 0, 1) ** .7
    for _ in range(2):
        want *= np.minimum(1, loudest / np.maximum(_colorful(np.c_[L, want * np.cos(h), want * np.sin(h)]), 1e-6))
    want = C + np.clip((C - .01) / .02, 0, 1) * np.maximum(want - C, 0)     # greys stay grey
    want = _smooth(want[:, None], 6)[:, 0]
    return np.c_[L, want * np.cos(h), want * np.sin(h)]


def _rising(L):
    """The lightness closest to L that never falls: each stretch that does fall gets its mean."""
    runs = []
    for v in L:
        runs.append((v, 1))
        while len(runs) > 1 and runs[-2][0] > runs[-1][0]:
            (a, k), (b, n) = runs[-2:]
            runs[-2:] = [((a * k + b * n) / (k + n), k + n)]
    return np.repeat([v for v, _ in runs], [n for _, n in runs])


def _bent_less(ab, L, width, ring):
    """The bends in a path of color rounded. It stays inside what a screen can show, whose edge has corners too, such as
    pure green, and no color gets stronger."""
    if len(ab) <= 3 * width:
        return ab
    smooth = _smooth_ring if ring else _smooth
    ab = smooth(ab, width)
    most = np.minimum(1, .98 * strongest(L, np.arctan2(ab[:, 1], ab[:, 0])) / np.maximum(np.hypot(*ab.T), 1e-9))
    share = most
    for _ in range(4):
        share = np.minimum(smooth(share[:, None], width)[:, 0], most)
    return ab * share[:, None]


class _Parts:
    """A map cut into parts, in each of which lightness goes one way, and what a repair makes of it. A repair is a dict:

    ends      lightness where the parts start and end; without it, lightness stays as it is
    straight  0 leaves each part its own course of lightness, as far as that goes one way; 1 makes it steady
    share     how far the hues reach around the map's main hue; 1 leaves them where they are
    turn      degrees by which the hue of one `side` of a two-sided map turns
    loudest   the colorfulness up to which weaker colors get stronger, but for the middle of a two-sided map
    fade      how much of its color the middle of a two-sided map loses
    width     how widely bends in the path of color are rounded
    even      how far the colors move toward an even rate of change: 0 leaves them in their places
    """

    def __init__(self, lab, type, cuts, up, old=None):
        self.lab, self.type, self.cuts, self.old, self.course, ends = lab, type, cuts, lab if old is None else old, [], []
        for (a, b), rises in zip(cuts, up):
            L = lab[a:b + 1, 0]
            L = _rising(L) if rises else -_rising(-L)
            ends.append((L[0], L[-1]))
            self.course.append((L - L[0]) / (L[-1] - L[0]) if abs(L[-1] - L[0]) > .05 else np.linspace(0, 1, len(L)))
        inner = [(a[1] + b[0]) / 2 for a, b in zip(ends, ends[1:])]                 # where two parts meet
        self.ends = ((ends[0][0] + ends[-1][1]) / 2, *inner) if type == "cyclic" else (ends[0][0], *inner, ends[-1][1])

    def build(self, how):
        """The repaired map, in sRGB as on a screen."""
        lab, ring = self.lab.copy(), self.type == "cyclic"
        if how.get("ends"):
            ends = (*how["ends"], how["ends"][0]) if ring else how["ends"]
            for (a, b), own, low, high in zip(self.cuts, self.course, ends, ends[1:]):
                steady = np.linspace(0, 1, b - a + 1)
                lab[a:b + 1, 0] = low + (high - low) * (own + how.get("straight", 0) * (steady - own))
            if ring:
                lab[:-1, :1] = _smooth_ring(lab[:-1, :1], WAVE)
                lab[-1] = lab[0]
        if how.get("share", 1) < 1:
            lab = _narrow(lab, how["share"])
        if how.get("turn"):
            a, b = self.cuts[how["side"]]
            far = np.linspace(0, 1, b - a + 1)[::1 if how["side"] else -1]
            turn = np.exp(1j * np.radians(how["turn"]) * np.clip(far / .3, 0, 1))   # none where the sides meet
            turned = (lab[a:b + 1, 1] + 1j * lab[a:b + 1, 2]) * turn
            lab[a:b + 1, 1:] = np.c_[turned.real, turned.imag]
        if self.type == "diverging":
            c, n = self.cuts[0][1], len(lab) - 1
            aside = np.clip(abs(np.arange(n + 1) - c) / (MIDDLE_FADE * n), 0, 1)[:, None]     # 0 in the middle
        if how.get("loudest"):
            strong = _livelier(lab, how["loudest"])
            lab = strong if self.type != "diverging" else lab + aside * (strong - lab)
        if how.get("fade"):
            lab[:, 1:] *= 1 - how["fade"] * (1 - aside)
        width = round(how.get("width", 0))
        if width and ring:
            lab[:-1, 1:] = _bent_less(lab[:-1, 1:], lab[:-1, 0], width, True)
            lab[-1] = lab[0]
        elif width:
            for a, b in self.cuts:
                lab[a:b + 1, 1:] = _bent_less(lab[a:b + 1, 1:], lab[a:b + 1, 0], width, False)
        if even := how.get("even"):
            seen = rgb_to_lab(lab_to_rgb(lab))
            for a, b in self.cuts:
                side, place = seen[a:b + 1], np.linspace(0, 1, b - a + 1)
                way = np.r_[0, np.cumsum(_steps(side) + 1e-9)]
                at = np.interp(place, (1 - even) * place + even * way / way[-1], place)
                lab[a:b + 1] = np.stack([np.interp(at, place, side[:, i]) for i in range(3)], 1)
        return lab_to_rgb(lab).round()

    def price(self, rgb, ring_cost):
        """How much a repair changes the map, place by place."""
        new = rgb_to_lab(rgb)
        return (float(distance(new, self.old).mean()) + HUE_COST * _hue_drift(self.old, new)
                + LOST_COST * _lost(self.old, new) + ring_cost * _rings(new, self.type))

    def back(self, how, key, share):
        """The repair with one of its numbers, or all ends at once, only `share` as far from what changes nothing."""
        if key in how and key != "ends":
            return how | {key: share * how[key]}
        return how | {"ends": tuple(own + share * (end - own) if key in ("ends", i) else end
                                    for i, (own, end) in enumerate(zip(self.ends, how["ends"])))}


def _coarse(lab, type, stronger=False):
    """The coarse repairs that the search starts from: (parts, repairs, the place where the parts start) for each way to
    cut a map into parts. A one-way map that is as dark at one end as at the other, such as jet, may run either way, and
    a cyclic one may have its dark and its pale place anywhere. With `stronger` colors it may also get darker."""
    n, L = len(lab) - 1, lab[:, 0]
    every = lambda **numbers: [dict(zip(numbers, x)) for x in product(*numbers.values())]
    fine = _judged(lab_to_rgb(lab), type, VISIONS[:1])["lightness direction"][-1] >= 1
    if type == "sequential":
        for up in (L[-1] > L[0],) if abs(L[-1] - L[0]) > .5 * np.ptp(L) else (True, False):
            parts = _Parts(lab, type, [(0, n)], [up])
            low, high = sorted(parts.ends)
            wide = min(low, .15), max(high, .97)
            ends = [tuple(own + share * (far - own) for own, far in zip((low, high), wide))[::1 if up else -1] for share in (1, .5, 0)]
            yield parts, every(ends=ends, straight=(.5, 1.), width=(0., 14.), even=(0., .5, 1.)) + (
                every(width=(0., 14.), even=(0., .5, 1.)) if fine else []), 0
    elif type == "diverging":
        c = min(max(int(abs(L - np.linspace(L[0], L[-1], n + 1)).argmax()), 8), n - 8)
        old, up = lab, L[c] > (L[0] + L[-1]) / 2
        if abs(L[n // 2] - L[c]) < .1:                                  # its middle belongs in the middle
            c = n // 2
        elif abs(c / n - .5) > MIDDLE:
            lab, c = np.vstack([_resample(lab[:c + 1], n // 2 + 1), _resample(lab[c:], n - n // 2 + 1)[1:]]), n // 2
        parts = _Parts(lab, type, [(0, c), (c, n)], [up, not up], old)
        a, middle, b = parts.ends
        wide = (min(a, .25), max(middle, .97), min(b, .25)) if up else (max(a, .9), min(middle, .12), max(b, .9))
        strength = float(chroma(lab[c]))
        fade = {"fade": 1 - NEUTRAL / 2 / strength} if strength > NEUTRAL else {}
        turns = [{}, *every(side=(0, 1), turn=(45., -45., 90., -90.))]
        yield parts, [how | turn | fade for turn in turns for how in every(ends=(parts.ends, wide), straight=(1.,), width=(14.,), even=(0., 1.))
                      + (every(width=(0., 14.), even=(0., 1.)) if fine else [])], 0
    else:
        own = int(L[:-1].argmin()), int((L[:-1].argmax() - L[:-1].argmin()) % n)
        wide = ((.3, .95), (.2, .92))[:1 + stronger]
        for dark, up in [own, *product((np.arange(24) / 24 * n).astype(int), (int(w * n) for w in (.4, .5, .6)))]:
            if .25 * n <= up <= .75 * n:
                parts = _Parts(_turned(lab, dark), type, [(0, up), (up, n)], [True, False])
                yield parts, every(ends=[(min(parts.ends[0], a), max(parts.ends[1], b)) for a, b in wide], straight=(1.,),
                                   width=(8., 24.), even=(0.,)) + (
                    every(width=(0., 8.), even=(0., .5, 1.)) if fine and (dark, up) == own else []), dark


class _Tried:
    """The repairs that a search looks at, each built and tested once."""

    def __init__(self, type, visions, ring_cost):
        self.type, self.visions, self.ring_cost, self.kept = type, visions, ring_cost, {}

    def _of(self, parts, how):
        key = id(parts), *sorted((k, v) for k, v in how.items() if v)
        if key not in self.kept:
            rgb = parts.build(how)
            self.kept[key] = [rgb, parts.price(rgb, self.ring_cost), None]
        return self.kept[key]

    def map(self, parts, how):
        return self._of(parts, how)[0]

    def price(self, parts, how):
        return self._of(parts, how)[1]

    def fails(self, parts, how):
        one = self._of(parts, how)
        if one[2] is None:
            one[2] = _broken(one[0], self.type, self.visions)
        return one[2]


def _closest(lab, type, visions, vivid=False, smooth=False, keep_hues=True):
    """The repair that changes a map least: (sRGB map, the rules it still breaks, the repair, its parts, where they
    start). From the coarse repairs that pass, the least expensive ones first, each number is moved back toward the one
    that changes nothing, as far as the rules allow and as long as the map gets closer to what it was."""
    fixed = ("straight", "width") if smooth else ()                     # what smooth=True asks for is not taken back
    ring_cost = RING_COST * (3 if smooth or not keep_hues else 1)
    best, seen = None, _Tried(type, visions, ring_cost)
    for loudest in LOUDEST if vivid else (None, *LOUDEST[::3]):         # stronger colors only if nothing else passes
        tried = []
        for parts, hows, start in _coarse(lab, type, loudest is not None):
            if smooth:
                hows = [how | {"width": w} for how in hows if how.get("straight") == 1 and how["width"] for w in (how["width"], 28.)]
            if type == "sequential" and not keep_hues:
                hows = [how | {"share": share} for how in hows for share in (.35, .5, .75, 1)]
            for how in hows:
                how = how | {"loudest": loudest}
                tried.append((seen.price(parts, how), len(tried), seen.map(parts, how), how, parts, start))
        found, begun = [], []
        for price, k, rgb, how, parts, start in sorted(tried, key=lambda t: t[:2]):
            fails = seen.fails(parts, how)
            if type == "cyclic" and fails and not how["even"]:          # places first, then the spacing for each
                how = how | {"even": .7}
                rgb, price, fails = seen.map(parts, how), seen.price(parts, how), seen.fails(parts, how)
            if best is None or len(fails) < len(best[1]):
                best = rgb, fails, how, parts, start
            way = id(parts), how.get("ends")
            if fails or type == "sequential" and begun.count(way) == 2:         # each direction and range gets two tries
                continue
            begun.append(way)
            keys = [k for k in ("even", "width", "straight", "turn") if how.get(k) and k not in fixed]
            keys += ["ends", *range(len(how["ends"]))] if how.get("ends") else []
            for _ in range(3):
                before = price
                for key in keys:
                    whole, low, high, share = how, 0, 1, 0
                    while high - low > 1 / 32:
                        trial = parts.back(whole, key, share)
                        cost = seen.price(parts, trial)
                        if cost < price and not seen.fails(parts, trial):
                            rgb, how, price, high = seen.map(parts, trial), trial, cost, share
                        else:
                            low = share
                        share = (low + high) / 2
                if price > before - .01:
                    break
            found.append((price, k, rgb, [], how, parts, start))
            if type != "sequential" and len(found) == 3:
                break
        if found:
            return min(found, key=lambda f: f[:2])[2:]
    return best


def _turns_repaired(lab, turns, dark, pale, gain, width, spaced):
    """A cycle of several turns, started where they meet, with one steady wave of lightness in each and every color
    about in its place: from `dark` to `pale`, or to as pale as each turn is by itself. `spaced`, from 0 to 1, is how
    much the steps of color are evened out as well, which moves colors along."""
    n = (len(lab) - 1) // turns
    x, up = lab[:-1], 1 - abs(2 * ((np.arange(turns * n) / n) % 1) - 1)
    tops = np.array([pale or min(max(x[i * n:(i + 1) * n, 0].max(), dark + FULL_RANGE + .02), .97) for i in range(turns)])
    L = dark + (tops[np.arange(turns * n) // n] - dark) * up
    strong = lambda ab: ab * np.minimum(1, .95 * strongest(L, np.arctan2(ab[:, 1], ab[:, 0])) / np.maximum(np.hypot(*ab.T), 1e-9))[:, None]
    ab = strong(gain * x[:, 1:])
    for _ in range(2):
        ab = strong(_smooth_ring(ab, width))
    out = np.c_[L, ab]
    ends = np.vstack([out, out[:1]])
    for i in range(turns if spaced else 0):
        part = ends[i * n:(i + 1) * n + 1]
        out[i * n:(i + 1) * n] = _spaced(part, rgb_to_cam(lab_to_rgb(part)), _cuts(part, "cyclic"), "cyclic", spaced, n + 1)[:-1]
    out[:, :1] = _smooth_ring(out[:, :1], WAVE)
    return np.vstack([out, out[:1]])


def _optimize_turns(source, turns, vivid, smooth, visions, strict, stacklevel):
    """optimize() for a cyclic map of several turns: the closest one that passes."""
    import warnings
    from itertools import product
    from matplotlib.colors import ListedColormap
    rgb = _array_of(source, turns)
    margins = lambda x: _judged(x, "cyclic", visions, turns)
    if not _broken(rgb, "cyclic", visions, turns) and not vivid and not smooth:
        out = source.copy()
        out.changes, out.moved, out.broken = [], 0.0, []
    else:
        original = rgb_to_lab(rgb)
        k = _meetings(original, turns)[0]
        lab = _turned(original, k)
        own = min(max(lab[:-1:(len(lab) - 1) // turns, 0].min(), .14), .3)
        best, closest, passed = None, None, 0

        def attempt(way):
            nonlocal best, closest, passed
            new = _turned(lab_to_rgb(_turns_repaired(lab, turns, *way)).round(), -k)
            got, seen = margins(new), rgb_to_lab(new)
            fails, worst = [rule for rule, w in got.items() if w[-1] < 1], min(w[-1] for w in got.values())
            rank = len(fails), distance(seen, original).mean() + HUE_COST * _hue_drift(original, seen)
            if best is None or rank < best[0]:
                best = rank, new, fails, way
            if closest is None or worst > closest[0]:
                closest = worst, way
            passed += bool(passed) or not fails

        ways = product(sorted({own, .16, .2}), (None, .95), (1.8, 1.4, 1.15) if vivid else (1, 1.2, .85),
                       (18, 24, 32) if smooth else (8, 12, 18), (.1, .35, .55))
        for way in sorted(ways, key=lambda w: w[3] / 200 + (.05 if w[1] else 0) + abs(w[0] - own) + w[4] / 20
                          + abs(w[2] - (1.8 if vivid else 1)) / 3):
            attempt(way)
            if passed > 6:                                              # these come about closest first
                break
        if not passed and closest[0] > .8:                              # nearly: look around it
            dark, pale, gain, width, spaced = closest[1]
            for way in product((dark, dark + .02, dark - .02), (pale,), (gain, .93 * gain), (width, width + 1, width + 3),
                               (spaced, spaced - .05, spaced + .05, max(spaced - .1, 0), spaced + .1)):
                if way[4] >= 0 and passed <= 6:
                    attempt(way)
        _, new, fails, (_, _, gain, _, spaced) = best
        out = ListedColormap(new / 255, name=f"{source.name}_optimized")
        out.changes = [f"all hues kept in their places in each of the {turns} turns", "lightness in one steady wave for each turn",
                       *(["spaced evenly"] if spaced else []), "bends rounded", *(["colors made stronger"] if gain > 1 else ["colors muted"] if gain < 1 else [])]
        out.moved, out.broken = round(float(distance(rgb_to_lab(new), original).max()), 3), fails
        if fails and strict:
            alike = [f for f in fails if f.startswith("distinct")]
            hint = ("" if not alike else ". With several turns, a color may come twice only where the turns meet: give each turn hues of its "
                    "own, also in its pale part" if "distinct, normal" in alike else ". With several turns, colors far apart on the map have to "
                    "differ for color-blind readers too: keep each turn to one side of the color circle, such as blue to violet and orange to rose")
            warnings.warn(f"{source.name} still breaks {', '.join(fails)} after every repair; this is the closest{hint}", stacklevel=stacklevel)
    out.type, out.turns = "cyclic", turns
    return out


def _said(how, parts, start):
    """A repair in words."""
    words, ends, even = [], how.get("ends"), how.get("even", 0)
    if parts.type == "cyclic":
        words.append("all hues kept in their order" if even else "every hue kept in its place")
    if ends and parts.type == "cyclic":
        n = len(parts.lab) - 1
        words.append(f"lightness in one wave, darkest at {start / n:.2f} and palest at {(start + parts.cuts[0][1]) / n % 1:.2f} of the map")
    elif ends:
        way = "climbs" if ends[1] > ends[0] else "falls"
        words.append(f"lightness {way} from {ends[0]:.2f} to {ends[1]:.2f}" + (f" and returns to {ends[2]:.2f}" if len(ends) > 2 else ""))
    if how.get("share", 1) < 1:
        words.append(f"hues brought {round(100 * (1 - how['share']))}% closer together")
    if how.get("turn"):
        words.append(f"hue of the {('low', 'high')[how['side']]} side turned by {round(how['turn'])} degrees")
    if how.get("fade"):
        words.append("color fades to a nearly grey middle")
    if even:
        words.append("spaced evenly" if even > .95 else "spaced more evenly")
    if round(how.get("width", 0)):
        words.append("bends rounded")
    if how.get("loudest"):
        words.append("colors made stronger")
    return words


def _uneven(rgb):
    """The largest of 32 and of 85 equal parts of a map, compared with their average."""
    steps = [np.linalg.norm(np.diff(rgb_to_cam(_pick(rgb, parts + 1)), axis=0), axis=1) for parts in (32, 85)]
    return max(s.max() / s.mean() for s in steps)


def _bend(rgb):
    """How far the lightness of a map leaves the straight line between its two ends, as J' of CAM16-UCS, 0 to 100."""
    J = rgb_to_cam(rgb)[:, 0]
    return float(abs(J - np.linspace(J[0], J[-1], len(J))).max())


def _straight(rgb):
    """The same hues in the same places, with lightness on a straight line from one end to the other. A color that a
    screen cannot show at its new lightness gets weaker."""
    lab, J = rgb_to_lab(rgb), rgb_to_cam(rgb)[:, 0]
    goal, share = np.linspace(J[0], J[-1], len(J)), np.ones(len(J))

    def settle(ab, rounds):
        L, light = lab[:, 0].copy(), lambda L: rgb_to_cam(lab_to_rgb(np.c_[L, ab]).clip(0, 255))[:, 0]
        for _ in range(rounds):                                 # a step of J' is close to .0085 in OKLab, but less near black
            now = light(L)
            L += (goal - now) / np.maximum((light(L + .001) - now) / .001, 60)
        return L

    for _ in range(60):
        now = np.c_[settle(lab[:, 1:] * share[:, None], 6), lab[:, 1:] * share[:, None]]
        lost = distance(rgb_to_lab(lab_to_rgb(now).clip(0, 255)), now) > .004
        if not lost.any():
            break
        share[lost] *= .985
    if share.min() < 1:
        share = np.minimum(_smooth(share[:, None], 6)[:, 0], 1)
    ab = lab[:, 1:] * share[:, None]
    return lab_to_rgb(np.c_[settle(ab, 12), ab]).clip(0, 255)


def _linear(rgb, visions):
    """_straight(), or as much of it as breaks no rule or aim that the map meets, and leaves its steps even."""
    from . import aims
    faults = lambda c: set(_broken(c, "sequential", visions)) | set(aims.missed(c.round(), "sequential", visions))
    before, now = faults(rgb), _uneven(rgb)
    most = UNEVEN_STEP if now <= UNEVEN_STEP else 1.25 * now              # a map with uneven steps may get a little more so
    old, new = rgb_to_lab(rgb), rgb_to_lab(_straight(rgb))
    for share in np.linspace(1, .05, 20):
        out = lab_to_rgb(old + share * (new - old)).clip(0, 255)
        if _uneven(out) <= most and not faults(out) - before:
            return out
    return rgb


def optimize(cmap, type=None, vivid=False, colorblind=True, strict=True, *, smooth=False, linear=False, background="white",
             use="any", grey=False, avoid=None, keep=(), hue=20, contrast=None, families=None, fewest=False,
             keep_hues=True, turns=None):
    """A copy of any colormap, or of a set of separate colors, changed as little as needed to pass
    check(). Or a finished figure, whose colors are changed where they are.

    A set of separate colors is what check() takes as one: a dict {name: color}, a short list
    such as "tab10", a Combination, or a list with type="categorical". Each color keeps its hue
    within `hue` degrees and changes lightness and strength first, so it stays recognizable, and
    a grey stays grey unless only a tint of it passes;
    every two colors end up apart, as check() asks. The colors that have to change move a little further
    than that, so that no pair is only just apart: the closest one usually ends at 1.5 times the limit.
    The set comes back in the form it was given, a dict or a list, with `changes`, `moved` and `broken`.
    A see-through color, such as "#d93a2f80" or ("#d93a2f", .5), is judged as it looks on the page. It keeps its alpha and
    comes back as #rrggbbaa. If no color passes at that alpha, a warning says which alpha would be enough. The options:

    background  the page, any color. A list of pages, such as ["white", "#191919"], gives one set
                for each, with the same hues on all of them, for slides and print
    use         "lines", "points", "text" or "areas": what the colors must be readable as on the page. "any", the
                default, asks nothing of the page. Also per color, as {name: use, "rest": use}:
                use={"Ours, held": "areas", "rest": "lines"}
    contrast    the least contrast with the page, such as 3: it takes the place of the 1.5:1 of lines (2:1 on a
                dark page) and 4.5:1 of text, and adds a floor for areas and "any". Also per color, as for use,
                or per page, as a list that goes with a list of pages: contrast=[3, 4.5] for print
                at 3:1 and a projected slide at 4.5:1, with the hues still the same on both
    grey        True: also apart in a black-and-white print; 2 asks for twice the difference
    avoid       a heatmap's colormap or colors that the set must stay clear of
    keep        names (or positions, for a list) of colors to leave exactly as they are
    families    colors that belong together, such as a line and its paler state, as {name: [members]} or a list of
                lists: families=[["Up", "Up, faded"], ["Down", "Down, faded"]]. Their hues turn together, the
                darker one stays darker, and each step in lightness keeps at least 0.7 of its size
    fewest      True: change as few colors as possible. These may then move further: up to 1.5 times as far as
                the furthest did without it, or 0.14, clearly another color. It takes two to four times as long

    A matplotlib figure is repaired whole and in place: optimize(fig) reads every color as check(fig) does, adjusts
    them together, and puts them back in the lines, markers, fills, bands, contours, texts, arrows and the legend.
    A color becomes one new color wherever it is drawn, and a band follows its line. Transparency never changes: a
    see-through color is judged as it shows on the page, and if a small change cannot make up for its alpha, it stays
    as it is and `broken` says what fails. A label in the color of a line may become a darker shade of it, while the
    line stays. Lines that a colorbar explains stay as they are. Colormaps that fail are repaired first, then marks on
    them; and a text that is hard to read on its bar or beside its plot gets an ink of the figure that reads there, or
    black or white. It gives {name: color now} with `changes`, `moved` and `broken`, and `check`, the figure's report
    afterwards. background is the page behind a see-through figure, as in check(). The other options for sets apply,
    with the names of the legend or hex codes in keep and families; vivid, smooth, linear and keep_hues apply to its colormaps.
    Pictures in full color, edges in the page's color and outlines drawn with patheffects stay as they are.

    For a colormap:

    Takes what check() takes. A map that already passes comes back unchanged, unless you ask for `vivid`,
    `smooth` or `linear`. Else it combines these repairs, each only as far as needed, and takes the answer that changes the
    map least: lightness that climbs, or falls, from one end to the other or to the middle; colors spaced more
    evenly; sharp bends rounded; on a two-sided map, one side turned to another hue, or its color faded toward the
    middle; and last, hues brought closer together. Change is measured from place to place, so that values keep
    their colors as far as they can, and turned hues, lost color strength and rings count extra. The colors
    keep their order. A cyclic map keeps its hues in their places if that passes, and its lightness becomes one
    round wave.

    type        as in check(); found from the map unless given
    vivid       also make the colors as strong as in the maps made here, keeping their hues
    smooth      also round every sharp turn in color and make lightness climb steadily, so that smooth data shows
                no rings. For a map that passes and still looks rough, or a rainbow that should look calm
    linear      also make lightness climb in a straight line from one end to the other, measured in CAM16-UCS, as in every
                sequential map of wada. For maps that run one way. The hues keep their places and the ends their colors.
                Where a straight line would break a check or make the steps uneven, it goes only part of the way
    keep_hues   every hue of the map stays, in order, unless no such repair passes: jet runs from pale blue
                through green, gold and red to dark red. False lets the hues come closer together, around the
                map's main one: jet then runs from dark green to pale yellow
    colorblind  False drops the checks for color-blind readers
    strict      False keeps quiet if no repair makes the map pass
    turns       how many turns a cyclic map makes, as in check(); found from the map unless given. Every hue
                keeps its place, and each turn gets a wave of lightness of its own

    The new map's `changes` lists what was done, `moved` is how far the color at one place moved at most
    (0.14 is clearly another color), and `broken` the rules it still breaks.
    """
    import warnings
    from matplotlib.colors import ListedColormap

    from . import sets
    from .preview import needs_figure
    from matplotlib.figure import Figure
    needs_figure("optimize", cmap)
    if isinstance(cmap, Figure):
        if type is not None or use != "any":
            raise ValueError(f"{'type' if type is not None else 'use'} is not for a figure: what each color is drawn as is read from it")
        from .recolor import optimize_figure
        return optimize_figure(cmap, None if background == "white" else background, grey, avoid, keep, colorblind, strict,
                               hue, contrast, families, fewest, vivid, smooth, keep_hues, linear)
    if sets.is_set(cmap, type):
        if not keep_hues:
            raise ValueError("keep_hues is for a colormap. For separate colors, hue= says how many degrees a hue may turn")
        if linear:
            raise ValueError("linear is for a colormap, not for separate colors")
        return sets.optimize_set(cmap, background, use, grey, avoid, keep, colorblind, strict, hue, contrast,
                                 families=families, fewest=fewest)
    _set_options({"background": background, "use": use, "grey": grey, "avoid": avoid, "keep": keep, "hue": hue,
                  "contrast": contrast, "families": families, "fewest": fewest})
    if type not in (None, *TYPES):
        raise ValueError(f"type must be one of {', '.join(TYPES)}, not {type!r}")
    from matplotlib.colors import ListedColormap as Listed
    source = as_cmap(cmap)
    rgb = _array(source)
    if isinstance(source, Listed) and source.N <= 20 or len(_turns(rgb_to_lab(rgb)[:, 0])) > 8:
        raise ValueError(f"{source.name} is a set of separate colors or stripes, not one path from low to high, "
                         "so it cannot be repaired into a colormap. Use wada.colormap() to make one, or "
                         "type=\"categorical\" to adjust it as separate colors")
    if hasattr(source, "places"):
        raise ValueError("this map is several maps joined: optimize each of them, then join({value: map, ...})")
    if hasattr(source, "parts") or type == "joined" and "cyclic" in _side_types(rgb):
        raise ValueError("this map is two maps joined: optimize each of them, then join(one, other)")
    if hasattr(source, "inserted"):
        raise ValueError("this map has a highlight in it: optimize the map and the highlight, then insert(map, highlight, low, high)")
    type = type or ("joined" if _is_joined(source) else "cyclic" if turns else type_of(rgb))
    if turns and type != "cyclic":
        raise ValueError(f'turns is for cyclic maps, not for type="{type}"')
    if linear and type != "sequential":
        raise ValueError(f'linear is for maps whose lightness runs one way, not for type="{type}"')
    visions, original = VISIONS if colorblind else VISIONS[:1], rgb_to_lab(rgb)
    if type == "cyclic" and distance(*original[[0, -1]]) > SEAM:
        raise ValueError("the ends of this map do not meet, so it cannot be made cyclic")
    guessed, several = turns is None and getattr(source, "turns", None) is None, None
    if type == "cyclic" and (turns := turns_of(source, turns)) > 1:
        if not guessed:
            return _optimize_turns(source, turns, vivid, smooth, visions, strict, 3)
        with warnings.catch_warnings(record=True) as said:
            warnings.simplefilter("always")
            several = _optimize_turns(source, turns, vivid, smooth, visions, strict, 3)
        if not several.broken:                           # else it may pass as one turn, such as red to red through all hues
            return several
    if type == "diverging" and not _extremes(original[:, 0])[0]:
        raise ValueError("the lightness of this map runs one way, so it has no middle and cannot be made diverging. "
                         "Use wada.colormap(\"diverging\") to make one")
    passes = not _broken(rgb, type, visions) and not vivid and not smooth
    if passes and not (linear and _bend(rgb) > STRAIGHT):
        out = source.copy()
        out.changes, out.moved, out.broken, out.type = [], 0.0, [], type
        return out
    if passes:                                                              # only its lightness is to change
        new, fails, changes = rgb, [], []
    elif type == "isoluminant":
        from . import level
        if vivid or smooth:
            raise ValueError(f"{'vivid' if vivid else 'smooth'} does not work with an isoluminant map")
        new, fails, changes = level.repair(original)
    elif type == "joined":                                                  # each side by itself
        half = len(rgb) // 2
        sides = [_closest(_resample(side), "sequential", visions, vivid, smooth, keep_hues) for side in (original[:half], original[half:])]
        new = np.vstack([lab_to_rgb(_resample(rgb_to_lab(side[0]), half)).round() for side in sides])
        fails, changes = _broken(new, type, visions), list(dict.fromkeys(word for side in sides for word in _said(*side[2:])))
    else:
        new, fails, how, parts, start = _closest(original, type, visions, vivid, smooth, keep_hues)
        if several is not None and (fails or distance(rgb_to_lab(_turned(new, -start)), original).max() >= several.moved):
            for w in said:
                warnings.warn(w.message, stacklevel=2)
            return several
        new, changes = _turned(new, -start), _said(how, parts, start)
        if type == "cyclic" and _flat_ring(new):
            changes = [c for c in changes if not c.startswith("lightness")] + ["one lightness all round, for typical vision only"]
    if linear and _bend(new) > STRAIGHT:
        straight = _linear(new, visions)
        if (left := _bend(straight)) < _bend(new) - .1:
            new, fails = straight, _broken(straight, type, visions)
            changes = [*changes, "lightness made straight" if left <= 1 else "lightness made straighter"]
        elif strict and left > 1:
            warnings.warn(f"the lightness of {source.name} cannot be made straighter without breaking a check or making its "
                          "steps uneven", stacklevel=2)
    if fails and strict:
        warnings.warn(f"{source.name} still breaks {', '.join(fails)} after every repair; this is the closest", stacklevel=2)
    out = ListedColormap(new / 255, name=f"{source.name}_optimized")
    out.changes, out.moved, out.broken, out.type = changes, round(float(distance(rgb_to_lab(new), original).max()), 3), fails, type
    return out


# ---------------------------------------------------------------- finding good ones

def _gain(colors, side):
    """Colorfulness of a side beyond its darkest and its palest color, the parts that a turn changes,
    each weighted by its length up to a lightness of .3."""
    if side is None:
        return 0
    stops = _stops(colors)
    t, M = side[::4, 0], _colorful(side[::4])
    out = 0
    for part in (t < stops[0, 0], t > stops[-1, 0]):
        if part.any():
            out += M[part].mean() * min(1, np.ptp(t[part]) / .3)
    return out


def _turn_options(g, dark, light, pale, visions):
    """For one group: its hue turns, the colorfulness each gives less its cost, and the middle of its
    side as each kind of vision sees it, (turn, vision, point, lab). Kept, as a search for a partner
    group asks again for the same given group each time."""
    try:
        return _turn_options_kept(tuple(g), dark, light, pale, visions)
    except TypeError:                                   # colors that cannot be kept, such as arrays
        return _turn_options_new(g, dark, light, pale, visions)


@lru_cache(maxsize=512)
def _turn_options_kept(g, dark, light, pale, visions):
    return _turn_options_new(g, dark, light, pale, visions)


def _turn_options_new(g, dark, light, pale, visions):
    middle = slice(N // 5, -N // 5, 8)                  # the sides meet at both ends
    grey = _vivid_side(g, dark, light, LOUDEST[0]) is None
    turns, score, looks = [], [], []
    for d in (0,) if grey else TURNS:
        for p in TURNS if pale and not grey else (0,):
            side = _side(g, dark, light, (1, 1), 14) if grey else _vivid_side(g, dark, light, LOUDEST[0], (d, p))
            turns.append((d, p))
            score.append(_gain(g, side) - TURN_COST * (abs(d) + abs(p)))
            rgb = lab_to_rgb(side[middle])
            looks.append([rgb_to_lab(see_as(rgb, v)) for v in visions])
    return tuple(turns), score, np.array(looks)


def _turns_for(groups, type, visions=aims.VISIONS, span=None):
    """Hue turns for each group, (dark, pale) in degrees, best first: those that give the most color.
    A diverging map keeps its pale ends, as a hue there would ring the middle. In a diverging or
    cyclic map, the sides have the same lightness at the same distance from the middle, so only
    hue tells them apart: turns that bring them closer, for any kind of color vision, come last."""
    dark, light = span or {"sequential": (.15, .96), "diverging": (.25, .96), "cyclic": (.2, .95),
                   "joined": (.15, .88)}[type]
    per = [_turn_options(g, dark, light, type != "diverging", tuple(visions)) for g in groups]
    apart = None
    if len(groups) == 2 and type in ("diverging", "cyclic"):     # closest the two middles come, for any vision
        apart = distance(per[0][2][:, None], per[1][2][None]).min((2, 3))
    options = []
    for index in product(*(range(len(turns)) for turns, _, _ in per)):
        turns = [p[0][i] for p, i in zip(per, index)]
        total = sum(p[1][i] for p, i in zip(per, index))
        options.append((turns, total, 1 if apart is None else apart[index]))
    still = max(o[2] for o in options if not any(map(any, o[0])))     # without any turn
    return [o[0] for o in sorted(options, key=lambda o: (o[2] < min(still, ALIKE + .03), -o[1]))]


SOFTER = (14, 1), (20, 1), (28, 1), (38, 1), (50, 1), (28, .85), (28, .7), (28, .6)      # width and strength


def make(groups, type, background="white", focus=None, colorblind=True, soft=False, passing=False, span=None):
    """(sRGB map, aims it misses). First strong colors, with the hue turns that give the most color,
    lowering the colorfulness limit until every aim is reached. Unless that works, or with `soft`, the
    colors are as strong as the groups', and the map is softened, by rounding the path and then
    muting the colors, until no color stands out and the rate is even. Of the hue turns at one colorfulness,
    those that make a one-way map shade as in nature come first."""
    visions = aims.VISIONS if colorblind else aims.VISIONS[:1]
    passed = []                                         # with `passing`: the first that breaks no rule, before one that does

    def test(**how):
        rgb = lab_to_rgb(path(groups, type, background, focus, span=span, **how)).round()    # as on a screen
        broken = aims.missed(rgb, type, visions, focus)
        if passing and broken and not passed and _shows(rgb, groups) and not _broken(rgb, type, VISIONS if colorblind else VISIONS[:1]):
            passed.append((rgb, broken))
        return rgb, broken

    best = None
    if not soft:
        options = _turns_for(groups, type, span=span)[:6]
        for loudest in LOUDEST:
            second = None
            for turns in options:
                rgb, broken = test(loudest=loudest, turns=turns)
                if not broken and _shows(rgb, groups):
                    if type != "sequential" or natural(rgb):
                        return rgb, broken
                    second = second or (rgb, broken)
            if second:
                return second
    for width, strength in SOFTER:
        rgb, broken = test(width=width, strength=strength)
        if best is None or len(broken) < len(best[1]):
            best = rgb, broken
        if not broken or any(b.startswith(("distinct", "sides")) for b in broken):
            break                                   # softening cannot make hues differ more
    if passed and best[1] and _broken(best[0], type, VISIONS if colorblind else VISIONS[:1]):
        return passed[0]
    return best


PARTNERS = 48        # so many colors are tried beside a given one; of 332 single colors, those with a map had it by the 24th


@lru_cache(256)
def _alone(colors, type, background, soft):
    """What the side of these colors misses in every two-sided or cyclic map, whatever the other side is: () if some way of
    making it misses nothing. Both sides are made and judged by themselves, but for how evenly their steps are spaced."""
    given, why = hex_to_lab(colors), set()
    ways = [dict(width=w, strength=s) for w, s in SOFTER]
    if not soft:
        turns = [((d, p), (0, 0)) for d in TURNS for p in (TURNS if type == "cyclic" else (0,))]
        if _vivid_side(colors, .2, .9, LOUDEST[0]) is None:
            turns = turns[:1]
        ways = [dict(loudest=loud, turns=t) for loud in LOUDEST for t in turns] + ways
    for how in ways:
        lab = path((colors, colors), type, background, spaced=False, **how)
        rgb = lab_to_rgb(lab)
        if distance(given[:, None], rgb_to_lab(rgb[:N])[None]).min(1).max() > TRUE + .003:
            why.add("shows its colors")
            continue
        cam, cuts = rgb_to_cam(rgb), _cuts(lab, type)
        for w in EVEN:
            side = rgb_to_lab(lab_to_rgb(_spaced(lab, cam, cuts, type, w, N)[:N // 2]).round())
            fails = aims.alone(side)
            if not fails:
                return ()
            why |= set(fails)
    return tuple(sorted(why))


def _shows(rgb, groups):
    """Whether every color a map came from can still be seen in it."""
    given = hex_to_lab([h for g in groups for h in g])
    return distance(given[:, None], rgb_to_lab(rgb)[None]).min(1).max() <= TRUE


def _warm(colors):
    lab = hex_to_lab(colors)
    return float((lab[:, 1] * .64 + lab[:, 2] * .77).mean())


def within(colors, type, background="white", focus=None, colorblind=True, strict=True, soft=False, span=None):
    """The best map of a type inside one set of colors: (groups, sRGB map, aims it misses), or
    None. Uses as many related colors as it can, then the strongest. A one-way map without related
    colors uses as many as shade as in nature together; see natural(). Contrasting colors, such as red
    and sea green, have no such map, and suit a two-sided one. Unless `strict`, the one that misses the
    fewest aims will do."""
    from .relations import families
    found, _ = families(tuple(colors))
    found = [tuple(f) for f in found]
    strength = lambda g: (sum(map(len, g)), float(min(chroma(hex_to_lab(f)).max() for f in g)))
    vivid = lambda g: bool(chroma(hex_to_lab(g[0])).min() > .04)    # between equals, no grey or near-black
    if type == "sequential":
        options = sorted(([f] for f in found if len(f) > 1), key=strength, reverse=True)
        related = {frozenset(f) for f, in options}
        parts = [[c] for n in range(len(colors), 1, -1) for c in combinations(colors, n) if frozenset(c) not in related]
        options += sorted(parts, key=lambda g: (*strength(g), vivid(g)), reverse=True) or [[tuple(colors)]]
    else:
        options = sorted((sorted(p, key=_warm) for p in combinations(found, 2)), key=strength, reverse=True)
        if type == "joined":
            options += [o[::-1] for o in options]
    rest = []
    for groups in options:
        rgb, broken = make(groups, type, background, focus, colorblind, soft, span=span)
        shades = type != "sequential" or natural(rgb, BACK_RELATED if frozenset(groups[0]) in related else BACK)
        if not broken and _shows(rgb, groups) and shades:
            return tuple(groups), rgb, []
        rest.append((tuple(groups), rgb, broken, len(broken) + (not shades)))
    return None if strict or not rest else min(rest, key=lambda r: r[3])[:3]


@lru_cache(1024)
def _within(*args):
    return within(*args)


FIXES = {"even rate": "use colors that are closer in strength",
         "lightness direction": "use fewer colors, or closer hues",
         "lightness range": "use a page nearer white or black, or leave out background",
         "clear border": "use two groups with different hues",
         "sides differ": "use two groups with different hues"}


def _room(background):
    """The lightness a sequential map, or each side of a diverging one, has on this page: from the
    end nearest the page, which stops short of it, to the far end."""
    from . import library
    page = hex_to_lab([library._background(background)])[0, 0]
    return min(.96, page - .04) - .15 if library._light(background) else .96 - max(.15, page + .04)


def _span(type, lightness):
    """`lightness` of colormap() as (darkest, palest) from 0 to 1 for a one-way map; None if it is not given."""
    if lightness is None:
        return None
    if type == "isoluminant":
        if not np.isscalar(lightness) or not 20 <= lightness <= 95:
            raise ValueError(f"an isoluminant map has one lightness, a number from 20 to 95 such as 65, not {lightness!r}")
        return None
    if type != "sequential":
        raise ValueError("lightness is for sequential and isoluminant maps")
    low, high = (float(x) for x in lightness) if np.size(lightness) == 2 else (0, 0)
    if not 0 <= low < high <= 100 or high - low < 100 * LIGHT_RANGE:
        raise ValueError(f"lightness is (darkest, palest) from 0 to 100, at least {100 * LIGHT_RANGE:.0f} apart, such as (45, 97), not "
                         f"{lightness!r}. For a map that changes only in hue, use colormap(\"isoluminant\")")
    return low / 100, high / 100


def _isoluminant(groups, count, lightness, focus, seed, colorblind, strict, soft):
    """colormap() for maps of one lightness."""
    import warnings
    from . import level, library
    from .compose import hexes_of
    if focus is not None or soft:
        raise ValueError(f"{'focus' if soft is False else 'soft'} does not work with an isoluminant map")
    if colorblind and strict:
        warnings.warn(level.HUE_ALONE + level.QUIET, stacklevel=3)
    if len(groups) > 1:
        raise ValueError('give the colors of an isoluminant map as one list, from low to high: colormap("isoluminant", ["Violet", "Golden Yellow"])')
    if groups:
        colors = tuple(hexes_of(library.get(groups[0]) if isinstance(groups[0], int) else groups[0]))
        rgb, broken = level.make(colors, lightness)
        if broken and strict:
            warnings.warn(f"this isoluminant map breaks {len(broken)} rule{'s' * (len(broken) > 1)}: {'; '.join(broken)}. It needs hues "
                          'that lie far apart, such as ["Violet", "Golden Yellow"] or, by way of green, '
                          '["Deep Lyons Blue", "Green", "Lemon Yellow"]', stacklevel=3)
        found = [((colors,), rgb, broken)]
    else:
        found = level.choose(count or 1, lightness, seed)
        if not found:
            raise ValueError(f"no isoluminant map at lightness {lightness} passes. Try one from 55 to 70, or leave it out")
    if count is not None and len(found) < count:
        warnings.warn(f"found only {len(found)} of {count}", stacklevel=3)
    maps = [_wrap(rgb, g, "isoluminant", None, missed, colorblind) for g, rgb, missed in found]
    return maps if count is not None else maps[0]


def _wrap(rgb, groups, type, focus=None, missed=(), colorblind=True):
    """A made map as a matplotlib colormap. One that misses no aim breaks no rule."""
    from matplotlib.colors import ListedColormap
    broken = _broken(rgb, type, VISIONS if colorblind else VISIONS[:1]) if missed else ()
    m = ListedColormap(rgb / 255, name=f"wada_{type}_" + "_".join(h[1:] for g in groups for h in g))
    m.groups, m.type, m.focus, m.broken = tuple(map(tuple, groups)), type, focus, tuple(broken)
    return m


def join(one, other, strict=True):
    """Two finished maps side by side in one, for two parts of a figure: see wada.join()."""
    import warnings
    from matplotlib.colors import ListedColormap
    parts = as_cmap(one), as_cmap(other)
    rgb = np.concatenate([_array(p) for p in parts])
    m = ListedColormap(rgb / 255, name="_and_".join(p.name for p in parts))
    m.parts, m.type = parts, "joined"
    m.broken = tuple(k for k, ok in check(m).items() if not ok)
    if m.broken and strict:
        hint = {("cyclic", "cyclic"): ". Two cyclic maps stay apart only if each keeps to one side of the color circle, such as "
                                      "blue to violet and orange to rose",
                ("sequential", "sequential"): '. colormap("joined") makes two that do not'}.get(_side_types(rgb), "")
        alike = f"; the two maps share colors{hint}" if "sides differ" in m.broken else ""
        warnings.warn(f"the joined map breaks {len(m.broken)} rule{'s' * (len(m.broken) > 1)}: {'; '.join(m.broken)}{alike}",
                      stacklevel=3)
    return m


def _as_given(group):
    """A group of colors in words, by the names or codes that it was given with."""
    from . import library
    from .compose import hexes_of
    names = group.names if isinstance(group, library.Combination) else [group] if isinstance(group, str) else list(group)
    return " and ".join(names if all(isinstance(n, str) for n in names) else hexes_of(group))


@lru_cache(1)
def _joined():
    """The joined maps that `python -m wada.build joined` made for a white page: {the colors of a combination: its map, or None}."""
    import json
    file = Path(__file__).parent / "data" / "joined.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def colormap(type="sequential", *groups, count=None, background="white", focus=None, seed=0,
             colorblind=True, strict=True, soft=False, lightness=None):
    """A colormap that follows the principles, or a list of `count` of them.

    type        "sequential", "diverging", "cyclic", "joined" or "isoluminant"; see the top of this file
    groups      the colors to start from: one group for a sequential map, two for the others,
                low values first. A group is a color, a list of colors or a combination:
                    colormap("sequential", "Scarlet")
                    colormap("diverging", ["Deep Indigo", "Blue"], "Scarlet")
                    colormap("cyclic", wada.get(261))         finds two groups inside it
                Leave groups out to have them chosen. An isoluminant map takes one list of at least two colors,
                in their order from low to high, and only their hues count:
                    colormap("isoluminant", ["Violet", "Golden Yellow"])
                A sequential map runs from dark for low values to light for high ones, on every page;
                colormap("sequential", "Scarlet").reversed() runs the other way
    lightness   L* from 0 to 100. For a sequential map (darkest, palest): lightness=(45, 97) makes a light one
                without a dark end, and black labels can be read on it. It shows fewer steps. For an isoluminant map
                one number, such as 65; without it, one is chosen
    background  the page, "white", "black" or any color. One end of a sequential map, and the
                middle of a two-sided one, comes close to it but stays apart from it. A page nearer
                mid-grey than about #c8c8c8 or #474747 leaves too little lightness for that
    focus       (low, high) from 0 to 1: the part of the scale that gets the strong color
    soft        True keeps the colors as strong as the groups' own, which are often muted. By
                default they are as strong as the screen and the checks allow, and a hue may
                turn toward the dark or pale end where the screen cannot show it strongly
    seed        change it for other choices
    colorblind  False drops the checks for color-blind readers and keeps the others. An isoluminant map never has them,
                and warns that color-blind readers may not be able to read it
    strict      False ignores every check: no errors or warnings about them, and the maps
                that break the fewest rules fill in when there are not enough good ones

    Your own groups are always used, with a warning if the map breaks a rule. Maps chosen
    for you pass unless `strict` is False. A map's `groups` are the colors it came from, and
    `broken` the rules it breaks.
    """
    import warnings
    from . import library
    from .compose import hexes_of, suggest
    if type not in TYPES:
        raise ValueError(f"type must be one of {', '.join(TYPES)}, not {type!r}")
    background = library._page_word(background)
    if focus is not None and not 0 <= focus[0] < focus[1] <= 1:
        raise ValueError(f"focus must be two numbers from 0 to 1, low first, not {focus!r}")
    span = _span(type, lightness)
    if type == "isoluminant":
        return _isoluminant(groups, count, lightness, focus, seed, colorblind, strict, soft)
    need = 1 if type == "sequential" else 2
    if len(groups) > need:
        raise ValueError(f"a {type} map takes {need} group{'s' * (need > 1)}, not {len(groups)}; "
                         "put colors that belong together in one list")
    groups = [library.get(g) if isinstance(g, int) else g for g in groups]
    many, want, found, spare = count is not None, count or 1, [], []
    options = background, focus, colorblind

    def add(g, checked=None):
        key = tuple(map(tuple, g))
        if key not in [f[0] for f in found + spare]:
            rgb, missed = checked or make(g, type, *options, soft, span=span)
            (found if not missed and _shows(rgb, g) else spare).append((key, rgb, missed))

    def choose(*requests):
        """Fill in what is missing, asking suggest() for each request in turn."""
        for what, between in requests:
            if len(found) >= want:
                return
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                sets = suggest(what, between=between, count=4 * want, seed=seed, colorblind=colorblind, _pad=True,
                               _loosen=False, _liked=False)     # its warnings are not read, so not worked out
            for c in sets:
                if len(found) < want:
                    add(c.subsets)

    if len(groups) == 1 and isinstance(groups[0], library.Combination) and len(groups[0].colors) > 1:
        inside = within(groups[0].colors, type, *options, strict, soft, span)
        if inside:
            groups = list(inside[0])
    if len(groups) == need:
        groups = [hexes_of(g) for g in groups]
        rgb, missed = make(groups, type, *options, soft, passing=True, span=span)
        broken = missed and _broken(rgb, type, VISIONS if colorblind else VISIONS[:1])
        if broken and strict:
            tips = dict.fromkeys(FIXES.get(b, "use two groups with more different hues" if need == 2
                                           else "use fewer colors, or closer hues") for b in broken)
            warnings.warn(f"this {type} map breaks {len(broken)} rule{'s' * (len(broken) > 1)}: "
                          f"{'; '.join(broken)}. To fix it, {', or '.join(tips)}", stacklevel=2)
        found.append((tuple(groups), rgb, missed))
        if type == "sequential" and want > 1 and len(groups[0]) < 5:
            choose(*[([("homologous", len(groups[0]) + k, groups[0])], "unrelated") for k in (1, 2)])
    elif groups:
        mine = hexes_of(groups[0])
        alone = _alone(tuple(mine), type, background, soft) if strict and focus is None else ()
        if alone:                                       # no partner can help
            raise ValueError(f"no {type} map with {_as_given(groups[0])} comes out as clear as colormap() aims for, whatever the other "
                             f"color is: its own side misses {' and '.join(map(repr, alone))}. Start from another color, or take "
                             "the closest with strict=False")
        choose(*[([mine, n], between) for between in ("complementary", "unrelated") for n in (2, 1)])
        for h in np.random.default_rng(seed).permutation(list(library.colors.values())):
            if len(found) >= want or not found and len(spare) >= PARTNERS:
                break
            if h not in mine:
                add((mine, (str(h),)))
    else:
        book = [c for c in library.combinations.values() if type == "joined" or c.info.get(type)]
        cramped = span is None and type in ("sequential", "diverging") and _room(background) < FULL_RANGE     # nothing can pass
        if cramped and strict:
            book = []
        ready = background == "white" and focus is None and not soft and span is None and (type != "joined" or colorblind)
        for k in np.random.default_rng(seed).permutation(len(book)):
            if len(spare if cramped else found) >= want:
                break
            made, what = (_joined(), " ".join(book[k].colors)) if type == "joined" else (book[k].info, type)
            if ready and what in made:                  # made and checked when the data was built
                if m := made[what]:
                    add(m["groups"], (np.frombuffer(bytes.fromhex(m["ramp"]), "uint8").reshape(-1, 3).astype(float), []))
                continue
            inside = _within(tuple(book[k].colors), type, background, None if focus is None else tuple(focus), colorblind, not cramped, soft, span)
            if inside:
                add(inside[0], inside[1:])
    if not strict:
        found += sorted(spare, key=lambda s: len(s[2]))
    if len(found) < want:
        if not found and span is None and type in ("sequential", "diverging") and (room := _room(background)) < FULL_RANGE:
            raise ValueError(f"on a page this grey, {background}, a map with one end beside the page has only {room:.2f} of "
                             f"lightness left, and colormap() aims for {FULL_RANGE}. Leave out background, as a map may be "
                             "lighter and darker than its page, or take what there is with strict=False")
        if not found:
            near = min((s[2] for s in spare if s[2]), key=len, default=["shows its colors"])
            raise ValueError(f"no {type} map with {_as_given(groups[0]) if groups else 'these'} comes out as clear as colormap() aims for. The closest one misses "
                             f"{' and '.join(map(repr, near))}. Start from another color, leave out color-blind "
                             "readers with colorblind=False, or take the closest with strict=False")
        warnings.warn(f"found only {len(found)} of {want}; start from fewer colors or try another seed", stacklevel=2)
    maps = [_wrap(rgb, g, type, focus, missed, colorblind) for g, rgb, missed in found[:want]]
    return maps if many else maps[0]
