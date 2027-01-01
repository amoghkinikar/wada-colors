"""Look up, search and use the colors. See README.md for examples."""
import json
import re
import warnings
from dataclasses import dataclass, field
from difflib import get_close_matches
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import relations
from .aims import DISTINCT, DISTINCT_CVD
from .color import (VISIONS, change, contrast, from_hex, hex_to_lab, is_light, look, pairwise,
                    rgb_to_lab, see_as, to_hex)
from .roles import BACKGROUNDS, line_contrast

_DATA = Path(__file__).parent / "data" / "library.json"
_MAPS = Path(__file__).parent / "data" / "maps.json"      # named maps, added with wada.build.add_map()
_PICKS = Path(__file__).parent / "data" / "picks.json"   # not Wada's: sets that one person picked in blind trials
_ISCC = Path(__file__).parent / "data" / "iscc.json"
_WORDS = Path(__file__).parent / "data" / "words.json"      # the ISCC-NBS names (1955) and their centroids (Centore 2016)
MAPS = ("sequential", "diverging", "cyclic")
ROLES = ("categorical", *MAPS, "accent")


@dataclass(frozen=True)
class Combination:
    id: int
    names: tuple
    colors: tuple
    info: dict = field(repr=False)

    def maps(self, type):
        """The colormap of a type this combination makes on white, as stored, or None. Made when first
        asked for: suggest() and join() leave them out, as few of their sets are ever used as maps."""
        if type not in self.info:
            from .roles import _map
            self.info[type] = _map(list(self.colors), type)
        return self.info[type]

    @property
    def roles(self):
        return tuple(r for r in ROLES if (self.maps(r) if r in MAPS else self.info[r])) or ("decorative",)

    @property
    def shares(self):
        """How much of the area each color gets, adding up to 1, main color first; None where Wada gave no
        proportions, as he did only for the months."""
        return self.info.get("shares")

    @property
    def loosened(self):
        """None, or which rule suggest() loosened to find this set, such as less contrast with the page."""
        return self.info.get("loosened")

    @property
    def kind(self):
        """How its colors relate. See relations.py."""
        return relations.kind(self.colors)

    @property
    def families(self):
        """Names of the related colors, grouped. Neutrals are left out."""
        name = dict(zip(self.colors, self.names))
        return tuple(tuple(name[c] for c in f) for f in relations.families(self.colors)[0])

    @property
    def ordered(self):
        return relations.is_ordered(self.colors)

    @property
    def opposed(self):
        return relations.is_opposed(self.colors)

    @property
    def subsets(self):
        """Hex codes, grouped as asked for in suggest(), or else by family. Asked for by names, they are
        {name: colors}, as palette() gives and takes them."""
        if "named" in self.info:
            return self.info["named"]
        fams, neutral = relations.families(self.colors)
        return self.info.get("subsets") or (*fams, *([neutral] if neutral else []))

    def cmap(self, type=None, background="white", focus=None, colorblind=True, strict=True, soft=False):
        """The combination's colormap, "sequential", "diverging" or "cyclic".

        The options are those of colormap(); strict=False gives its best try at any type.
        """
        from .colormaps import _wrap, within
        background = _page_word(background)
        type = type or next((t for t in MAPS if self.maps(t)), "sequential")
        if type not in MAPS:
            raise ValueError(f"type must be one of {', '.join(MAPS)}, not {type!r}")
        m = self.maps(type) if background == "white" and focus is None and not soft else None
        if m:
            found = m["groups"], np.frombuffer(bytes.fromhex(m["ramp"]), "uint8").reshape(-1, 3), []
        else:
            _background(background)
            found = within(self.colors, type, background, focus, colorblind, strict, soft)
        if not found:
            best = within(self.colors, type, background, focus, colorblind, False, soft)
            other = next((f" They make a {t} one: cmap({t!r})." for t in MAPS if t != type and self.maps(t)), "")
            if best and not best[2]:        # it reaches every aim, and still the colors do not blend well
                raise ValueError(f"The colors of combination {self.id} do not shade into each other well enough for "
                                 f"a {type} colormap.{other} strict=False gives the best try")
            raise ValueError(f"Combination {self.id} makes no {type} colormap as clear as colormap() aims for.{other} "
                             "Try colorblind=False, or strict=False for its best try")
        out = _wrap(found[1], found[0], type, focus, found[2], colorblind)
        if m:
            out.name = f"wada_{self.id or 'joined'}_{type[:3]}".lower().replace(" ", "_")
        return out


def _load():
    if not _DATA.exists():      # before the first `python -m wada.build`
        return {}, {}
    data = json.loads(_DATA.read_text(encoding="utf-8"))
    every = {**data["colors"], **data.get("month_colors", {})}
    made = lambda which: {c["id"]: Combination(c["id"], tuple(c["names"]),
                                               tuple(every[n] for n in c["names"]), c)
                          for c in data.get(which, ())}
    months.clear()
    months.update(made("months"))
    months.colors = data.get("month_colors", {})
    picks.clear()
    if _PICKS.exists():
        picks.update({b["id"]: Combination(b["id"], tuple(b["colors"]), tuple(b["colors"]), b)
                      for b in json.loads(_PICKS.read_text(encoding="utf-8"))})
    return data["colors"], made("combinations")


class Months(dict):
    """Wada's combinations for the months, {"May 2": Combination}: six for each month, each one main color with two
    to six accents, in the proportions he gave (`.shares`). Called, it finds the ones that fit:

        wada.months("May")                       # the six for May
        wada.months(main="blue")                 # those whose main color is a blue
        wada.months(main="Olive", accent="red or orange", n=4)

    main, accent    a color, which must be one of Wada's, or a hue word, as in wada.colors(hue=...)
    n               number of colors, the main one included

    `months.colors` has the 14 colors that he named only here, such as "Grape Green"; every function knows their names.
    """
    colors = {}

    def __call__(self, month=None, main=None, accent=None, n=None):
        if month is not None:
            full = [m for m in MONTHS if isinstance(month, str) and len(month) > 2 and m.lower().startswith(month.strip().lower())]
            if not full:
                raise ValueError(f"month is a name, such as \"May\", not {month!r}")
            month = full[0]

        def among(colors, wanted):
            if wanted is None:
                return True
            return bool(of_hue(colors, wanted).any()) if is_hue(wanted) else _wadas(wanted) in colors
        return {k: c for k, c in self.items()
                if (month is None or k.split()[0] == month) and (n is None or len(c.colors) == n)
                and among(c.colors[:1], main) and among(c.colors[1:], accent)}


MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
          "December")
months = Months()


class Picks(dict):
    """Sets of four colors that one person picked in blind trials, {"Pick 1": Combination}. They are not Wada's:
    the colors were drawn at random, every hue equally often, from all that a screen can show, and each set
    passed wada's checks as fills on white, also for color-blind readers. They were ranked five at a
    time. The first 48 were picked both times they were shown; the rest come in the order of
    their rank on their screen. Called, it finds the ones that fit:

        wada.picks(hue="orange")                    # those with an orange
        wada.picks(without="green or teal")         # those with neither
        wada.picks(twice=True)                      # the 48 picked twice
        wada.picks(background="white")              # those whose colors all work as lines on white

    hue, without    hue words, as in wada.colors(hue=...)
    twice           True for those picked both times they were shown, False for the rest
    background      the page, "white", "black" or any color: keep sets whose colors all work as lines on it

    Each has `.colors`, best kept in its order; `.names` are its hex codes. `.info` has "twice", "rank" (1 to 5 on its
    screen) and "screen". They are not in find() or suggest(), which use Wada's colors and combinations only.
    """

    def __call__(self, hue=None, without=None, twice=None, background=None):
        page = _page_word(background)
        return {k: c for k, c in self.items()
                if (hue is None or of_hue(c.colors, hue).any())
                and (without is None or not of_hue(c.colors, without).any())
                and (twice is None or c.info.get("twice") == twice)
                and (page is None or _all_lines(c, page))}


picks = Picks()


# Hue words: OKLCh hue in degrees, as (from, to), set by Wada's own names: his "Orange" is at 48, "Yellow"
# at 106, "Light Green Yellow" at 113, "Green" at 157, "Peacock Blue" at 202, "Blue" at 248, "Violet" at 291; a
# screen's pure yellow is at 110. A sector may wrap past 360. Grey is any color with no hue that can be seen.
HUE_WORDS = {"red": (350, 40), "orange": (40, 72), "yellow": (72, 112), "green": (112, 185),
             "teal": (185, 215), "blue": (215, 280), "purple": (280, 350), "pink": (330, 45),
             "brown": (25, 100), "olive": (83, 130), "warm": (350, 112), "cool": (140, 300), "grey": None}
SAME = {"cyan": "teal", "gray": "grey"}    # words for the same hue: read as the word they stand for
HUED = .03          # OKLab chroma from which a hue can be seen
# Words that are also a lightness and a strength, as (hue, lightness, chroma) regions, (from, to) each. A color can
# have several names, as in speech, and his names say where: he calls no color with a yellow hue yellow below
# L 0.6 (but olive, citrine, sepia), none with an orange hue orange below 0.55 unless strong (but brown, umber),
# and dark yellow-greens green (Lincoln, Rainette, Kronbergs Green). A pink is light; a beige is not pink, a scarlet
# not brown, and a dark red is a brown only when muted.
REGIONS = {"pink": [((330, 45), (.68, 1.01), (.05, 1))],
           "brown": [((25, 100), (0, .55), (HUED, .16)), ((10, 25), (0, .55), (HUED, .07))],
           "orange": [((40, 72), (.55, 1.01), (HUED, 1)), ((40, 72), (.45, .55), (.13, 1))],
           "yellow": [((72, 112), (.6, 1.01), (HUED, 1))],
           "olive": [((83, 130), (0, .65), (HUED, .14))],
           "green": [((112, 185), (0, 1.01), (HUED, 1)), ((107, 112), (0, .6), (HUED, 1))],
           "warm": [((350, 100), (0, 1.01), (HUED, 1)), ((100, 112), (.6, 1.01), (HUED, 1))]}    # yellows, not olives
# A descriptor that leaves such a word no lightness moves it to what people mean: a light brown is a tan, a dark
# pink a rose, a dark yellow a mustard, a dark orange a burnt orange, a light olive an olive buff.
MOVED = {("pink", "dark"): [((330, 20), (.45, .68), (.05, 1))],
         ("brown", "light"): [((20, 100), (.55, .8), (HUED, .1))],
         ("yellow", "dark"): [((72, 112), (.58, .76), (.09, 1))],
         ("orange", "dark"): [((40, 72), (.45, .62), (.1, 1))],
         ("olive", "light"): [((83, 130), (.65, .85), (HUED, .12))]}
# Descriptors, before a hue word or alone: OKLab lightness and chroma, (from, to) each. The same for every hue, as
# OKLab chroma looks about as strong in every hue.
# pastel, neon and dusty as the xkcd survey has them, on this scale: people call colors pastel as light as pale ones
# and a little stronger, neon stronger than bright and not dark, and dusty where they call them muted, mid to light.
DESCRIPTORS = {"light": ((.7, 1.01), (0, 1)), "pale": ((.7, 1.01), (0, .1)), "dark": ((0, .45), (0, 1)),
               "deep": ((0, .5), (.08, 1)), "bright": ((0, 1.01), (.12, 1)), "muted": ((0, 1.01), (0, .07)),
               "pastel": ((.7, 1.01), (.04, .13)), "neon": ((.55, 1.01), (.17, 1)), "dusty": ((.5, .82), (HUED, .08))}
SOFT = {"pale", "muted", "pastel", "dusty"}  # these ask for less strength: a hue shows at a glance from less chroma
# Words for a kind of set, read as the words they stand for
KINDS = {"earthy": "brown or olive or light brown or dark orange or dark yellow or dusty orange or dusty yellow or "
                   "dusty green",
         "jewel": "deep red or deep green or deep teal or deep blue or deep purple"}


@lru_cache(1)
def _xkcd():
    """Color words fitted to the xkcd color survey, such as "navy" and "khaki": {way of
    writing it: word}, {word: (hue sector or None, lightness, chroma)}, {word: the plainest color, in OKLab}."""
    words = json.loads(_WORDS.read_text())["words"]
    return ({f: w for w, d in words.items() for f in d["forms"]},
            {w: (d["sector"] and tuple(d["sector"]), tuple(d["lightness"]), tuple(d["chroma"])) for w, d in words.items()},
            {w: np.array(d["center"]) for w, d in words.items()})


NAMED_NEAR = .15     # from a word's plainest color to this far in OKLab, a color goes from plain to far from it


def _cut(regions, said, light=True):
    """The regions, (hue, lightness, chroma), within the descriptors, or only within their chroma; those that keep no
    color are left out."""
    out = []
    for hue, (lo, hi), (weak, strong) in regions:
        for w in said:
            (a, b), (c, d) = DESCRIPTORS[w] if light else ((0, 1.01), DESCRIPTORS[w][1])
            lo, hi, weak, strong = max(lo, a), min(hi, b), max(weak, c), min(strong, d)
        if lo < hi and weak < strong:
            out.append((hue, (lo, hi), (weak, strong)))
    return out


# The ISCC-NBS names (Kelly and Judd 1955): 267, each a modifier and a hue, such as "moderate reddish brown", each a
# block of colors; here, the colors closest to its centroid as a screen shows it (Centore 2016; 7 have none). A part
# with one of its own words is read its way: each of its words must be in the name of the block, so a vivid purplish
# blue is a vivid blue too, as names overlap in speech. Without them, words of both keep wada's meaning: "pale blue"
# is read as above, "very pale blue" as ISCC-NBS has it, where light and dark depend on the hue.
ISCC_OWN = {"vivid", "brilliant", "strong", "moderate", "grayish", "blackish", "very", "medium", "reddish",
            "yellowish", "greenish", "bluish", "purplish", "pinkish", "brownish", "violet", "white", "black"}
ISCC_WORDS = ISCC_OWN | {"light", "dark", "pale", "deep", "pink", "red", "orange", "brown", "yellow", "olive",
                         "green", "blue", "purple", "gray"}
ISCC_NEAR = .1       # from a centroid to this far in OKLab, a color goes from the plainest of its name to far from it


@lru_cache(1)
def _iscc():
    """The ISCC-NBS names that a screen can show, as sets of words, and their centroids in OKLab."""
    blocks = [b for b in json.loads(_ISCC.read_text())["centroids"] if b["hex"]]
    return [frozenset(b["name"].split()) for b in blocks], hex_to_lab([b["hex"] for b in blocks])


def _iscc_of(lab, words):
    """For colors in OKLab: which are in a block whose name has all the words, and how far each is from the
    closest centroid of such a block."""
    names, centroids = _iscc()
    has = np.array([words <= n for n in names])
    far = np.linalg.norm(lab[:, None] - centroids[None], axis=2)
    return has[far.argmin(1)], far[:, has].min(1)


def _wada(said, part):
    """wada's reading of a part, as words: [(descriptors, hue word or None, hue sector or None, lightness,
    chroma)], the last two as (from, to); None if they are not wada's words. Raises if no color fits."""
    *said, hue = said or [""]
    if hue in DESCRIPTORS:
        said, hue = [*said, hue], None
    elif hue not in HUE_WORDS and hue not in _xkcd()[1]:
        return None
    if not all(w in DESCRIPTORS for w in said):
        return None
    if not _cut([(None, (0, 1.01), (0, 1))], said):
        raise ValueError(f"no color is {part.strip()!r}: {' and '.join(said)} ask for different colors")
    regions = [_xkcd()[1][hue]] if hue in _xkcd()[1] else REGIONS.get(
        hue, [(HUE_WORDS.get(hue), (0, 1.01), (0, HUED) if hue == "grey" else (HUED, 1))])
    kept = _cut(regions, said)
    ways = {"light" if DESCRIPTORS[w][0][0] > 0 else "dark" for w in said if DESCRIPTORS[w][0] != (0, 1.01)}
    if not kept and len(ways) == 1 and (hue, *ways) in MOVED:   # a light brown, a dark pink
        kept = _cut(MOVED[(hue, *ways)], said, light=False)
    if not kept:
        raise ValueError(f"no color is {part.strip()!r}: a grey has less strength than "
                         f"{[w for w in said if DESCRIPTORS[w][1][0] > 0][0]} asks" if hue == "grey" else
                         f"no color is {part.strip()!r}")
    return [(frozenset(said), hue, *k) for k in kept]


def _parts(words):
    """For hue words, a list with one (descriptors, hue word or None, hue sector or None, lightness, chroma, ISCC-NBS
    words or None) for each region of each part joined by " or ", lightness and chroma as (from, to); None for other
    words. Raises for a part that no color fits."""
    if not isinstance(words, str) or not words.strip():
        return None
    out = []
    for part in words.split(" or "):
        if part.strip() in KINDS:
            out += _parts(KINDS[part.strip()])
            continue
        said, forms = [SAME.get(w, w) for w in part.split()], _xkcd()[0]
        if " ".join(said[-2:]) in forms:                # "navy blue" is navy, "lime green" lime
            said = [*said[:-2], forms[" ".join(said[-2:])]]
        elif said and said[-1] in forms:
            said[-1] = forms[said[-1]]
        regions = None if set(said) & ISCC_OWN else _wada(said, part)
        if regions is not None:
            out += [(*r, None) for r in regions]
            continue
        own = frozenset("gray" if w == "grey" else w for w in said if w in ISCC_WORDS or w == "grey")
        rest = [w for w in said if w not in ISCC_WORDS and w != "grey"]     # wada's own words, as in "vivid teal"
        regions = _wada(rest, part) if rest else [(frozenset(), None, None, (0, 1.01), (0, 1))]
        if not own or regions is None:
            return None
        if not any(own <= name for name in _iscc()[0]):
            raise ValueError(f"no color is {part.strip()!r}: no ISCC-NBS name has the words "
                             f"{' and '.join(sorted(own))}, such as \"vivid purplish blue\" or \"grayish olive\"")
        out += [(*r, own) for r in regions]
    return out


def is_hue(words):
    """True for hue words: a hue such as "blue", a descriptor such as "pale", or both, "pale blue"; or several of these
    joined by " or ", such as "brown or yellow" and "dark red or deep purple"."""
    return _parts(words) is not None


def hue_from(words):
    """("wada", "near" or "any", hue words) for a hue that may say which colors it takes: "blue" is Wada's blues,
    "near blue" also new ones close to his, and "any blue or teal" all that a screen can show. Or None."""
    if not isinstance(words, str):
        return None
    source, _, rest = words.strip().partition(" ")
    if source in ("wada", "near", "any") and is_hue(rest):
        return source, rest
    return ("wada", words) if is_hue(words) else None


def _words_of(words):
    parts = _parts(words)
    if parts is None:
        raise ValueError(f"hue is one of {', '.join([*HUE_WORDS, *SAME])}, a descriptor before it or alone "
                         f"({', '.join(DESCRIPTORS)}: \"pale blue\", \"bright\"), a color word such as \"navy\", "
                         f"\"khaki\" or \"mint\" (wada.colors.words), a kind of set ({', '.join(KINDS)}), an ISCC-NBS "
                         f"name or its words (\"vivid purplish blue\", \"grayish\", \"reddish orange\"), or several joined "
                         f"by \" or \", not {words!r}")
    return parts


def of_hue(hexes, words):
    """Which of the colors fit any of the hue words."""
    parts = _words_of(words)
    lab = hex_to_lab(list(hexes))
    L, C, h = lab[:, 0], np.hypot(lab[:, 1], lab[:, 2]), np.degrees(np.arctan2(lab[:, 2], lab[:, 1])) % 360
    out = np.zeros(len(lab), bool)
    for _, _, sector, (lo, hi), (weak, strong), iscc in parts:
        inside = True
        if sector is not None:
            a, b = sector
            inside = (h >= a) & (h < b) if a < b else (h >= a) | (h < b)
        if iscc is not None:
            inside = inside & _iscc_of(lab, iscc)[0]
        out |= inside & (C >= weak) & (C < strong) & (L >= lo) & (L < hi)
    return out


CLEAR = .1           # a color with this much chroma shows its hue at a glance, also when it is pale or dark
OTHER = .05          # as faint as this much less: a light red, which is called pink, or a dark orange, called brown


def faint(hexes, words):
    """How far each color is from showing the hue asked for at a glance: 0 for a clear red, more for a pale, a nearly
    black or a nearly grey one, and for one that has another name, pink or brown, which was not asked for: a red
    that is also a pink is not the plainest red. With a descriptor the other names do not count, as it says which
    reds: a light red is a pink. A pale or muted color is asked to show its hue with less. An ISCC-NBS name says how
    strong a color is, so it asks for no more."""
    parts, C = _words_of(words), np.hypot(*hex_to_lab(list(hexes))[:, 1:].T)
    asked = {hue for _, hue, *_ in parts}
    if "grey" in asked:
        return np.zeros(len(C))
    out = np.full(len(C), np.inf)
    for said, hue, _, _, (_, strong), iscc in parts:
        f = np.maximum(min(CLEAR, (HUED + strong) / 2) - C, 0)
        if iscc is not None and hue is None or hue in _xkcd()[1]:
            f = np.zeros(len(C))
        elif not said and hue not in (None, "warm", "cool") and iscc is None and not asked & {"warm", "cool"}:
            for name in {"pink", "brown", "olive"} - asked:
                f = f + OTHER * of_hue(hexes, name)
        out = np.minimum(out, f)
    return out


def unusual(hexes, words):
    """How far each color is from the plainest one of the hue asked for, from 0 to 1: by its place in the hue's range
    and by its strength. A scarlet is the plainest red; a pink and a maroon are red as well. Among pale or muted
    colors, strength does not count. For an ISCC-NBS name, the plainest is the centroid of its block."""
    parts, lab = _words_of(words), hex_to_lab(list(hexes))
    C, h = np.hypot(lab[:, 1], lab[:, 2]), np.degrees(np.arctan2(lab[:, 2], lab[:, 1])) % 360
    out = np.ones(len(C))
    for said, hue, *_, iscc in parts:
        if iscc is not None:
            out = np.minimum(out, np.minimum(_iscc_of(lab, iscc)[1] / ISCC_NEAR, 1))
            continue
        if hue in _xkcd()[2]:
            out = np.minimum(out, np.minimum(np.linalg.norm(lab - _xkcd()[2][hue], axis=1) / NAMED_NEAR, 1))
            continue
        if hue == "grey":
            out = np.minimum(out, np.minimum(C / HUED, 1))
            continue
        if hue in (None, "warm", "cool"):                              # no one hue is the plainest of these
            off = np.zeros(len(C)) if hue is None else np.where(of_hue(hexes, hue), 0., 1.)
        else:
            a, b = HUE_WORDS[hue]
            half = (b - a) % 360 / 2
            off = np.minimum(abs((h - a - half + 180) % 360 - 180) / half, 1)
        weak = 1 - np.minimum(C / (2 * CLEAR), 1)
        if hue == "brown":                                             # a strong brown is an orange
            weak = np.minimum(abs(C / CLEAR - 1), 1)
        if said & SOFT:
            weak = 0
        out = np.minimum(out, off / 2 + weak / 2)
    return out


class Colors(dict):
    """Wada's colors, {name: hex code}. Called, it finds colors close to another, or of a hue:

        wada.colors(near="#1f3f8f")       # the 5 closest, closest first
        wada.colors(hue="blue")           # all his blues
        wada.colors(hue="brown or yellow", near="Khaki", n=8)

    Hue words: red, orange, yellow, green, teal (or cyan), blue, purple, pink (light reds and purples), brown
    (dark oranges and yellows, and muted dark reds), olive (dark yellows and yellow-greens), warm (red to
    yellow), cool (green to violet) and grey. Each is a range of hue set by his own names, so his "Orange"
    is orange; the edges are approximate. Some are also a lightness, as his names show: he calls nothing
    darker than L 0.6 yellow, nor a dull color darker than 0.55 orange, so dark yellows are olive or
    brown, and dark yellow-greens olive and green.

    Descriptors go before a hue word, "pale blue", or alone, "bright" for any hue. Each is a range of
    OKLab lightness L (0 black, 1 white) and chroma C, the same for every hue:

        light    L 0.7 and up                 dark     L below 0.45
        pale     L 0.7 and up, C below 0.1    deep     L below 0.5, C 0.08 and up
        bright   C 0.12 and up                muted    C below 0.07, with a hue that shows
        pastel   L 0.7 and up, C 0.04 to 0.13 neon     L 0.55 and up, C 0.17 and up
        dusty    L 0.5 to 0.82, C below 0.08, with a hue that shows

    pastel, neon and dusty are placed on this scale by how people use them in the xkcd color survey.

    Several are all asked: "dark muted green". Each part joined by " or " stands alone: "pale blue or
    pale teal". A color can have several names: a light red is a pink, a muted dark red a brown. Where a
    descriptor leaves a word no lightness it moves it, as people do: "light brown" is a tan, "dark pink"
    a rose, "dark yellow" a mustard, "dark orange" a burnt orange. "light grey" and "dark grey" are greys. Wada has few
    colors of each kind, none that is "bright teal": wada.suggest(..., colors="near bright teal")
    makes new ones.

        wada.colors(hue="pale blue")
        wada.colors(hue="dark red or deep purple")

    Color words: 77 that people use most in the xkcd color survey (Munroe 2010), such as "navy", "khaki",
    "mint" and "burgundy", each the middle 80% of the colors people called by it in hue, lightness and
    strength; also as "navy blue", and with a descriptor, "pale mint". Where he has a color of that name,
    it comes first: wada.colors(hue="khaki"). colors.words lists them. ISCC-NBS names (Kelly and Judd 1955)
    and their words are read as its blocks of color: "vivid purplish blue", "grayish", "reddish orange".
    Kinds of set: "earthy" (browns, olives, tans and dusty greens) and "jewel" (deep reds, greens, teals,
    blues and purples).
    """

    @property
    def words(self):
        """The color words, such as "navy" and "khaki", fitted to the xkcd color survey, with their other ways of
        writing them: {word: ["navy blue", ...]}."""
        forms = _xkcd()[0]
        return {w: [f for f, v in forms.items() if v == w and f != w] for w in _xkcd()[1]}

    def __call__(self, near=None, n=5, hue=None):
        names = list(self)
        if hue is not None:
            names = [k for k, ok in zip(names, of_hue([self[k] for k in names], hue)) if ok]
            said = {part.strip().lower() for part in hue.split(" or ")}
            names.sort(key=lambda k: k.lower().removesuffix(" color") not in said)   # his color of that name first:
            # "khaki", "violet", "slate" (his Slate Color)
            if near is None:
                return {k: self[k] for k in names}
        if near is None:
            return dict(self)
        far = change(hex_to_lab([color(near)]), hex_to_lab([self[k] for k in names]))[0]          # as match() does
        return {names[i]: self[names[i]] for i in np.argsort(far, kind="stable")[:n]}


colors, combinations = _load()
colors = Colors(colors)
_by_name = {n.lower(): h for n, h in {**months.colors, **colors}.items()}


# ---------------------------------------------------------------- reading colors: every function does it here

class NoColor(ValueError, KeyError):
    """Something given as a color is not one."""

    __str__ = Exception.__str__          # a KeyError would put its message in quotes


def is_one(x):
    """True for what is written as one color: a string, or three or four numbers."""
    return isinstance(x, str) or (isinstance(x, (tuple, list, np.ndarray)) and len(x) in (3, 4) and
                                  all(isinstance(v, (int, float, np.number)) and not isinstance(v, bool) for v in x))


def color(c):
    """Hex code of one color, in any form. Every function of wada takes colors in all of these:

        "Scarlet"                    a name of Wada's, in capitals or not. His names come first, so "blue" is his Blue
        "crimson", "tab:blue", "C0", "xkcd:teal", "0.5"     what matplotlib knows
        "#cb2f43", "#c24", "rgb(203, 47, 67)"
        (.8, .18, .26)               red, green and blue from 0 to 1: a tuple, a list or an array
    """
    h, alpha = color_alpha(c)
    if alpha < 1:
        warnings.warn(f"{c!r} is see-through, and is used here as if solid. tint(color, share, background=page) gives "
                      "a solid pale version to use instead", stacklevel=3)
    return h


def color_alpha(c):
    """(hex code, alpha) of one color in any form, also as (color, alpha). See color()."""
    if isinstance(c, tuple) and len(c) == 2 and isinstance(c[0], str) and isinstance(c[1], (int, float)):     # as in matplotlib
        if not 0 <= c[1] <= 1:
            raise NoColor(f"alpha runs from 0 to 1, not {c[1]!r}")
        return color_alpha(c[0])[0], float(c[1])
    if isinstance(c, str):
        text = c.strip()
        if text.lower() in _by_name:
            return _by_name[text.lower()], 1.
        if re.fullmatch("#[0-9a-fA-F]{6}", text):
            return text.lower(), 1.
        if m := re.fullmatch(r"rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,/\s]+([\d.]+)(%?))?\s*\)", text):
            rgba = [float(x) / 255 for x in m.groups()[:3]] + [float(m[4] or 1) / (100 if m[5] else 1)]
        else:
            try:
                from matplotlib.colors import to_rgba
                rgba = to_rgba(text)
            except (ImportError, ValueError):
                if re.fullmatch("#[0-9a-fA-F]+", text):
                    raise NoColor(f"{c!r} is not a hex code, which has 3 or 6 digits") from None
                names = [*colors, *months.colors]
                near = [n for n in names if text and text.lower() in n.lower()]
                near = near or [n for n in names if n.lower() in get_close_matches(text.lower(), _by_name, 3)]
                raise NoColor(f"No color called {c!r}." + (f" Similar: {', '.join(near)}." if near else "")) from None
            if rgba == (0, 0, 0, 0):
                raise NoColor(f"{c!r} draws nothing, so it is not a color")
    elif is_one(c):
        rgba = [float(x) for x in c]
    else:
        raise NoColor(f"not a color: {c!r}. A color is a name, a hex code, or red, green and blue from 0 to 1")
    if not all(0 <= x <= 1 for x in rgba):
        raise NoColor(f"red, green and blue run from 0 to 1, not {c!r}" + (
            ". Counted to 255, write \"rgb({:g}, {:g}, {:g})\"".format(*rgba)
            if not isinstance(c, str) and all(0 <= x <= 255 for x in rgba) else ""))
    return to_hex(np.array(rgba[:3]) * 255), float(rgba[3]) if len(rgba) == 4 else 1.


def hexes(what):
    """Hex codes of any colors: one color, a Combination, a palette, {name: color}, or a list of these."""
    if is_one(what):
        return (color(what),)
    if hasattr(what, "colors"):
        what = what.colors
    if isinstance(what, dict):
        what = what.values()
    if not np.iterable(what):
        color(what)                          # which says what a color is
    return tuple(h for w in what for h in hexes(w))


def _wadas(c):
    """Hex code of one of Wada's own colors, in any form."""
    h = color(c)
    if h not in colors.values() and h not in months.colors.values():
        raise NoColor(f"{c!r} is not one of Wada's colors. The closest: "
                      + ", ".join(f"{n} {x}" for n, x in colors(near=h, n=3).items()))
    return h


def get(number):
    """One combination, by its number, by its month and number, or one of the picks:
    get(182), get("May 2"), get("Pick 12")."""
    if isinstance(number, str):
        name = " ".join(number.split()).capitalize()
        if name not in months and name not in picks:
            raise KeyError(f"No combination {number!r}. Those for the months are \"January 1\" to \"December 6\"; "
                           f"the picks \"Pick 1\" to \"Pick {len(picks)}\"")
        return months.get(name) or picks[name]
    if number not in combinations:
        raise KeyError(f"No combination {number}; the library has {len(combinations)}")
    return combinations[number]


def _named(what):
    """The combination that a number or a name such as "May 2" or "Pick 12" stands for; anything else as it is."""
    name = " ".join(what.split()).capitalize() if isinstance(what, str) else None
    return get(what) if name in months or name in picks or isinstance(what, int) else what


def _background(name):
    """The page as a hex code: a color in any form, where "white" and "black" are pure."""
    if isinstance(name, str) and name in BACKGROUNDS:
        return BACKGROUNDS[name]
    try:
        return color(name)
    except NoColor as e:
        raise NoColor(f"background must be white, black or a color such as '#191919', not {name!r}. {e}") from None


def _page_word(background):
    """The page as "white" or "black" if it is, else as a hex code, so that "#ffffff" gives what "white" does."""
    if background is None:
        return None
    page = _background(background)
    return next((word for word, h in BACKGROUNDS.items() if h == page), page)


def _light(background):
    """True if `background` is a light page, on which high values are dark."""
    return is_light(_background(background))


def _all_lines(combo, page):
    """True if every color of a combination works as lines on the page, given as _page_word() gives it."""
    if page in BACKGROUNDS:
        return page in combo.info["lines_on"]
    bg = _background(page)
    return all(contrast(h, bg) >= line_contrast(bg) for h in combo.colors)


def find(role=None, n=None, include=None, background=None, colorblind=True,
         kind=None, ordered=None, opposed=None):
    """Combinations that fit, best separated first.

    role        "categorical", "sequential", "diverging", "cyclic" or "accent"
    n           number of colors
    include     a color of Wada's that the combination must contain
    background  the page, "white", "black" or any color: keep sets whose colors all work as
                lines on it
    colorblind  for categorical sets, require them to work for color-blind readers
    kind        "homologous", "one apart", "paired", "mixed", "separate" or "neutral"
    ordered     True for sets with a clear lightness step between every color
    opposed     True for sets with hues on opposite sides
    """
    if kind is not None and kind not in relations.KINDS:
        raise ValueError(f"kind must be one of {', '.join(relations.KINDS)}, not {kind!r}")
    if role is not None and role not in ROLES:
        raise ValueError(f"role must be one of {', '.join(ROLES)}, not {role!r}")
    background = _page_word(background)
    lines = lambda c: _all_lines(c, background)
    want = None if include is None else _wadas(include)
    out = [c for c in combinations.values()
           if (role is None or c.info[role])
           and (role != "categorical" or not colorblind or c.info["colorblind"])
           and (n is None or len(c.colors) == n)
           and (want is None or want in c.colors)
           and (background is None or lines(c))
           and (kind is None or c.kind == kind)
           and (ordered is None or c.ordered == ordered)
           and (opposed is None or c.opposed == opposed)]
    return sorted(out, key=lambda c: -min(c.info["separation"][v] for v in VISIONS))


def _is_map(x):
    """A colormap, or the name of one that is not also a color of Wada's."""
    import matplotlib as mpl
    from matplotlib.colors import Colormap
    if not isinstance(x, str):
        return isinstance(x, Colormap)
    try:
        _wadas(x)
    except ValueError:
        return x in set(mpl.colormaps)
    return False


def join(*parts, widths=None, strict=True):
    """Join combinations, or colormaps, into a new one.

    Takes combination numbers, Combination objects or colors of Wada's. Colors that appear
    twice are kept once. The result has no number, as it is not one of Wada's, and is classified like any other.

    Two finished colormaps, or their names, become one map: the first on its lower half, the second on
    its upper. They are for two parts of one figure, such as the phase inside and outside a domain, so no
    color of one may be taken for one of the other, and it warns when some may. One-way and cyclic maps both
    work. `.parts` has the two maps and `.broken` the rules that fail; check() has the margins.

    A dict gives each map its own range of values, and the result goes to imshow() like that of heatmap():

        look = wada.join({-450: "mammatus", 0: "hearth_r", 850: "snowline", 2200: None})     # None where the last map ends
        plt.colorbar(ax.imshow(height, **look), ticks=look["norm"].borders)

    A map can also be a stretch of one, as (map, from, to) with places from 0 to 1: ("hearth", .97, .72) runs
    backward. Equal steps in the values are equal steps in color within a part, not between parts.
    widths      how much of the colorbar each part gets, such as [2, 1, 2]; equal if left out
    strict      False keeps quiet when values from different parts look alike. `look["cmap"].broken` has the rules
    """
    if len(parts) == 1 and isinstance(parts[0], dict):
        from .parts import join_at
        return join_at(parts[0], widths, strict)
    if widths is not None:
        raise ValueError('widths= is for maps with their values, such as join({0: "grove", 850: "snowline", 2200: None}, widths=[1, 2])')
    from .roles import describe
    if any(map(_is_map, parts)):
        if len(parts) != 2 or not all(map(_is_map, parts)):
            raise ValueError("join() takes two colormaps, or any number of colors and combinations, not a mix of them. For more "
                             'maps, say where each begins: join({0: "grove", 850: "snowline", 2200: None})')
        from .colormaps import join as join_maps
        return join_maps(*parts, strict=strict)
    names = []
    for p in parts:
        if is_one(p):
            value = _wadas(p)
            names += [n for n, h in colors.items() if h == value]
        else:
            names += (get(p) if isinstance(p, int) else p).names
    names = tuple(dict.fromkeys(names))
    if len(names) < 2:
        raise ValueError("a combination needs at least two different colors")
    hexes = tuple(colors[n] for n in names)
    same = next((c for c in combinations.values() if set(c.names) == set(names)), None)
    return same or Combination(None, names, hexes, describe(list(hexes), maps=False))


def distinct(n, background="white", include=()):
    """`n` colors from the whole library that stay apart for every kind of vision.

    Derived from Wada's colors, not one of his combinations. All of them are strong
    enough for lines on `background`. `include` takes colors to build around.
    """
    bg = _background(background)
    fixed = list(dict.fromkeys(hexes(include)))
    pool = fixed + [h for h in colors.values()
                    if h not in fixed and contrast(h, bg) >= line_contrast(bg)]
    if not len(fixed) <= n <= len(pool) or n < 2:
        raise ValueError(f"n must be between {max(2, len(fixed))} and {len(pool)}")
    rgb = np.array([from_hex(h) for h in pool])
    D = {v: pairwise(look(rgb_to_lab(see_as(rgb, v)))) for v in VISIONS}
    # one score per pair; 1 is exactly at the pass mark
    score = np.min([D[v] / (DISTINCT if v == "normal" else DISTINCT_CVD) for v in VISIONS], axis=0)
    np.fill_diagonal(score, np.inf)
    worst = lambda s: score[np.ix_(s, s)].min()
    best, base = None, list(range(len(fixed)))
    for start in ([None] if fixed else range(len(pool))):
        s = base + ([] if start is None else [start])
        while len(s) < n:
            near = score[:, s].min(1)
            near[s] = -1
            s.append(int(near.argmax()))
        improved = True
        while improved:                      # swap one color at a time while it helps
            improved = False
            for i in range(len(base), n):
                rest = s[:i] + s[i + 1:]
                near = score[:, rest].min(1)
                near[rest] = -1
                j = int(near.argmax())
                if near[j] > near[s[i]] + 1e-9:
                    s[i], improved = j, True
        if best is None or worst(s) > worst(best):
            best = s
    if worst(best) < 1:
        warnings.warn(f"{n} colors cannot all stay distinct for every reader; "
                      "add markers, line styles or direct labels", stacklevel=2)
    return [pool[i] for i in best]


def use(what):
    """Set matplotlib's color cycle from a combination, its number or month, or a list of colors. Gives their hex codes."""
    import matplotlib as mpl
    from cycler import cycler
    cycle = hexes(_named(what))
    mpl.rcParams["axes.prop_cycle"] = cycler(color=cycle)
    return cycle


def show(what=None, data=None, **scale):
    """Preview a combination, its number or month, or a list of colors on lines, bars and its colormaps; one with
    proportions of its own also as Wada drew it.

    A list of sets, such as suggest(4), find(include="Blue") or match(colors, count="all"), is drawn side by side, each with
    its place in the list, so that you can choose by eye: sets[3] is the one with the number 3. So are colormaps, such as
    those of from_photo(photo, count=4) or colormap(count=4).

    data    your own values in 2D, to choose a map by eye: show(["orbit", "reef", "viridis"], data=z) draws them in each of
            these colormaps, with the limits that heatmap(z, cmap=...) gives. Further arguments go to heatmap(), such as
            center=0, log=True, period=360 or ignore=0. show(wada.maps, data=z) draws them in all named maps, and
            show(data=z) in up to eight that suit them: if most values are low or most are high, maps that are quiet there
            and vivid at the rare values; with a center or a period, the two-sided or the cyclic maps"""
    import matplotlib.pyplot as plt
    from matplotlib.colors import Colormap
    if data is not None:
        return _maps_on_data(what, data, scale)
    if what is None:
        raise TypeError("show() needs something to draw: a combination, a list of colors or of maps, or your data as data=z")
    if scale:
        raise TypeError(f"show() takes {', '.join(scale)} only together with data")
    maps = list(what) if isinstance(what, (list, tuple)) else [what]
    if maps and all(isinstance(m, Colormap) for m in maps):
        return _maps_side_by_side(maps)
    many = isinstance(what, (list, tuple)) and len(what) and not (is_one(what) and max(what) <= 1)     # 1, 0, 0 is a color
    what = [_named(w) for w in what] if many else _named(what)
    if many and not any(map(is_one, what)):
        return _side_by_side(what)
    combo = what if isinstance(what, Combination) else None
    cycle = hexes(combo or what)
    kinds = [k for k in MAPS if combo and combo.maps(k)]
    shares = combo and combo.shares
    fig, axes = plt.subplots(1, 2 + len(kinds) + bool(shares), figsize=(3.2 * (2 + len(kinds)) + .9 * bool(shares), 2.8),
                             layout="constrained", width_ratios=[.28] * bool(shares) + [1] * (2 + len(kinds)))
    if shares:
        top = 1 - np.cumsum((0, *shares[:-1]))
        axes[0].bar(0, shares, bottom=top - shares, color=cycle)
        axes[0].set(xlim=(-.4, .4), ylim=(0, 1))
        axes[0].axis("off")
        axes = axes[1:]
    x = np.linspace(0, 6, 200)
    for i, c in enumerate(cycle):
        axes[0].plot(x, np.sin(x + i * .7) + .3 * i, color=c, lw=2)
        axes[1].bar(i, 1 + (i * 3 % 4), color=c)
    axes[1].set_xticks([])
    X, Y = np.meshgrid(np.linspace(-3, 3, 160), np.linspace(-3, 3, 160))
    Z = (1 - X / 2 + X ** 5 + Y ** 3) * np.exp(-X ** 2 - Y ** 2)
    for ax, kind in zip(axes[2:], kinds):
        z = {"sequential": np.hypot(Z, .2), "diverging": Z, "cyclic": np.arctan2(Y, X)}[kind]
        lim = {"diverging": np.abs(Z).max(), "cyclic": np.pi}.get(kind)
        im = ax.imshow(z, cmap=combo.cmap(kind), vmin=-lim if lim else None, vmax=lim)
        fig.colorbar(im, ax=ax)
        ax.set(title=kind, xticks=[], yticks=[])
    if combo:
        fig.suptitle(f"{combo.id or 'joined'}: " + ", ".join(combo.names), fontsize=9)
    return fig


def _maps_side_by_side(maps, across=4):
    """Each colormap on the same surface, with its colorbar and its place in the list."""
    import matplotlib.pyplot as plt
    x, y = np.meshgrid(np.linspace(-3, 3, 200), np.linspace(-3, 3, 200))
    z = 3 * (1 - x) ** 2 * np.exp(-x ** 2 - (y + 1) ** 2) - 10 * (x / 5 - x ** 3 - y ** 5) * np.exp(-x ** 2 - y ** 2) - np.exp(-(x + 1) ** 2 - y ** 2) / 3
    across = min(across, len(maps))
    down = -(-len(maps) // across)
    fig, axes = plt.subplots(down, across, figsize=(2.9 * across, 3.5 * down), layout="constrained", squeeze=False)
    for k, ax in enumerate(axes.flat):
        if k >= len(maps):
            ax.remove()
            continue
        image = ax.imshow(z, cmap=maps[k], origin="lower")
        ax.set(xticks=[], yticks=[], title=str(k) if len(maps) > 1 else maps[k].name)
        fig.colorbar(image, ax=ax, location="bottom", ticks=[])
    return fig


# the named maps that did best in the author's rankings of 24 of them on fifteen pictures, for data without a rare end
LIKED = "sunset", "tulip", "passionfruit", "arcade", "fjord", "marigold", "orbit", "foxglove"
RARE = 1 / 3            # the median of the data lies this close to one end of the scale when the values at the other end are rare
QUIET = .3              # a background is loud also when it is light behind high values or dark behind low ones: 10 units of
                        # lightness count like 3 of color strength
ALIKE = 13              # maps closer than this on average (CAM16-UCS) are not suggested together


def _suited(data, scale, count=8):
    """Named maps to try on the data. In trials, maps looked best when the common values were quiet and the rare ones vivid."""
    from . import maps
    from .color import rgb_to_cam
    from .colormaps import _array
    from .heatmap import heatmap
    kind = "diverging" if scale.get("center") is not None else "cyclic" if scale.get("period") is not None else "sequential"
    names = [n for n, m in maps.items() if m.type == kind]
    if kind != "sequential":
        return names[:count]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")                                   # they come when the maps are drawn
        norm = heatmap(data, cmap=LIKED[0], **scale)["norm"]
    values = np.ma.masked_invalid(np.ma.asarray(data, float)).compressed()
    at = np.ma.asarray(norm(values), float).compressed()
    at = np.clip(at / (norm.N - 1 if hasattr(norm, "boundaries") else 1), 0, 1)
    middle = np.median(at) if len(at) else .5
    if RARE <= middle <= 1 - RARE:
        return list(LIKED[:count])
    t = np.linspace(0, 1, 101)
    common = np.histogram(at, 101, (0, 1))[0] / len(at)
    rare = (t > .5) & (t < .95) if middle < .5 else (t > .05) & (t < .5)          # the very ends are nearly black or white
    looks = {n: np.stack([np.interp(t, np.linspace(0, 1, len(c)), x) for x in c.T], 1)
             for n in names for c in [rgb_to_cam(_array(maps[n]))]}
    strength = {n: np.hypot(c[:, 1], c[:, 2]) for n, c in looks.items()}
    loud = {n: strength[n] + QUIET * (c[:, 0] if middle < .5 else 100 - c[:, 0]) for n, c in looks.items()}
    best = []
    for n in sorted(names, key=lambda n: loud[n] @ common - strength[n][rare].mean()):
        if all(np.linalg.norm(looks[n] - looks[b], axis=1).mean() >= ALIKE for b in best):
            best.append(n)
    return best[:count]


def _maps_on_data(maps, data, scale):
    """The data in each colormap, with the limits of heatmap() and a colorbar. Names stand above, or places in the list."""
    import matplotlib.pyplot as plt
    from .heatmap import heatmap
    if np.ndim(data) != 2 or 0 in np.shape(data):
        raise ValueError(f"data needs rows and columns of numbers, as for imshow(), not the shape {np.shape(data)}")
    maps = _suited(data, scale) if maps is None else list(maps) if isinstance(maps, (list, tuple, dict)) else [maps]
    if not maps:
        raise ValueError("give at least one colormap, such as show([\"orbit\", \"reef\"], data=z)")
    titles = [m if isinstance(m, str) else getattr(m, "name", "") if len(maps) == 1 else str(k) for k, m in enumerate(maps)]
    looks, said = [], {}
    for m, title in zip(maps, titles):
        with warnings.catch_warnings(record=True) as now:
            warnings.simplefilter("always")
            looks.append(heatmap(data, cmap=m, **scale))
        for text in dict.fromkeys(str(w.message) for w in now):
            said.setdefault(text, []).append(title)
    for text, those in said.items():                             # advice about the data is the same for every map: say it once
        warnings.warn(text if len(those) == len(maps) else f"{', '.join(those)}: {text}", stacklevel=3)
    across = min(4 if len(maps) <= 16 else 8, len(maps))
    down, (rows, columns) = -(-len(maps) // across), np.shape(data)
    tall = 3.1 * min(max(rows / columns, .3), 2)
    fig, axes = plt.subplots(down, across, figsize=(3.5 * across, (tall + 1.1) * down), layout="constrained", squeeze=False)
    fig.get_layout_engine().set(w_pad=.12, h_pad=.12)
    for k, ax in enumerate(axes.flat):
        if k >= len(maps):
            ax.remove()
            continue
        image = ax.imshow(data, **looks[k])
        ax.set_title(titles[k])
        fig.colorbar(image, ax=ax, location="bottom")
    return fig


def _side_by_side(sets, across=4, wide=2.75, high=.21):
    """Tiles with the colors of each set, what they are called and the numbers of its combinations; for sets from match(),
    the colors that were given come first. Sizes in inches."""
    import matplotlib.pyplot as plt
    from .sets import text_color
    tiles, his = [(str(k), s) for k, s in enumerate(sets)], {h: n for n, h in colors.items()}
    if hasattr(sets[0], "given"):
        tiles = [("yours", sets[0].given), *tiles]
    across = min(across, len(tiles))
    rows = [tiles[k:k + across] for k in range(0, len(tiles), across)]
    tall = [.42 + high * max(len(hexes(s)) for _, s in row) for row in rows]
    W, H = .2 + across * (wide + .2), .1 + sum(tall)
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, W), ylim=(H, 0))
    ax.axis("off")
    top = .1
    for row, step in zip(rows, tall):
        for k, (title, s) in enumerate(row):
            x, codes, named = .2 + k * (wide + .2), hexes(s), getattr(s, "names", None)
            called = list(named.values()) if isinstance(named, dict) else list(named or [his.get(c, c) for c in codes])
            ours = [k if len(k) < 25 else k[:23] + "…" for k in map(str, s)] if isinstance(s, dict) else [""] * len(codes)
            numbers = list(getattr(s, "combinations", None) or ([s.id] if getattr(s, "id", None) else []))
            ax.text(x, top + .14, title, weight="bold", fontsize=9, va="center")
            if numbers:
                word = "" if isinstance(numbers[0], str) else "no. "                              # "May 2" has a name
                ax.text(x + wide, top + .14, word + " + ".join(map(str, numbers)), fontsize=8, va="center", ha="right")
            for i, (c, name, own) in enumerate(zip(codes, called, ours)):
                y, ink = top + .26 + i * high, dict(color=text_color(c), fontsize=7.5, va="center")
                ax.add_patch(plt.Rectangle((x, y), wide, high, color=c, lw=0))
                ax.text(x + .07, y + high / 2, name, **ink)
                ax.text(x + wide - .07, y + high / 2, own, ha="right", **ink)
            ax.add_patch(plt.Rectangle((x, top + .26), wide, high * len(codes), fill=False, color="#b8b8b8", lw=.6))
        top += step
    return fig


def _named_maps():
    """{name: colormap} for the named maps, such as "lightning". Each has `.type` and `.source`."""
    try:
        from matplotlib.colors import ListedColormap
    except ImportError:
        return {}
    out = {}
    for name, m in (json.loads(_MAPS.read_text(encoding="utf-8")) if _MAPS.exists() else {}).items():
        out[name] = ListedColormap(m["colors"], name=name)
        out[name].type, out[name].source = m["type"], m["source"]
    return out


maps = _named_maps()


def _register():
    try:
        import matplotlib as mpl
    except ImportError:
        return
    # register() looks for similar spellings of every new name, which takes seconds for all of
    # ours, so write to the registry's own dictionary where matplotlib still has it.
    store = getattr(mpl.colormaps, "_cmaps", None)
    for c in combinations.values():
        for kind in MAPS:
            if c.info[kind]:
                m = c.cmap(kind)
                for cmap in (m, m.reversed()):
                    if isinstance(store, dict):
                        store[cmap.name] = cmap
                    else:
                        mpl.colormaps.register(cmap, force=True)
    for m in maps.values():                                     # "lightning" and "lightning_r"
        for cmap in (m.copy(), m.reversed()):
            if isinstance(store, dict):
                store[cmap.name] = cmap
            else:
                mpl.colormaps.register(cmap, force=True)


_register()
