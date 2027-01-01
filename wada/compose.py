"""Make new combinations from subsets and the relationships between them.

Every request becomes a list of slots, one per color, and every rule a table that says which
two colors may stand in two slots. So one search serves all requests, small or large. A set is
only as clear as its closest pair, so the search spreads that pair as far as it can. It starts
from many of his colors at once, and the list then shows the sets that look most different.
Whether any set exists, and which one is the clearest, is settled by exact.py, which leaves
nothing out.

Appealing here means following the rules already set: his colors, the kinds in relations.py,
colors far enough apart, clear steps between shades, and green away from purple. There is no
separate score for beauty: none of the twelve simple measures we tried tells his sets from
random sets of his colors with the same grouping.
"""
import itertools
import re
import warnings
from functools import lru_cache
from pathlib import Path

import numpy as np

from wada import library
from wada.aims import DISTINCT, DISTINCT_CVD, EASED, GREY, TEXT_CONTRAST
from wada.color import (LOOK, VISIONS, _lab_to_linear, chroma, contrast, from_hex, hex_to_lab,
                        lab_to_rgb, look, pairwise, rgb_to_lab, see_as, to_hex)
from wada.relations import (DARK, KINDS, LIGHT, NARROW, NEUTRAL, OPPOSED, STEP, WIDE, _hue, _hue_gap,
                            is_opposed, is_ordered, kind)
from wada.roles import clearance, describe, line_contrast
from wada.exact import Exact, Unsure
from wada.feel import leans, toward, words as feel_words

FAMILY = 60            # hue range of a suggested family; narrower than the 120 used to classify
SHADES = 20, .08       # hue range and smallest lightness step of shades
NEIGHBOR = 30, 90      # neighboring: hues this far apart; different hue: at least the first
SAME = 20              # same hue: hues no further apart than this
SEEN = .5              # two hues differ if hue alone gives this much of the distance two colors need
STRONGER = .06         # stronger or quieter: by at least this much chroma
CLOSE = .06            # new colors are at most this far from one of Wada's
ROUNDS, STARTS, STEPS = 8, 1024, 60       # search effort; starts are shared by the slots of a set
SPARE = 1000           # sets to see for each one that is shown
POWER, BROKEN = 8, 1e3 # cost of a pair: margin ** -POWER, or BROKEN if it breaks a rule
ENOUGH = 2             # times the distance that two colors need; more than this is not better
TIE = 1e-7             # at most this added to the cost of a change, to choose among equal ones at random; far
                       # below what a step of clearness changes (1e-5 for a pair at 1.999 times the distance)
# Which sets suggest() shows first: the author's taste. It only orders sets that keep every rule, and most sets are as
# clear as clearness is counted, so that without it the first would be chance. Fitted on 258 screens of five random sets
# of four, ranked best to worst, with four patterns that held on screens
# kept back, and how close the colors are to Wada's. It puts 67.6% of pairs on unseen screens in the author's order (the order
# before it, 64.8%; a second ranking of the same screens agreed on 69%), and on 640 sets of two to four graded earlier,
# whose grades it was not fitted on, it puts the better liked of two first in 80% of cases (the order before it, 79%,
# fitted on them; on the 37 sets of only Wada's colors 62% against 68%). The numbers are grades (no 0, okay 1,
# love it 2) for one unit of each measure, in OKLab, scaled on those 640. Left out on purpose: single colors, which
# foretell a little more but would lean every set to his pinks.
WIDE_ENOUGH = .6       # from the darkest to the lightest color; more than this is not better
TASTE = {"range": 1.03,        # range of lightness, up to WIDE_ENOUGH
         "dark": -.29,         # lightness of the darkest color: a dark one is better
         "green or teal": -.3, # any color of hue COLD, as strong as a hue can be seen
         "hue gap": -.89,      # how far apart the hues are, on average over the pairs of colors that show one, 1 = 180
                               # degrees; for three colors or more, as for two it foretold nothing in rounds 4 to 6
         "astray": -10.9}      # how far the colors are, on average, beyond CLOSE from one of Wada's
COLD = (112, 220)      # green and teal, in degrees
VARIETY, NEW_LOOK = .2, 3   # what a set gains for looking unlike those before it: grades for each step (the distance that
                       # two colors need, on average over the set's colors), up to so many steps
NEARLY = .85           # for a set he likes better, the closest pair may be this share as clear as it could be

FEEL = 2               # what a set gains for each unit it goes toward the feel asked for (wada.feel()), ahead of taste
RELATED = ("unrelated", "different hue", "any")   # with a feel, the hues may come this much closer when no set fits
PLAIN = 10             # what a set loses for a hue that was asked for and hardly shows: grades for each unit of faint()
AGAIN = 1              # and for each earlier set with the very same color for that hue, so that not every blue is one blue
PLAINEST = 3           # and for one that is far from the plainest of its hue, in unusual(): more than taste can make up for

ORDERS = 6             # random orders to try when the clear sets of a hue seem to run out
SEATS = 60             # ways of putting your own colors in slots that are tried

QUIET = "quiet"        # greys that recede: as close to the page as the checks allow, and standing out from
                       # it less than every other color in use
SUBSETS = (*KINDS, "shades", "greys", QUIET)
HUE_RELATIONS = ("unrelated", "different hue", "complementary", "neighboring", "same hue", "evenly spaced", "any")
MIRROR = {"lighter": "darker", "darker": "lighter", "stronger": "quieter", "quieter": "stronger"}
RELATIONS = (*HUE_RELATIONS, *MIRROR, "same lightness")
LOOSEN = .5, 2 / 3     # too few sets differ: less contrast with the page, in steps of .5, to at most a third less
USES = ("lines", "points", "text", "areas", "guides", "any")


def compared(a, b):
    """Whether two colors with these uses must look different: only where their shape does not tell them
    apart already. Text is compared with other text only, and guides (axes, gridlines, borders) with nothing."""
    return "guides" not in (a, b) and (a == "text") == (b == "text")


# ---------------------------------------------------------------- the colors to draw from

class _Far(dict):
    """{(how it is drawn, whether for color-blind readers too): how far every two colors are apart}, each made when first asked for."""
    def __init__(self, views):
        self.views = views

    def __missing__(self, key):
        mark, colorblind = key
        out = pairwise(look(self.views[0], mark)) / DISTINCT if not colorblind else np.minimum.reduce(
            [self[mark, False], *(pairwise(look(v, mark)) / DISTINCT_CVD for v in self.views[1:])])
        self[key] = out
        return out


class _Pool:
    def __init__(self, names, hexes, weight, original):
        self.names, self.hexes, self.weight, self.original = names, hexes, weight, original
        rgb = np.array([from_hex(h) for h in hexes])
        self.lab = hex_to_lab(hexes)
        self.L, self.C, self.H = self.lab[:, 0], chroma(self.lab), _hue(self.lab) % 360
        views = [rgb_to_lab(see_as(rgb, v)) for v in VISIONS]
        self.far = _Far(views)                                        # 1 is just far enough
        his = hex_to_lab(list(library.colors.values()))
        self.astray = np.maximum(np.linalg.norm(self.lab[:, None] - his[None], axis=-1).min(1) - CLOSE, 0)
        self.gap = _hue_gap(self.H[:, None], self.H[None])
        # A hue shows as much as its color is strong. So: how far apart the two hues are at the
        # chroma of the weaker color, when nothing else differs.
        weaker = np.minimum.outer(self.C, self.C)
        self.seen = 2 * LOOK[None][1] * weaker * np.sin(np.radians(self.gap / 2)) / DISTINCT
        self.related = (weaker >= NEUTRAL) & (self.gap <= np.interp(
            np.maximum.outer(self.L, self.L), [DARK, LIGHT], [WIDE, NARROW]))
        green, purple = ((self.C >= .035) & x for x in ((self.H >= 125) & (self.H < 195),
                                                        (self.H >= 290) | (self.H < 5)))
        self.clash = np.outer(green, purple) | np.outer(purple, green)

    def member(self, source):
        """Which colors belong to "wada", "near", "any" or a list of hex codes."""
        if source == "any":
            return np.ones(len(self.hexes), bool)
        if source in ("wada", "near"):
            return self.original | (source == "near") & np.char.startswith(self.names, "near ")
        return np.isin(self.hexes, source)


@lru_cache(maxsize=2)
def _new(step=.04):
    """Evenly spaced colors from all that a screen can show, but for copies of Wada's: (names, hex codes). Those
    close to one of his, and no stronger than it, are named after it; the others have their hex code for a name."""
    grid = np.stack(np.meshgrid(np.arange(.06, 1, step), *[np.arange(-.32, .32, step)] * 2, indexing="ij"), -1).reshape(-1, 3)
    linear = _lab_to_linear(grid)
    grid = grid[(linear.min(1) >= 0) & (linear.max(1) <= 1)]
    names, lab = list(library.colors), hex_to_lab(list(library.colors.values()))
    far = np.linalg.norm(grid[:, None] - lab[None], axis=-1)
    k = far.argmin(1)
    near = (far.min(1) <= CLOSE) & (chroma(grid) <= chroma(lab)[k])
    keep = far.min(1) >= step / 2
    hexes = [to_hex(c) for c in lab_to_rgb(grid[keep])]
    return [f"near {names[i]}" if n else h for i, n, h in zip(k[keep], near[keep], hexes)], hexes


@lru_cache(maxsize=8)
def _pool(source):
    """`source` is "wada", "near", "any" or a tuple of hex codes, or several of these in a tuple."""
    names, hexes = list(library.colors), list(library.colors.values())
    used = [float(sum(n in c.names for c in library.combinations.values())) for n in names]
    original = len(hexes)
    if "near" in source or "any" in source:
        more, new = zip(*[(n, h) for n, h in zip(*_new()) if "any" in source or n.startswith("near ")])
        names, hexes, used = names + [*more], hexes + [*new], used + [float(np.median(used))] * len(new)
    extra = [h for s in source if s not in ("wada", "near", "any") for h in s if h not in hexes]
    extra = list(dict.fromkeys(extra))
    return _Pool(names + extra, hexes + extra, np.array(used + [float(np.median(used))] * len(extra)),
                 np.arange(len(hexes) + len(extra)) < original)


def hexes_of(what):
    """Hex codes of colors in any form, each once; see library.hexes()."""
    return tuple(dict.fromkeys(library.hexes(what)))


TABLE = 20           # a list of more colors than this, all as numbers, is a colormap, as for matplotlib's lists


def _seen(avoid):
    """What to stay clear of, as [(whether it is a colormap, sRGB (n, 3) from 0 to 255), ...]. Takes a color, a
    colormap in any form that check() takes, a Combination, a palette, {name: color}, or a list of these. A name is
    first one of Wada's colors, then a colormap, as "gray" and "pink" are, then a color of matplotlib's."""
    import matplotlib as mpl
    from wada.colormaps import _array
    a_map = lambda x: [(True, _array(x)[::4])]
    if isinstance(avoid, mpl.colors.Colormap) or isinstance(avoid, Path):
        return a_map(avoid)
    if isinstance(avoid, str) and avoid in set(mpl.colormaps) and avoid.lower() not in library._by_name:
        return a_map(avoid)
    if library.is_one(avoid):
        try:
            return [(False, np.array([from_hex(library.color(avoid))]))]
        except library.NoColor as e:
            if not isinstance(avoid, str):
                raise
            try:
                return a_map(avoid)                                          # a file
            except ValueError as no_map:
                raise ValueError(f"{e} And {no_map}") from None
    if hasattr(avoid, "colors"):
        avoid = avoid.colors
    if isinstance(avoid, dict):
        avoid = avoid.values()
    if not np.iterable(avoid):
        library.color(avoid)                                                 # which says what a color is
    avoid = list(avoid)
    numbers = avoid and all(library.is_one(a) and not isinstance(a, str) for a in avoid)
    if numbers and (len(avoid) > TABLE or np.max([max(a) for a in avoid]) > 1):
        return a_map(np.array(avoid))
    return [part for a in avoid for part in _seen(a)]


def rgb_of(avoid):
    """sRGB (n, 3), 0 to 255, of what to stay clear of, in any form; see _seen()."""
    return np.concatenate([rgb for _, rgb in _seen(avoid)] or [np.empty((0, 3))])


def cells_of(avoid):
    """rgb_of(avoid), or None if there is nothing to stay clear of: avoid=None, and an empty list."""
    cells = None if avoid is None else rgb_of(avoid)
    return cells if cells is not None and len(cells) else None


# ---------------------------------------------------------------- quiet greys

def loudness(colors, page):
    """How far hex codes stand out from the page, by lightness and strength together."""
    return np.linalg.norm(look(hex_to_lab(colors)) - look(hex_to_lab([page])), axis=1)


@lru_cache(maxsize=32)
def _ladder(page):
    """Greys from the page on, in steps too small to see: (hex codes, loudness, contrast with the page)."""
    near = hex_to_lab([page])[0, 0]
    L = np.arange(near, -.001, -.005) if near > .5 else np.arange(near, 1.001, .005)
    hexes = list(dict.fromkeys(to_hex(c) for c in lab_to_rgb(np.c_[L, 0 * L, 0 * L])))
    return hexes, loudness(hexes, page), np.array([contrast(h, page) for h in hexes])


def _quiet_enough(on, need):
    """Which greys of a ladder, of contrast `on` with the page, are quiet because they must reach a contrast: the first
    that does, and those up to 3:1, as the first may look like a pale color of the data."""
    return (np.arange(len(on)) == (on >= need).argmax()) | (on >= need) & (on <= 3) if need else np.zeros(len(on), bool)


def quiet_greys(count, louder, others, page, need=None, colorblind=True, avoid=None, lines=None, printed=False, skip=0):
    """`count` greys as close to the page as the checks allow, nearest first, or None: the one rule for
    suggest() and palette(). They stand out from the page as areas must, and reach the contrast `need`. They
    stand out from it less than every color in `louder`, by lightness and strength together, except for those that
    are as quiet as `need` allows; see _quiet_enough(). They stay apart from `others`, also for color-blind
    readers and, with `printed`, in grey, and clear of `avoid`, sRGB (n, 3). Colors are hex codes.
    If the greys are thin lines, `lines` holds the colors that are too: they are told apart as lines.
    `skip` leaves out that many of the quietest."""
    hexes, loud, on = _ladder(page)
    able = on >= (need or 1)
    if not able.any():
        return None
    ceiling = loudness(louder, page).min() if len(louder) else np.inf
    able &= (loud < ceiling) | _quiet_enough(on, need)
    rgb = lambda colors: np.array([from_hex(c) for c in colors])
    clear = lambda colors, mark=None: clearance(hexes, colors, colorblind, mark) >= 1
    able &= clear(rgb([page]))
    if others:
        able &= clear(rgb(others))
        if printed:
            able &= abs(hex_to_lab(hexes)[:, :1] - hex_to_lab(others)[:, 0]).min(1) >= GREY * printed
    if lines:
        able &= clear(rgb(lines), "line")
    if avoid is not None and len(avoid):
        # a little more than enough, as palette() has these colors as hex codes and check() has them in full
        able &= clearance(hexes, np.round(avoid), colorblind, None if lines is None else "line") >= 1.01
    chosen = []
    while len(chosen) < count:
        if not able.any():
            return None
        chosen.append(hexes[np.flatnonzero(able)[min(skip, able.sum() - 1)]])
        skip = 0
        able &= clear(rgb(chosen)) & (clear(rgb(chosen), "line") if lines is not None else True)
        if printed:
            able &= abs(hex_to_lab(hexes)[:, 0] - hex_to_lab(chosen[-1:])[0, 0]) >= GREY * printed
    return chosen


# ---------------------------------------------------------------- reading the parts of a request

def plain_numbers(x):
    """Numbers of numpy's as Python's own, also inside lists, tuples and dicts."""
    if isinstance(x, np.generic):
        return x.item()
    if type(x) in (list, tuple):
        return type(x)(map(plain_numbers, x))
    return {plain_numbers(k): plain_numbers(v) for k, v in x.items()} if type(x) is dict else x


def read(name, value, start=None):
    """(class or None, member names or a number, colors) for one family of a request by names, as palette()
    and suggest() take it. Colors alone, as many as there are members, are given."""
    start = hexes_of(start) if start is not None else ()
    if isinstance(value, tuple) and len(value) == 3 and value[0] in SUBSETS:
        if start:
            raise ValueError(f"{name!r} has colors to start from in two places")
        value, start = value[:2], hexes_of(value[2])
    if isinstance(value, dict) and value:
        if start:
            raise ValueError(f"{name!r} has its colors already, so it cannot start from others")
        return None, [str(m) for m in value], tuple(map(library.color, value.values()))
    if isinstance(value, library.Combination) or _are_colors(value):
        return None, len(hexes_of(value)), hexes_of(value)          # colors, also a subset from suggest()
    kind = None
    if isinstance(value, str) and value == QUIET:
        kind, value = QUIET, 1
    elif isinstance(value, tuple) and len(value) == 2 and value[0] in SUBSETS:
        kind, value = value
    if isinstance(value, (list, tuple)) and value and all(isinstance(v, str) for v in value):
        if len(set(value)) < len(value):
            raise ValueError(f"{name!r} lists a member twice")
        value = list(value)
    elif not (isinstance(value, int) and not isinstance(value, bool) and value > 0):
        raise ValueError(f"{name!r} needs a number of colors, a list of member names or a color, not {value!r}")
    if kind == QUIET:
        _greys_only(start, repr(name))
    return kind, value, start


def _are_colors(value):
    """Whether the value of a family is its colors. A list of words is the names of its members, unless every
    word is a color and one can be nothing else, such as "#cb2f43"."""
    if library.is_one(value):
        return not isinstance(value, str) or value not in SUBSETS
    if not isinstance(value, (list, tuple, np.ndarray)) or not len(value):
        return False
    if not all(isinstance(v, str) for v in value):
        return all(map(library.is_one, value))
    sure = [bool(re.match(r"#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$|rgba?\(|tab:|xkcd:", v.strip().lower())) for v in value]
    return any(sure) and all(s or _is_name(v) for s, v in zip(sure, value))


def _is_name(word):
    """Whether a word is the name of a color."""
    try:
        return bool(library.color(word)) and not re.fullmatch(r"[\d.]+|C\d+", word)
    except ValueError:
        return False


def named_after_colors(name, value):
    """A warning for a family whose members all have names of colors, as these may have been meant; or None."""
    if isinstance(value, (list, tuple)) and len(value) and all(isinstance(v, str) for v in value) and \
            not _are_colors(value) and all(map(_is_name, value)):
        return (f"{', '.join(map(repr, value))} in {name!r} are read as names of its members, and wada chooses their colors. "
                f"To use the colors of those names, give both: {{{name!r}: {{{', '.join(f'{v!r}: {v!r}' for v in value)}}}}}")


def size_of(members):
    return members if isinstance(members, int) else len(members)


def most_first(hexes, page):
    """The members of a new family: the first stands out most from the page."""
    near = hex_to_lab([page])[0, 0]
    return sorted(hexes, key=lambda h: -abs(hex_to_lab([h])[0, 0] - near))


def _greys_only(colors, what):
    if bad := [c for c in colors if chroma(hex_to_lab([c]))[0] >= NEUTRAL]:
        raise ValueError(f"{what} is quiet, so it takes only greys, not {bad[0]}")


def _by_number(what, options):
    """A request by names as one by numbers: (its names, its families as read() gives them, subsets, options)."""
    names, read_as = [str(n) for n in what], [read(str(n), v) for n, v in what.items()]
    subsets = [list(colors) if kind is None and len(colors) == size_of(members) else
               (kind or "homologous", size_of(members), colors) for kind, members, colors in read_as]

    def number(key):
        if key == "rest":
            return key
        if isinstance(key, tuple):
            return tuple(map(number, key))
        if str(key) not in names:
            raise ValueError(f"there is no {key!r} in this request; it has {', '.join(map(repr, names))}")
        return names.index(str(key))

    return names, read_as, subsets, {k: {number(n): x for n, x in v.items()} if isinstance(v, dict) else v
                                     for k, v in options.items()}


def _members(family, hexes, page):
    """The colors of one family as palette() gives them: one color, several, or {member: color} if named."""
    kind, members, start = family
    if start and len(start) == size_of(members):
        hexes = start
    elif kind != QUIET:
        hexes = most_first(hexes, page)
    return dict(zip(members, hexes)) if not isinstance(members, int) else hexes[0] if len(hexes) == 1 else tuple(hexes)


def _recipe(name, n):
    """The families inside a subset, as (size, type)."""
    if name == GROUP:
        return [(n, GROUP)]
    least = {"one apart": 3, "paired": 4, "mixed": 4, "neutral": 2}.get(name, 1)
    if name not in SUBSETS:
        raise ValueError(f"a subset must be one of {', '.join(SUBSETS)}, not {name!r}")
    if not isinstance(n, int) or n < least:
        raise ValueError(f"{name!r} needs at least {least} color{'s' * (least > 1)}, not {n!r}")
    return {"homologous": [(n, "family")], "shades": [(n, "shades")], "greys": [(n, "greys")],
            "one apart": [(n - 1, "family"), (1, "family")],
            "paired": [(n - n // 2, "family"), (n // 2, "family")],
            "mixed": [(n - 2, "family"), (1, "family"), (1, "family")],
            "separate": [(1, "family")] * n,
            "neutral": [(1, "family"), (n - 1, "greys")], QUIET: [(n, QUIET)]}[name]


GROUP = "ready-made"


def _subset(s):
    """(class, size, starting colors) from 3, ("shades", 3) or ("shades", 3, "Scarlet").
    Colors alone, such as "Scarlet" or ["Scarlet", "Carmine"], are a ready-made group."""
    if isinstance(s, int):
        return "homologous", s, ()
    if isinstance(s, str) and s == QUIET:
        return QUIET, 1, ()
    if library.is_one(s) or isinstance(s, library.Combination) or len(s) and not any(isinstance(x, int) for x in s):
        group = hexes_of(s)
        return GROUP, len(group), group
    if len(s) not in (2, 3):
        raise ValueError(f"a subset is a number, (class, n), (class, n, colors) or a list of colors, not {s!r}")
    return s[0], s[1], hexes_of(s[2]) if len(s) == 3 else ()


def _between(between, count, quiet=()):
    """{(i, j): relations} for every pair of subsets with i < j. Those in `quiet` have none: they only recede."""
    out = {(i, j): () for j in range(count) for i in range(j)}
    chosen = between if isinstance(between, dict) else {"rest": between}
    rest = [(p, chosen.get("rest", "unrelated")) for p in out
            if p not in chosen and p[::-1] not in chosen]
    for pair, names in rest + [x for x in chosen.items() if x[0] != "rest"]:
        names = (names,) if isinstance(names, str) else tuple(names)
        bad = [x for x in names if x not in RELATIONS]
        if bad:
            raise ValueError(f"a relationship must be one of {', '.join(RELATIONS)}, not {bad[0]!r}")
        i, j = pair
        if i == j or not (0 <= i < count and 0 <= j < count):
            raise ValueError(f"no subsets {pair}; they are numbered 0 to {count - 1}")
        if {i, j} & set(quiet):
            if pair in chosen:
                raise ValueError(f"subset {i if i in quiet else j} is quiet: it recedes behind every other color, so it "
                                 "takes no relationship")
            continue
        if i > j:
            i, j, names = j, i, tuple(MIRROR.get(x, x) for x in names)
        if not any(x in HUE_RELATIONS for x in names):       # only lighter and such: hue as for the rest
            usual = chosen.get("rest", ())
            usual = (usual,) if isinstance(usual, str) else usual
            names = (*([x for x in usual if x in HUE_RELATIONS] or ["unrelated"]), *names)
        out[i, j] = names
    if not isinstance(between, dict) and count - len(quiet) > 2 and any("complementary" in x for x in out.values()):
        raise ValueError("more than two subsets cannot all be complementary; say which, "
                         'as in between={(0, 1): "complementary"}')
    return out


def _each(value, count, usual=None):
    """One value for every subset, or {subset: value, "rest": value}, as a list."""
    if not isinstance(value, dict):
        return [value] * count
    if bad := [k for k in value if k != "rest" and k not in range(count)]:
        raise ValueError(f"no subset {bad[0]!r}; they are numbered 0 to {count - 1}")
    return [value.get(k, value.get("rest", usual)) for k in range(count)]


def _of_hue(source, words):
    """Hex codes of a hue, from Wada's colors, these and new ones near them, or any."""
    out = tuple(library.colors(hue=words).values())
    if source == "wada":
        return out
    for step in (.04, .02):                              # smaller steps for a narrow hue, such as teal
        more = [h for n, h in zip(*_new(step)) if source == "any" or n.startswith("near ")]
        more = np.array(more)[library.of_hue(more, words)].tolist()
        if len(more) >= 60:
            break
    return (*out, *more)


def sources(colors, count):
    """Where each subset takes its colors from: "wada", "near", "any" or a tuple of hex codes."""
    each = _each(colors, count, "wada")
    out = [_of_hue(*hue) if (hue := library.hue_from(c)) else c if library.is_one(c) else hexes_of(c) for c in each]
    if bad := [c for c, got in zip(each, out) if got is c and not (isinstance(c, str) and c in ("wada", "near", "any"))]:
        raise ValueError(f"colors must be 'wada', 'near', 'any', a hue such as 'blue', 'pale blue', 'brown or yellow' "
                         f"or 'any blue', or a list of colors, not {bad[0]!r}")
    if empty := [library.hue_from(c) for c, got in zip(each, out) if not len(got)]:
        source, words = empty[0]
        raise ValueError(f"no color a screen can show is {words!r}" if source == "any" else
                         f"none of Wada's colors {'or new ones near them ' if source == 'near' else ''}are {words!r}: "
                         + " or ".join(f'"{x} {words}"' for x in ("near", "any")[source == "near":]) + " makes new ones")
    return out


_ratio = contrast                 # the contrast of two colors, under a name that options cannot hide


def _floors(contrast, count):
    """The least contrast with the page for each subset, or None where `use` decides."""
    floors = _each(contrast, count)
    for f in floors:
        if f is not None and (isinstance(f, bool) or not isinstance(f, (int, float)) or not 1 <= f <= 21):
            raise ValueError(f"contrast is a ratio from 1 to 21, such as 3 or 4.5, not {f!r}")
    return floors


# ---------------------------------------------------------------- the rules, as tables

def _table(p, names, mark, compare, colorblind, count, printed=False, loud=None, share=1):
    """(allowed, margin) for two slots that stand in these relations: table[a, b] is for color a in
    the first and b in the second. The margin is how clearly they differ; 1 is just enough.
    Without `compare` they may look alike, as their shape tells them apart, but they are not one color.
    `loud` says how far each color stands out from the page, for quiet greys. `share` is how much of the
    usual distance is enough."""
    L, C = p.L, p.C
    grey = C < NEUTRAL
    grey = grey[:, None] | grey[None]                     # greys go with any hue
    rise, margin = L[None] - L[:, None], p.far[mark, colorblind] / share
    if printed:                                           # also apart in a black-and-white print
        margin = np.minimum(margin, abs(rise) * LOOK[mark][0] / (GREY * printed))
    if not compare:
        margin = np.where(np.eye(len(L), dtype=bool), 0, float(ENOUGH))
    hue = {"unrelated": ~p.related, "different hue": p.gap >= NEIGHBOR[0], "complementary": p.gap >= OPPOSED,
           "neighboring": (p.gap >= NEIGHBOR[0]) & (p.gap <= NEIGHBOR[1]), "evenly spaced": p.gap >= .75 * 360 / count}
    ok = margin >= 1
    for name in names:
        if name in hue:
            ok = ok & (grey | hue[name] & (p.seen >= SEEN))
        elif name == "same hue":
            ok = ok & (grey | (p.gap <= SAME))
        elif name == "family":
            ok = ok & (grey | p.related & (p.gap <= FAMILY))
        elif name == "shades":
            ok, margin = ok & (grey | (p.gap <= SHADES[0])) & (rise >= SHADES[1]), np.minimum(margin, rise / SHADES[1])
        elif name in ("lighter", "darker"):
            ok = ok & ((-rise if name == "lighter" else rise) >= STEP)
        elif name in ("stronger", "quieter"):
            ok = ok & ((C[:, None] - C[None]) * (1 if name == "stronger" else -1) >= STRONGER)
        elif name == "rising":
            ok = ok & (rise >= STEP)
        elif name == "same step":
            ok = ok & (abs(rise) <= STEP)
        elif name == "any step":
            ok = ok & (abs(rise) >= STEP)
        elif name == "louder":
            ok = ok & (loud[:, None] > loud[None])
        elif name == "recedes":
            ok = ok & (loud[:, None] < loud[None])
    return ok, margin


def _slot_rules(slots, rules, rank, ordered):
    """The names of the rules between every two slots."""
    matched = {k for pair, names in rules.items() if "same lightness" in names for k in pair}
    out = {}
    for t, (j, g, type_) in enumerate(slots):
        for s, (i, f, other) in enumerate(slots[:t]):
            if QUIET in (type_, other):                       # no hue or step, only behind the rest
                out[s, t] = () if type_ == other else ("louder",) if type_ == QUIET else ("recedes",)
                continue
            if i != j:
                names = tuple(x for x in rules[i, j] if x != "same lightness")
                if "same lightness" in rules[i, j] and rank[s] == rank[t]:
                    names += "same step",
            elif f != g:
                names = "unrelated",
            else:
                names = () if type_ == "greys" else (type_,)
                if i in matched and type_ != "shades":
                    names += "rising",
            out[s, t] = names + (("any step",) if ordered else ())
    return out


# ---------------------------------------------------------------- the search

def _supported(dom, tables):
    """Drop colors that no color in some other slot goes with, again and again."""
    while True:
        before, done = dom.sum(), {}
        for (s, t), (a, _) in tables.items():
            for to, by, turned in ((s, t, False), (t, s, True)):
                key = id(a), turned, dom[by].tobytes()        # slots with the same rules and colors: worked out once
                if key not in done:
                    done[key] = a[dom[by]].any(0) if turned else a[:, dom[by]].any(1)
                dom[to] &= done[key]
        if dom.sum() == before:
            return dom


def _begin(dom, p, rng):
    """The random part of _search(): (a color for each slot of each start, the slot that keeps it, a tie-break)."""
    k, n = dom.shape
    starts = max(STARTS // k, 8)
    draw = dom * np.maximum(p.weight, 1e-9)
    X = np.stack([rng.choice(n, starts, p=d / d.sum()) for d in draw], 1)
    free = np.flatnonzero(dom.sum(1) > 1)
    stays = rng.choice(free, starts) if len(free) > 1 else None       # the starting color stays
    return X, stays, rng.random((starts, 1, n))


def _pass(dom, p, rng):
    """Use up the random numbers of a search that is not needed, so that the next finds what it always did."""
    starts = len(_begin(dom, p, rng)[0])
    for _ in range(STEPS):
        rng.integers(0, len(dom), starts)


def _search(dom, tables, p, rng, enough=None):
    """(every set on the way that breaks no rule, the set that breaks the fewest).

    Each set starts from one of his colors, which stays, and random others. In every step it makes
    the single change that spreads its closest pairs most, also when that is a step back, and does
    not undo it for a while (tabu search). Changes that are as good are chosen among at random: the
    first in the list would be one of his colors or a dark one, as the new colors run dark to pale, so
    a pale blue beside a dark color, as clear as a pale pink is, would hardly ever be seen.
    It ends early when `enough` says so of the sets found in a step."""
    k, n = dom.shape
    X, stays, tie = _begin(dom, p, rng)
    starts = len(X)
    each, kinds = np.arange(starts), list({id(x): x for x in tables.values()}.values())
    use = np.flatnonzero(dom.any(0))                                  # a color that no slot may take is never tried
    small, cut, at = len(use), np.ix_(use, use), np.zeros(n, int)
    at[use] = np.arange(small)
    X = at[X]
    cost = np.zeros((2 * len(kinds) + 1, small, small), np.float32)   # the last one: not judged
    which = np.full((k, k), len(cost) - 1)
    for m, (ok, margin) in enumerate(kinds):
        near = np.clip(margin[cut], .5, ENOUGH) ** -POWER - ENOUGH ** -POWER + p.clash[cut]
        cost[2 * m] = np.where(ok[cut], near, BROKEN)
        cost[2 * m + 1] = cost[2 * m].T
        for (s, t), x in tables.items():
            if x is kinds[m]:
                which[s, t], which[t, s] = 2 * m, 2 * m + 1
    lines, rows, slots = cost.reshape(-1, small), which * small, np.arange(k) * small
    total = np.where(dom[:, use], 0, 1e6).astype(np.float32)[None].repeat(starts, 0)   # cost of each color in each slot
    for s in range(k):
        for t in range(k):
            total[:, s] += cost[which[t, s], X[:, t]] if s != t else 0
    if stays is not None:
        total[each, stays] += 1e6 * (np.arange(small) != X[each, stays][:, None])
    tie = (tie * TIE).astype(np.float32)[:, :, use].astype(float)     # which of equal changes: at random
    until, best, least, good = np.zeros((starts, k * small), np.int32), X.copy(), np.full(starts, np.inf), []
    diff, change, new, last = np.empty_like(total), np.empty((starts, k, small)), np.empty_like(total), np.empty_like(total)
    whole, less, flat = (x.reshape(starts, -1) for x in (total, diff, change))
    left = []                                                         # what was given up in the last steps
    for step in range(STEPS):
        place = slots + X
        own = whole[each[:, None], place]
        now = own.sum(1) / 2
        good.append(X[now < BROKEN / 2])
        better = now < least
        best[better], least[better] = X[better], now[better]
        if enough is not None and len(good[-1]) and enough(use[good[-1]]):
            for _ in range(step, STEPS):
                rng.integers(0, k, starts)
            break
        np.subtract(total, own[:, :, None], out=diff)
        np.add(diff, tie, out=change)
        for q in left:
            hot = until[each, q] > step
            e, c = each[hot], q[hot]
            flat[e, c] = less[e, c].astype(float) + 1e5 + tie[e, 0, c % small]
        flat[each[:, None], place] = 1e7                              # every step changes something
        s, c = np.divmod(flat.argmin(1), small)
        old = X[each, s]
        until[each, s * small + old] = step + 4 + rng.integers(0, k, starts)
        left = [*left, s * small + old][-(k + 3):]
        np.take(lines, rows[s] + c[:, None], axis=0, out=new, mode="clip")
        np.take(lines, rows[s] + old[:, None], axis=0, out=last, mode="clip")
        new -= last
        total += new
        X[each, s] = c
    return use[np.concatenate(good)], use[best[least.argmin()]]


def _closest(X, tables):
    """Margin of the closest pair of each set; 0 if a pair breaks a rule."""
    worst = np.full(len(X), float(ENOUGH))
    for (s, t), (ok, margin) in tables.items():
        worst = np.minimum(worst, ok[X[:, s], X[:, t]] * margin[X[:, s], X[:, t]])
    return worst


def _shared(far, one, others, above=None):
    """For each set in `others`, how many of its colors look like a color of `one` (closer than the
    limit), each color matched to at most one other, in the order that matches the most. With `above`,
    exact only where it decides whether the count exceeds `above`: elsewhere a bound on the same side."""
    same = far[one][:, others].transpose(1, 0, 2) < 1                 # set, color of one, color of other
    n = same.shape[1]
    out = np.minimum(same.any(2).sum(1), same.any(1).sum(1))          # at most this many
    taken, least = np.zeros((len(same), n), bool), np.zeros(len(same), int)
    for i in range(n):                                                # at least this many: match greedily
        free = same[:, i] & ~taken
        hit = free.any(1)
        taken[hit, free[hit].argmax(1)] = True
        least += hit
    if above is None:                                                 # exact where the bounds differ
        todo = np.flatnonzero(least < out)
    else:
        out = np.where(least > above, least, out)
        todo = np.flatnonzero((out > max(1, above)) & (least <= above))
    if n <= 6:
        perms = np.array(list(itertools.permutations(range(n))))
        for part in np.array_split(todo, max(1, len(todo) * len(perms) // 200000)):
            out[part] = same[part][:, np.arange(n), perms].sum(2).max(1)
    else:
        from scipy.optimize import linear_sum_assignment       # loads in 0.7 s, so only when needed
        for j in todo:
            r, c = linear_sum_assignment(~same[j])
            out[j] = same[j][r, c].sum()
    return out


def _alike(a, b, given=()):
    """Two sets look alike when more than half of their new colors look the same as one of the
    other's, each matched to at most one, in the order that matches the most (as in _choose)."""
    from scipy.optimize import linear_sum_assignment
    A, B = (look(hex_to_lab([c for c in s if c not in given])) for s in (a, b))
    same = np.linalg.norm(A[:, None] - B[None], axis=-1) < DISTINCT
    r, c = linear_sum_assignment(~same)
    return same[r, c].sum() > len(A) // 2


def _looser(request, plan, found, count, seed):
    """More sets for a crowded request: the same request with less contrast with the page, a step at a
    time, keeping only sets unlike all found so far. Never looser on any other rule."""
    given = {plan.p.hexes[c] for _, c in plan.given}
    own = {i for i, (name, *_) in enumerate(plan.asked) if name in (GROUP, QUIET)}     # kept as they are
    plain = lambda c: [h for i, part in enumerate(c.info["subsets"]) if i not in plan.quiet for h in part]
    ladders = [[] if n is None or i in own else
               [n - LOOSEN[0] * k for k in range(1, 99) if n - LOOSEN[0] * k >= n * LOOSEN[1] - 1e-9]
               for i, n in enumerate(plan.needs)]
    added = []
    for step in range(max(map(len, ladders))):
        each = [None if n is None else (ladder[min(step, len(ladder) - 1)] if ladder else n)
                for n, ladder in zip(plan.needs, ladders)]
        said = ", ".join(dict.fromkeys(f"{e:g}:1 instead of {n:g}:1" for e, n in zip(each, plan.needs) if n and e != n))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            more = suggest(**(request | {"contrast": dict(enumerate(each))}), count=count, seed=seed, _loosen=False)
        for c in more:
            if len(found) + len(added) < count and not any(_alike(plain(c), plain(o), given) for o in found + added):
                added.append(library.Combination(None, c.names, c.colors, c.info | {"loosened": f"contrast with the page {said}"}))
        if len(found) + len(added) >= count:
            break
    return added


def _liking(p, X):
    """The grade that each set, a row of colors, is expected to get, but for a constant; see TASTE."""
    seen = p.C >= .035
    cold = seen & ((p.H - COLD[0]) % 360 < COLD[1] - COLD[0])
    i, j = np.triu_indices(X.shape[1], 1)
    both = seen[X[:, i]] & seen[X[:, j]]                              # pairs of colors that both show a hue
    gap = np.where(both, p.gap[X[:, i], X[:, j]], 0).sum(1) / np.maximum(both.sum(1), 1) / 180
    each = {"range": np.minimum(np.ptp(p.L[X], axis=1), WIDE_ENOUGH),
            "dark": p.L[X].min(1),
            "green or teal": cold[X].any(1),
            "hue gap": gap * (X.shape[1] > 2),
            "astray": p.astray[X].mean(1)}
    return sum(TASTE[k] * v for k, v in each.items())


def _choose(plan, X, good, count, pad=False, liked=True):
    """As many sets as asked for that look different, with the highest closest pair at which that
    is possible, or nearly; of these the ones expected to be liked best, unless `liked` is False. Two sets
    look different when at least half of their new colors have no match in the other. pad=True fills up
    with sets that look alike when there are not enough."""
    given, keep = [c for _, c in plan.given], {}
    order = np.argsort(-good, kind="stable")
    order = order[np.sort(np.unique(np.sort(X[order], 1), axis=0, return_index=True)[1])]
    X, good, far = X[order], good[order], plan.p.far[None, False]
    new = X[~np.isin(X, given)].reshape(len(X), -1)
    last = plan.p.clash[new[:, :, None], X[:, None]].any((1, 2))      # green with purple
    ok = lambda k: keep[k] if k in keep else keep.setdefault(k, plan.keeps(plan.parts(X[k])))
    half, alike, apart = new.shape[1] // 2, {}, {}
    best = _liking(plan.p, X) if liked and X.shape[1] > 1 else good       # the order to show them in
    if plan.feel:                                                     # the feel asked for, then taste
        best = (best if best is not good else 0) + FEEL * plan.feeling(X)
    hued = [k for k, s in enumerate(plan.colored) if plan.slots[s][0] in plan.hues]
    faint, unusual = plan.faint(X)                                    # where a hue was asked for: how little it shows
    plain = ~last & (faint <= 0)
    if not plain.any():
        plain = ~last

    def unlike_of(k):
        """How different every set is from set k, on average over the colors; kept, as the search
        below picks the same sets again for each floor it tries."""
        if k not in apart:
            f = far[new[k]][:, new]
            apart[k] = f.min(0).mean(1) / 2 + f.min(2).mean(0) / 2
        return apart[k]

    if best is not good:
        best = best - PLAIN * faint - PLAINEST * unusual

    def spread(allowed, least, picked=(), first=best, trade=False, order=None):
        """The highest on `first`, then each time the set least like those picked, or with trade=True the best mix of
        `first` and unlike those picked, or the highest on `order`, until all look like one of them. least=None: only sets that look different from
        every one picked; otherwise any set farther than least."""
        picked, unlike, todo = [], np.full(len(X), np.inf), list(picked)
        times = np.zeros(len(plan.p.hexes))               # how often each color was picked for a hue that was asked for
        near = np.zeros(len(X), bool)
        while todo or len(picked) < count and (left := allowed & (unlike > (-.5 if least is None else least))
                                                         & ~near).any():
            value = first if not picked else order if order is not None else \
                first + VARIETY * np.minimum(unlike, NEW_LOOK) - AGAIN * times[X[:, hued]].sum(1) if trade else unlike
            k = todo.pop(0) if todo else int(np.where(left, value, -np.inf).argmax())
            unlike[k] = -1
            if ok(k):                                     # unlike: how different from the closest
                picked.append(k)                          # picked set, on average over the colors
                times[X[k, hued]] += 1
                unlike = np.minimum(unlike, unlike_of(k))
                if least is None and len(picked) < count:         # there is another to choose
                    near |= alike[k] if k in alike else alike.setdefault(k, _shared(far, new[k], new, half) > half)
        return picked

    def highest(value, allowed):
        """The sets with at least the highest floor on `value` that leaves `count` looks, and that floor."""
        floors = np.unique(value[allowed]) if allowed.any() else [value.min()]
        low, high = 0, len(floors) - 1
        while low < high:
            mid = (low + high + 1) // 2
            low, high = (mid, high) if len(spread(allowed & (value >= floors[mid]), None, first=value)) >= count else (low, mid - 1)
        return allowed & (value >= floors[low]), floors[low]

    def complete(picked):
        """Filled up to `count` with sets that are less clear, those that show a hue asked for best first, then with
        green and purple ones."""
        for allowed in (plain, ~last, np.ones(len(X), bool)):
            if len(picked) < count:
                picked = spread(allowed, None, picked, order=-faint if faint.any() and allowed is not plain else None)
        return picked

    clear, floor = highest(good, plain)                  # a blue that looks black only when the clear blues run out
    picked = []
    if best is not good:
        nearly = plain & (good >= NEARLY * floor)
        picked = complete(spread(nearly, None, trade=True))
    if plan.hues:                                        # nearly as clear, and the plainest red for "red"
        clear, good_first = plain & (good >= NEARLY * floor), -unusual
    else:
        good_first = good
    if len(picked) < count:                              # the clearest first can leave room for more
        picked = max(picked, complete(spread(clear, None, first=good_first)), key=len)
    if plan.hues and (faint[picked] > 0).any():          # each the least like the others uses up the room; chance leaves more
        rng, shown = np.random.default_rng(0), lambda sets: int((faint[sets] <= 0).sum())
        for _ in range(ORDERS):
            more = spread(plain, None, first=good_first, order=rng.random(len(X)))
            if len(more) > shown(picked):
                picked = complete(more)
    if pad:
        for least in (.5, 0):
            picked = spread(~last, least, picked)
        picked = spread(last, 0, picked)
    if best is good:
        return [plan.parts(X[k]) for k in sorted(picked, key=lambda k: (last[k], PLAIN * faint[k] + unusual[k] - best[k]))]
    shown, unlike, times = [], np.full(len(X), np.inf), np.zeros(len(plan.p.hexes))        # the best first, then each time the best that also looks new
    while picked:                                        # a hue asked for that hardly shows, or green with purple: last
        k = max(picked, key=lambda k: -PLAIN * (last[k] + (faint[k] > 0)) + best[k]
                + (VARIETY * min(unlike[k], NEW_LOOK) if shown else 0) - AGAIN * times[X[k, hued]].sum())
        picked.remove(k)
        shown.append(k)
        times[X[k, hued]] += 1
        unlike = np.minimum(unlike, unlike_of(k))
    return [plan.parts(X[k]) for k in shown]


class _Way:
    """One way to put your colors and quiet greys in slots: what a round asks, but for the choices it makes by chance."""

    def __init__(self, plan, tables):
        self.dom, self.tables, self.begin = plan.wide, tables, plan.begin
        self.key = self.dom.tobytes(), tuple(tables), tuple(map(tuple, self.begin))
        self.small = _supported(self.dom.copy(), tables)
        self.empty = not self.small.any(1).all()


class _Sure:
    """What the exact search adds to the one by chance: that nothing fits, that nothing is clearer, or the set that was missed."""

    def __init__(self, plan, clearest):
        self.plan, self.clearest, self.known, self.exact, self.hopeless = plan, clearest, {}, Exact(plan, ENOUGH), None

    def find(self, way, *how, **options):
        """A set, False if there is none, or None if that is not known; kept, as most rounds ask the same."""
        key = way.key, how, tuple(options.items())
        if key not in self.known:
            his, plan = self.plan.p.original, self.plan
            whole = lambda x: all(his[x[mine]].any() for mine in way.begin) and plan.keeps(plan.parts([x[s] for s in plan.colored]))
            try:
                x = None if way.empty else self.exact.find(way.small, way.tables, *how, whole=whole, **options)
                self.known[key] = False if x is None else x
            except Unsure:
                self.known[key] = None
        return self.known[key]

    def exists(self, way):
        """Whether anything fits. If your colors or quiet greys can stand in several ways, this first leaves them out: where the
        others do not fit even so, no way has to be tried."""
        plan = self.plan
        if self.hopeless is None and len(plan.seats) * len(plan.tries) > 1:
            tables = {q: x for q, x in plan.tables.items() if set(q) <= set(plan.colored)}
            dom = _supported(plan.may.copy(), tables)
            try:
                self.hopeless = not dom[plan.colored].any(1).all() or bool(tables) and self.exact.find(dom, tables) is None
            except Unsure:
                self.hopeless = False
        return False if self.hopeless else self.find(way)

    def enough(self, way):
        """When the search can end: only the clearest set is asked for, and the first one that cannot be clearer is it."""
        if not self.clearest or (top := self.find(way, ENOUGH, clash=False, nodes=((400, 400),))) is None or top is False:
            return None
        def enough(X):
            good = _closest(X, way.tables)
            return self.best([(X[good >= ENOUGH][:, self.plan.colored], good[good >= ENOUGH])]) == (False, ENOUGH)
        return enough

    def best(self, sets):
        """(whether it has green beside purple, the margin of its closest pair) of the clearest set so far that keeps every rule."""
        clash, given = self.plan.p.clash, [c for _, c in self.plan.given]
        out = None
        for X, good in sets:
            order = np.argsort(-good, kind="stable")
            last = (clash[X[:, :, None], X[:, None]] & ~np.isin(X, given)[:, :, None]).any((1, 2))
            for bad in (False, True):
                for k in order[last[order] == bad]:
                    if out is not None and (bad, -good[k]) >= out:
                        break
                    if self.plan.keeps(self.plan.parts(X[k])):
                        out = bad, -good[k]
                        break
        return out and (out[0], -out[1])

    def settled(self, sets, way):
        """Whether no other round could find a clearer set, as rounds differ only by chance."""
        return (self.clearest and len(self.plan.seats) * len(self.plan.tries) == 1 and (now := self.best(sets)) is not None
                and self.clearer(way, *now) is False)

    def clearer(self, way, bad, margin):
        """A set that palette() would rather have than one of this kind; False if there is none, None if not known."""
        if bad and (x := self.find(way, clash=False)) is not False:
            return x
        return self.find(way, margin, True, clash=bad) if margin < ENOUGH else False

    def more(self, sets, ways):
        """Sets that the search by chance has missed: any, if it found none, and otherwise the clearest, if only that is asked for."""
        out, row = [], lambda x, way: (x[None, self.plan.colored], _closest(x[None], way.tables))
        for way in {w.key: w for w in ways}.values():
            x = None if sets else self.known.get((way.key, (), ()))
            if x is not None and x is not False:
                out.append(row(x, way))
            now = self.best(out) if self.clearest and not sets else None      # what chance has found stays as it is
            while now and (x := self.clearer(way, *now)) is not None and x is not False:
                out.append(row(x, way))
                now = self.best(out[-1:])
        return out


# ---------------------------------------------------------------- reading the whole request

class _Plan:
    """A request as slots: which colors may fill each, and a table for every two of them."""

    def __init__(self, what, n, between, include, colors, colorblind, background, ordered, opposed, avoid, use,
                 grey=False, contrast=None, feel=None, _eased=()):
        self.feel = feel and feel_words(feel)
        if isinstance(what, str):
            if n is None:
                raise ValueError(f"how many colors? For example suggest({what!r}, 4)")
            self.kind, asked = what if what in KINDS else None, [_subset((what, n))]
        else:
            if n is not None:
                raise ValueError("n goes with a class name; a list of subsets already has its sizes")
            self.kind, asked = None, [_subset(s) for s in ([1] * what if isinstance(what, int) else what)]
        size, self.asked, self.ordered, self.opposed = len(asked), asked, ordered, opposed
        self.slots = [(i, f, t) for i, (name, k, _) in enumerate(asked)
                      for f, (m, t) in enumerate(_recipe(name, k)) for _ in range(m)]
        self.quiet = {i: colors for i, (name, _, colors) in enumerate(asked) if name == QUIET}
        self.colored = [s for s, x in enumerate(self.slots) if x[2] != QUIET]     # the slots that the search fills
        self.colorblind, self.printed = colorblind, grey
        rules = _between(between, size, self.quiet)
        if not asked:
            raise ValueError("ask for at least one color")
        if all(name in (GROUP, QUIET) for name, _, _ in asked):
            raise ValueError("every color is given already; add a subset to fill, such as 2" +
                             (". palette() finds a quiet grey for colors you have" if self.quiet else ""))
        for (i, j), names in rules.items():
            if "same lightness" in names and asked[i][1] != asked[j][1]:
                raise ValueError(f"same lightness needs subsets of one size, not {asked[i][1]} and {asked[j][1]}")
        for i, colors_ in self.quiet.items():
            _greys_only(colors_, f"subset {i}")
            if len(colors_) > asked[i][1]:
                raise ValueError(f"subset {i} starts from more greys than it has")
        given = [(i, c) for i, s in enumerate(asked) if i not in self.quiet for c in s[2]] + [(None, c) for c in hexes_of(include)]
        if len({c for _, c in given}) < len(given):
            raise ValueError("a starting color is given twice")

        usual = "areas" if background else "any"        # with a page, colors are fills unless said otherwise
        uses = _each(use or usual, size, usual)
        if bad := [u for u in uses if u not in USES]:
            raise ValueError(f"use must be one of {', '.join(USES)}, not {bad[0]!r}")
        self.page = page = library._background(background or "white")
        floors = _floors(contrast, size)
        self.needs = [{"lines": line_contrast(page), "points": line_contrast(page), "text": TEXT_CONTRAST}.get(u) if f is None else f
                      for u, f in zip(uses, floors)]      # the contrast with the page asked of each subset
        avoids = [cells_of(a) for a in _each(avoid, size)]
        self.uses = uses
        self.lines = [u == "lines" for u in self.uses]
        self.avoids = avoids

        # Quiet greys are chosen before the rest, in each round other ones, the quietest first; the search
        # then finds colors that stand out more. With the colors known, suggest() gives the quietest that fits.
        beside = {i: [c for k, c in given if k == i] for i in (None, *range(size))}
        self.tries = [{}] if not self.quiet else [t for r in range(ROUNDS) if (t := self.greys(beside, 4 * r))]
        self.hues = {i: hue[1] for i, c in enumerate(_each(colors, size, "wada"))
                     if (hue := library.hue_from(c)) and asked[i][0] not in (GROUP, QUIET)}
        self.source = ["wada" if i in self.quiet else c for i, c in enumerate(sources(colors, size))]
        pool = [c for _, c in given] + [c for t in self.tries for part in t.values() for c in part]
        self.p = p = _pool(tuple(dict.fromkeys([*self.source, tuple(dict.fromkeys(pool))])))
        self.given = [(i, p.hexes.index(c)) for i, c in given]
        on = np.array([_ratio(h, page) for h in p.hexes])
        strong = {"any": on > 0, "lines": on >= line_contrast(page), "text": on >= TEXT_CONTRAST,
                  "areas": clearance(p.hexes, np.array([from_hex(page)]), colorblind) >= 1}
        strong["guides"], strong["points"] = strong["areas"], strong["lines"]
        strong = [strong[u] if f is None else strong[u if u in ("areas", "guides") else "any"] & (on >= f)
                  for u, f in zip(uses, floors)]             # contrast= takes the place of the use's own
        clear = [on > 0 if a is None else                # lines are told from a map as lines, as check() does
                 clearance(p.hexes, a, colorblind, "line" if line else None) >= 1
                 for a, line in zip(avoids, self.lines)]
        self.may = np.array([strong[i] & clear[i] & p.member(self.source[i]) &
                             ((p.C < NEUTRAL) if type_ == "greys" else (p.C >= NEUTRAL) | isinstance(self.source[i], tuple)) for i, _, type_ in self.slots])
        if self.feel:                                     # every color it fills leans toward the feel
            lean = leans(p.hexes, self.feel)
            self.may &= np.array([lean | (asked[i][0] in (GROUP, QUIET)) for i, _, _ in self.slots])
        loud = loudness(p.hexes, page)
        for i in self.quiet:                              # a grey that has to reach a contrast is quiet enough
            hexes, _, reached = _ladder(page)
            if self.needs[i] and (reached >= self.needs[i]).any():
                enough = set(np.array(hexes)[_quiet_enough(reached, self.needs[i])].tolist())
                loud[[k for k, h in enumerate(p.hexes) if h in enough]] = 0

        rank = [s - min(t for t, y in enumerate(self.slots) if y[0] == x[0]) for s, x in enumerate(self.slots)]
        for i, (name, _, group) in enumerate(asked):
            if name == GROUP:                             # your own groups keep their order
                first = [x[0] for x in self.slots].index(i)
                rank[first:first + len(group)] = np.argsort(np.argsort(hex_to_lab(group)[:, 0]))
        self.seats = self.seated()
        cache, self.tables = {}, {}
        for (s, t), names in _slot_rules(self.slots, rules, rank, ordered).items():
            i, j = self.slots[s][0], self.slots[t][0]
            key = names, "line" if self.lines[i] and self.lines[j] else None, compared(self.uses[i], self.uses[j])
            if frozenset((i, j)) in _eased and i != j and not {i, j} & set(self.quiet):    # groups that do not touch
                key = tuple(x for x in names if x != "unrelated"), *key[1:], EASED
            if key not in cache:
                cache[key] = _table(p, *key[:3], colorblind, size - len(self.quiet), grey and not key[3:], loud, *key[3:])
            self.tables[s, t] = cache[key]

    def greys(self, parts, skip=0):
        """{quiet subset: its greys} beside these colors, {subset: hex codes}, or None if they do not fit.
        None as a subset is for colors that may go in any."""
        colors = {i: part for i, part in parts.items() if i not in self.quiet}
        louder, out = [c for part in colors.values() for c in part], {i: list(have) for i, have in self.quiet.items()}
        for i, have in out.items():
            if more := self.asked[i][1] - len(have):
                rivals = {j: part for j, part in (colors | out).items()
                          if j is None or compared(self.uses[i], self.uses[j])}
                found = quiet_greys(more, louder, [c for part in rivals.values() for c in part], self.page, self.needs[i],
                                    self.colorblind, self.avoids[i],
                                    [c for j, part in rivals.items() if j is not None and self.lines[j] for c in part]
                                    if self.lines[i] else None, self.printed, skip)
                if found is None:
                    return None
                out[i], skip = have + found, 0
        return out

    def seated(self):
        """Ways to put the given colors in slots, as lists of slots, at most SEATS. Those of one family go from dark to
        light, as its slots do, so no way is tried twice and none is missed."""
        L, group = self.p.L, lambda i: i is not None and self.asked[i][0] == GROUP
        order = sorted(range(len(self.given)), key=lambda k: (not group(self.given[k][0]), self.given[k][0] is None))
        open_to = []
        for i, c in self.given:
            free = [s for s, x in enumerate(self.slots)
                    if (x[0] == i if i is not None else self.asked[x[0]][0] not in (GROUP, QUIET))]
            open_to.append([s for s in free if self.may[s, c]] or free if not group(i) else free)

        def ways(at, taken):
            if at == len(order):
                yield [taken[k] for k in range(len(order))]
                return
            i, c = self.given[order[at]]
            for s in open_to[order[at]]:
                if s in taken.values():
                    continue
                if group(i):
                    yield from ways(at + 1, taken | {order[at]: s})      # in the order you gave
                    return
                if all((L[c] - L[self.given[k][1]]) * (s - t) >= 0 for k, t in taken.items() if self.slots[t] == self.slots[s]):
                    yield from ways(at + 1, taken | {order[at]: s})

        found = list(itertools.islice(ways(0, {}), 20 * SEATS))
        if not found:
            names = ", ".join(self.p.names[c] for _, c in self.given)
            raise ValueError(f"there are not slots enough for the colors that are given: {names}")
        return found if len(found) <= SEATS else [found[k] for k in np.linspace(0, len(found) - 1, SEATS).astype(int)]

    def round(self, rng, number):
        """Put the given colors in slots, each round in others. Returns (colors for each slot, tables
        that count)."""
        dom, fixed, p = self.may.copy(), set(), self.p
        for i, part in self.tries[number // len(self.seats) % len(self.tries)].items():
            for s, h in zip([s for s, x in enumerate(self.slots) if x[0] == i], part):
                fixed.add(s)
                dom[s] = np.arange(len(p.L)) == p.hexes.index(h)
        for (_, c), s in zip(self.given, self.seats[number % len(self.seats)]):
            fixed.add(s)
            dom[s] = np.arange(len(p.L)) == c
        alone, self.wide, self.begin = [], dom.copy(), []      # what is asked, before the choices by chance
        for i, source in enumerate(self.source):          # a family near his colors starts from one of them
            mine = [s for s, x in enumerate(self.slots) if x[0] == i]
            if source == "near" and not fixed & set(mine):
                if len(mine) > 1:
                    dom[rng.choice(mine)] &= p.original
                    self.begin.append(mine)
                else:
                    alone += mine
        if alone and len(alone) == len(self.colored):     # of separate colors, one is his; the rest can be new
            dom[rng.choice(alone)] &= p.original
            self.begin.append(alone)
        return dom, {q: x for q, x in self.tables.items() if not set(q) <= fixed}

    def parts(self, x):
        """Colors of each subset, from one color per colored slot. Families go from dark to light, your own
        groups stay as they are, and quiet subsets stay empty; see hexes()."""
        out, slots = [[] for _ in self.asked], [self.slots[s] for s in self.colored]
        for key in dict.fromkeys(slots):
            f = [int(c) for c, y in zip(x, slots) if y == key]
            out[key[0]] += f if key[2] == GROUP else sorted(f, key=lambda c: self.p.L[c])
        return out

    def faint(self, X):
        """For each set, a row of colors, how little the hues that were asked for show, and how far they are from the
        plainest of their kind; see library.faint() and library.unusual(). One member of a subset is enough to show its
        hue, so that the others may be its pale and dark shades."""
        out = np.zeros((2, len(X)))
        for i, words in self.hues.items():
            mine = X[:, [k for k, s in enumerate(self.colored) if self.slots[s][0] == i]]
            out += [f(self.p.hexes, words)[mine].min(1) for f in (library.faint, library.unusual)]
        return out

    def feeling(self, X):
        """For each set, a row of colors, how far it goes toward the feel asked for: the mean of its colors."""
        return toward(self.p.hexes, self.feel)[X].mean(1)

    def ease(self):
        """Leave out the rules about quiet greys."""
        self.tables = {q: x for q, x in self.tables.items() if set(q) <= set(self.colored)}
        self.quiet, self.tries = {}, self.tries or [{}]

    def hexes(self, parts):
        """Hex codes of each subset, with the quietest greys that fit, or None if none do."""
        out = {i: [self.p.hexes[c] for c in part] for i, part in enumerate(parts)}
        if not self.quiet:
            return list(out.values())
        greys = self.greys(out)
        return greys and [greys.get(i, part) for i, part in out.items()]

    def keeps(self, parts):
        """The rules about the whole set."""
        hexes = [self.p.hexes[c] for part in parts for c in part]
        return not (frozenset(hexes) in {frozenset(c.colors) for c in library.combinations.values()}
                    or self.kind and kind(hexes) != self.kind
                    or self.ordered is not None and is_ordered(hexes) != self.ordered
                    or self.opposed is not None and is_opposed(hexes) != self.opposed
                    or self.hexes(parts) is None)


def _most(plan, ways):
    """The slots to leave out so that the rest can be filled: as few as possible."""
    none = {s for s in plan.colored if not plan.may[s].any() and plan.slots[s][2] != GROUP}      # no color at all
    open_, exact = [s for s in plan.colored if s not in none and plan.slots[s][2] != GROUP], Exact(plan, ENOUGH)
    ways = {w.key: w for w in ways}.values()
    for count in range(len(open_)):
        looks = set()
        for out in itertools.combinations(open_, count):
            look = tuple(sorted((plan.slots[s], plan.may[s].tobytes()) for s in out))
            if look in looks:                             # another member of the same family
                continue
            looks.add(look)
            stay = [s for s in range(len(plan.slots)) if s not in out and s not in none]
            for way in ways:
                part = {(stay.index(s), stay.index(t)): x for (s, t), x in way.tables.items() if s in stay and t in stay}
                small = _supported(way.dom[stay].copy(), part)
                try:
                    if small.any(1).all() and (not part or exact.find(small, part) is not None):
                        return none | set(out)
                except Unsure:
                    pass
    return none | set(open_)


def _explain(request, plan, ways, names=None):
    """Say how much of a request fits, and which rule is in the way. `names` are those of the subsets."""
    call = lambda k: tuple(map(call, k)) if isinstance(k, tuple) else names[k] if names and k != "rest" else k
    out = _most(plan, ways)
    fits = [sum(i == j and s not in out for s, (i, _, _) in enumerate(plan.slots)) for j in range(len(plan.asked))]
    between, tries = request["between"], {}
    if request["colorblind"]:
        tries["colorblind=False"] = {"colorblind": False}
    if request.get("grey"):
        tries["grey=False"] = {"grey": False}
    if request["colors"] in ("wada", "near"):
        tries |= {f'colors="{x}"': {"colors": x} for x in ("near", "any") if x != request["colors"]}
    given = request["colors"] if isinstance(request["colors"], dict) else {"rest": request["colors"]}
    if words := {k: hue[1] for k, c in given.items() if (hue := library.hue_from(c)) and hue[0] == "wada"}:
        for x in ("near", "any"):                        # more of the hues that were asked for
            more = {k: f"{x} {w}" for k, w in words.items()}
            said = f'"{more["rest"]}"' if given is not request["colors"] else \
                "{" + ", ".join(f"{call(k)!r}: {c!r}" for k, c in (given | more).items()) + "}"
            tries[f"colors={said}"] = {"colors": given | more}
    if isinstance(between, dict):
        tries |= {f'between={{{call(k)!r}: "any"}}': {"between": between | {k: "any"}} for k in between}
    elif len(plan.asked) > 1 and between != "any":
        tries |= {f'between="{x}"': {"between": x} for x in ("different hue", "any") if x != between}
    floors = request.get("contrast")
    if isinstance(floors, dict):                         # which subset's contrast is in the way
        tries |= {f"no contrast for {repr(call(k)) if names else f'subset {k}'}": {"contrast": {j: v for j, v in floors.items() if j != k}}
                  for k in floors if k != "rest"}
    tries |= {f"no `{k}`": {k: None} for k in ("avoid", "background", "use", "contrast", "ordered", "opposed")
              if request.get(k) is not None}
    if plan.quiet and request["n"] is None:              # without its rules a quiet grey is only a place in the list
        tries["no quiet grey"] = {"_quiet": False}
    helps = [text for text, change in tries.items() if suggest(**request | change, count=1, _rounds=2, _exists=True)]
    asked = [s[1] for s in plan.asked]
    most = f"{sum(fits)} of the {sum(asked)} colors asked for"
    if max(asked) > 1:                                   # then also by subset: which fall short
        most += (" (" + ", ".join(f"{call(i)!r}: {f} of {a}" for i, (f, a) in enumerate(zip(fits, asked)) if f < a) + ")"
                 if names else f" ({fits} of {asked}, by subset)")
    return ("no set found. " + (f"The most that fits is {most}. " if out else "") +      # if all fit, a rule about the whole set is in the way
            (f"It works with {', or with '.join(helps)}" if helps else
             f"None of these alone is enough: {', '.join(tries)}. Ask for fewer colors"))


# ---------------------------------------------------------------- the generator

def suggest(what, n=None, between="unrelated", include=(), count=8, colors="wada",
            colorblind=True, background=None, ordered=None, opposed=None, seed=0,
            avoid=None, use=None, grey=False, contrast=None, feel=None, _rounds=None, _pad=False, _loosen=True, _quiet=True,
            _liked=True, _eased=(), _related=True, _exists=False):
    """New combinations, built from subsets and the relationships between them.

    what        a number of separate colors, suggest(4), the same as suggest([1, 1, 1, 1]);
                a class and a number, suggest("paired", 4); or a list of subsets:
                    3                        three colors of one family
                    ("shades", 4)            four colors of that class
                    ("shades", 4, "Scarlet") the same, starting from one or more colors
                    ["Scarlet", "Carmine"]   your own group, kept as it is
                    "quiet", ("quiet", 2)    greys that recede, for context: as close to the page as
                                             the checks allow, and standing out from it less than every
                                             other color. The others are chosen so that it fits
                Colors can be names, hex codes or a combination, as in wada.get(154).
                Classes: homologous, one apart, paired, mixed, separate, neutral,
                shades (one hue, dark to light), greys (with black and white) and quiet.
                Or {name: what it needs}, written as for palette(). Then the options below take names
                instead of numbers, and the same request works in both: suggest() shows several sets,
                and wada.palette(sets[0].subsets, "paper.json") keeps one
    between     how the subsets relate, for all of them or for chosen ones, counted from 0:
                    "complementary"
                    ("same hue", "lighter")
                    {(0, 1): "complementary", (0, 2): "stronger"}
                    {(0, 1): "complementary", "rest": "different hue"}
                Hue: unrelated, different hue, complementary, neighboring, same hue, evenly
                spaced, any. Every color of one subset must keep it with every color of the
                other, and a hue only counts as far as it can be seen: a nearly grey color is
                not "different" from anything. "different hue" is looser than "unrelated":
                purple passes next to red and blue, orange does not pass next to red.
                Also: lighter, darker, stronger, quieter (the first compared with the second),
                and same lightness: the darkest of both alike, then the next, and so on.
    use         what the colors are for, for all subsets or as {subset: use, "rest": use}:
                "lines" (thin lines: 2:1 with a light page, 3:1 with a dark one, and told apart as lines), "points"
                (small markers: the same contrast, told apart as dots), "text" (4.5:1), "areas" (can be told from the page without an
                outline; the default with a background), "guides" (axes, gridlines and borders: visible on the
                page), or "any" (nothing asked of the page; the default without a background). Subsets not
                named are areas with a background. Colors must look different only where their shape does not
                tell them apart: text is compared with other text only, and guides with nothing
    background  the page: "white", "black" or any color. Alone it keeps colors that stand out from it as
                fills; use="lines" asks the contrast of lines and tells colors apart as thin lines, which
                needs larger differences, above all in lightness
    avoid       a heatmap's colormap, or its name: only colors that cannot be taken for one of
                its own, so they also work as markers on it, and with use="lines" as thin lines on
                it. Colors and lists work too.
                Also per subset, {subset: colormap}
    include     colors that must appear, in any subset
    colors      "wada" for his 159 colors; "near" to add new colors close to his, where every
                family starts from one of his and a set of separate colors holds at least one; "any"
                for colors from all that a screen can show, his among them: by far the most sets, but
                not in his style; a hue word for his colors of that hue; or your own list. Also per
                subset, as for `use`. A hue fixed by custom, without fixing the color:
                colors={0: "blue", 1: "brown or yellow", "rest": "wada"}. "blue" is his blues,
                "near blue" also new ones close to his, "any blue" every blue of a screen. Words: red,
                orange, yellow, green, teal (or cyan), blue, purple, pink, brown, olive, warm, cool, grey, with a
                descriptor before them or alone: light, pale, dark, deep, bright, muted, pastel, neon, dusty,
                such as "pale blue", "any dark red or deep purple" or "muted". Also color words from the
                xkcd survey, "navy", "khaki", "mint" (wada.colors.words), ISCC-NBS names, "vivid purplish
                blue", and kinds of set, "earthy" and "jewel"; see wada.colors(hue=...)
    feel        how the set should feel, by the color-emotion models of Ou and Luo (2004): warm or cool,
                heavy or light, active or passive, hard or soft, or several joined by "and", such as
                "light and soft". Every color leans that way (by 0.25 at least, on the scale of wada.feel()),
                and a warm or cool one has a hue of that word, as colors(hue="warm") reads it, browns too;
                the sets that go furthest come first, ahead of taste. Unrelated hues go all around the
                hue circle, and a warm or cool set keeps to half of it: with warm or cool the default
                between="unrelated" means "different hue", and with any feel it gives way to the next,
                "different hue" then "any", when fewer than `count` sets fit. See wada.feel()
    contrast    the least contrast with the page, such as 3 or 4.5, for all subsets or per subset as
                for `use`. It takes the place of the contrast that `use` asks for: 3 for lines, 4.5
                for text, none for areas. use="areas", contrast=3 is the WCAG 2.1 rule for graphics;
                a higher value suits a projector in a bright room. Without a background, the page is white
    colorblind  keep every pair apart for color-blind readers
    grey        also keep every pair apart in a black-and-white print, by lightness alone: one
                noticeable step; grey=2 asks for two
    ordered, opposed    keep only sets like that; see relations.py
    seed        change it for other results

    The sets are as clear as possible while all of them look different, or nearly so: of sets about as
    clear, those the author likes best come first: a wide range of lightness, a dark color, no green or
    teal, hues close together (three colors or more), and colors not far from Wada's (TASTE, from blind
    rankings). The first is the one expected
    to be liked best; each next one is a mix of being liked and looking unlike those before it. A hue asked for by a word comes
    first in colors that show it at a glance, the plainest red before a maroon or a pink, and pale, nearly
    black or greyish ones after these. Two sets differ when at least half of their new colors have no
    color in the other set that looks the same, in any order. When fewer sets than `count` differ, fewer
    come back, with a warning, rather than variations of the same set. Then, if the page asks for
    contrast, more sets come from asking less of it, in steps of .5 to at most a third less (2:1 down
    to 1.5:1); each says so in .loosened, after every set that meets the request in full. No other rule
    is loosened, and a request that nothing meets gets none of these. Your own colors are kept as they are and are never judged against
    each other. The `subsets` of a result hold the hex codes, grouped the way you asked: a tuple for each
    subset, or, asked by names, {name: a color, several, or {member: color}}.
    """
    if feel and _related and isinstance(between, str) and between == "unrelated":
        # Unrelated hues go all around the hue circle, and a warm or a cool set keeps to half of it: with a feel,
        # the hues may come closer when no set fits, and for warm or cool they start from different hues, as
        # unrelated ones would take in the colors that are warm or cool the least.
        asked = dict(n=n, include=include, count=count, colors=colors, colorblind=colorblind, background=background,
                     ordered=ordered, opposed=opposed, seed=seed, avoid=avoid, use=use, grey=grey, contrast=contrast,
                     feel=feel, _rounds=_rounds, _pad=_pad, _loosen=_loosen, _quiet=_quiet, _liked=_liked, _eased=_eased,
                     _related=False, _exists=_exists)
        best = None
        for hues in RELATED[bool({"warm", "cool"} & set(feel_words(feel))):]:
            with warnings.catch_warnings(record=True) as told:
                warnings.simplefilter("always")
                found = suggest(what, between=hues, **asked)
            if best is None or len(found) > len(best[0]):           # closer hues only for more sets
                best = found, told
            if len(found) >= count:
                break
        for w in best[1]:
            warnings.warn_explicit(w.message, w.category, w.filename, w.lineno)
        return best[0]
    names, background = None, library._page_word(background)
    what, n, between, contrast, count = map(plain_numbers, (what, n, between, contrast, count))
    if isinstance(what, dict):                            # by names, as in palette()
        if n is not None:
            raise ValueError("n goes with a class name; a request by names already has its sizes")
        for text in filter(None, (named_after_colors(str(k), v) for k, v in what.items())):
            warnings.warn(text, stacklevel=2)
        names, families, what, named = _by_number(what, dict(between=between, colors=colors, use=use, contrast=contrast,
                                                             avoid=avoid if isinstance(avoid, dict) else None))
        between, colors, use, contrast = (named[k] for k in ("between", "colors", "use", "contrast"))
        avoid = named["avoid"] if isinstance(avoid, dict) else avoid
    request = dict(what=what, n=n, between=between, include=include, colors=colors, colorblind=colorblind,
                   background=background, ordered=ordered, opposed=opposed, avoid=avoid, use=use, grey=grey,
                   contrast=contrast, feel=feel, _eased=_eased)
    plan = _Plan(**request)
    if not _quiet:                                        # to see whether a quiet grey is what is in the way
        plan.ease()
    if not plan.tries:
        if not _rounds and _loosen:
            warnings.warn("no set found. The colors that are given leave no room for a quiet grey, which must be "
                          "visible on the page but stand out less than every other color. Make the palest of them "
                          "stronger, ask for fewer quiet greys or, for gridlines and borders, use=\"guides\"", stacklevel=2)
        return []
    p, rng, sets, attempts = plan.p, np.random.default_rng(seed), [], []
    sure = _Sure(plan, clearest=count == 1 and not _liked and not _pad and not plan.hues and not plan.feel)
    searched = 0
    for number in range(max(_rounds or ROUNDS, min(len(plan.seats) * len(plan.tries), 2 * SEATS))):     # a way to seat your colors that cannot work costs little
        dom, tables = plan.round(rng, number)
        way = _Way(plan, tables)                          # what this round asks, without its choices by chance
        attempts.append(way)
        if (small := _supported(dom.copy(), tables)).any(1).all():
            some = sure.exists(way)                       # a set, False if there is none, or None if that is not known
            if _exists and some is not None and some is not False:
                return [some]
            if some is False:
                _pass(small, p, rng)
            else:
                found, _ = _search(small, tables, p, rng, sure.enough(way))
                sets += [(found[:, plan.colored], _closest(found, tables))] if len(found) else []
            searched += 1
        if sets and sure.settled(sets, way):              # no other set is clearer
            break
        if searched >= (_rounds or ROUNDS) and (sets or _rounds) or \
                sum(len(x) for x, _ in sets) >= SPARE * count and number + 1 >= len(plan.seats):
            break
    if _exists:
        return [x[0] for x, _ in sets if len(x)][:1]
    sets += sure.more(sets, attempts)                     # what the search by chance has missed
    pool = np.concatenate([x for x, _ in sets]) if sets else []
    picked = _choose(plan, *map(np.concatenate, zip(*sets)), count, _pad, _liked) if sets else []
    alike = len(np.unique(np.sort(pool, 1), axis=0)) if len(pool) else 0
    if not _rounds and _loosen and not picked:
        warnings.warn(_explain(request | {"seed": seed}, plan, attempts, names), stacklevel=2)
    out = []
    for parts in picked:
        subsets = plan.hexes(parts)
        hexes = tuple(c for part in subsets for c in part)
        alone = [c for i, part in enumerate(subsets) if plan.uses[i] not in ("text", "guides") for c in part]
        info = describe(alone or list(hexes), maps=False) | {"subsets": tuple(map(tuple, subsets))}
        called = dict(zip(p.hexes, p.names))
        out.append(library.Combination(None, tuple(called.get(c, c) for c in hexes), hexes, info))
    loose = (_looser(request, plan, out, count, seed) if _loosen and not _rounds and not _pad
             and 0 < len(out) < count and any(plan.needs) else [])
    if not _rounds and _loosen and picked and len(picked) < count:
        said = (f"only {len(picked)} set{'s' * (len(picked) > 1)} of these look different; the other {alike - len(picked)} "
                f"found are variations of {'them' if len(picked) > 1 else 'it'}" if alike > len(picked)
                else f"found only {len(picked)} of {count}")
        if loose:
            said += (f". {len(loose)} more, which differ, have less contrast with the page and say so in .loosened: "
                     + "; ".join(dict.fromkeys(c.loosened.removeprefix("contrast with the page ") for c in loose)))
        wider = {"near": 'colors="near" (new colors close to his), ', "any": 'colors="any" (any color, by far the most), '}
        wider = [text for x, text in wider.items() if isinstance(colors, str) and colors in ("wada", "near") and x != colors]
        said += (f'. For more: {"".join(wider)}fewer colors, looser relationships such as between="different hue", '
                 'or colorblind=False')
        warnings.warn(said, stacklevel=2)
    for c in out + loose if names else ():
        c.info["named"] = {n: _members(f, part, plan.page) for n, f, part in zip(names, families, c.info["subsets"])}
    return out + loose
