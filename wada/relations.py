"""Classify a combination by how its pairs relate.

Two colors are related if their hues are close enough, and dark colors tolerate a wider
gap than light ones. A pair alone says little, since a line can be drawn between any two
colors; related pairs chain into families that cover at most a third of the hue circle,
and the pattern of families gives the combination its kind:

    homologous   one family
    one apart    a family and one unrelated color
    paired       two families
    mixed        a family and two unrelated colors
    separate     every color unrelated to the others
    neutral      at most one real color, the rest black, white or grey

Neutrals go with anything, so they never decide the kind.
"""
from itertools import combinations

import numpy as np

from .color import chroma, hex_to_lab

# How far apart two related hues can be. The lighter color of the two decides. The numbers
# are round on purpose: nearby values agree about as well with the judgments they come from.
DARK, WIDE = .5, 80    # lightness up to .5 (black 0, white 1): 80 degrees
LIGHT, NARROW = .9, 30 # lightness from .9: 30 degrees, and evenly in between
SPAN = 120             # a family never covers more of the hue circle than this, in degrees
NEUTRAL = .02          # below this chroma a color is neutral
STEP = .035            # smallest lightness step in an ordered set
OPPOSED = 120          # degrees between the hues of opposed families

KINDS = ("homologous", "one apart", "paired", "mixed", "separate", "neutral")


def _hue(lab):
    return np.degrees(np.arctan2(lab[..., 2], lab[..., 1]))


def _hue_gap(a, b):
    return abs((a - b + 180) % 360 - 180)


def _hue_limit(p, q):
    return float(np.interp(max(p[0], q[0]), [DARK, LIGHT], [WIDE, NARROW]))


def _related(p, q):
    return bool(min(chroma(p), chroma(q)) >= NEUTRAL
                and _hue_gap(_hue(p), _hue(q)) <= _hue_limit(p, q))


def related(a, b):
    """Do two hex colors look like one family?"""
    return _related(*hex_to_lab([a, b]))


def hue_limit(a, b):
    """The widest hue gap, in degrees, at which two hex colors like these look related."""
    return _hue_limit(*hex_to_lab([a, b]))


def _span(hues):
    """Degrees of the hue circle these hues cover."""
    h = np.sort(np.asarray(hues) % 360)
    return 360 - np.diff(np.append(h, h[0] + 360)).max()


def families(colors):
    """Split colors into families, largest first. Neutrals are returned separately.

    The closest related hues join first, and a family stops growing at SPAN.
    """
    lab = dict(zip(colors, hex_to_lab(colors)))
    neutral = tuple(c for c in colors if chroma(lab[c]) < NEUTRAL)
    hue = {c: _hue(lab[c]) for c in lab if c not in neutral}
    family = {c: (c,) for c in hue}
    links = [p for p in combinations(hue, 2) if _related(lab[p[0]], lab[p[1]])]
    for a, b in sorted(links, key=lambda p: _hue_gap(hue[p[0]], hue[p[1]])):
        both = family[a] + family[b]
        if family[a] != family[b] and _span([hue[c] for c in both]) <= SPAN:
            family.update(dict.fromkeys(both, both))
    return sorted(dict.fromkeys(family.values()), key=len, reverse=True), neutral


def kind(colors):
    sizes = [len(f) for f in families(colors)[0]]
    big = sum(s > 1 for s in sizes)
    if sum(sizes) < 2:
        return "neutral"
    if not big:
        return "separate"
    if len(sizes) == 1:
        return "homologous"
    if big == 1 and len(sizes) == 2:
        return "one apart"
    return "paired" if big == len(sizes) == 2 else "mixed"


def is_ordered(colors):
    """Three or more colors with a clear lightness step between each."""
    return len(colors) > 2 and bool(np.diff(np.sort(hex_to_lab(colors)[:, 0])).min() >= STEP)


def is_opposed(colors):
    """Two of its families have hues on opposite sides."""
    middle = [_hue(hex_to_lab(f).mean(0)) for f in families(colors)[0]]
    return any(_hue_gap(a, b) >= OPPOSED for a, b in combinations(middle, 2))
