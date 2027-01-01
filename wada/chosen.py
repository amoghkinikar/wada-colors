"""Sets for lines and for points that were chosen by eye, from which palette() starts.

One reader made ten sets of five from Wada's colors by hand, and then judged them on 36 screens beside the best of 96 others, as bands, curves
and scatter plots, four at a time: which is best, which is worst (30 December 2026). These won. For scatter plots, the same reader liked a very
dark color and fewer hues more than for lines. Colors furthest apart by calculation, which palette() took before, were among the last.

People write about "the red line", so every color of a set has another everyday name.
"""
import numpy as np

from . import limits
from .color import contrast, distance, from_hex, hex_to_lab, look
from .roles import clearance, line_contrast

# The best first. Within a set, the order in which colors are used: any part of it passes the checks, and few colors get the clearest
BEST = ("#006eb8", "#cc1236", "#fcb315", "#1a7444", "#a1a39a")      # blue, red, yellow, green, grey
SECOND = ("#006eb8", "#f15a30", "#62c6bf", "#fcb315", "#489b6e")    # blue, orange, teal, yellow, green
CHOSEN = {
    "lines": (BEST, SECOND,
              ("#099197", "#fcb315", "#f8b6ba", "#b5b1d8", "#a1a39a"),      # teal, yellow, pink, purple, grey
              ("#005b8d", "#cc1236", "#e2b540", "#1a7444", "#70727c"),      # blue, red, yellow, green, grey
              ("#006eb8", "#e31f26", "#afd472", "#4f4086", "#f99d1b")),     # blue, red, green, purple, orange
    "points": (BEST, SECOND,
               ("#33383b", "#f37420", "#a1a39a", "#fcb315", "#f8b6ba"),     # black, orange, grey, yellow, pink
               ("#332a35", "#c55347", "#a7d4e4", "#e2b540", "#f27291"),     # black, red, blue, yellow, pink
               ("#332a35", "#5a82b3", "#e31f26", "#f99d1b", "#6450a1")),    # black, blue, red, orange, purple
}
# Those of Wada's colors that have one everyday name: from ISCC-NBS, corrected by eye. A color between two names is left out
NAMED = {
    "red": "e31f26 cc1236 ab2439 aa2e31 a62c37 da525d c55347 dd4027 82241f 802626 782631", "pink": "f9c1ce f8b6ba f37f94 f27291 bf5892",
    "orange": "f15a30 eb5324 f37420 f68c50 f99d1b c56127 c16b27", "yellow": "fcb315 e2b540 c19f2c",
    "brown": "644338 72523f 8d5a41 793327 644b1e 816646 986f2d", "green": "1a7444 009465 437742 489b6e 67c98f 87c540 afd472 004f46",
    "teal": "359b86 00908a 00939b 099197 06828e 62c6bf", "blue": "1775a3 5a82b3 006eb8 005b8d 1c4286 97acc8 a7d4e4 064f6e",
    "purple": "7d5fb3 6450a1 4f4086 a36aa5 59256a b984af 642d5e 80719e b5b1d8", "grey": "a7a7a3 a1a39a 70727c 918f80",
    "black": "272325 2d2e3d 332a35 33383b 413f3b"}
NAME = {"#" + h: name for name, hexes in NAMED.items() for h in hexes.split()}
SHADE = .2           # two colors of one name differ by this much in lightness, to be called light and dark: "light blue"


def name_of(color):
    """The everyday name of a color, or of the closest one that has a name."""
    return NAME.get(color) or NAME[min(NAME, key=dict(zip(NAME, distance(look(hex_to_lab([color])), look(hex_to_lab(list(NAME)))))).get)]


def choose(count, use, page, *, room=0, beside=(), above=None, hues=None, contrast_=None, added=0, colorblind=True, skip=0):
    """(`count` colors, up to `room` more for later) from the chosen sets for this `use`, or None if none of them fits. A set that is
    too small gets more colors that have a name.

    beside      colors in use that must look different, hex codes. A set that has them already comes first
    above       for each color, whether it may be used, such as whether it stands out more than a quiet grey
    hues        {place: hue words} for the colors that must have a certain hue
    contrast_   the least contrast with the page, a hex code, in place of what check() asks for
    added       the least contrast of the colors that a set does not have itself
    skip        so many sets that would fit are passed over"""
    hexes, need = list(NAME), contrast_ or line_contrast(page, limits)
    rgb = np.array([from_hex(h) for h in hexes])
    fits = np.array([contrast(h, page) >= need for h in hexes])
    if above is not None:
        fits &= np.array([above(h) for h in hexes])
    if beside:
        fits &= clearance(hexes, np.array([from_hex(h) for h in beside]), colorblind, by=limits) >= 1
    apart = np.array([clearance(hexes, c[None], colorblind, by=limits) for c in rgb])
    light, at = hex_to_lab(hexes)[:, 0], {h: i for i, h in enumerate(hexes)}
    strong = np.array([contrast(h, page) >= added for h in hexes])
    called = {name_of(h) for h in beside}
    new = fits & np.array([NAME[h] not in called for h in hexes])        # no second blue beside a blue, unless nothing else fits
    sets = sorted(CHOSEN[use], key=lambda s: -len(set(s) & set(beside)))
    for spare, fits in [(r, f) for f in ((new, fits) if called else (fits,)) for r in range(room, -1, -1)]:
        passed = 0
        for s in sets:
            have = [at[h] for h in s if fits[at[h]]]
            have += _more(have, count + spare - len(have), fits & strong, apart, light, hexes)
            if len(have) < count + spare or (mine := _by_hue([hexes[i] for i in have], count, hues or {})) is None:
                continue
            if passed == skip:
                return mine, [hexes[i] for i in have if hexes[i] not in mine][:spare]
            passed += 1
    return None


def _more(have, count, fits, apart, light, hexes):
    """`count` more colors, or fewer if no more fit: those with a new name first, then a lighter or darker one of a name in use. Among
    as many, the ones that stay furthest apart."""
    if count <= 0:
        return []
    names = [NAME[h] for h in hexes]
    best = (0, 0., ())

    def go(new, left, margin):
        nonlocal best
        if (len(new), margin) > best[:2]:
            best = len(new), margin, tuple(new)
        if len(new) == count:
            return
        for k, i in enumerate(left):
            if len(new) + len({names[j] for j in left[k:]}) < best[0]:      # one color of each name at most
                return
            m = min([margin, *(apart[i, j] for j in [*have, *new])])
            if len(new) + 1 == best[0] == count and m <= best[1]:
                continue
            go([*new, i], [j for j in left[k + 1:] if names[j] != names[i] and apart[i, j] >= 1], m)

    used = {names[i] for i in have}
    free = [i for i in range(len(hexes)) if fits[i] and all(apart[i, j] >= 1 for j in have)]
    go([], [i for i in free if names[i] not in used], np.inf)
    new = list(best[2])
    while len(new) < count:                              # "light blue" beside "dark blue"
        now = [*have, *new]
        ok = [i for i in free if i not in now and all(apart[i, j] >= 1 for j in now) and (
            twins := [j for j in now if names[j] == names[i]]) and len(twins) == 1 and abs(light[i] - light[twins[0]]) >= SHADE]
        if not ok:
            break
        new.append(max(ok, key=lambda i: min(apart[i, j] for j in now)))
    return new


def _by_hue(colors, count, hues):
    """The first `count` of the colors, with those that must have a certain hue in their places, or None if one is missing."""
    from .library import faint, of_hue
    may = {k: [c for c in colors if of_hue([c], words)[0] and not faint([c], words)[0]] for k, words in hues.items()}

    def go(places, given):
        if not places:
            return given
        k = min(places, key=lambda k: len(may[k]))
        for c in may[k]:
            if c not in given.values() and (found := go([p for p in places if p != k], given | {k: c})):
                return found
        return None

    given = go(list(hues), {})
    if given is None:
        return None
    rest = iter(c for c in colors if c not in given.values())
    return [given[k] if k in given else next(rest) for k in range(count)]
