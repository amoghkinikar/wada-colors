"""Names that keep their colors, across figures and over the life of a paper.

Colors chosen one at a time run into dead ends, so all families are planned together, with room
for later ones. A color that has been given to a name is never changed by this file.
"""
import json
import os
import warnings
from difflib import get_close_matches
from pathlib import Path

import numpy as np

from . import __version__, aims, chosen, library, limits, popular
from .aims import EASED, TEXT_CONTRAST
from .color import contrast, distance, from_hex, hex_to_lab, lab_to_rgb, look, to_hex
from .compose import (QUIET, USES, _between, _floors, compared, hexes_of, loudness, most_first,
                      named_after_colors, quiet_greys, read, rgb_of, size_of, sources, suggest)
from .roles import clearance, line_contrast
from .touching import is_eased
from .touching import read as read_touching
from .feel import words as feel_words

MOST = {"lines": (5, 7), "areas": (7, 7)}   # separate families for which Wada's colors pass every check, at most, on a
                                            # light page and on a dark one (measured: room=0, one color each)
MORE = {"lines": (13, 11), "areas": (19, 20)}      # the same with between="any", as hues may then be related
TRIES = 5            # plans to try when the first has no version for another page
MANY, ROUNDS = 8, 8   # with more colors than this, their versions for another page are chosen, not adjusted; in so many tries
CLEAR = 3            # contrast with the page of a color added to a chosen set, so that a quiet grey still fits
ORDERS = ("dark to light", "light to dark")


# ---------------------------------------------------------------- choosing colors

def _options(saved, names=(), ask=None):
    """suggest()'s options. `names` are the families in the order of its subsets; room kept for
    later families comes after them. A family with its own `use`, `contrast` or `avoid` gets them there,
    and those in `ask` the relationships and hues that this call asks for."""
    ask = ask or {}
    own = saved.get("avoid by family") or {}
    out = {"background": saved["background"], "colorblind": saved["colorblind"], "feel": ask.get("feel"),
           "avoid": {i: own.get(n, saved["avoid"]) for i, n in enumerate(names)} | {"rest": saved["avoid"]} if own else
           saved["avoid"], "grey": saved.get("grey", False), "contrast": saved.get("contrast")}
    if ask.get("any hues"):                             # to see whether this helps
        out["between"] = "any"
    elif between := ask.get("between"):
        out["between"] = {(names.index(a), names.index(b)): x for (a, b), x in between.items()
                          if a in names and b in names} | {"rest": "unrelated"}
    uses, floors = saved.get("use") or {}, saved.get("floor") or {}
    if touching := saved.get("touching"):
        out["_eased"] = {frozenset((i, j)) for j, b in enumerate(names) for i, a in enumerate(names[:j])
                         if is_eased(touching, a, b)}
    if saved["background"] is None or not any(uses.get(n) or floors.get(n) for n in names):
        return out
    lines = line_contrast(library._background(saved["background"]))
    usual = saved.get("contrast") or lines               # what a family without a use of its own needs
    out["use"] = {i: uses.get(n) or "any" for i, n in enumerate(names)} | {"rest": "any"}
    out["contrast"] = {i: floors.get(n) or saved.get("contrast") or (
                       None if uses.get(n) or n in saved.get("quiet", []) else lines)
                       for i, n in enumerate(names)} | {"rest": usual}
    return out


def _need(saved, name, by=aims):
    """The least contrast with the page that a family's colors must have, or None. A quiet grey without a
    use needs none."""
    floor = (saved.get("floor") or {}).get(name) or saved.get("contrast")
    use = (saved.get("use") or {}).get(name)
    lines = line_contrast(library._background(saved["background"] or "white"), by)
    usual = None if name in saved.get("quiet", []) else lines
    return floor or {"areas": None, "any": None, "guides": None, "text": TEXT_CONTRAST, "lines": lines, "points": lines}.get(use, usual)


def _each_family(value, families, what):
    """{family: value} for the families of this call, from one value or {family: value, "rest": value}."""
    names = [str(n) for n in families or ()]
    if value is None:
        return {}
    if not isinstance(value, dict):
        return dict.fromkeys(names, value)
    if stray := [k for k in value if k != "rest" and str(k) not in names]:
        raise ValueError(f"{what} names a family that is not in families: {stray[0]!r}")
    value = {str(k): v for k, v in value.items()}
    return {n: value.get(n, value.get("rest")) for n in names if value.get(n, value.get("rest")) is not None}


def _search(fixed, wanted, saved, seed, tries, strict=True, names=(), ask=None, his=False, exists=False):
    """Colors for the wanted families that go with the fixed ones, or None. With `his`, separate colors stay
    Wada's own: room for later names is no reason to leave them."""
    if not strict:                                      # give up one check after another
        free = {"colorblind": False, "avoid": None, "avoid by family": None}
        for less in ({}, {"colorblind": False}, free, free | {"background": None, "contrast": None}):
            if found := _search(fixed, wanted, saved | less, seed, min(tries, 6000), names=names, ask=ask):
                return found
        return None
    forms = [[("shades" if k is None and n > 1 else k, n, c) for k, n, c in wanted],
             [("homologous" if k is None and n > 1 else k, n, c) for k, n, c in wanted]]
    for form in forms[:1 if all(n == 1 or k for k, n, _ in wanted) else 2]:
        what = [*fixed, *[(k or "homologous", n, c) if c else (k or "homologous", n) for k, n, c in form]]
        hues = (ask or {}).get("colors") or {}
        for colors in ("wada", "near"):                 # for families without a hue or colors of their own
            colors = {len(fixed) + k: "wada" for k, (_, n, _) in enumerate(form) if his and n == 1} | {
                names.index(n): c for n, c in hues.items() if n in names} | {"rest": colors}
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                found = suggest(what, colors=colors, count=1, seed=seed, _rounds=None if tries >= 30000 else max(1, tries // 3000),
                                _liked=False,                   # the order of suggest() is for sets to look at
                                _loosen=False,                  # its warnings are not read, so not worked out
                                _exists=exists,
                                **_options(saved, names, ask))
            if found:
                return True if exists else [list(s) for s in found[0].subsets[len(fixed):]]
    return None


def _plan(fixed, wanted, room, saved, seed, strict, names=(), ask=None):
    """(colors for the wanted families, reserved families). Keeps as much room as it can."""
    sizes = [n for k, n, _ in wanted if k != QUIET] + [f[1] if isinstance(f, tuple) else len(f) for f in fixed]
    reserves = [[(None, n, ())] * k for k in range(room, 0, -1) for n in range(max(sizes, default=1), 0, -1)]
    for reserve in reserves:
        found = _search(fixed, [*wanted, *reserve], saved, seed, 3000, names=names, ask=ask, his=True)
        if found:
            return found[:len(wanted)], found[len(wanted):]
    return (_search(fixed, wanted, saved, seed, 30000, strict, names, ask) if wanted else []), []


def _chosen(new, room, saved, seed, ask):
    """As _plan(), from the sets for lines or points that were chosen by eye, see chosen.py; None if the request asks for more than
    single colors on a light page, or if none of those sets fits it."""
    uses, page = saved.get("use") or {}, library._background(saved["background"] or "white")
    kinds, ask = {uses.get(n) for n in new}, ask or {}
    if not kinds or not kinds <= {"lines", "points"} or not library._light(page) or any(
            kind is not None or start or size_of(members) != 1 for kind, members, start in new.values()):
        return None
    if ask.get("between") or ask.get("feel") or saved["avoid"] or saved.get("avoid by family") or saved.get("grey") or saved.get("touching"):
        return None
    hues = {k: library.hue_from(c) for k, n in enumerate(new) if (c := (ask.get("colors") or {}).get(n)) not in (None, "wada")}
    if any(h is None or h[0] != "wada" for h in hues.values()):         # a list, or colors beyond Wada's
        return None
    floors, quiet = [(saved.get("floor") or {}).get(n) or saved.get("contrast") for n in new], saved.get("quiet", [])
    use = "points" if kinds == {"points"} else "lines"
    beside = [h for f, m in saved["colors"].items() if compared(use, uses.get(f)) for h in m.values()]
    greys = [h for f in quiet for h in saved["colors"].get(f, {}).values()]
    least = loudness(greys, page).max() if greys else None
    beside_quiet = lambda h: not quiet or chosen.NAME[h] != "grey"      # "the grey line" is then the quiet one
    found = chosen.choose(len(new), use, page, room=room, beside=beside, hues={k: h[1] for k, h in hues.items()}, skip=seed,
                          above=lambda h: beside_quiet(h) and (least is None or loudness([h], page)[0] > least),
                          contrast_=max((f for f in floors if f), default=None), added=CLEAR if quiet else 0, colorblind=saved["colorblind"])
    return found and ([[h] for h in found[0]], [[h] for h in found[1]])


def _known(new, room, saved, seed, ask, before=()):
    """As _plan(), from a palette that many readers know, see popular.py: the one that `style` names, or else for fills the usual one.
    Without a style, None if the request asks for more than single fills on a light page, or if that palette does not fit it.
    `before` are the families that had their colors before this call."""
    style, uses, ask = saved.get("style"), saved.get("use") or {}, ask or {}
    page, kinds = library._background(saved["background"] or "white"), {uses.get(n) or "areas" for n in new}
    if style == "wada" or not style and (seed or kinds != {"areas"} or not library._light(page) or ask.get("colors") or
                                         saved["avoid"] or saved.get("avoid by family") or saved.get("touching")):
        return None
    name = style or popular.USUAL
    beside = [h for f, m in saved["colors"].items() if any(compared(use, uses.get(f)) for use in kinds) for h in m.values()]
    if not style and any(compared("areas", uses.get(f)) for f in before) and not set(beside) & set(popular.POPULAR[name]):      # a file with Wada's colors goes on with them
        return None
    single = all(kind is None and not start and size_of(members) == 1 for kind, members, start in new.values())
    beyond = [what for what, on in {"several colors for one name": not single, "between=": ask.get("between"), "feel=": ask.get("feel"),
                                    "grey=True": saved.get("grey"), "avoid= for single names": saved.get("avoid by family")}.items() if on]
    hues = {k: library.hue_from(c) for k, n in enumerate(new) if (c := (ask.get("colors") or {}).get(n)) not in (None, "wada")}
    if any(h is None or h[0] != "wada" for h in hues.values()):
        beyond.append("colors= other than hue words, such as \"blue\"")
    if beyond:
        if style:
            raise ValueError(f"style={name!r} gives one color of that palette to each name, so it does not go with {beyond[0]}. "
                             "Leave out style= to have Wada's colors calculated for this")
        return None
    quiet = saved.get("quiet", [])
    greys = [h for f in quiet for h in saved["colors"].get(f, {}).values()]
    least = loudness(greys, page).max() if greys else None
    floors = [f for n in new if (f := (saved.get("floor") or {}).get(n) or saved.get("contrast"))]
    fits = popular.fitting(name, kinds, page, beside=beside, avoid=saved["avoid"], contrast_=max(floors, default=None),
                           colorblind=saved["colorblind"], greys=not quiet,
                           above=lambda h: least is None or loudness([h], page)[0] > least)
    found = popular.give(fits, len(new), {k: h[1] for k, h in hues.items()},
                         [h for h in beside if h not in popular.POPULAR[name]])
    if found:
        return [[h] for h in found[0]], [[h] for h in found[1][:room]]
    if style:
        raise ValueError(f"{len(fits) or 'none'} of the {len(popular.POPULAR[name])} colors of {name!r} can be used here"
                         f"{', but not in the hues asked for' if len(fits) >= len(new) else f', for {len(new)} names'}. Nothing was "
                         "changed. Another style has other colors, and without style= Wada's colors are calculated")
    return None


def _fixed(saved, without=None):
    """The families that have their colors, as subsets for suggest(). Quiet ones stay quiet: what is added
    must stand out more."""
    return [(QUIET, len(m), tuple(m.values())) if f in saved.get("quiet", []) else list(m.values())
            for f, m in saved["colors"].items() if f != without]


# ---------------------------------------------------------------- the palette

def _as_named(colors, call):
    """The colors of a plan in the order in which a call named them, {family: its members}, and then the others."""
    first = lambda d, names: {n: d[n] for n in dict.fromkeys([*names, *d]) if n in d}
    return {f: first(m, call.get(f, ())) for f, m in first(colors, call).items()}


class Palette:
    """Colors by name. See `palette`.

        p["Ours"]                   one color
        p["STS"]                    all colors of a family
        p["STS", 0], p["center"]    one member, by number or by its own name
        p.paint(ax)                 color what is drawn, by its labels
        p.colors                    {name: hex code} for all, in the order of the call
        p.rename({"CD8": "CD8 T"})  the same colors under other names
        p.on("#191919")             the same names on another page of the plan, also a Palette
    """

    def __init__(self, saved, file=None, call=None):
        self._saved, self.file, self._call = saved, file, call or {}        # {family: its members} as the call named them

    @property
    def families(self):
        """{family: {member: hex code}}, in the order in which the call named them. What else is in the file comes after."""
        return _as_named(self._saved["colors"], self._call)

    @property
    def colors(self):
        """{name: hex code} of every color, as p[name] finds it: "Ours", or "STS center" in a family of several. In the
        order in which the call named them, so ours, theirs = palette({"Ours": 1, "Theirs": 1}).colors.values() is safe."""
        return {f if len(m) == 1 else f"{f} {k}": h for f, m in self.families.items() for k, h in m.items()}

    @property
    def touching(self):
        """{family: the families it touches}, for those named in palette(..., touching=...)"""
        return {f: list(others) for f, others in self._saved.get("touching", {}).items()}

    @property
    def pages(self):
        """The pages of the plan, the main one first."""
        return (self._saved["background"], *(v["page"] for v in self._saved.get("pages", {}).values()))

    def on(self, page):
        """The same names with their colors for another page of the plan, one of `pages`."""
        page = library._background(page)
        if page == library._background(self._saved["background"]):
            return self
        others = self._saved.get("pages", {})
        if page not in others:
            raise ValueError(f"this plan has no colors for the page {page}; it has {', '.join(map(str, self.pages))}. "
                             "palette({...}, file, background=[...]) with both pages adds it")
        return Palette({k: v for k, v in self._saved.items() if k != "pages"} |
                       {"background": others[page]["page"], "colors": others[page]["colors"], "reserved": []}, None, self._call)

    @property
    def reserved(self):
        """Families kept free for later. They can still change."""
        return tuple(map(tuple, self._saved["reserved"]))

    def __getitem__(self, key):
        colors = self.families
        if isinstance(key, tuple) and len(key) == 2 and key[0] in colors:
            family, member = colors[key[0]], key[1]
            if isinstance(member, (int, np.integer)) and -len(family) <= member < len(family):
                return list(family.values())[member]
            if member in family:
                return family[member]
            raise KeyError(f"{key[0]!r} has no member {member!r}; it has {', '.join(family)}")
        if key in colors:
            found = tuple(colors[key].values())
            return found[0] if len(found) == 1 else found
        return self._one(key)

    def _one(self, label):
        """The single color that a label stands for."""
        colors, text = self._saved["colors"], " ".join(str(label).split())
        names = {}
        for family, members in colors.items():
            if len(members) == 1:
                names.setdefault(family, []).append(*members.values())
            for m, h in members.items():
                for name in ({f"{family} {m}", f"{family}, {m}"} | ({m} - {str(i) for i in range(1, 100)})):
                    names.setdefault(name, []).append(h)
        if text in names and len(set(names[text])) == 1:
            return names[text][0]
        if text in names:
            raise KeyError(f"several families have a member {text!r}; write the family too, as in "
                           f"{next(f for f in colors if text in colors[f]) + ' ' + text!r}")
        if text in colors:
            raise KeyError(f"{text!r} has {len(colors[text])} colors; say which, as in "
                           f"{text + ' ' + next(iter(colors[text]))!r}")
        near = get_close_matches(text, [*names, *colors], 3)
        raise KeyError(f"no color is saved for {text!r}" + (f". Did you mean {' or '.join(map(repr, near))}?" if near else ""))

    def paint(self, *axes, ring=True):
        """Color everything that has a label, in one or more axes, with the color saved for it.

            ax1.plot(x0, y0, "o", label="center")       # a spot on the image
            ax2.plot(bias, curve, label="center")       # the curve measured there
            p.paint(ax1, ax2)

        The label alone decides the color, so the two cannot disagree. A label that is not in
        the palette is an error, and then nothing is changed. Things without a label are left
        alone. With `ring`, markers on an image get a thin white and black edge.
        """
        import matplotlib.pyplot as plt
        axes = list(np.ravel(np.array(axes, dtype=object))) if axes else [plt.gca()]
        todo, unknown = [], []
        for ax in axes:
            for thing in _labeled(ax):
                try:
                    todo.append((thing, self._one(thing.get_label()), ring and _has_image(ax)))
                except KeyError as e:
                    unknown.append(e.args[0])
        if unknown:
            raise ValueError("nothing was painted: " + "; ".join(dict.fromkeys(unknown)))
        if not todo:
            raise ValueError("nothing has a label; add label=... to what you plot")
        for thing, color, ringed in todo:
            _recolor(thing, color)
            if ringed:
                _ring(thing)
        for ax in axes:
            legend = ax.get_legend()
            for handle, text in zip(legend.legend_handles, legend.get_texts()) if legend else ():
                try:
                    _recolor(handle, self._one(text.get_text()))
                except KeyError:
                    pass                                # an entry that was never painted

    def rename(self, names):
        """Give families or members another name, {old: new}, with the same colors, when the data calls them
        something else. A palette that has a file is saved there.

            p.rename({"CD8": "CD8 T cells"})
        """
        saved, call = json.loads(json.dumps(self._saved)), self.families
        every = [saved["colors"], *(v["colors"] for v in saved.get("pages", {}).values()), call]
        for old, new in names.items():
            old, new = str(old), " ".join(str(new).split())
            homes = [f for f, m in saved["colors"].items() if old in m and len(m) > 1]
            if old not in saved["colors"] and len(homes) != 1:
                self[old]                                # says what there is instead
                raise KeyError(f"{old!r} is not the name of one family or member")
            family = None if old in saved["colors"] else homes[0]
            if new in saved["colors"] if family is None else new in saved["colors"][family]:
                raise ValueError(f"{new!r} is in the palette already, with a color of its own")
            swap = lambda d: {new if k == old else k: v for k, v in d.items()}
            for colors in every:
                changed = swap(colors) if family is None else colors | {family: swap(colors[family])}
                colors.clear()
                colors.update(changed)
            if family is None:
                for key in ("use", "floor", "avoid by family", "touching"):
                    if key in saved:
                        saved[key] = swap(saved[key])
                if "quiet" in saved:
                    saved["quiet"] = [new if n == old else n for n in saved["quiet"]]
                if "touching" in saved:
                    saved["touching"] = {k: [new if n == old else n for n in v] for k, v in saved["touching"].items()}
        self._saved, self._call = saved, call
        if self.file:
            self.save()

    def save(self, file=None):
        """Write to a file, which coauthors can also read: names and hex codes in JSON."""
        file = Path(file or self.file or "")
        if not file.name:
            raise ValueError("give a file name, such as 'paper.json'")
        part = file.with_name(file.name + ".part")
        part.write_text(json.dumps(self._saved, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(part, file)
        self.file = file

    def __repr__(self):
        rows = [(f if len(m) == 1 and k == "1" else f"{f}, {k}", h, *from_hex(h).astype(int))
                for f, m in self.families.items() for k, h in m.items()]
        wide = max((len(r[0]) for r in rows), default=4)
        others = [[h for m in self.on(page).families.values() for h in m.values()] for page in self.pages[1:]]
        lines = [f"{n:{wide}}  {h}  RGB {r:3} {g:3} {b:3}" + "".join(f"  on {page}: {hexes[i]}" for page, hexes in
                                                                    zip(self.pages[1:], others))
                 for i, (n, h, r, g, b) in enumerate(rows)]
        kept = ", ".join(f"one family of {len(r)}" if len(r) > 1 else "one color" for r in self.reserved)
        return "\n".join(lines + [f"Room left for: {kept or 'nothing planned'}"])


def palette(families=None, file=None, *, start=None, replace=(), room=None, between="unrelated", colors="wada", use=None,
            touching=None, avoid=None, background=None, colorblind=None, grey=None, contrast=None, feel=None, order=None,
            style=None, strict=True, seed=0):
    """Colors for names, planned together and kept in a file.

        p = wada.palette({"STS": ["center", "edge"], "ESR": 3, "Reference": "Black"},
                         "paper.json", avoid="afmhot")
        p = wada.palette("paper.json")          # everywhere else: only read the file

    families    {name: what it needs}, where that is
                    1                    one color, unlike all others
                    3                    three shades that belong together
                    ["center", "edge"]   the same, with a name for each member
                    "Black"              this color
                    ["#1c4286", "#9a72aa"]   these colors, such as a subset from suggest()
                    {"low": "#9a72aa", "high": "#1c4286"}   the same, with a name for each member
                    ("shades", 3)        members of a class; see suggest(). 3 alone gives shades if they
                                         fit, or else another family of three
                    ("shades", 3, "Scarlet")    the same, starting from a color
                    "quiet"              a grey that recedes, for context such as "Others" or
                                         grid lines: as close to the page as the checks allow,
                                         and standing out from the page less than every other
                                         color in use (by lightness and strength together), so
                                         never more than what it is the context of. The other
                                         new colors are chosen so that it fits. On white it is pale, too pale
                                         for thin lines unless use="lines" or `contrast` asks for more;
                                         ("quiet", 2) for two. It looks like no other color; if
                                         it draws only gridlines or borders, use={"Grid": "guides"}
                                         lets it, which leaves more room
                These are the requests of suggest(), so suggest({...}) shows several sets for the same
                families, and palette(sets[0].subsets, ...) keeps one of them.
                A list of names gives each one color. Colors go to names in the order of the
                names, as the plan found them: the same list in another order gets the same
                colors, given out differently. Use `order` or `start` to choose.
    file        where to keep them. Names that are already there keep their colors, so the
                same line can run again. New names, or more members, are added at the end of the file. What a
                call returns is always in the order of that call
    start       {name: color or colors} to start a family from
    replace     names to plan again, such as ["Pair"] after changing what "Pair" asks for: every other
                color in the file stays as it is. Without it, colors in a file never change
    room        how many more families to leave room for: 1 by default, or 0 with `touching`
    between     how families relate, as in suggest(): one relationship for all of this call, or
                {("Gain", "Loss"): "complementary", "rest": "different hue"}. A name can also be one
                that is in the file
    colors      where the colors come from, as in suggest(), for all families or by name, such as
                {"Flooded": "blue"}, {"Flooded": "any blue"} or {"Others": "muted", "Focus": "bright red"}.
                By default Wada's colors, or ones near them when none fit
    use         what the colors are for, for all families or as {name: use, "rest": use}: "lines" or "points"
                (thin lines, or the small markers of a scatter plot. On a light page these start from sets that were
                chosen by eye, with another everyday name for each color, see wada/chosen.py; when none of them fits,
                colors with 2:1, or 3:1 on a dark page, are calculated), "text" (4.5:1), "areas" (fills: they
                stand out from the page, with no ratio asked), "guides" (axes, gridlines and
                borders) or "any". Fills start from the first palette of `style`. Text is compared with other text only, and guides with
                nothing, as their shape tells them apart. Without it a new family is "areas"; a family
                already in a file keeps what it was planned for. Also for colors you give, such as ink:
                {"Ours": "#d93a2f", "Ink": "#1a1c20"} with use={"Ink": "text", "rest": "lines"}
    touching    for many groups, such as 28 clusters of cells: which of them lie next to each other, as
                [("T cells", "NK cells"), ...], as {"T cells": ["NK cells"], ...}, or as
                wada.touching(x, y, labels) finds them. Only those must be easy to tell apart. Other
                pairs may come closer, to half that distance, so write the names on the plot. A
                name that is not in it stays easy to tell from all. A file keeps its pairs, and later calls add to them
    avoid       the colormap of a heatmap that the colors are drawn on top of; also per family, as for
                `use`. It leaves few colors, so do not use it for a panel beside the map, which may repeat them
    background  the page: "white" (the default), "black" or any color. A list, such as ["white", "#191919"],
                plans for several: p["Ours"] is the color on the first, p.on("#191919")["Ours"] the one
                with the same hue on the other. Names added later get a color on each page of the file,
                and a page can be added to a file. Colors you give are kept on the first page and
                adjusted as little as needed on the others
    grey        True keeps the colors apart in a black-and-white print too; see suggest()
    contrast    the least contrast with the page: none for fills, which need only stand out from it; 3 for
                lines that must meet WCAG, 4.5 for a projector in a bright room; see suggest(). Also per family, as for `use`:
                {"Cases": 4.5, "rest": 3}. It takes the place of what `use` asks for
    feel        how the colors should feel together: warm or cool, heavy or light, active or passive, hard or
                soft, or several joined by "and"; see suggest() and wada.feel(). Every new color leans that
                way, for the families planned in this call
    order       "dark to light" gives the darkest colors to the names listed first, among the new
                families of one size that have no `start`; "light to dark" the opposite
    style       a palette that readers know, corrected where its colors looked alike to color-blind readers: "observable", "tab10",
                "okabe-ito", "tol" or "petroff", see wada/popular.py. For one color for each name, with any `use`. Without a style, fills
                on a light page take "observable", as long as nothing asks for certain hues or relationships; "wada" always
                calculates them from Wada's colors. A file keeps its style
    colorblind  False drops the checks for color-blind readers
    strict      False relaxes the checks, one after another, when nothing fits, without warnings
    seed        another choice: 1 to 4 are the next of the sets chosen for lines or points, and for fills other sets of Wada's
                colors. It has no effect with a `style`, and no effect on names that are already in the file

    The first call can take up to half a minute when little fits. To start over, delete the file.
    """
    if isinstance(families, (str, Path)):
        if file is not None:
            raise ValueError("name the families in a list or a dictionary")
        families, file = None, families
    if families is not None and not isinstance(families, dict):
        if not hasattr(families, "__iter__"):
            raise ValueError(f"name the things that need colors, as in palette([\"A\", \"B\"]), not {families!r}")
        families = {n: 1 for n in families}
    if isinstance(seed, bool) or not isinstance(seed, (int, np.integer)):
        raise ValueError(f"seed is a whole number, not {seed!r}")
    file = Path(file) if file is not None else None
    start = dict(start or {})
    replace = [replace] if isinstance(replace, str) else list(replace)
    if stray := [n for n in replace if n not in (families or {})]:
        raise ValueError(f"replace names a family that is not in families: {stray[0]!r}")
    if stray := [n for n in start if n not in (families or {})]:
        raise ValueError(f"start has a name that is not in families: {stray[0]!r}")
    pages = [background]
    if isinstance(background, (list, tuple)) and not library.is_one(background):
        pages = list({library._background(b): library._page_word(b) for b in background}.values())
        if not pages:
            raise ValueError("background is a page or a list of pages, such as [\"white\", \"#191919\"]")
    background = library._page_word(pages[0])
    plain = lambda a: list(dict.fromkeys(to_hex(c) for c in rgb_of(a)))
    own = {n: plain(a) for n, a in _each_family(avoid, families, "avoid").items()} if isinstance(avoid, dict) else {}
    avoid = None if avoid is None or isinstance(avoid, dict) else plain(avoid)
    if touching is not None:
        touching = read_touching(touching)
        if order:
            raise ValueError("order= does not go with touching=, as the colors are chosen for their places")
    style = popular.read(style)
    if order not in (None, *ORDERS):
        raise ValueError(f"order must be {' or '.join(map(repr, ORDERS))}, not {order!r}")
    uses = _each_family(use, families, "use")
    floors = _each_family(contrast, families, "contrast") if isinstance(contrast, dict) else {}
    if bad := [u for u in uses.values() if u not in USES]:
        raise ValueError(f"use must be one of {', '.join(USES)}, not {bad[0]!r}")
    for f in [*floors.values(), contrast if not isinstance(contrast, dict) else None]:
        if f is not None:
            _floors(f, 1)
    contrast = None if isinstance(contrast, dict) else contrast
    asked = {"background": background, "avoid": avoid, "colorblind": colorblind, "grey": grey, "contrast": contrast}
    if file is not None and file.exists():
        saved = json.loads(file.read_text(encoding="utf-8"))
        if not isinstance(saved, dict) or "colors" not in saved:
            raise ValueError(f"{file} is not a palette file")
        if families is None:                            # with a page, the colors for that one
            return Palette(saved, file) if background is None or len(pages) > 1 else Palette(saved, file).on(background)
        if len(pages) > 1 and (main := library._page_word(saved["background"])) in pages:
            pages = [main, *(b for b in pages if b != main)]          # the file says which is the main one
            asked["background"] = main
        for k, v in asked.items():
            if v is not None and v != saved.get(k) and not (k == "avoid" and _same(v, saved[k])) and not (
                    k == "background" and v == library._page_word(saved[k])):
                raise ValueError(f"{file} was made with another {k!r}. Use the same one, or start a new file")
    elif families is None:
        raise ValueError(f"there is no file {file}" if file else "name the families that need colors")
    else:
        saved = {"made with": f"wada-colors {__version__}", "background": background or "white", "avoid": avoid,
                 "colorblind": colorblind is not False, "grey": grey or False, "contrast": contrast,
                 "colors": {}, "reserved": []}
    wanted = {str(n): read(str(n), v, start.get(n)) for n, v in families.items()}
    before = json.dumps(saved)
    if style and saved.get("style") not in (None, style):
        raise ValueError(f"{file} was made with style={saved['style']!r}. Use the same one, or start a new file")
    if style:
        saved["style"] = style
    if touching is not None:
        if stray := [n for n in touching if n not in saved["colors"] and n not in wanted]:
            raise ValueError(f"touching names {stray[0]!r}, which is not a family here or in the file")
        older = saved.get("touching", {})                    # pairs in the file stay, as their groups may still touch
        saved["touching"] = {n: list(dict.fromkeys([*older.get(n, ()), *touching.get(n, ())]))
                             for n in dict.fromkeys([*older, *touching])}
    ask = {"colors": {} if isinstance(colors, str) and colors == "wada" else _each_family(colors, families, "colors"),
           "between": _relations(between, wanted, saved), "feel": feel and feel_words(feel)}
    sources(dict(enumerate(ask["colors"].values())), len(ask["colors"]))       # an unknown hue is an error here
    more = saved.setdefault("pages", {})
    for b in pages[1:]:
        more.setdefault(library._background(b), {"page": b, "colors": {}, "reserved": {}})
    if more and (own or saved.get("avoid by family")):
        raise ValueError("avoid for single families does not go with several pages; use one avoid for all, or a file for each page")
    for name in replace:                                 # planned again, around the colors that stay
        for where in (saved, *more.values()):
            where["colors"].pop(name, None)
    if room is None:
        room = 0 if saved.get("touching") else 1
    stored = saved.get("use") or {}                     # new families are fills unless said otherwise; those in a file
    uses |= {n: "areas" for n in wanted if n not in uses and n not in saved["colors"] and n not in stored}   # keep theirs
    if uses:
        saved.setdefault("use", {}).update(uses)
    if floors:
        saved.setdefault("floor", {}).update(floors)
    if own:
        saved.setdefault("avoid by family", {}).update(own)
    unsure = [x for n, v in families.items() if str(n) not in saved["colors"] and (x := named_after_colors(str(n), v))]
    for again in range(TRIES):                          # colors that fit the first page may leave no room on another
        try:
            plan, said = _extend(saved, wanted, room, seed + 1000 * again, strict, order, ask)
            said += _for_pages(plan, strict)
            break
        except NoVersion:
            if again == TRIES - 1:
                raise
    saved = plan
    names = dict.fromkeys([*json.loads(before)["colors"], *wanted])     # new ones last in the file, in the order of the call
    for where in (saved, *saved["pages"].values()):
        where["colors"] = {n: where["colors"][n] for n in names}
    if not saved["pages"]:
        del saved["pages"]
    said = unsure + said + (_met(saved, json.loads(before)["colors"]) if touching is not None else [])
    for text in said if strict else ():
        warnings.warn(text, stacklevel=2)
    p = Palette(saved, file, {n: _labels(members) for n, (_, members, _) in wanted.items()})
    if file is not None and json.dumps(saved) != before:
        p.save()
    return p


class NoVersion(ValueError):
    """A plan has no version for one of its other pages."""


def _for_pages(saved, strict):
    """Gives every color of the plan that has none yet a version for each other page of it: the same hue, moved as
    little as the checks allow there. The quiet greys come after the colors, so that the colors move least; when no
    grey fits among them, they come first, nearest that page, and the colors are moved around them. Returns warnings."""
    said = []
    for page, other in saved["pages"].items():
        here = {k: v for k, v in saved.items() if k != "pages"} | {"background": page}
        have = other["colors"]
        for family, members in saved["colors"].items():     # members are only ever added, so their places hold
            have[family] = dict(zip(members, have.get(family, {}).values()))
        have = {f: have[f] for f in saved["colors"]}
        done = {f: dict(m) for f, m in have.items()}
        reserved = _colors_for(done, saved, other, here | {"colors": done}, strict)
        if reserved is None:
            raise NoVersion(f"no version of these colors passes every check on {other['page']}. Nothing was changed. Ask for "
                            "fewer colors, or use line styles, markers or labels for some; use={...: \"areas\"} for fills and "
                            "\"text\" for ink leave more room")
        if failed := _greys_for(done, saved, here):
            first = {f: dict(m) for f, m in have.items()}   # the greys first, and the colors stand out from the page more
            if not _greys_for(first, saved, here) and (again := _colors_for(first, saved, other, here | {
                    "colors": first, "floor": _beyond_greys(first, saved, here)}, True)) is not None:
                done, reserved = first, again
            elif strict:
                raise NoVersion(f"no room for a quiet grey for {failed!r} on {other['page']}. Nothing was changed. Ask for "
                                f"fewer colors, or use={{{failed!r}: \"guides\"}} if it draws only gridlines, axes or borders")
            else:
                _greys_for(done, saved, here, False)
        other["colors"] = {f: {m: members[m] for m in saved["colors"][f]} for f, members in done.items()}   # in the plan's order
        other["reserved"] = reserved
    return said


def _colors_for(have, saved, other, here, strict=True):
    """Gives the colors of the plan that have no version in `have` one on the page of `here`, beside those in it; returns
    the versions of the colors kept for later, {hex code: version}, or None if no version passes every check and
    `strict`. A quiet grey in `have` stands out from that page less than every version."""
    page, quiet = here["background"], saved.get("quiet", [])
    todo = [(f, m, h) for f, members in saved["colors"].items() if f not in quiet
            for m, h in members.items() if m not in have[f]]
    kept = [(f, m, h) for f, members in have.items() for m, h in members.items()]
    room = [h for r in saved["reserved"] for h in r]
    asked, found, greys = {h for *_, h in todo}, None, [h for f in quiet for h in have.get(f, {}).values()]
    # With the colors kept for later, as they are or with new ones, or else without them
    for known, spare in ((set(room) | asked, True), (set(room) - asked, True), (set(), False)):
        known = {h: v for h, v in other["reserved"].items() if h in known}
        held = [(f, m, known[h]) for f, m, h in todo if h in known] + [
            (None, h, v) for h, v in known.items() if h not in asked]
        free = [(f, m, h) for f, m, h in todo if h not in known] + [
            (None, h, h) for h in room if spare and h not in known]
        found = _version(kept + held, free, here, saved["background"])
        if found and greys and loudness([*found.values()], page).min() <= loudness(greys, page).max():
            found = None                                 # a quiet grey of the plan stands out less than all others
        if found is not None:
            break
    if found is None and not todo:                       # nothing new, so only no room for later
        known, found = {}, {}
    if found is None and strict:
        return None
    if found is None:
        found = _version(kept, todo, here, saved["background"], False)
    new = known | {h: v for (f, _, h), v in found.items() if f is None}
    for f, m, h in todo:
        have[f][m] = found.get((f, m, h)) or known[h]
    return {h: new[h] for h in room if h in new}


def _beyond_greys(have, saved, here):
    """{family: the least contrast with the page of `here`} for the families that are not quiet: what they need, and a
    little more than the quiet greys in `have`, so that they stand out from the page more than these."""
    page, quiet = library._background(here["background"]), saved.get("quiet", [])
    greys = max(contrast(h, page) for f in quiet for h in have[f].values()) * 1.02
    return {f: max(_need(here, f) or 1, greys) for f in saved["colors"] if f not in quiet}


def _greys_for(have, saved, here, strict=True):
    """Gives the quiet greys of the plan that have no version in `have` one on the page of `here`, beside the colors in
    it: as near the page as the checks allow. Returns the first family for which none fits, if `strict`; otherwise
    such a family keeps its own greys."""
    for f in saved.get("quiet", []):
        if missing := [m for m in saved["colors"][f] if m not in have[f]]:
            greys, _ = _quiet(len(missing), here | {"colors": have, "reserved": []}, f)
            if greys is None and strict:
                return f
            have[f] |= dict(zip(missing, greys or [saved["colors"][f][m] for m in missing]))
    return None


def _version(kept, free, saved, main, strict=True):
    """{(family, member, color): its color on the page of `saved`} for the free ones, beside the kept ones; None if
    no version passes every check. A family of None is a color held for later. `main` is the page the
    colors were made for."""
    from .sets import check_set, optimize_set
    uses, all_of = saved.get("use") or {}, [*kept, *free]
    names = [str(i) for i in range(len(all_of))]
    of = lambda value: dict(zip(names, (value(f) for f, *_ in all_of)))
    use, need = of(lambda f: uses.get(f) or "any"), of(lambda f: _need(saved, f))
    groups = saved.get("touching", {})
    near = {n: [m for m, (g, *_) in zip(names, all_of) if m != n and (g == f or g in groups[f])]
            for n, (f, *_) in zip(names, all_of) if f in groups} or None
    if not free:
        fits = not kept or all(check_set(dict(zip(names, (h for *_, h in kept))), saved["background"], use,
                                         saved.get("grey") or False, saved["avoid"], saved["colorblind"], need, near, aims).values())
        return {} if fits or not strict else None
    start = [h for *_, h in kept] + [_as_strong(h, uses.get(f), main, saved["background"]) for f, _, h in free]
    options = dict(use=use, grey=saved.get("grey") or False, avoid=saved["avoid"], colorblind=saved["colorblind"],
                   contrast=need, touching=near, by=aims)
    if len(free) > MANY:
        hexes = _chosen_versions(start, len(kept), [use[n] for n in names], [need[n] for n in names], near and
                                 [[m == n or n in near and m in near and m not in near[n] for m in names] for n in names], saved)
        now = hexes and dict(zip(names, hexes))
    else:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            now = optimize_set(dict(zip(names, start)), saved["background"], keep=names[:len(kept)], strict=False, **options)
    if strict and not (now and all(check_set(now, saved["background"], **options).values())):
        return None
    return dict(zip(free, list((now or dict(zip(names, start))).values())[len(kept):]))


def _chosen_versions(start, held, uses, needs, eased, saved):
    """_version() for many colors, which are slow to adjust together: each takes a color of its own hue from all that a
    screen can show, and then goes back as close to where it started as the others allow. None if none fit. The
    first `held` stay; `eased` says for every two whether they may come closer, see touching.py."""
    from .compose import _pool, _table
    from .compose import _search as search
    from .relations import NEUTRAL
    from .sets import HUE, HUED, _rules
    p, n = _pool(("any", tuple(dict.fromkeys(start)))), len(start)
    rgb, at = np.array([from_hex(h) for h in p.hexes]), [p.hexes.index(h) for h in start]
    page, grey, fits = library._background(saved["background"]), saved.get("grey") or False, {}
    dom = np.zeros((n, len(rgb)), bool)
    for s, (c, key) in enumerate(zip(at, zip(uses, needs))):
        if s < held:
            dom[s, c] = True
            continue
        if key not in fits:
            rules = _rules(page, key[0], grey, saved["colorblind"], saved["avoid"], key[1], None, len(rgb), by=aims)
            fits[key] = np.all([m >= 1 for m in rules.singles(rgb, report=False).values()] or [np.ones(len(rgb), bool)], 0)
        same = p.C < NEUTRAL if p.C[c] < NEUTRAL else (p.gap[c] <= HUE) & (p.C >= min(p.C[c], HUED))
        dom[s] = fits[key] & same
    if not dom.any(1).all():
        return None
    cache, tables = {}, {}
    for t in range(n):
        for s in range(t):
            key = "line" if uses[s] == uses[t] == "lines" else None, compared(uses[s], uses[t]), bool(eased and eased[s][t])
            if key not in cache:
                cache[key] = _table(p, (), *key[:2], saved["colorblind"], n, grey and not key[2], share=EASED if key[2] else 1)
            if not (s < held and t < held):
                tables[s, t] = cache[key]
    moved = np.linalg.norm(look(p.lab)[at][:, None] - look(p.lab)[None], axis=-1)            # (color, candidate)
    for number in range(ROUNDS):
        good, _ = search(dom, tables, p, np.random.default_rng(number))
        if len(good):
            break
    else:
        return None
    x = good[moved[np.arange(n), good].sum(1).argmin()].copy()
    for _ in range(ROUNDS):
        before = x.copy()
        for s in range(held, n):
            ok = dom[s].copy()
            for (a, b), (table, _) in tables.items():
                if s in (a, b):
                    ok &= table[:, x[b]] if s == a else table[x[a]]
            x[s] = np.where(ok, moved[s], np.inf).argmin()
        if (x == before).all():
            break
    return [p.hexes[c] for c in x]


def _as_strong(color, use, main, page):
    """Where to start from for a color on another page. Ink, gridlines, greys and black get about the contrast that
    they have on the main one, so that black ink becomes white on a black page; other colors stay as they are."""
    from .relations import NEUTRAL
    lab = hex_to_lab([color])[0]
    if use not in ("text", "guides") and np.hypot(*lab[1:]) >= NEUTRAL:
        return color
    page, aim = library._background(page), contrast(color, library._background(main))
    L = np.linspace(0, 1, 101)
    tries = [to_hex(c) for c in lab_to_rgb(np.c_[L, np.outer(1 - abs(2 * L - 1), lab[1:])])]    # less strong near the ends
    beyond = [h for h in tries if (hex_to_lab([h])[0, 0] > hex_to_lab([page])[0, 0]) != library._light(page)]
    return min(beyond, key=lambda h: abs(contrast(h, page) - aim))


def _same(a, b):
    """Whether two lists of colors show the same colormap."""
    if not a or not b:
        return False
    a, b = hex_to_lab(a), hex_to_lab(b)
    d = distance(a[:, None], b[None])
    return max(d.min(0).max(), d.min(1).max()) < .03


def _met(saved, before):
    """Say which groups of the file touch by now, but have colors that were chosen when they did not."""
    uses, out = saved.get("use") or {}, []
    for b, others in saved["touching"].items():
        for a in others:
            if a < b and all(saved["colors"][n] == before.get(n) for n in (a, b)) and compared(uses.get(a), uses.get(b)):
                theirs = np.array([from_hex(h) for h in saved["colors"][a].values()])
                if clearance(list(saved["colors"][b].values()), theirs, saved["colorblind"], by=limits).min() < 1:
                    out.append(f"{a!r} and {b!r} now touch, but their colors are hard to tell apart; "
                               f"replace=[{b!r}] gives {b!r} another")
    return out


def _relations(between, families, saved):
    """{(family, family): relations} from one relation for the families of this call, or {(family, family):
    relations, "rest": relations}, as in suggest() but by name."""
    names = [n for n, f in families.items() if f[0] != QUIET]
    far = lambda a, b: is_eased(saved.get("touching", {}), a, b)         # these may have any hues
    if not isinstance(between, dict):
        _between(between, len(names))                    # its mistakes are explained there
        return {} if between == "unrelated" else {(a, b): between for k, b in enumerate(names) for a in names[:k] if not far(a, b)}
    known = list(dict.fromkeys([*families, *saved["colors"]]))
    out = {}
    for pair, names_ in between.items():
        if pair == "rest":
            continue
        if not isinstance(pair, tuple) or len(pair) != 2 or (bad := [n for n in pair if str(n) not in known]):
            raise ValueError(f"between relates two families by name, as in {{('Gain', 'Loss'): \"complementary\"}}; "
                             f"{pair!r} does not")
        out[tuple(map(str, pair))] = names_
    quiet = [known.index(n) for n in known if families.get(n, (None,))[0] == QUIET or n in saved.get("quiet", [])]
    _between({tuple(map(known.index, pair)): x for pair, x in out.items()}, len(known), quiet)
    if rest := between.get("rest"):
        out |= {(a, b): rest for k, b in enumerate(names) for a in names[:k] if (a, b) not in out and (b, a) not in out and not far(a, b)}
    return out


def _extend(saved, families, room, seed, strict, order=None, ask=None):
    """(the plan with what is new, warnings). Quiet greys are as close to the page as the other colors
    allow. If those leave no room for them, all are planned again together."""
    quiet = {n: f for n, f in families.items() if f[0] == QUIET}
    rest = {n: f for n, f in families.items() if n not in quiet}
    given = lambda f: f[0] is None and len(f[2]) == size_of(f[1])
    again = quiet and any(n not in saved["colors"] and not given(f) for n, f in rest.items())
    for together in (False, True) if again else (False,):
        plan, said = json.loads(json.dumps(saved)), []
        plan["quiet"] = list(dict.fromkeys([*plan.get("quiet", []), *quiet]))
        for name, (_, members, start) in quiet.items():    # greys that were given
            if start and name not in plan["colors"]:
                plan["colors"][name] = dict(zip(_labels(members), start))
        _extend_colors(plan, rest, room, seed, strict, said, order, ask, _missing(plan, quiet) if together else {})
        stuck = None
        for name, missing in _missing(plan, quiet).items():
            greys, palest = _quiet(len(missing), plan, name)
            if greys is None:
                stuck = _no_quiet(name, len(missing), palest, plan, together)
                break
            plan["colors"][name] = plan["colors"].get(name, {}) | dict(zip(missing, greys))
        if not stuck:
            if not plan["quiet"]:
                del plan["quiet"]
            return plan, said + _too_loud(plan, quiet)
    raise ValueError(stuck)


def _missing(saved, quiet):
    """{quiet family: the names of its members that have no grey yet}"""
    out = {}
    for name, (_, members, _) in quiet.items():
        have = saved["colors"].get(name, {})
        labels = _labels(members)
        if missing := [m for m in labels if m not in have] if not isinstance(members, int) else labels[len(have):]:
            out[name] = missing
    return out


def _others(saved, name, quiet=True):
    """{hex: family} for the colors of the other families, all or only those that are not quiet."""
    return {h: f for f, m in saved["colors"].items() if f != name and (quiet or f not in saved.get("quiet", []))
            for h in m.values()}


def _quiet(count, saved, name):
    """(`count` greys for a quiet family, see quiet_greys(), or None; then the (family, hex code) nearest the
    page, if that is what left no room)."""
    page, uses = library._background(saved["background"]), saved.get("use") or {}
    use, colors, louder = uses.get(name), saved["colors"], _others(saved, name, quiet=False)
    rivals = {f: list(m.values()) for f, m in colors.items() if f == name or compared(use, uses.get(f))}
    kept = [h for r in saved.get("reserved", []) for h in r] if compared(use, None) else []
    avoid = (saved.get("avoid by family") or {}).get(name, saved["avoid"])
    found = quiet_greys(count, list(louder), [h for m in rivals.values() for h in m] + kept, page, _need(saved, name),
                        saved["colorblind"], np.array([from_hex(c) for c in avoid]) if avoid else None,
                        [h for f, m in rivals.items() if uses.get(f) == "lines" for h in m] if use == "lines" else None,
                        saved.get("grey") or False)
    if found or not louder:
        return found, None
    far = dict(zip(louder, loudness(list(louder), page)))
    palest = min(far, key=far.get)
    return None, (louder[palest], palest)


def _too_loud(saved, quiet):
    """Say which greys given as quiet stand out more than another color."""
    page, out = library._background(saved["background"]), []
    for name, (_, _, start) in quiet.items():
        if start and (louder := _others(saved, name, quiet=False)):
            far = dict(zip(louder, loudness(list(louder), page)))
            palest, grey = min(far, key=far.get), max(start, key=lambda h: loudness([h], page)[0])
            if loudness([grey], page)[0] >= far[palest]:
                out.append(f"{name!r} ({grey}) stands out from the page more than {louder[palest]!r} ({palest}), so it is "
                           "not quiet beside it. Without a color of yours, \"quiet\" finds a grey that is")
    return out


def _no_quiet(name, count, palest, saved, together):
    """Why no quiet grey was found, and what helps."""
    some = "a grey" if count == 1 else f"{count} greys"
    use = (saved.get("use") or {}).get(name)
    tips = [f"use={{{name!r}: \"guides\"}} if it draws only gridlines, axes or borders, as these may look like any "
            "other color"] if compared(use, None) else []
    tips += ["ask for fewer colors or shades" if together else "make the palest colors stronger"]
    tips += ["ask for fewer quiet greys"] if count > 1 else []
    tips += ["use colorblind=False in a new file"] if saved["colorblind"] else []
    why = (f"a quiet grey must stand out from the page less than every other color and look like none of them, and "
           f"{palest[0]!r} ({palest[1]}) is nearest the page") if palest else "the greys near the page are too close to it"
    return (f"no room for {some} for {name!r}{', also when all colors are planned together' if together else ''}: {why}. "
            f"Nothing was changed. These help: {'; '.join(tips)}; or leave {name!r} out and use a color already in the "
            "plan for context")


def _extend_colors(saved, families, room, seed, strict, said, order=None, ask=None, quiet=()):
    """Add what is new. Colors that have a name stay as they are. `quiet` are families of greys to leave room
    for, {family: members}, and `said` collects the warnings."""
    colors = saved["colors"]
    before = [n for n in colors if n not in saved.get("quiet", [])]
    new, grow = {}, {}
    plain = lambda name: "".join(name.casefold().split())
    for name, (kind, members, start) in families.items():
        if name not in colors:
            if twin := next((n for n in colors if plain(n) == plain(name)), None):
                raise ValueError(f"{name!r} is not in the file, but {twin!r} is. Write it the same way")
            new[name] = kind, members, start
            continue
        have = colors[name]
        if other := [h for h in start if h not in have.values()]:
            raise ValueError(f"{name!r} already has {', '.join(have.values())}, so it cannot get {other[0]}. "
                             f"Colors in a file never change unless asked: replace=[{name!r}] gives it the new color")
        unnamed = list(have) == [str(i + 1) for i in range(len(have))]
        if not isinstance(members, int):
            if unnamed and len(members) >= len(have):   # members get names, in the same order
                colors[name] = have = dict(zip(members, have.values()))
            missing = [m for m in members if m not in have]
        else:
            missing = [str(i + 1) for i in range(len(have), members)] if unnamed else []
            if not unnamed and members > len(have):
                raise ValueError(f"the members of {name!r} have names; add the new ones by name")
        if missing:
            grow[name] = kind, missing
    if not new and not grow:
        return

    for name, (kind, members, start) in list(new.items()):
        if kind is None and len(start) == size_of(members):         # colors that were given
            colors[name] = dict(zip(_labels(members), start))
            del new[name]
            said += _comment(name, start, saved)
    for name, (kind, missing) in grow.items():
        have = list(colors[name].values())
        found = _search(_fixed(saved, name), [(kind or "homologous", len(have) + len(missing), tuple(have))], saved, seed,
                        30000, strict, [f for f in colors if f != name] + [name], ask)
        if not found:
            raise ValueError(_stuck(f"{name!r} cannot get {len(missing)} more", saved, strict=strict))
        colors[name] |= dict(zip(missing, [h for h in found[0] if h not in have]))

    fixed = _fixed(saved)
    asked = {n for pair in (ask or {}).get("between") or () for n in pair} | set((ask or {}).get("colors") or ())
    if not grow and new and saved["reserved"] and not quiet and not asked & set(new):     # use the room kept for this
        spare = [list(r) for r in saved["reserved"]]
        taken = {}
        for name, (kind, members, start) in new.items():
            fit = next((r for r in spare if len(r) >= size_of(members)), None)
            if kind is None and not start and fit:
                k = np.linspace(0, len(fit) - 1, size_of(members)).round().astype(int)
                mine = [fit[i] for i in k]               # it was kept for a family without a use of its own
                if not _comment(name, mine, saved, {n: dict(enumerate(c)) for n, c in taken.items()}):
                    spare.remove(fit)
                    taken[name] = mine
        if len(taken) == len(new):
            for name, (_, members, _) in new.items():
                colors[name] = dict(zip(_labels(members), taken[name]))
            new = {}
            fixed = _fixed(saved)
    if not any(len(f) for f in fixed) and not new:
        return
    wanted = [(k, size_of(m), s) for k, m, s in new.values()] + [(QUIET, len(m), ()) for m in dict(quiet).values()]
    if not wanted and (not room or len(fixed) == 0):
        saved["reserved"] = []
        return
    found, saved["reserved"] = ((not quiet or saved.get("style")) and new and _known(new, room, saved, seed, ask, before) or
                                not quiet and new and _chosen(new, room, saved, seed, ask)) or _plan(
        fixed, wanted, room, saved, seed, strict, [*colors, *new, *quiet], ask)
    if found is None and quiet:
        raise ValueError(_no_quiet(next(iter(quiet)), len(next(iter(quiet.values()))), None, saved, True))
    if found is None:
        few = list(map(repr, new))[:4] + ([f"{len(new) - 4} more"] if len(new) > 4 else [])
        raise ValueError(_stuck("no colors fit for " + ", ".join(few), saved, new, asked & set(new), _helping(
            fixed, [(k, size_of(m), s) for k, m, s in new.values()], saved, seed, [*colors, *new], ask), strict))
    if order:                                           # families of one size trade colors by lightness
        free = [i for i, (_, _, s) in enumerate(new.values()) if not s]
        for size in {len(found[i]) for i in free}:
            same = [i for i in free if len(found[i]) == size]
            light = sorted((found[i] for i in same), key=lambda f: hex_to_lab(f)[:, 0].mean(),
                           reverse=order == "light to dark")
            for i, f in zip(same, light):
                found[i] = f
    for (name, (_, members, start)), hexes in zip(new.items(), found):
        colors[name] = dict(zip(_labels(members), hexes if len(start) == size_of(members) else
                                most_first(hexes, library._background(saved["background"]))))
    if len(saved["reserved"]) < room:
        left = len(saved["reserved"])
        said.append(f"there is {f'room for only {left}' if left else 'no room for any'} more famil"
                    f"{'y' if left == 1 else 'ies'} after this. Plan line styles or markers for later names, or use "
                    "room=0 if none will come")


def _comment(name, given, saved, more=None):
    """What is wrong with colors for a family, as a list of sentences, judged as check() judges them beside the
    other families of the plan and those in `more`. Colors that were given are used all the same."""
    from .sets import _rules
    page, uses = library._background(saved["background"]), saved.get("use") or {}
    rgb = lambda hexes: np.array([from_hex(h) for h in hexes])
    need, use, out = _need(saved, name, limits), uses.get(name), []
    floor = (saved.get("floor") or {}).get(name) or saved.get("contrast")
    fix = (f"; wada.optimize({{name: color, ...}}, background={saved['background']!r}, use=\"{use or 'lines'}\"" +
           (f", contrast={floor:g}" if floor else "") +
           ") adjusts your colors as little as needed, keeping their hues")
    if need and min(contrast(h, page) for h in given) < need:
        fill = "" if use else f". If it fills areas, say so with use={{{name!r}: \"areas\"}}. Otherwise"
        out.append(f"{name!r} has less than {round(need, 2):g}:1 contrast with the page, {saved['background']}" + fill +
                   (fix[1:] if fill else fix))
    avoid = (saved.get("avoid by family") or {}).get(name, saved["avoid"]) or None
    alone = _rules(page, use or "any", False, saved["colorblind"], avoid, None, None, len(given)).singles(rgb(given), report=False)
    fails = [rule for rule, m in alone.items() if m.min() < 1]
    if "stand out from the page" in fails:
        out.append(f"{name!r} is too close to the page to stand out without an outline" + fix)
    share = lambda f: EASED if is_eased(saved.get("touching", {}), name, f) else 1
    if "unlike the heatmap" in fails:
        out.append(f"{name!r} also appears in the heatmap, so give its markers a ring or a label, or "
                   "pass avoid= to wada.optimize() with your colors")
    if any(clearance(given, rgb(m.values()), saved["colorblind"], by=limits).min() < share(f)
           for f, m in (saved["colors"] | (more or {})).items() if f != name and m and compared(use, uses.get(f))):
        out.append(f"{name!r} is hard to tell from another color in this palette. If it is only for text, say so with "
                   f"use={{{name!r}: \"text\"}}, as text may look like a mark. If the others came from suggest(), give "
                   f"{name!r} to it too, as a fixed subset such as [\"Black\"]: it keeps clear only of the colors in "
                   f"its own call" + fix)
    return out


def _labels(members):
    return [str(i + 1) for i in range(members)] if isinstance(members, int) else members


def _helping(fixed, wanted, saved, seed, names, ask):
    """What makes a request fit that did not, tried: the first of these that works, as options to write."""
    ask, changes = ask or {}, {}
    if not ask.get("between"):
        changes['between="any"'] = {"any hues": True}
    if not ask.get("colors"):                           # Wada's colors and those near them have been tried
        changes['colors="any"'] = {"colors": dict.fromkeys(names, "any")}
    if len(changes) == 2:
        changes['between="any", colors="any"'] = {k: v for c in list(changes.values()) for k, v in c.items()}
    what = {'between="any"': "related hues may be used, as long as they look different",
            'colors="any"': "colors beyond Wada's, so look at them"}
    for text, change in changes.items():
        if _search(fixed, wanted, saved, seed, 6000, names=names, ask=ask | change, exists=True):
            return f"It works with {text} ({'; '.join(w for k, w in what.items() if k in text)})"
    return None


def _stuck(what, saved, new=None, asked=(), helps=None, strict=True):
    tips = ["ask for fewer"]
    if asked:
        tips.append("ask for a looser relationship or hue")
    if saved["colorblind"]:
        tips.append("use colorblind=False in a new file")
    if saved["avoid"]:
        tips.append("leave out `avoid` and put numbers on the image")
    if strict:
        tips.append("use strict=False to relax the checks")
    uses = [(saved.get("use") or {}).get(n) for n in new or ()]
    areas = bool(uses) and all(u == "areas" for u in uses)
    page = saved["background"]
    kind, side = "areas" if areas else "lines", 0 if page is None or library._light(page) else 1
    out = (f"{what}: " + ("every color that passes the checks is too close to one that is in use" if any(saved["colors"].values())
                          else "no set of colors passes every check") + ". Nothing was changed. ")
    out += f"{helps}. " if helps else ""
    out += (f"Color alone rarely separates more than {MOST[kind][side]} {'fills' if areas else 'lines'}"
            f"{'' if page is None else ' on this page'}, or {MORE[kind][side]} with between=\"any\", so ")
    if not saved.get("touching") and "lines" not in uses and len(saved["colors"]) + len(new or ()) > MOST[kind][side]:
        out += ("for many groups, such as clusters or regions, say which lie next to each other, touching=wada.touching(x, y, "
                "labels): only those must then be easy to tell apart. Or ")
    out += (f"use {'labels or patterns' if areas else 'line styles, markers or direct labels'}, or {', or '.join(tips)}")
    if any(start and size_of(members) > len(start) for _, members, start in (new or {}).values()):
        out += (". Families started from your colors take the rest from Wada's colors, which may have nothing in "
                "that hue. For paler or darker states of colors you have, tint(colors, among=plan) chooses them "
                "apart from the rest; then give them here as colors, with use=\"areas\" for fills")
    return out


# ---------------------------------------------------------------- painting

def _labeled(ax):
    """Lines, points, bars, areas and error bars that have a label."""
    named = lambda a: str(a.get_label() or "_")[0] != "_"
    inside = {id(part) for c in ax.containers for part in _parts(c)}
    free = [a for a in (*ax.lines, *ax.collections, *ax.patches) if id(a) not in inside]
    return [a for a in (*ax.containers, *free) if named(a)]


def _parts(container):
    out = []
    for part in container:
        out += _parts(part) if isinstance(part, (tuple, list)) else [part] if part is not None else []
    return out


def _recolor(thing, color):
    from matplotlib.collections import LineCollection
    from matplotlib.container import Container
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    if isinstance(thing, Container):
        for part in _parts(thing):
            _recolor(part, color)
    elif isinstance(thing, (Line2D, LineCollection)):
        thing.set_color(color)
    elif isinstance(thing, Patch):
        if thing.get_fill():
            thing.set_facecolor(color)
        else:
            thing.set_edgecolor(color)
    else:
        hollow = len(thing.get_facecolor()) == 0
        thing.set_array(None)
        if hollow:
            thing.set_edgecolor(color)
        else:
            thing.set_facecolor(color)


def _has_image(ax):
    from matplotlib.collections import QuadMesh
    return bool(ax.images) or any(isinstance(c, QuadMesh) for c in ax.collections)


def _ring(thing):
    from matplotlib.collections import PathCollection
    from matplotlib.lines import Line2D
    from matplotlib.patheffects import withStroke
    if isinstance(thing, Line2D) and thing.get_marker() not in ("", " ", "None", None) and thing.get_linestyle() == "None":
        thing.set_markeredgecolor("white")
        thing.set_markeredgewidth(1.2)
    elif isinstance(thing, PathCollection):
        thing.set_edgecolor("white")
        thing.set_linewidth(1.2)
    else:
        return
    thing.set_path_effects([withStroke(linewidth=2.8, foreground="black")])
