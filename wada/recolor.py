"""optimize() for a finished figure: read every color with what it is drawn as, adjust them together, and put
them back."""
import warnings

import numpy as np

from . import adjust, library, sets
from .color import chroma, contrast, distance, from_hex, hex_to_lab
from .legend import key_of
from .limits import TEXT_CONTRAST
from .preview import (_at, _Behind, _blend, _called, _Drawn, _faces_edges, _floor, _names, _own_color, _read, _shades, _solid,
                      _texts, check_figure)
from .relations import NEUTRAL


MOST = 40            # separate colors in a figure; more are a colormap given by hand
FAR = .3             # a see-through mark that would have to change more than this, 30 of 100 in lightness, stays


class FigureColors(sets.ColorSet):
    """{name: hex code} of the colors now in the figure, named by their labels, with what optimize() did: `changes`,
    `moved` and `broken`, and `check`, the figure's report afterwards, as from check(fig). A see-through color is given
    as the solid one that it is drawn with."""


def optimize_figure(figure, background=None, grey=False, avoid=None, keep=(), colorblind=True, strict=True, hue=20,
                    contrast=None, families=None, fewest=False, vivid=False, smooth=False,
                    keep_hues=True, linear=False):
    """See optimize()."""
    page = "#ffffff" if background is None else library._background(background)
    read = _read(figure, page)
    if (many := max((len({f.solid for f in found["marks"].values() if f.places}) for found in read.values()), default=0)) > MOST:
        raise ValueError(f"the figure has {many} separate colors, too many to adjust. Colors that follow a value belong in a "
                         "colormap, c=values, cmap=, or need a colorbar, as with sweep()")
    changes = _repair_maps(figure, colorblind, vivid, smooth, keep_hues, linear)
    read = _read(figure, page, read.behind) if changes else read
    judge, options = dict(grey=grey, colorblind=colorblind, contrast=contrast), dict(hue=hue, fewest=fewest)
    now, moved, marks, inks, wanted, kept = {}, {}, {}, {}, _Keep(keep), set()

    def solve(names, start, pages, forms, fixed, far, avoid=None):
        """Adjust the colors {name: solid color} on their pages, from `start`; {page: {solid color: new one}}."""
        order, given = {h: i for i, h in enumerate(names.values())}, list(names.values())
        called = {h: name for name, h in names.items()}
        rules = [_Drawn(forms[p], p, [called[f.solid] for f in forms[p]], [order[f.solid] for f in forms[p]], avoid=avoid, **judge) for p in pages]
        begin = dict(zip(names, start))
        inks = _other_ink(begin, rules, fixed)
        got = _solve(begin | inks, pages, rules, fixed, far, families=_members(families, names, given), **options)
        for p, new in got.items():
            said = f" on {p}" if len(read) > 1 else ""
            for name, h in new.items():
                shown = name if now.get(name, h) == h else f"{name}{said}"
                gone = float(distance(*hex_to_lab([begin[name], h]))) if name in inks else new.moved[name]
                now[shown], moved[shown] = h, max(round(gone, 3), moved.get(shown, 0))
                if h != names[name]:
                    changes.append(sets._say(name, names[name], h) + said)
        return {p: {names[name]: h for name, h in new.items() if h != names[name]} for p, new in got.items()}

    for pages in _together(read):
        forms, names = {p: [f for f in read[p]["marks"].values() if not f.copy] for p in pages}, {}     # copies follow
        for p in pages:
            for name, f in _called(read[p] | {"inks": {}}, None, p).items():
                if f.solid not in names.values():
                    names[name if name == f.label and name not in names else f.solid] = f.solid
        held = {f.solid for p in pages for f in forms[p] if f.by_value}                # a colorbar explains them
        fixed = wanted.of(names, [f for p in pages for f in read[p]["marks"].values()]) + [k for k, h in names.items() if h in held]
        marks |= solve(names, names.values(), pages, forms, fixed, FAR, avoid)
    for p, found in read.items():                  # a text in the color of a mark follows it, and may get darker
        if forms := list(found["inks"].values()):
            names = {f.solid if f.solid not in now else f"text in {f.solid}": f.solid for f in forms}
            fixed = wanted.of(names, forms)
            kept |= {names[k] for k in fixed}
            grey = chroma(hex_to_lab(list(names.values()))) < NEUTRAL                 # black and grey name nothing
            inks |= solve(names, [h if g else marks.get(p, {}).get(h, h) for h, g in zip(names.values(), grey)], [p], {p: forms}, fixed, np.inf)
    wanted.all_found(now)
    if any(marks.values()) or any(inks.values()):
        _put(figure, page, read, marks, inks)
    changes += _repair_texts(figure, page, contrast, kept, read.behind)
    with warnings.catch_warnings():
        if not strict:
            warnings.simplefilter("ignore")
        report = check_figure(figure, background=background, behind=read.behind, **judge)
    out = FigureColors(now)
    each = report if not hasattr(report, "failures") else {report.page: report}
    out.changes, out.moved, out.check = changes, moved, report
    out.broken = list(dict.fromkeys(rule for r in each.values() for rule, ok in r.items() if not ok))
    if out.broken and strict:
        fails = [(rule, w, r) for r in each.values() for rule, all_of in r.failures.items() for w in all_of]
        said = "; ".join(f"{rule}{_at(w, rule, r)}" for rule, w, r in fails[:3]) + (f"; and {len(fails) - 3} more" if len(fails) > 3 else "")
        pale = [name for _, w, r in fails for name in w[:-1] if name in r._named and r._named[name].alpha < 1]
        warnings.warn(f"the figure still fails {said}. {_advice(out.broken, pale)}", stacklevel=4)
    return out


def _advice(broken, pale):
    if any(b.startswith("marks on") for b in broken):
        return "Outline the marks that get lost on the map, with patheffects.withStroke() or an edge"
    if all(b.startswith("map ") for b in broken):
        return "The map cannot be repaired here: make one with heatmap()"
    if pale:
        return f"{pale[0]!r} is see-through, which optimize() does not change: draw it with a higher alpha"
    return "Fewer groups, a larger hue= or fewer colors in keep would leave more room, or tell some groups apart by markers, line styles or labels"


# ---------------------------------------------------------------- colormaps

def _mappables(figure):
    """Every image and collection that is colored by value, those of the colorbars left out."""
    for ax in _Behind(figure).axes:
        if key_of(ax) is None:
            for m in (*ax.images, *ax.collections):
                if m.get_visible() and m.get_array() is not None and not _own_color(m) and not (m in ax.images and np.ndim(m.get_array()) != 2):
                    yield m


def _with_extremes(cmap, given):
    if hasattr(cmap, "with_extremes"):                         # set_extremes() goes away in matplotlib 3.11
        return cmap.with_extremes(**given)
    cmap.set_extremes(**given)
    return cmap


def _repair_maps(figure, colorblind, vivid, smooth, keep_hues, linear=False):
    """Exchange the colormaps that fail for repaired ones; what was done, in words."""
    from .colormaps import _array, check, optimize, type_of
    done, said = [], []                                        # done: [(map, the one to use instead, or None)]
    for m in _mappables(figure):
        old = m.get_cmap()
        if sets.is_set(old):                                   # classes and groups are not one path of color
            continue
        if not any(old == k for k, _ in done):
            new = None
            straight = linear and type_of(_array(old)) == "sequential"          # two-sided and cyclic maps have no one line
            if vivid or smooth or straight or not all(check(old, colorblind=colorblind).values()):
                try:
                    new = optimize(old, colorblind=colorblind, strict=False, vivid=vivid, smooth=smooth,
                                   keep_hues=keep_hues, linear=straight)
                except ValueError:                             # stripes, or a kind that cannot be repaired
                    pass
            if new is not None and new.changes:
                said.append(f"map {old.name}: {', '.join(new.changes)}")
                new = new.resampled(old.N) if new.N != old.N else new
                # the colors for missing values and those beyond the ends, when the map was given any
                given = {k: getattr(old, f"_rgba_{k}", None) for k in ("bad", "under", "over")}
                new = _with_extremes(new, {k: c for k, c in given.items() if c is not None})
            else:
                new = None
            done.append((old, new))
        if (new := next(n for k, n in done if k == old)) is not None:
            m.set_cmap(new)
    return said


# ---------------------------------------------------------------- separate colors

def _together(read):
    """The pages with marks, in groups that share a color: it keeps one hue on all of them."""
    groups = []                                                # [(pages, their colors)]
    for p, found in read.items():
        if mine := {f.solid for f in found["marks"].values()}:
            joined = [g for g in groups if g[1] & mine]
            groups = [g for g in groups if g not in joined] + [([*(q for g in joined for q in g[0]), p], mine.union(*(g[1] for g in joined)))]
    return [pages for pages, _ in groups]


class _Keep:
    """The colors to leave as they are, by their labels or as the color itself, solid or as it shows on the page."""

    def __init__(self, keep):
        self.wanted = [keep] if isinstance(keep, str) or library.is_one(keep) else list(keep)
        self.found = set()

    def of(self, names, forms):
        """The names of those among the colors {name: solid color}, found by what any of their `forms` is called or
        looks like."""
        called, known = {h: name for name, h in names.items()}, {name: name for name in names}
        for said in ("label", "solid", "shown"):
            for f in forms:
                known.setdefault(getattr(f, said), called[f.solid])
        found = {i: place for i, k in enumerate(self.wanted) if (place := sets._place(k, list(known), list(known))) in known}
        self.found |= set(found)
        return [known[place] for place in found.values()]

    def all_found(self, there):
        if lost := [k for i, k in enumerate(self.wanted) if i not in self.found]:
            raise ValueError(f"keep names a color that is not in the figure: {lost[0]!r}. It has {', '.join(there)}")


def _members(families, names, hexes):
    """`families` with only the members that these names hold: a figure can have them on several pages."""
    if families is None:
        return None
    given = list(families.values()) if isinstance(families, dict) else list(families)
    given = [given] if all(isinstance(f, str) for f in given) else given
    return [[k for k in f if sets._place(k, list(names), hexes) in names] for f in given]


def _other_ink(names, rules, keep):
    """{name: black} for white marks that get lost on their map, and white for black ones, where every rule then holds. The
    nearest color that passes would be a pale grey on a pale map."""
    rgb, lab, out = np.array([from_hex(h) for h in names.values()]), hex_to_lab(list(names.values())), {}
    for i, (name, L, C) in enumerate(zip(names, lab[:, 0], chroma(lab))):
        other = "#000000" if L > .9 else "#ffffff" if L < .35 else None
        if other and C < NEUTRAL and name not in keep and any(
                m[i] < 1 for r in rules for rule, m in r.singles(rgb).items() if rule.startswith("marks on")):
            new = rgb.copy()
            new[i] = from_hex(other)
            if all(np.min(m[i]) >= 1 for r in rules for m in (*r.singles(new).values(), *r.pairs(new).values())):
                rgb, out[name] = new, other
    return out


def _solve(names, pages, rules, keep, far, families, hue, fewest):
    """{page: ColorSet} from optimize_set(). What no color can meet is given up, so that nothing changes for it in vain:
    see _Drawn.give_up(). For see-through colors a quick look says what that is, as a thorough search takes seconds to
    fail."""
    hexes, free = list(names.values()), np.array([name not in keep for name in names])
    start = np.array([from_hex(h) for h in hexes])
    asked = hex_to_lab(hexes), rules, ~free, hue, sets._families(families, list(names), hexes)
    given_up = lambda now: any([r.give_up(start, rgb, free, moved > far) for r, (rgb, moved) in zip(rules, now)])
    while any((r.alpha < 1).any() for r in rules):
        search, x = adjust.closest(*asked, thorough=False)
        if not given_up([(rgb.round(), search.moved(x)) for rgb in search.colors(x)]):
            break
    while True:
        got = sets.optimize_set(names, pages, strict=False, rules=rules, keep=keep, families=families, hue=hue, fewest=fewest)
        if not given_up([(np.array([from_hex(h) for h in new.values()]), np.array(list(new.moved.values()))) for new in got.values()]):
            return got


# ---------------------------------------------------------------- putting colors back

def _new(color, table):
    """The color to draw instead of a matplotlib color, as see-through as that is, or None if it stays."""
    from matplotlib.colors import to_rgba
    rgba = to_rgba(color)
    new = table.get(_solid(rgba)) if rgba[3] > 0 else None
    return None if new is None else (*to_rgba(new)[:3], rgba[3])


def _all_new(colors, table):
    """The same for an array of colors, or None if all stay."""
    colors = np.reshape(np.asarray(colors, float), (-1, 4))
    each, at = np.unique(colors, axis=0, return_inverse=True)
    new = [_new(c, table) for c in each]
    return np.array([c if n is None else n for c, n in zip(each, new)])[np.ravel(at)] if any(new) else None


def _put(figure, page, read, marks, inks):
    """Exchange colors in every artist of the figure, legends included: {page: {solid color now: new one}} for the marks
    and for the texts."""
    from matplotlib.artist import Artist
    from matplotlib.legend import Legend
    from matplotlib.table import Cell
    from matplotlib.text import Text
    behind = read.behind
    legends = [a for owner in (*behind.axes, *behind.figures) for a in owner.get_children() if isinstance(a, Legend)]
    alone = {}                 # {artist: {color now: new one}} for marks in the page's color, which gaps have too
    for p, table in marks.items():
        if new := table.pop(p, None):
            for f in (f for f in read[p]["marks"].values() if f.solid == p):
                handles = [h for legend in legends for h, t in zip(legend.legend_handles, legend.get_texts()) if t.get_text() == f.label]
                alone |= dict.fromkeys([*f.artists, *handles], {p: new})
    tables = lambda each, here: each.get(here, {h: n for t in each.values() for h, n in t.items()})
    seen, elsewhere = set(), {t for t, _, ground, _, here in _texts(behind) if ground != here}     # see _repair_texts()

    def visit(a, table, ink):
        if a in seen or not isinstance(a, Artist):
            return
        seen.add(a)
        for child in (*a.get_children(), getattr(a, "arrow_patch", None), a.get_text() if isinstance(a, Cell) else None):
            # an annotation's arrow and the text of a table's cell are no children
            visit(child, table, ink)
        _exchange(a, ink if isinstance(a, Text) and a not in elsewhere else table | alone.get(a, {}))

    for owner in (*behind.axes, *behind.figures):
        here = behind.figures.get(owner) or behind.page(owner)
        table, ink = tables(marks, here), tables(inks, here)
        if owner in behind.figures:
            for a in owner.get_children():
                if a is not owner.patch and a not in behind.figures:
                    visit(a, table, ink)
        elif key_of(owner) is None:
            seen.update(_ticks(owner, ink, elsewhere))
            visit(owner, table, ink)
        seen.add(owner)
    behind.recolored()


def _ticks(ax, table, elsewhere):
    """Give the tick labels of a plot their new colors, and say which these are. New ones take their color from the
    axis, so it is set there when all have one color. They are read by the first one; when that is not read on the
    plot's own page, none is."""
    from matplotlib.colors import to_rgba
    done = set()
    for axis in (ax.xaxis, ax.yaxis):
        ticks = [t for tick in (*axis.get_major_ticks(), *axis.get_minor_ticks()) for t in (tick.label1, tick.label2)]
        if not (labels := _names(axis)) or labels[0] in elsewhere:
            done.update(ticks)
        elif (new := _new(labels[0].get_color(), table)) and len({to_rgba(t.get_color()) for t in ticks}) == 1:
            axis.set_tick_params(which="both", labelcolor=new)
            done.update(ticks)
    return done


def _exchange(a, table):
    """New colors for one artist, all read before any is set, as an old color can be the new one of another. Its
    transparency stays as it is."""
    from matplotlib.collections import Collection
    from matplotlib.colors import ListedColormap, to_rgba
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    from matplotlib.text import Text
    if isinstance(a, (Line2D, Patch, Text)):
        parts = {Line2D: ("color", "markerfacecolor", "markeredgecolor", "markerfacecoloralt"), Patch: ("facecolor", "edgecolor")}
        parts = next((names for kind, names in parts.items() if isinstance(a, kind)), ("color",))
        new = {part: c for part in parts if (c := _new(getattr(a, f"get_{part}")(), table))}
        for part, c in new.items():                    # a marker without a color of its own follows the line by itself
            if part == "color" or to_rgba(getattr(a, f"get_{part}")()) != c:
                getattr(a, f"set_{part}")(c)
    elif isinstance(a, Collection) and _own_color(a):              # contours keep their own colors as a colormap
        if (new := _all_new(a.get_cmap()(np.arange(a.get_cmap().N)), table)) is not None:
            a.set_cmap(ListedColormap(new))
    elif isinstance(a, Collection) and a.get_array() is None and not _shades(a):
        faces, edges = _faces_edges(a)
        follows = isinstance(a._edgecolors, str) or np.array_equal(faces, edges)
        face, edge = _all_new(faces, table), _all_new(edges, table)
        if face is not None:
            a.set_facecolor(face)
        if edge is not None:
            a.set_edgecolor("face" if follows and len(faces) else edge)


# ---------------------------------------------------------------- texts on fills and beside plots

def _repair_texts(figure, page, asked, kept, behind):
    """Give each text that is hard to read on a fill, or on what else is behind it, an ink of the figure that reads
    there, or black or white; what was done, in words. Those in `kept` stay."""
    from matplotlib.colors import to_rgba
    need = _floor(asked, None, "text") or TEXT_CONTRAST
    grounds, inks, said = {}, {}, {}
    for t, rgba, ground, _, here in _texts(behind):
        grounds.setdefault(t, (_solid(rgba), rgba[3], here, []))[3].append(ground)
        if chroma(hex_to_lab([_solid(rgba)]))[0] < NEUTRAL:
            inks[_solid(rgba)] = inks.get(_solid(rgba), 0) + 1
    choices = [*sorted(inks, key=inks.get, reverse=True), "#ffffff", "#000000"]
    axes = {t[0]: axis for ax in behind.axes for axis in (ax.xaxis, ax.yaxis) if (t := _names(axis))}
    for t, (ink, alpha, here, under) in grounds.items():
        reads = lambda c: min(contrast(_blend((*from_hex(c) / 255, alpha), g), g) for g in under)
        if set(under) == {here} or ink in kept or reads(ink) >= need:
            continue
        new = next((c for c in choices if reads(c) >= need), max(choices, key=reads))
        if reads(new) <= reads(ink):
            continue
        drawn = _new(t.get_color(), {ink: new})
        if t in axes:
            axes[t].set_tick_params(which="both", labelcolor=drawn)
        t.set_color(drawn)
        said.setdefault((ink, new), []).append(" ".join(t.get_text().split())[:24])
    return [f"text {', '.join(map(repr, t[:3]))}{f' and {len(t) - 3} more' if len(t) > 3 else ''}: {a} -> {b}, to read on what is behind it"
            for (a, b), t in said.items()]
