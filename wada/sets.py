"""Check a set of colors you already have, and adjust them as little as needed until they pass.

The colors are judged by limits.py: every two of them far enough apart for typical vision and for red-green
blind readers, and, if asked, on a page, in a black-and-white print and away from a heatmap's colors. 1 means
just far enough.
"""
import warnings

import numpy as np

from . import adjust, aims, limits
from .adjust import HUED
from .color import LOOK, contrast, distance, from_hex, hex_to_lab, lab_to_rgb, labs_seen, look, rgb_to_lab, to_hex
from .compose import USES, _ratio, cells_of, compared
from .limits import EASED, GREY, TEXT_CONTRAST
from .roles import line_contrast
from .touching import eased

HUE = 20             # degrees a color's hue may turn while it is adjusted; lightness and strength first
SNAP = .01           # a color the search moved less than this goes back to where it was, if the set still passes


# ---------------------------------------------------------------- reading what was given

def is_set(colors, type=None):
    """True if `colors` is meant as separate colors rather than one colormap."""
    from matplotlib.colors import ListedColormap
    from . import library
    from .palette import Palette
    if type == "categorical" or isinstance(colors, (dict, ColorList, library.Combination, Palette)):
        return True
    if type is not None:                                     # a colormap type was named
        return False
    if isinstance(colors, str):
        import matplotlib as mpl
        colors = mpl.colormaps[colors] if colors in set(mpl.colormaps) else None
    return isinstance(colors, ListedColormap) and colors.N <= 20


def read(colors, alphas=False):
    """(names or None, hex codes) of a set in any form: {name: color}, a list of colors, one color, a
    Combination, a palette, or a matplotlib list of colors such as "tab10". With `alphas`, also how solid each
    color is, from 0 to 1; without it, see-through colors count as solid, with a warning."""
    import matplotlib as mpl
    from matplotlib.colors import ListedColormap
    from . import library
    if isinstance(colors, str) and colors in set(mpl.colormaps):
        colors = mpl.colormaps[colors]
    if isinstance(colors, library.Combination):
        colors = dict(zip(colors.names, colors.colors))
    if hasattr(colors, "colors"):                            # matplotlib's lists, and palette()
        colors = colors.colors if isinstance(colors.colors, dict) else list(colors.colors)
    if library.is_one(colors):
        colors = [colors]
    names = [str(k) for k in colors] if isinstance(colors, dict) else None
    values = list(colors.values()) if isinstance(colors, dict) else list(colors)
    hexes, solid = zip(*map(library.color_alpha, values)) if alphas and values else (list(map(library.color, values)), None)
    if len(hexes) < 1:
        raise ValueError("give at least one color")
    return (names, list(hexes), np.array(solid)) if alphas else (names, hexes)


def _with_alpha(color, alpha):
    """#rrggbb, or #rrggbbaa for a see-through color."""
    return color if alpha == 1 else f"{color}{round(alpha * 255):02x}"


def lightness(colors):
    """CIE L* (0 black, 100 white) of colors in any form. One color gives one number."""
    from . import library
    one = library.is_one(colors)
    L = hex_to_lab(read(colors)[1])[:, 0] * 100
    return float(L[0]) if one else [float(x) for x in L]


# ---------------------------------------------------------------- the measures

def _pages(background):
    from . import library
    many = isinstance(background, (list, tuple)) and not library.is_one(background)
    return [library._background(b) for b in (background if many else [background])], many


def _per_page(contrast, pages, many):
    """The contrast asked on each page: one for all, or a list with one for each page."""
    if not isinstance(contrast, (list, tuple)):
        return [contrast] * len(pages)
    if not many or len(contrast) != len(pages):
        raise ValueError("a list of contrasts goes with a list of pages of the same length, "
                         "such as background=[\"white\", \"#191919\"], contrast=[3, 4.5]")
    return list(contrast)


def _keys(background, pages):
    """Results for several pages are found under the pages as given: "white", or a hex code."""
    return [b if isinstance(b, str) else p for b, p in zip(background, pages)]


class _Rules:
    """Every rule that a set must meet on one page, as numbers that are 1 or more when met. The numbers behind them come
    from `by`: limits.py, or aims.py for colors that are being chosen."""

    def __init__(self, page, use, grey, colorblind, avoid, contrast=None, by=limits):
        if use not in USES:
            raise ValueError(f"use must be one of {', '.join(USES)}, not {use!r}")
        from .compose import _floors
        self.page, self.use, self.grey, self.by = page, use, grey, by
        self.mark = by.MARK if use == "lines" else None
        self.contrast = _floors(contrast, 1)[0]
        self.visions = by.VISIONS if colorblind else by.VISIONS[:1]
        self.avoid = cells_of(avoid)
        self.page_rgb = from_hex(page)
        self.clear = [(rule, self._views(np.asarray(others, float), need), need) for rule, others, need in (
            ("stand out from the page", self.page_rgb[None] if use in ("areas", "guides") else None, by.FROM_PAGE),
            ("unlike the heatmap", self.avoid, None)) if others is not None]

    def _views(self, rgb, need=None):
        """The colors as each reader sees them, scaled so that a distance of 1 is just enough: `need`, or as two
        colors."""
        return [look(lab, self.mark) / (need or (self.by.DISTINCT if v == "normal" else self.by.DISTINCT_CVD))
                for v, lab in zip(self.visions, labs_seen(rgb, self.visions))]

    def pairs(self, rgb, rows=None, who=None, split=False):
        """{rule: (n, n) margins}, infinite for two colors that may look alike.

        For the search in adjust.py: `rows` are other versions of the colors `who`, each compared with every color
        of the set, and with `split` each kind of color blindness is a rule of its own, as slopes jump where the
        worst one changes."""
        out = {}
        views = mine = self._views(rgb if rows is None else np.vstack([rgb, rows]))
        if rows is not None:
            views, mine = ([v[part] for v in views] for part in (slice(len(rgb)), slice(len(rgb), None)))
        far = [np.linalg.norm(m[:, None] - v[None], axis=-1) for m, v in zip(mine, views)]
        out["apart"] = far[0]
        if len(far) > 1:
            out |= self._split("apart for color-blind readers", far[1:]) if split else {
                "apart for color-blind readers": np.min(far[1:], 0)}
        if self.grey:
            L, own = (rgb_to_lab(c)[:, 0] * LOOK[self.mark][0] for c in (rgb, rgb if rows is None else rows))
            out["apart in grey"] = abs(own[:, None] - L[None]) / (GREY * self.grey)
        return out if compared(self.use, self.use) else {rule: np.full_like(m, np.inf) for rule, m in out.items()}

    @staticmethod
    def _split(rule, margins):
        return {f"{rule} {k}": m for k, m in enumerate(margins)}

    def singles(self, rgb, report=True, who=None, split=False):
        """{rule: (n,) margins} for each color against the page and the heatmap. With `report`, also
        the rules that are only reported, never chased: in a black-and-white print, a mark on a
        heatmap that spans the greys always shares its grey with some cells. `who` and `split` as for pairs()."""
        out = {}
        need = self.contrast or {**dict.fromkeys(("lines", "points"), line_contrast(self.page, self.by)), "text": self.by.TEXT_CONTRAST}.get(self.use)
        if need:                                             # contrast= takes the place of the use's own
            y, p = _luminance(rgb), _luminance(self.page_rgb[None])[0]
            name = (f"readable as {self.use} on the page" if self.contrast is None
                    else f"{need:g}:1 contrast with the page")
            out[name] = ((np.maximum(y, p) + .05) / (np.minimum(y, p) + .05)) / need
        for rule, theirs, need in self.clear:
            far = [np.linalg.norm(a[:, None] - b[None], axis=-1).min(1) for a, b in zip(self._views(rgb, need), theirs)]
            out |= self._split(rule, far) if split else {rule: np.min(far, 0)}
        if self.avoid is not None:
            if self.grey and report:
                L, theirs = rgb_to_lab(rgb)[:, 0], rgb_to_lab(np.asarray(self.avoid, float))[:, 0]
                out["unlike the heatmap in grey"] = (abs(L[:, None] - theirs[None]).min(1) * LOOK[self.mark][0]
                                                     / (GREY * self.grey))
        return out

    def on_map(self, parts):
        """{rule: margin} for one mark drawn on the heatmap, from its color and those of its outlines, as
        (sRGB from 0 to 255, alpha): in every cell at least one of them must stand out. With no outline
        it is what singles() gives."""
        cells = np.asarray(self.avoid, float)
        shown = [np.asarray(c, float) * a + cells * (1 - a) for c, a in parts]
        apart = [np.max([np.linalg.norm(v - cell, axis=-1) for v in views], 0)
                 for cell, *views in zip(self._views(cells), *map(self._views, shown))]
        out = {"unlike the heatmap": float(np.min(apart))}
        if self.grey:
            L = lambda rgb: rgb_to_lab(rgb)[:, 0] * LOOK[self.mark][0]
            out["unlike the heatmap in grey"] = float(np.max([abs(L(c) - L(cells)) for c in shown], 0).min()
                                                      / (GREY * self.grey))
        return out


class Each(dict):
    """`avoid` for a set whose colors must stay clear of different colors: {place in the set: colors}."""


class _Mixed:
    """The rules for a set whose colors have uses or contrasts of their own. Each color meets those of
    its own use on the page; two colors are told apart as thin lines only when both are lines, and not at
    all when their shape tells them apart, see compared(). A rule that does not apply to a color or a
    pair gives it an infinite margin."""

    def __init__(self, page, uses, grey, colorblind, avoid, floors, by):
        self.groups = {}
        apart = avoid if isinstance(avoid, Each) else dict.fromkeys(range(len(uses)), avoid)
        for i, key in enumerate(zip(uses, floors)):
            self.groups.setdefault((*key, id(apart.get(i))), []).append(i)
        self.rules = {key: _Rules(page, key[0], grey, colorblind, apart.get(idx[0]), key[1], by) for key, idx in self.groups.items()}
        self.points, self.lines = (_Rules(page, use, grey, colorblind, None, None, by) for use in ("any", "lines"))
        lines = np.array([u == "lines" and by.MARK is not None for u in uses])
        self.both = lines[:, None] & lines[None]
        self.free = np.array([[not compared(a, b) for b in uses] for a in uses])

    def pairs(self, rgb, rows=None, who=None, split=False):
        who = np.arange(len(rgb)) if who is None else who
        out = self.points.pairs(rgb, rows, who, split)
        if self.both.any():
            for rule, m in self.lines.pairs(rgb, rows, who, split).items():
                out[rule] = np.where(self.both[who], m, out[rule])
        return {rule: np.where(self.free[who], np.inf, m) for rule, m in out.items()}

    def singles(self, rgb, report=True, who=None, split=False):
        out, who = {}, np.arange(len(rgb)) if who is None else who
        for key, idx in self.groups.items():
            mine = np.isin(who, idx)
            for rule, m in self.rules[key].singles(rgb[mine], report, split=split).items() if mine.any() else ():
                out.setdefault(rule, np.full(len(rgb), np.inf))[mine] = m
        return out


def _per_color(value, names, n, usual, what):
    """One value for each color, from one value or {name or position: value, "rest": value}."""
    if not isinstance(value, dict):
        return [value] * n
    keys = list(names) if names else list(range(n))
    if stray := [k for k in value if k != "rest" and k not in keys and k not in range(n)]:
        raise ValueError(f"{what} names a color that is not in the set: {stray[0]!r}")
    return [value.get(k, value.get(i, value.get("rest", usual))) for i, k in enumerate(keys)]


class _Eased:
    """Rules for groups of which only some lie next to each other: the others may come closer, see touching.py."""

    def __init__(self, rules, eased):
        self.rules, self.eased, self.singles = rules, eased, rules.singles

    def pairs(self, rgb, rows=None, who=None, split=False):
        out, eased = self.rules.pairs(rgb, rows, who, split), self.eased if who is None else self.eased[who]
        near = [np.where(eased, m / EASED, np.inf) for rule, m in out.items() if rule != "apart in grey"]
        rule = "not alike, where not touching"
        return {rule: np.where(eased, np.inf, m) for rule, m in out.items()} | (
            _Rules._split(rule, near) if split else {rule: np.min(near, 0)})


class _SeeThrough:
    """Rules for colors of which some are see-through: each is judged as it looks on the page, and against a heatmap as it
    looks on each of its cells. The search moves the color itself, and its alpha stays."""

    def __init__(self, rules, alpha, page, uses, over=None):
        self.rules, self.alpha, self.page, self.uses = rules, alpha[:, None], from_hex(page), np.array(uses)
        self.over = over or {}                               # {use: _Rules with the heatmap in `avoid`}

    def shown(self, rgb, who=slice(None)):
        return self.alpha[who] * rgb + (1 - self.alpha[who]) * self.page

    def pairs(self, rgb, rows=None, who=None, split=False):
        return self.rules.pairs(self.shown(rgb), None if rows is None else self.shown(rows, who), who, split)

    def singles(self, rgb, report=True, who=None, split=False):
        who = np.arange(len(rgb)) if who is None else who
        out = self.rules.singles(self.shown(rgb, who), report, who, split)
        for use, r in self.over.items():
            at, cells = np.flatnonzero(self.uses[who] == use), np.asarray(r.avoid, float)
            a = self.alpha[who[at]][:, None]
            mixed = (a * rgb[at][:, None] + (1 - a) * cells[None]).reshape(-1, 3)
            each = lambda views: [v.reshape(len(at), len(cells), -1) for v in views]
            far = [np.linalg.norm(m - c[None], axis=-1).min(1) for m, c in zip(each(r._views(mixed)), r._views(cells))]
            found = r._split("unlike the heatmap", far) if split else {"unlike the heatmap": np.min(far, 0)}
            if r.grey and report:
                L = lambda c: rgb_to_lab(c)[:, 0] * LOOK[r.mark][0]
                found["unlike the heatmap in grey"] = abs(L(mixed).reshape(len(at), -1) - L(cells)).min(1) / (GREY * r.grey)
            for rule, m in found.items():
                out.setdefault(rule, np.full(len(who), np.inf))[at] = m
        return out


def _rules_for(alpha, page, use, grey, colorblind, avoid, contrast, names, n, touching=None, by=limits):
    """_rules() for colors that may be see-through."""
    if (alpha == 1).all():
        return _rules(page, use, grey, colorblind, avoid, contrast, names, n, touching, by)
    uses = _per_color(use, names, n, "any", "use")
    over = None if cells_of(avoid) is None else {u: _Rules(page, u, grey, colorblind, avoid, None, by) for u in dict.fromkeys(uses)}
    return _SeeThrough(_rules(page, use, grey, colorblind, None, contrast, names, n, touching, by), alpha, page, uses, over)


def _rules(page, use, grey, colorblind, avoid, contrast, names, n, touching=None, by=limits):
    """_Rules for one page, or _Mixed when `use` or `contrast` differs between the colors."""
    if touching is not None:
        return _Eased(_rules(page, use, grey, colorblind, avoid, contrast, names, n, by=by), eased(names or range(n), touching))
    uses = _per_color(use, names, n, "any", "use")
    floors = _per_color(contrast, names, n, None, "contrast")
    if len(set(zip(uses, floors))) > 1 or isinstance(avoid, Each):
        for u in uses:
            if u not in USES:
                raise ValueError(f"use must be one of {', '.join(USES)}, not {u!r}")
        return _Mixed(page, uses, grey, colorblind, avoid, floors, by)
    return _Rules(page, uses[0], grey, colorblind, avoid, floors[0], by)


def _luminance(rgb):
    from .color import to_linear
    return to_linear(rgb) @ [.2126, .7152, .0722]


# ---------------------------------------------------------------- check

SAID = 6             # a report names at most this many failures of one rule


def measured(rule, margin, page, needs=None):
    """What a margin says in a report: "1.6:1, needs 4.5:1" for a contrast, as every reader of WCAG knows it,
    else the margin itself."""
    need = (needs or {}).get(rule) or (line_contrast(page, limits) if rule.startswith(("readable as lines", "readable as points")) else TEXT_CONTRAST if
                                       rule.startswith("readable as text") else None)
    if need is None and rule.endswith(":1 contrast with the page"):
        need = float(rule.split(":")[0])
    if need is None:
        return f"{margin:.2f}"
    digits, asked = 1 if abs(margin - 1) * need >= .1 else 2 if abs(margin - 1) * need >= .01 else 3, round(need, 2)
    return f"{margin * need if margin < 1 else max(margin * need, asked):.{digits}f}:1, needs {asked:g}:1"


def failing(failures, say):
    """Lines for a report on the failures of one rule, the worst first."""
    return [say(w) for w in failures[:SAID]] + ([f"... and {len(failures) - SAID} more"] if len(failures) > SAID else [])


class SetCheck(dict):
    """{rule: passed} for a set of colors, with the numbers behind it:

    worst       {rule: (first, second, margin)} for a rule about pairs, (color, margin) for a rule
                about single colors: the colors, then the margin, so w[-1] is always the margin;
                1 is just enough, and infinite means that no two colors need to be told apart
    failures    {rule: [...]} for the rules that fail: every pair or color that fails, as in `worst`,
                the worst first
    lightness   {color: CIE L*}, 0 black to 100 white
    contrast    {color: WCAG contrast with the page}
    """

    def __repr__(self):
        say = lambda rule, w: f": {' and '.join(map(str, w[:-1]))}, {measured(rule, w[-1], self.page)}" if np.isfinite(w[-1]) else ""
        rows = [row for rule, ok in self.items() for row in (
            [f"pass  {rule}{say(rule, self.worst[rule])}"] if ok else
            failing(self.failures[rule], lambda w: f"FAIL  {rule}{say(rule, w)}"))]
        L = ", ".join(f"{k} {v:.0f}" for k, v in self.lightness.items())
        return "\n".join(rows + [f"lightness: {L}", f"page: {self.page}"])


def check_set(colors, background="white", use="any", grey=False, avoid=None, colorblind=True, contrast=None,
              touching=None, by=limits):
    """Test a set of colors. Takes what optimize() takes; see there."""
    pages, many = _pages(background)
    each = _per_page(contrast, pages, many)
    if many:
        return {k: check_set(colors, p, use, grey, avoid, colorblind, c, touching, by)
                for k, p, c in zip(_keys(background, pages), pages, each)}
    names, hexes, alpha = read(colors, alphas=True)
    rules = _rules_for(alpha, pages[0], use, grey, colorblind, avoid, contrast, names, len(hexes), touching, by)
    return report(names or list(map(_with_alpha, hexes, alpha)), hexes, rules, pages[0])


def report(labels, hexes, rules, page):
    """A SetCheck: what `rules` say of these colors on one page."""
    rgb = np.array([from_hex(h) for h in hexes])
    out, worst, failures = SetCheck(), {}, {}
    if len(hexes) > 1:
        i, j = np.triu_indices(len(hexes), 1)
        for rule, m in rules.pairs(rgb).items():
            k = int(np.argmin(m[i, j]))
            worst[rule] = labels[i[k]], labels[j[k]], round(float(m[i[k], j[k]]), 3)
            out[rule] = bool(m[i[k], j[k]] >= 1)
            if not out[rule]:
                failures[rule] = [(labels[i[k]], labels[j[k]], round(float(m[i[k], j[k]]), 3))
                                  for k in np.argsort(m[i, j], kind="stable") if m[i[k], j[k]] < 1]
    for rule, m in rules.singles(rgb).items():
        k = int(np.argmin(m))
        worst[rule] = labels[k], round(float(m[k]), 3)
        out[rule] = bool(m[k] >= 1)
        if not out[rule]:
            failures[rule] = [(labels[k], round(float(m[k]), 3)) for k in np.argsort(m, kind="stable") if m[k] < 1]
    out.worst, out.failures, out.page = worst, failures, page
    if isinstance(rules, _SeeThrough):
        hexes = [to_hex(c) for c in rules.shown(rgb)]
    out.lightness = dict(zip(labels, lightness(hexes)))
    out.contrast = {k: round(_ratio(h, page), 2) for k, h in zip(labels, hexes)}
    return out


# ---------------------------------------------------------------- optimize

class ColorSet(dict):
    """{name: hex code}, with what optimize() or match() did: `changes`, `moved` (how far each color moved;
    0.14 is clearly another color) and `broken` (rules still not met)."""


class ColorList(list):
    """Hex codes, with what optimize() or match() did: `changes`, `moved` and `broken`, as for ColorSet."""


def _place(k, labels, hexes):
    """The name or place of a color in a set, from that, or from the color itself in any form."""
    from . import library
    if isinstance(k, (str, int)) and k in labels or not library.is_one(k):
        return k
    try:
        return labels[hexes.index(library.color(k))]
    except ValueError:
        return k


def _families(families, labels, hexes):
    """The places of the colors of each family, from {name: [members]}, a list of lists, or one list of members;
    each member is a name, a position or the color itself."""
    from . import library
    if families is None or isinstance(families, dict) and not families:
        return []
    given = list(families.values()) if isinstance(families, dict) else [families] if isinstance(families, str) else list(families)
    single = lambda k: isinstance(k, (str, int)) or library.is_one(k)
    given = [list(f) if not single(f) else f for f in given]
    if any(map(single, given)):
        if not all(map(single, given)):
            raise ValueError("families is {name: [members]}, or a list of lists of members, such as "
                             "[[\"Up\", \"Up, faded\"], [\"Down\", \"Down, faded\"]]")
        given = [given]
    out = [[_place(k, labels, hexes) for k in f] for f in given]
    flat = [k for f in out for k in f]
    if stray := [k for k in flat if k not in labels]:
        raise ValueError(f"families names a color that is not in the set: {stray[0]!r}")
    if twice := [k for k in flat if flat.count(k) > 1]:
        raise ValueError(f"{twice[0]!r} is in families twice; a color can follow only one family")
    return [[labels.index(k) for k in f] for f in out if len(f) > 1]


def optimize_set(colors, background="white", use="any", grey=False, avoid=None, keep=(), colorblind=True,
                 strict=True, hue=HUE, contrast=None, touching=None, families=None, fewest=False, by=limits, rules=None):
    """See optimize(). `rules`, one for each page, is for a figure, where not every two colors meet."""
    from . import library
    names, hexes, alpha = read(colors, alphas=True)
    pages, many = _pages(background)
    labels = names or list(range(len(hexes)))
    one = library.is_one(keep) and not all(isinstance(k, int) for k in keep)      # (1, 0, 2) are places
    keep = [keep] if one or isinstance(keep, (str, int)) else list(keep)
    keep = [_place(k, labels, hexes) for k in keep]
    if bad := [k for k in keep if k not in labels]:
        raise ValueError(f"keep names a color that is not in the set: {bad[0]!r}")
    fixed = np.array([k in keep for k in labels])
    tied = _families(families, labels, hexes)
    each = _per_page(contrast, pages, many)
    rules_at = lambda a, p, c: _rules_for(a, p, use, grey, colorblind, avoid, c, names, len(hexes), touching, by)
    rules = rules or [rules_at(alpha, p, c) for p, c in zip(pages, each)]
    asked = hex_to_lab(hexes), rules, fixed, hue, tied
    search, x = adjust.closest(*asked)
    if fewest:
        search, x = adjust.fewest(*asked, search, x, by.DISTINCT)
    if by is limits:                                                              # wada's own colors follow stricter numbers
        x = adjust.wider(*asked, search, x)
    same = np.array_equal(x, search.start.ravel())                                # nothing to do

    results = []
    for page, mine, rgb, floor in zip(pages, rules, search.colors(x), each):
        judged = lambda hs: report(list(map(str, labels)), hs, mine, page)
        new = [old if f else to_hex(c) for c, f, old in zip(rgb, search.fixed, hexes)]
        if same:
            new = list(hexes)
        else:                                                # undo moves too small to matter
            small = [i for i in range(len(new)) if new[i] != hexes[i] and
                     distance(hex_to_lab([new[i]]), hex_to_lab([hexes[i]]))[0] < SNAP]
            fails = lambda hs: sum(not ok for ok in judged(hs).values())
            for i in small:                                  # one at a time: some small moves are needed
                trial = new[:i] + [hexes[i]] + new[i + 1:]
                if fails(trial) <= fails(new):
                    new = trial
        given = list(map(_with_alpha, new, alpha))
        result = ColorSet(zip(names, given)) if names else ColorList(given)
        checked = judged(new)
        result.broken = [rule for rule, ok in checked.items() if not ok]
        moved = search.far(np.arange(len(new)), np.array([from_hex(h) for h in new]))
        result.moved = {lab: round(float(m), 3) for lab, m in zip(labels, moved)}
        result.changes = [_say(lab, a, b, alpha=s) for lab, a, b, s in zip(labels, hexes, new, alpha) if a != b]
        result.background = page
        strength = lambda h: adjust.lch(hex_to_lab([h]))[0, 1]
        faded = [lab for lab, a, b, f in zip(labels, hexes, new, fixed)
                 if not f and strength(a) >= 2 * HUED and strength(b) < HUED]
        if faded and strict:
            print_too = "; so would grey=False, if the figure will not be printed in black and white" if grey else ""
            warnings.warn(f"{', '.join(map(repr, faded))} keep{'s' if len(faded) == 1 else ''} almost none of "
                          f"{'its' if len(faded) == 1 else 'their'} hue on {page}: these rules leave only a lightness "
                          f"at which no such color can be strong. Fewer colors would keep it colored{print_too}",
                          stacklevel=3)
        kept_pairs = {f"{w[0]} and {w[1]}" for rule, w in checked.worst.items() if rule in result.broken
                      and len(w) == 3 and str(w[0]) in map(str, keep) and str(w[1]) in map(str, keep)}
        if kept_pairs and strict:
            warnings.warn(f"{', '.join(sorted(kept_pairs))} are both in `keep` and too close to tell apart; "
                          "optimize() never changes kept colors, so keep only one of each such pair", stacklevel=3)
        elif result.broken == ["unlike the heatmap in grey"] and strict:
            warnings.warn(f"in a black-and-white print, marks on the heatmap share their grey with some of its cells "
                          f"on {page}: no color avoids that, so give them a pattern or an outline", stacklevel=3)
        elif result.broken and set(result.broken) <= {"unlike the heatmap", "unlike the heatmap in grey"} and strict:
            kept = sorted({str(w[0]) for rule, w in checked.worst.items() if rule in result.broken
                           and len(w) == 2 and str(w[0]) in map(str, keep)})
            held = (f"; {' and '.join(kept)} {'is' if len(kept) == 1 else 'are'} in `keep`, which optimize() "
                    "never changes" if kept else "")
            warnings.warn(f"marks on the heatmap still look like some of its cells on {page}{held}: give them an "
                          "outline, or try fewer colors or hue= a larger turn", stacklevel=3)
        elif result.broken and strict and all(set(map(str, w[:-1])) <= set(map(str, keep))
                                              for rule in result.broken for w in checked.failures[rule]):
            why = [f"{rule} ({', '.join(str(w[0]) for w in checked.failures[rule])})" for rule in result.broken]
            warnings.warn(f"only kept colors still fail on {page}: {'; '.join(why)}. optimize() never changes those, so leave them "
                          "out of `keep`, or give them labels, thicker lines or an outline", stacklevel=3)
        elif result.broken and strict:
            enough = next((s for s in np.arange(.05, 1.01, .05) if (alpha < min(s, 1)).any() and all(report(
                list(map(str, labels)), new, rules_at(np.where(alpha < 1, np.maximum(alpha, min(s, 1)), 1), page, floor), page).values())), None)
            solid = f"These colors would pass with an alpha of {enough:.2g} or more. " if enough else ""
            warnings.warn(f"still breaks {', '.join(result.broken)} on {page} after adjusting; this is the closest. {solid}"
                          f"Fewer colors, colorblind=False, {'no families, ' if tied else ''}or hue= a larger turn may help", stacklevel=3)
        results.append(result)
    return dict(zip(_keys(background, pages), results)) if many else results[0]


def _say(label, old, new, called=None, alpha=1):
    a, b = hex_to_lab([old])[0], hex_to_lab([new])[0]
    ca, cb = np.hypot(*a[1:]), np.hypot(*b[1:])
    parts = []
    if abs(b[0] - a[0]) >= .01:
        parts.append(f"{'lighter' if b[0] > a[0] else 'darker'} by {abs(b[0] - a[0]) * 100:.0f} L*")
    if abs(cb - ca) >= .01:
        parts.append("stronger" if cb > ca else "quieter")
    if min(ca, cb) >= .02:
        turn = (np.degrees(np.arctan2(b[2], b[1]) - np.arctan2(a[2], a[1])) + 180) % 360 - 180
        if abs(turn) >= 3:
            parts.append(f"hue turned {abs(turn):.0f} degrees")
    return f"{label}: {_with_alpha(old, alpha)} -> {called + ' ' if called else ''}{_with_alpha(new, alpha)} ({', '.join(parts) or 'barely'})"


# ---------------------------------------------------------------- colors made from others

SHARES = np.round(np.arange(.1, .91, .05), 2)          # the shares tint() chooses from


def tint(colors, share=None, background="white", *, levels=1, among=None, use="areas", colorblind=True,
         grey=False, strict=True):
    """Solid, paler versions of colors on a light page (darker on a dark one), for bands, faded
    marks and fills that must not be see-through. The hue stays; lightness moves toward the page and
    strength fades by the same share, from 0 (the color) to 1 (the page). Takes one color or several,
    in any form; gives hex codes back in the same shape.

    share       None, the default, chooses it: the share nearest halfway to the page (for several
                levels, evenly spaced: 1/3 and 2/3) at which every tint stands apart from its own
                color, from the other tints and from `among`, and stands out from the page, by the
                aims of suggest(). Halfway keeps a line readable on its own band. One share
                for all colors if one works, else one for each. A number uses that share; a list, such as [.3, .5, .7],
                gives one result per share, in that order
    levels      with share=None, how many tints of each color, palest last, such as 2 for nested
                bands; more than one gives a list, one result per level
    among       other colors in the figure that the tints must stand apart from; the colors
                themselves always count
    use         what the tints are for, as in check(): "areas" (fills, bands), "lines" or "any"
    colorblind, grey
                as in check()
    strict      False: no warning when no shares pass; the closest come back

    On a dark page a faded yellow looks olive, because dark yellows do.
    """
    from . import library
    if share is None:
        return _tint_chosen(colors, library._background(background), levels, among, use, colorblind, grey,
                            strict)
    if isinstance(share, (list, tuple, np.ndarray)):
        return [tint(colors, s, background) for s in share]
    if not 0 <= share <= 1:
        raise ValueError(f"share runs from 0 to 1, not {share!r}")
    one = library.is_one(colors)
    names, hexes = read(colors)
    out = _tints(hexes, np.full(len(hexes), share), library._background(background))
    if one:
        return out[0]
    return dict(zip(names, out)) if names else out


def _tints(hexes, shares, page):
    """Hex codes of each color faded by its own share toward the page."""
    L = hex_to_lab([page])[0, 0]
    lch = adjust.lch(hex_to_lab(hexes))
    lch[:, 0] += shares * (L - lch[:, 0])
    lch[:, 1] *= 1 - shares
    return [to_hex(c) for c in lab_to_rgb(adjust.from_lch(lch))]


def _tint_chosen(colors, page, levels, among, use, colorblind, grey, strict):
    """tint() with the shares chosen; see there."""
    from itertools import combinations
    from . import library
    if not isinstance(levels, (int, np.integer)) or not 1 <= levels <= 4:
        raise ValueError(f"levels is a whole number from 1 to 4, not {levels!r}")
    if use not in USES:
        raise ValueError(f"use must be one of {', '.join(USES)}, not {use!r}")
    one = library.is_one(colors)
    names, hexes = read(colors)
    others = [] if among is None else list(library.hexes(among))
    base, n = hexes + others, len(hexes)
    rules = _Rules(page, use, grey, colorblind, None, by=aims)
    aim = np.arange(1, levels + 1) / (levels + 1)          # .5; or 1/3 and 2/3; ...
    i, j = np.triu_indices(len(base) + n * levels, 1)
    mine = j >= len(base)                                   # pairs with a tint in them
    i, j = i[mine], j[mine]

    # Every margin that can come up, for the given colors and each of them at each share, worked out once
    every = np.array([from_hex(h) for h in base + [h for s in SHARES for h in _tints(hexes, np.full(n, s), page)]])
    pairs, singles = rules.pairs(every), rules.singles(every, report=False)

    def margins(S):                                         # S: (color, level) shares
        at = np.concatenate([np.arange(len(base)), *(len(base) + n * np.searchsorted(SHARES, S[:, k] - 1e-6) + np.arange(n) for k in range(levels))])
        return [(rule, m[at[i], at[j]]) for rule, m in pairs.items()] + [(rule, m[at[len(base):]]) for rule, m in singles.items()]

    def flat(S):                                            # margins, and the tints in each (k * n + color)
        parts = margins(S)
        tint = lambda x: np.where(x >= len(base), x - len(base), -1)
        who = [np.stack([tint(i), tint(j)], 1) if len(m) == len(i) else
               np.stack([np.arange(len(m)), np.full(len(m), -1)], 1) for _, m in parts]
        return np.concatenate([m for _, m in parts]), np.concatenate(who)

    def score(S, m=None):                                   # the worst first, then the rest, then the aim
        m = flat(S)[0] if m is None else m
        return (float(min(m.min(), 1)), float(np.minimum(m, 1).sum()), -float(abs(S - aim).sum()),
                bool(m.min() >= 1))

    def allowed(S, a, k):                                   # levels of one color stay .1 apart, in order
        low = S[a, k - 1] + .1 - 1e-9 if k else 0
        high = S[a, k + 1] - .1 + 1e-9 if k + 1 < levels else 1
        return SHARES[(SHARES >= low) & (SHARES <= high)]

    def sweep(S, s):                                        # each color its own: change one at a time
        for a in range(n):
            for k in range(levels):
                for x in allowed(S, a, k):
                    T = S.copy()
                    T[a, k] = x
                    if (t := score(T))[:3] > s[:3]:
                        S, s = T, t
        return S, s

    def jump(S, s):                                         # the worst pair's tint and the one it then
        m, who = flat(S)                                    # runs into, changed together
        best = S, s
        for q in who[int(np.argmin(m))]:
            if q < 0:
                continue
            for x in allowed(S, q % n, q // n):
                T = S.copy()
                T[q % n, q // n] = x
                m2, who2 = flat(T)
                if (t := score(T, m2))[:3] > best[1][:3]:
                    best = T, t
                for q2 in who2[int(np.argmin(m2))]:
                    if q2 < 0 or q2 == q:
                        continue
                    for y in allowed(T, q2 % n, q2 // n):
                        U = T.copy()
                        U[q2 % n, q2 // n] = y
                        if (u := score(U))[:3] > best[1][:3]:
                            best = U, u
        return best

    def climb(S, s):
        for _ in range(8):
            S, s = sweep(S, s)
            if s[3]:
                break
            T, t = jump(S, s)
            if t[:3] <= s[:3]:
                break
            S, s = T, t
        return S, s

    common = sorted((c for c in combinations(SHARES, levels) if (np.diff(c) >= .1 - 1e-9).all()),
                    key=lambda c: float(abs(np.array(c) - aim).sum()))
    tried = []
    for c in common:                                        # one share, or set of levels, for all
        S = np.tile(np.array(c, float), (n, 1))
        tried.append((score(S), S))
        if tried[-1][0][3]:
            break
    s, S = max(tried, key=lambda t: t[0][:3])
    if not s[3]:                                            # each its own: the best there is
        least = lambda parts, take: np.min([take(m) for m in parts.values()], 0) if parts else np.inf
        pick = _nearest_choice(least(pairs, lambda m: m), least(singles, lambda m: np.broadcast_to(m, len(every))), len(base), n, levels, aim)
        if pick is not None:
            S = pick
            s = score(S)
    if not s[3] and strict:
        label = [*(names or hexes), *others,
                 *[f"{(names or hexes)[a]}, tint" + (f" {k + 1}" if levels > 1 else "")
                   for k in range(levels) for a in range(n)]]
        rule, m = min(margins(S), key=lambda r: r[1].min())
        w = int(np.argmin(m))
        what = (f"{label[i[w]]!r} and {label[j[w]]!r}" if len(m) == len(i)
                else f"{label[len(base) + w]!r}")
        warnings.warn(f"no shares give tints that pass every check: {what} fail {rule!r} "
                      f"(margin {m[w]:.2f}). The closest come back. Ask for fewer levels or colors, "
                      f"set the shares yourself, or move the tints with optimize(..., keep=...)", stacklevel=3)
    out = [_tints(hexes, S[:, k], page) for k in range(levels)]
    shaped = [o[0] if one else dict(zip(names, o)) if names else o for o in out]
    return shaped[0] if levels == 1 else shaped


def _nearest_choice(pair, single, B, n, levels, aim, most=20000):
    """The (color, level) shares nearest `aim` with which every margin passes, or those with the largest worst margin if none do.
    `pair` and `single` are the margins of the B given colors and then of all n colors at each share. None: too many to try."""
    from itertools import combinations
    sets = np.array([c for c in combinations(range(len(SHARES)), levels) if all(np.diff(c) >= 2)])
    off = abs(SHARES[sets] - aim).sum(1)
    order = np.argsort(off, kind="stable")
    sets, off = sets[order], off[order]                                                     # the nearest first
    rows = B + n * sets[None] + np.arange(n)[:, None, None]                                 # (color, set, level)
    own = np.minimum(pair[rows][..., :B].min((2, 3)), np.broadcast_to(single, len(pair))[rows].min(2))
    for i, j in combinations(range(levels), 2):
        own = np.minimum(own, pair[rows[:, :, i], rows[:, :, j]])
    two = {}

    def both(a, b):                                                                         # worst margin of two colors, for all sets of each
        if (a, b) not in two:
            m = np.min([pair[rows[a, :, i][:, None], rows[b, :, j][None]] for i in range(levels) for j in range(levels)], 0)
            two[a, b], two[b, a] = m, m.T
        return two[a, b]

    def search(need, first):
        best, tries = [None, np.inf], [0]

        def go(chosen, may, spent):
            tries[0] += 1
            if tries[0] > most:
                raise OverflowError
            if not may:
                best[:] = dict(chosen), spent
                return first
            least = {a: off[np.argmax(ok)] for a, ok in may.items()}
            rest = sum(least.values())
            a = min(may, key=lambda a: may[a].sum())                                        # the color with the fewest choices left
            for t in np.flatnonzero(may[a]):
                if spent + rest - least[a] + off[t] >= best[1] - 1e-9:
                    break
                left = {b: ok & (both(a, b)[t] >= need) for b, ok in may.items() if b != a}
                if all(ok.any() for ok in left.values()) and go({**chosen, a: t}, left, spent + off[t]):
                    return True
            return False
        may = {a: own[a] >= need for a in range(n)}
        if all(ok.any() for ok in may.values()):
            go({}, may, 0.)
        return best[0]
    try:
        got = search(1, False)
        if got is None:                                                                     # what is the largest worst margin?
            top = min(own.max(1).min(), min((both(a, b).max() for a, b in combinations(range(n), 2)), default=np.inf))
            values = np.unique(np.concatenate([own.ravel()] + [both(a, b).ravel() for a, b in combinations(range(n), 2)]))
            values = values[values <= min(top, 1)]
            low, high = 0, len(values)                                                      # values[low] can be reached
            while high - low > 1:
                mid = (low + high) // 2
                low, high = (mid, high) if search(values[mid], True) else (low, mid)
            got = search(values[low], False)
    except OverflowError:
        return None
    return np.array([SHARES[sets[got[a]]] for a in range(n)])


def text_color(fill, dark="#000000", light="#ffffff"):
    """Black or white, whichever is easier to read on `fill`, a color in any form. Text needs a
    contrast of 4.5; if neither reaches it, a warning says so. Gives a hex code. `dark` and `light` can be your own
    inks; text is judged as text, so check them with use="text", apart from the data colors."""
    _, (h,) = read([fill])
    _, inks = read([dark, light])
    ink = max(inks, key=lambda c: contrast(c, h))
    if contrast(ink, h) < TEXT_CONTRAST:
        plain = [c for c in ("#000000", "#ffffff") if c not in inks and contrast(c, h) >= TEXT_CONTRAST]
        warnings.warn(f"neither {inks[0]} nor {inks[1]} reaches {TEXT_CONTRAST}:1 on {h}; "
                      + (f"{plain[0]} does, so use it for this text" if plain else "make the fill lighter or darker"),
                      stacklevel=2)
    return ink
