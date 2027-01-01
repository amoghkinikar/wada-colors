"""See a finished figure as readers with each color-vision deficiency see it, and in grey."""
from pathlib import Path

import numpy as np

from . import limits
from .adjust import HUED
from .color import contrast as _ratio
from .color import chroma, distance, from_hex, hex_to_lab, lab_to_rgb, look, rgb_to_lab, see_as, to_hex
from .legend import key_of
from .limits import TEXT_CONTRAST

VIEWS = ("normal", "deutan", "protan", "tritan", "grey")
TITLES = {"normal": "as made", "deutan": "deuteranopia (red-green color blindness)", "protan": "protanopia (red-green color blindness)",
          "tritan": "tritanopia (blue-yellow color blindness)", "grey": "black-and-white print"}
LISTED = 12          # failures written below the views


def needs_figure(call, thing):
    """An error that helps, if a function was given an axes, or nothing, in place of a figure."""
    from matplotlib.axes import Axes
    if isinstance(thing, Axes):
        raise ValueError(f"{call}() takes the whole figure, not one axes: {call}(ax.figure)")
    if thing is None:
        raise ValueError(f"{call}() was given None: pass a figure" + ("" if call == "preview" else ", colors or a colormap"))


def _pixels(figure):
    """sRGB from 0 to 255, (height, width, 3), of a matplotlib figure or an image file."""
    from matplotlib.figure import Figure
    if isinstance(figure, Figure):
        figure.canvas.draw()
        return np.asarray(figure.canvas.buffer_rgba())[..., :3].astype(float)
    import matplotlib.pyplot as plt
    img = plt.imread(figure)
    img = img[..., :3] if img.ndim == 3 else np.repeat(img[..., None], 3, -1)
    return img.astype(float) * (255 if img.dtype.kind == "f" else 1)


def _distinct_colors(flat):
    """(the colors of a picture, each once, which of them each pixel has), or the pixels themselves if they are no whole numbers."""
    whole = flat.astype(np.int64)
    if not np.array_equal(whole, flat):
        return flat, slice(None)
    code = whole @ [65536, 256, 1]
    there = np.zeros(1 << 24, bool)
    there[code] = True
    each, place = np.flatnonzero(there), np.zeros(1 << 24, np.int32)
    place[each] = np.arange(len(each))
    return np.stack([each >> 16, each >> 8 & 255, each & 255], 1).astype(float), place[code]


def preview(figure, views=VIEWS, width=4.5, checks=True, grey=False, *, background=None, touching=None, names=None):
    """A figure showing `figure` once for each view: a matplotlib figure, or the path of a PNG or
    JPEG. Views are "normal", "deutan", "protan", "tritan" and "grey" (full severity, as the checks
    assume). Blue-yellow blindness, "tritan", is very rare, and the checks do not judge it. Save it or show it:

        wada.preview(fig).savefig("check.png")
        wada.preview("figure1.png")

    For a matplotlib figure it also checks every color in it, as wada.check(fig) does: a view in
    which two colors look alike gets its title in red, naming them, and the failures are listed
    below the views, up to 12 of them; check(fig).failures has all. grey=True adds the black-and-white print
    rules. checks=False leaves them out.
    `background`, `touching` and `names` are those of check(fig): names=p, a palette, names the colors in the report.
    An image file shows the views only, as its colors cannot be told from its pixels.
    """
    import matplotlib.pyplot as plt
    from matplotlib.figure import Figure
    needs_figure("preview", figure)
    if bad := [v for v in views if v not in VIEWS]:
        raise ValueError(f"views are {', '.join(VIEWS)}, not {bad[0]!r}")
    if isinstance(figure, (str, Path)) and Path(figure).suffix.lower() in (".svg", ".pdf", ".eps"):
        raise ValueError(f"preview() cannot read {Path(figure).suffix} files. Pass the figure itself, or save it as a .png and pass that")
    flagged, failures, read = {}, [], 0
    if checks and isinstance(figure, Figure):
        try:
            found = check_figure(figure, grey=grey, background=background, touching=touching, names=names)
        except ValueError:
            found = {}
        for result in [found] if isinstance(found, FigureCheck) else list(found.values()):
            where, lines = _flags(result)
            for v, said in where.items():
                flagged.setdefault(v, []).extend(said)
            failures += lines
            read += len(result.colors)
    rgb = _pixels(figure)
    h, w = rgb.shape[:2]
    cols = min(len(views), 3)
    rows = -(-len(views) // cols)
    shown = failures[:LISTED] + ([f"... and {len(failures) - LISTED} more"] if len(failures) > LISTED else [])
    if checks and isinstance(figure, Figure) and read and not failures:
        shown = [f"every check passes for the {read} colors read from the figure"]
    below = (.25 * len(shown) + .3) if shown else .1
    titles = []
    for view in views:
        said = list(dict.fromkeys(flagged.get(view, [])))
        titles.append(TITLES[view] + "".join(f"\n{t}" for t in said[:2]) + ("\n..." if len(said) > 2 else ""))
    # Each row gets the room its own titles need, in inches, so that none is cut off or covers a picture
    above = [.2 + .17 * max(t.count("\n") + 1 for t in titles[r * cols:(r + 1) * cols]) for r in range(rows)]
    wide = width - .2
    tall = wide * h / w
    height = sum(above) + rows * tall + below
    out, axes = plt.subplots(rows, cols, figsize=(width * cols, height), squeeze=False)
    out.set_layout_engine("none")                      # also when the style asks for one
    for k, ax in enumerate(axes.flat):
        r, c = divmod(k, cols)
        bottom = height - sum(above[:r + 1]) - (r + 1) * tall
        ax.set_position([(c * width + .1) / (width * cols), bottom / height, wide / (width * cols), tall / height])
        ax.axis("off")
    flat, at = _distinct_colors(rgb.reshape(-1, 3))
    for ax, view, title in zip(axes.flat, views, titles):
        seen = lab_to_rgb(rgb_to_lab(flat) * [1, 0, 0]) if view == "grey" else see_as(flat, view)
        ax.imshow(np.clip(seen, 0, 255).astype(np.uint8)[at].reshape(h, w, 3))
        ax.set_title(title, fontsize=10, pad=6, color="#c0002a" if flagged.get(view) else "black")
    if shown:
        out.text(.01, .01, "\n".join(shown), fontsize=9, family="monospace", va="bottom",
                 color="#c0002a" if failures else "black")
    return out


# ---------------------------------------------------------------- reading a figure's colors

ON_FILL = "readable as text on its fill"
BEHIND = "readable as text on what is behind it"       # for text that is not on its plot's own page
MARK_SIZE = 100                                        # scatter markers up to this size (points squared) are marks
OUTLINE = .5                                           # an outline counts if it shows this much, in points, on each side
MANY = 20                                              # more colors than this in one collection are shades of one thing
SAME = .01                                             # a color this close to one of a colormap is taken from it


class FigureCheck(dict):
    """{rule: passed} for every color in a figure, as check() judges a set, with:

    worst       {rule: (first, second, margin)} or (color, margin), as for a set; for the rules of a map,
                places on it from 0 to 1 instead of colors
    failures    {rule: [...]} for the rules that fail: every pair or color that fails, the worst first
    colors      {name: (hex code, use)}: what was read, named by the artist's label or by the hex code
    maps        the colormaps of images and colored scatter plots, each also checked
    page        the page color

    A figure with plots on several page colors gives {page: FigureCheck}. Each is true only if all in it passes, so
    all(wada.check(fig).values()) says whether everything does, for one page or several.
    """

    def __bool__(self):
        return all(self.values())

    def __repr__(self):
        from .sets import failing
        rows = []
        for rule, ok in self.items():
            rows += ([f"pass  {rule}{_at(self.worst[rule], rule, self)}"] if ok else
                     failing(self.failures[rule], lambda w: f"FAIL  {rule}{_at(w, rule, self)}"))
        read = ", ".join(f"{k} ({u})" for k, (h, u) in self.colors.items())
        return "\n".join(rows + [f"colors: {read}", f"page: {self.page}"])


def _at(w, rule="", result=None):
    """What a rule's worst entry says, for its line in a report."""
    from .colormaps import _where
    from .sets import measured
    if isinstance(w[0], float) or not np.isfinite(w[-1]):
        return _where(w)
    return f": {' and '.join(map(str, w[:-1]))}, {measured(rule, w[-1], getattr(result, 'page', '#ffffff'), getattr(result, '_needs', None))}"


def _solid(rgba):
    """The hex code of a matplotlib color, whatever its transparency."""
    return to_hex(np.asarray(rgba[:3], float) * 255)


def _key(rgba):
    """What says which _Form a color belongs to: (its solid color, its alpha)."""
    return _solid(rgba), round(float(rgba[3]), 3)


def _blend(rgba, page):
    """A matplotlib color, 0 to 1 with alpha, as it shows on the page: a hex code."""
    rgba = np.asarray(rgba, float)
    alpha = rgba[3] if len(rgba) > 3 else 1.
    return to_hex(rgba[:3] * 255 * alpha + from_hex(page) * (1 - alpha))


def _own_color(c):
    """Whether contours were given a color of their own, contour(colors=ink), rather than a colormap:
    matplotlib keeps it as one all the same. Filled contours of several colors are a map of classes."""
    from matplotlib.contour import ContourSet
    return (isinstance(c, ContourSet) and c.colors is not None
            and not (c.filled and len(np.unique(c.get_facecolor(), axis=0)) > 1))


def _is_guide(line, ax):
    """Whether a line is axhline() or axvline() without a label: a gridline drawn by hand."""
    # the same transform, not an equal one: on axes from 0 to 1 that of the data is equal to it
    across = (ax.get_xaxis_transform(which="grid"), ax.get_yaxis_transform(which="grid"))
    return str(line.get_label() or "_").startswith("_") and any(line.get_transform() is t for t in across)


def _outlines(artist, width=0, edge=None):
    """The colors drawn around a mark, ((red, green, blue, alpha), ...): its edge, `width` points wide,
    and the strokes beneath it, patheffects.withStroke(), where they show around it."""
    from matplotlib.colors import to_rgba
    from matplotlib.patheffects import Stroke
    out = [to_rgba(edge)] if edge is not None and width >= OUTLINE else []
    for effect in artist.get_path_effects() or ():
        pen = getattr(effect, "_gc", {})
        if isinstance(effect, Stroke) and "foreground" in pen and pen.get("linewidth", 0) >= width + 2 * OUTLINE:
            rgba = to_rgba(pen["foreground"])
            out.append((*rgba[:3], pen.get("alpha") or rgba[3]))
    return tuple(tuple(round(float(x), 4) for x in c) for c in out if c[3] > 0)


def _cells(ax):
    """The cells of the tables in a plot, as (table, cell)."""
    return [(t, c) for t in ax.tables if t.get_visible() for c in t.get_celld().values() if c.get_visible()]


def _fills(ax, page):
    """The fills drawn on some axes, as (place in the drawing order, hit, box): hit(x, y) is the color
    there, in pixels, or None, and box the pixels it lies in, if known."""
    from matplotlib.collections import LineCollection
    order = {id(a): i for i, a in enumerate(ax.get_children())}
    inside = lambda a, x, y: not a.get_clip_on() or ax.bbox.contains(x, y)

    def on_patch(p):
        return lambda x, y: p.get_facecolor() if inside(p, x, y) and p.contains_point((x, y)) else None

    def on_collection(c):
        shapes = []                                    # made when first asked for

        def hit(x, y):
            if not inside(c, x, y):
                return None
            if not shapes:
                shapes.append(_Shapes(c))
            top, colors = shapes[0].top(x, y), c.get_facecolor()
            return colors[top % len(colors)] if top is not None and len(colors) else None
        return hit

    out = []
    for p in ax.patches:
        if p.get_visible() and p.get_fill():
            out.append(((p.get_zorder(), order.get(id(p), 0)), on_patch(p), p.get_path().get_extents(p.get_transform())))
    for t, p in _cells(ax):
        if p.get_fill():
            out.append(((t.get_zorder(), order.get(id(t), 0)), on_patch(p), p.get_path().get_extents(p.get_transform())))
    for c in ax.collections:
        if c.get_visible() and not isinstance(c, LineCollection):
            out.append(((c.get_zorder(), order.get(id(c), 0)), on_collection(c), None))
    return _Fills(sorted(out, key=lambda f: f[0]))


class _Fills(list):
    """What _fills() finds, with the boxes as a table, so that the few fills at a place are found at once."""

    def __init__(self, fills):
        super().__init__(fills)
        self.boxes = np.array([(-np.inf, -np.inf, np.inf, np.inf) if box is None else box.extents for _, _, box in fills]).reshape(-1, 4)

    def near(self, x, y):
        b = self.boxes
        return [self[i] for i in np.flatnonzero((b[:, 0] <= x) & (x <= b[:, 2]) & (b[:, 1] <= y) & (y <= b[:, 3]))]


class _Shapes:
    """The shapes of a collection. matplotlib's own contains() tests every one of them, which takes a quarter of a second for
    25,000 points; here, only those whose box holds the place are tested, from the top down."""

    def __init__(self, c):
        c.axes.viewLim                                 # brings the limits up to date, as contains() does
        self.master, turn, offsets, self.paths = c._prepare_points()
        self.n = max(len(self.paths), len(offsets)) if len(self.paths) else 0
        self.turns = np.asarray(c.get_transforms(), float).reshape(-1, 3, 3)[:self.n]
        self.offsets, k = turn.transform(offsets) if len(offsets) else np.zeros((0, 2)), np.arange(self.n)
        if not self.n:
            return
        ends = np.array([(*np.fmin.reduce(p.vertices), *np.fmax.reduce(p.vertices)) if len(p.vertices) else [np.nan] * 4 for p in self.paths])
        corners = np.stack([ends[:, [0, 1]], ends[:, [0, 3]], ends[:, [2, 1]], ends[:, [2, 3]]], 1)            # (paths, 4, 2)
        turns = self.master.get_matrix() @ (self.turns if len(self.turns) else np.eye(3)[None])
        if len(self.paths) == 1 and len(turns) == 1:
            box = corners[0] @ turns[0, :2, :2].T + turns[0, :2, 2]
            low, high = box.min(0)[None], box.max(0)[None]
        else:
            t = turns[k % len(turns)]
            box = np.einsum("nij,nkj->nki", t[:, :2, :2], corners[k % len(self.paths)]) + t[:, None, :2, 2]
            low, high = box.min(1), box.max(1)
        at = self.offsets[k % len(self.offsets)] if len(self.offsets) else 0
        self.low, self.high = np.broadcast_to(low + at, (self.n, 2)), np.broadcast_to(high + at, (self.n, 2))

    def top(self, x, y):
        """The place in the collection of the highest shape at a pixel, or None."""
        from matplotlib.transforms import Affine2D
        if not self.n:
            return None
        for i in np.flatnonzero((self.low[:, 0] <= x) & (x <= self.high[:, 0]) & (self.low[:, 1] <= y) & (y <= self.high[:, 1]))[::-1]:
            m = self.master.get_matrix() @ (self.turns[i % len(self.turns)] if len(self.turns) else np.eye(3))
            if len(self.offsets):
                m[:2, 2] += self.offsets[i % len(self.offsets)]
            if self.paths[i % len(self.paths)].contains_point((x, y), Affine2D(m)):
                return int(i)
        return None


def _grounds(text, place, fills, page, behind):
    """What a text is read on, at its middle and near both its ends: {(color, the fill's own color)}, where
    anything but a fill is (color, None). behind(x, y) is the color beneath the plot's fills, None if not known."""
    from matplotlib.text import Text
    box = Text.get_window_extent(text)                 # an annotation's own also holds its arrow
    turn = np.radians(text.get_rotation())
    out = set()
    for part in (-.4, 0, .4):
        x = (box.x0 + box.x1) / 2 + part * box.width * np.cos(turn)
        y = (box.y0 + box.y1) / 2 + part * box.height * np.sin(turn)
        base = ground = behind(x, y)
        if base is None:                               # on a map or a picture: text_color()'s matter
            continue
        fill = None
        for at, hit, _ in fills.near(x, y) if fills else ():      # from the lowest up: a pale one shows what is under it
            if at < place and (rgba := hit(x, y)) is not None and rgba[3] > 0:
                ground, fill = _blend(rgba, ground), _blend(rgba, page)
        out.add((ground, fill if ground != base else None))
    return out


class _Behind:
    """What is seen behind a plot, or at a place, in a figure that is laid out. A plot's background is drawn over
    what lies beneath it, but there is none with axis("off") or the frame off, nor for the second axes of twinx(),
    which are seen on the first. In 3D it is always drawn. A colorbar covers its own."""

    def __init__(self, figure, page="#ffffff"):
        from matplotlib.colors import to_rgba
        self.axes, self.around, self.figures = [], {}, {}          # every plot, as drawn; {plot: the one it is in}

        def within(ax, outer=None):
            if ax.get_visible():
                self.axes.append(ax)
                self.around[ax] = outer
                for a in sorted(ax.child_axes, key=lambda a: a.get_zorder()):
                    within(a, ax)

        def color(fig, page):
            self.figures[fig] = page = _blend(to_rgba(fig.get_facecolor()), page)
            for part in fig.subfigs:
                color(part, page)

        color(figure, page)
        for ax in sorted(figure.axes, key=lambda a: a.get_zorder()):
            within(ax)
        self.place, self.known, self.boxes, self.reach = {a: i for i, a in enumerate(self.axes)}, {}, None, None

    def _once(self, what, ax, find):
        if (what, ax) not in self.known:
            self.known[what, ax] = find()
        return self.known[what, ax]

    def recolored(self):
        """Forget the pages: the background of a plot has a new color if it had that of a mark."""
        self.known = {k: found for k, found in self.known.items() if k[0] != "page"}

    def fills(self, ax):
        return self._once("fills", ax, lambda: _fills(ax, None))

    def holds_map(self, ax):
        return self._once("map", ax, lambda: _holds_map(ax))

    def _lay_out(self):
        """The box of each plot, and that of its background, which is not always the same."""
        if self.boxes is None:
            self.boxes = np.array([a.bbox.extents for a in self.axes]).reshape(-1, 4)
            back = np.array([a.patch.get_path().get_extents(a.patch.get_transform()).extents for a in self.axes]).reshape(-1, 4)
            pad = np.array([1 + a.patch.get_linewidth() for a in self.axes])[:, None]
            self.reach = np.hstack([np.fmin(self.boxes[:, :2], back[:, :2]) - pad, np.fmax(self.boxes[:, 2:], back[:, 2:]) + pad])

    def _drawn(self, ax):
        return (ax.patch.get_visible() and (ax.name == "3d" or ax.axison and ax.get_frame_on())
                and key_of(ax) is None)

    def page(self, ax):
        """The color that what is drawn in a plot is seen on."""
        return self._once("page", ax, lambda: self._page(ax))

    def _page(self, ax):
        from matplotlib.colors import to_rgba
        bar, outer = key_of(ax), self.around[ax]
        plot = getattr(bar.mappable, "axes", None) if bar is not None else None
        if plot in self.around:                        # a colorbar is judged where its map is
            return self.page(plot)
        if outer is not None and min(ax.bbox.width, ax.bbox.height) < 1:    # secondary_xaxis() is only an axis
            return self.page(outer)
        self._lay_out()
        k, page = self.place[ax], self.figures[ax.figure]
        b, here = self.boxes[:k + 1], self.boxes[k]
        around = (b[:, 0] <= here[0] + 1) & (b[:, 1] <= here[1] + 1) & (b[:, 2] >= here[2] - 1) & (b[:, 3] >= here[3] - 1)
        around[k] = True
        for i in np.flatnonzero(around):
            if self._drawn(self.axes[i]):
                page = _blend(to_rgba(self.axes[i].get_facecolor()), page)
        return page

    def at(self, owner, x, y):
        """The color at a place, in pixels, beneath what is drawn in a plot, or on a figure itself; None on a map or
        a picture, whose color there is not known."""
        from matplotlib.colors import to_rgba
        self._lay_out()
        color = self.figures[owner.figure if owner in self.around else owner]
        b = self.reach[:self.place[owner] + 1 if owner in self.around else None]
        for i in np.flatnonzero((b[:, 0] <= x) & (x <= b[:, 2]) & (b[:, 1] <= y) & (y <= b[:, 3])):
            a = self.axes[i]
            if self._drawn(a) and a.patch.contains_point((x, y)):
                rgba = to_rgba(a.get_facecolor())
                color = _blend(rgba, color) if color else _blend(rgba, "#ffffff") if rgba[3] == 1 else None
            if not a.bbox.contains(x, y):              # looking through the fills of a large plot is slow
                continue
            if self.holds_map(a):
                color = None
            elif color and a is not owner:             # its own fills are up to _grounds(), as some are above the text
                for _, hit, _ in self.fills(a).near(x, y):
                    if (rgba := hit(x, y)) is not None:
                        color = _blend(rgba, color)
        return color


def _holds_map(ax):
    """Whether a plot shows a map or a picture."""
    return key_of(ax) is not None or any(im.get_visible() for im in ax.images) or any(
        c.get_visible() and c.get_array() is not None and not _own_color(c) for c in ax.collections)


def _names(axis):
    """The first label that an axis really draws at its ticks: those beyond its ends, and on the side that shows
    none, exist too."""
    low, high = sorted(axis.get_view_interval())
    edge = 1e-9 * (high - low)
    for tick in axis.get_major_ticks():
        if low - edge <= tick.get_loc() <= high + edge:
            for t in (tick.label1, tick.label2):
                if t.get_visible() and t.get_text().strip():
                    return [t]
    return []


class _Form:
    """A color as it is drawn on a page: `solid`, at its transparency `alpha`, which makes it look like `shown`. One
    color can have several forms, such as a line and the see-through band around it."""

    def __init__(self, solid, alpha, shown):
        self.solid, self.alpha, self.shown, self.label = solid, alpha, shown, None
        self.uses, self.artists = set(), []
        self.plots, self.legends = set(), set()        # where it is seen: _meet() adds what lies on a plot, and the legends
        self.places = set()        # those of them where other colors have to differ from it
        self.copy = False          # only drawn beside a more solid form of its color, which says what it belongs to
        self.by_value = False      # a colorbar explains it
        self.on_page = False       # drawn on the page itself, not only on a map
        self.beneath = {}          # {(map, outlines, use): [the colors beneath it there, NaN for the page]}

    @property
    def use(self):
        return next(u for u in ("text", "lines", "areas", "guides") if u in self.uses)


def _faces_edges(c):
    """The face and the edge colors that a collection was given; 3D adds shading by depth to those that it draws."""
    from matplotlib.collections import Collection
    faces = Collection.get_facecolor(c)
    return faces, faces if isinstance(c._edgecolors, str) else Collection.get_edgecolor(c)


def _shades(c):
    """Whether the faces of a collection are shades of one thing that nothing names: a surface in 3D, lit from one side,
    or more than MANY colors."""
    from matplotlib.collections import PolyCollection
    rgb = np.unique(np.round(np.reshape(_faces_edges(c)[0], (-1, 4))[:, :3], 3), axis=0)
    hues = np.unique(np.round(rgb / np.maximum(np.linalg.norm(rgb, axis=1), 1e-9)[:, None], 2), axis=0)
    return len(rgb) > MANY or isinstance(c, PolyCollection) and hasattr(c, "do_3d_projection") and len(hues) < len(rgb)


def _along(paths, most=400):
    """Points spread evenly along some paths."""
    paths = [paths[i] for i in np.linspace(0, len(paths) - 1, min(len(paths), most // 2)).astype(int)]
    lines = [p for path in paths for p in path.to_polygons(closed_only=False) if len(p) > 1]
    steps = [np.r_[0, np.cumsum(np.nan_to_num(np.hypot(*np.diff(p, axis=0).T)))] for p in lines]
    total, out = sum(way[-1] for way in steps), [np.empty((0, 2))]
    for p, way in zip(lines, steps):
        n = max(2, round(most * way[-1] / max(total, 1e-9)))
        out.append(np.stack([np.interp((np.arange(n) + .5) / n * way[-1], way, x) for x in np.transpose(p)], 1))
    return np.concatenate(out)


def _marks(ax, page):
    """All that a plot draws besides texts and maps, as (artist, color, use, label, outlines, places): places() gives
    pixels that it covers."""
    from matplotlib.collections import LineCollection, PathCollection
    from matplotlib.colors import to_rgba
    from matplotlib.markers import MarkerStyle
    named = {id(a): k.get_label() for k in ax.containers for a in k.get_children()}      # bars and error bars
    label = lambda a: next((str(n) for n in (a.get_label(), named.get(id(a))) if n and not str(n).startswith("_")), None)
    draws = lambda what: not isinstance(what, (str, type(None))) or bool(what) and what.strip().lower() not in ("", "none")
    unseen = lambda rgba: rgba[3] == 0 or _blend(rgba, page) == page

    for line in ax.lines:
        if not line.get_visible():
            continue
        alpha, turn = line.get_alpha(), line.get_transform()
        if draws(line.get_linestyle()) and line.get_linewidth() > 0:
            yield (line, to_rgba(line.get_color(), alpha), "guides" if _is_guide(line, ax) else "lines", label(line),
                   _outlines(line, line.get_linewidth()), lambda: _along([turn.transform_path(line.get_path())]))
        if draws(line.get_marker()):                   # a marker such as "x" or a cap has no face, only an edge
            filled, width = MarkerStyle(line.get_marker()).is_filled(), line.get_markeredgewidth()
            face, edge = to_rgba(line.get_markerfacecolor() if filled else "none", alpha), to_rgba(line.get_markeredgecolor(), alpha)
            dots = lambda: turn.transform(line.get_xydata())
            if face[3] > 0:
                yield line, face, "lines", label(line), _outlines(line, width, edge), dots
            if unseen(face) and width > 0 and edge[3] > 0:
                yield line, edge, "lines", label(line), _outlines(line, width) + ((face,) if face[3] > 0 else ()), dots

    for c in ax.collections:
        own = _own_color(c)
        if not c.get_visible() or c.get_array() is not None and not own or _shades(c):
            continue
        faces, edges = _faces_edges(c)
        thin = isinstance(c, LineCollection) or own and not c.filled
        small = isinstance(c, PathCollection) and len(c.get_sizes()) and max(c.get_sizes()) <= MARK_SIZE
        parts = [np.zeros((1, 4)) if thin or not len(faces) else faces, edges if len(edges) else np.zeros((1, 4)),
                 np.reshape(c.get_linewidth(), (-1, 1)) if len(np.atleast_1d(c.get_linewidth())) else np.zeros((1, 1))]
        n = max(map(len, parts))
        each, first, which = np.unique(np.column_stack([p[np.arange(n) % len(p)] for p in parts]), axis=0, return_index=True,
                                       return_inverse=True)
        for k in np.argsort(first):
            face, edge, width = tuple(each[k, :4]), tuple(each[k, 4:8]), float(each[k, 8])

            def places():
                spots = np.ma.filled(np.ma.asarray(c.get_offsets(), float), np.nan)
                dots = len(spots) > 1 or spots.any()
                mine = np.flatnonzero(np.ravel(which)[np.arange(len(spots) if dots else len(c.get_paths())) % n] == k)
                return (c.get_offset_transform().transform(spots[mine]) if dots else
                        _along([c.get_transform().transform_path(c.get_paths()[i]) for i in mine]))
            if face[3] > 0:
                yield c, face, "lines" if small else "areas", label(c), _outlines(c, width, edge), places
            if edge[3] > 0 and width > 0 and (thin or isinstance(c, PathCollection) and unseen(face)):
                yield c, edge, "lines", label(c), _outlines(c, width) + ((face,) if face[3] > 0 else ()), places

    for p in ax.patches:
        if p.get_visible() and p.get_fill() and p.get_facecolor()[3] > 0:
            edge = p.get_edgecolor()
            yield (p, p.get_facecolor(), "areas", label(p), _outlines(p, p.get_linewidth() if edge[3] > 0 else 0, edge),
                   lambda: _along([p.get_transform().transform_path(p.get_path())]))

    for t, p in _cells(ax):                            # a grey cell, as in a header or every second row, is layout
        if p.get_fill() and p.get_facecolor()[3] > 0:
            grey = chroma(hex_to_lab([_solid(p.get_facecolor())]))[0] < HUED
            yield p, p.get_facecolor(), "guides" if grey else "areas", None, (), lambda: _along([p.get_transform().transform_path(p.get_path())])


class _Beneath:
    """What lies beneath the marks of a plot: its maps and pictures, drawn by themselves. `layers` has them as (place in
    the drawing order, artist, name), the lowest first."""

    def __init__(self, figure, ax, page, layers):
        self.figure, self.ax, self.page, self.layers, self.drawn = figure, ax, page, sorted(layers, key=lambda f: f[0]), {}

    def at(self, place, xy):
        """(name of the highest map below `place`, the colors at the pixels `xy`, NaN where there is only the page), or
        None if there is no map."""
        from matplotlib.backends.backend_agg import RendererAgg
        k = sum(at < place for at, _, _ in self.layers)
        xy = xy[np.isfinite(xy).all(1)] if k else xy
        x0, y0, x1, y1 = self.ax.bbox.extents
        inside = (x0 <= xy[:, 0]) & (xy[:, 0] <= x1) & (y0 <= xy[:, 1]) & (xy[:, 1] <= y1) if k else np.zeros(1, bool)
        if not inside.any():
            return None
        width, height = map(int, self.figure.bbox.size)
        if k not in self.drawn:
            sheet = RendererAgg(width, height, self.figure.dpi)
            for _, artist, _ in self.layers[:k]:
                artist.draw(sheet)
            self.drawn[k] = np.asarray(sheet.buffer_rgba()).copy()
        x, y = np.clip(xy[inside].astype(int), 0, [width - 1, height - 1]).T
        rgba = self.drawn[k][height - 1 - y, x].astype(float)
        share = rgba[:, 3:] / 255
        return self.layers[k - 1][2], np.where(share > 0, share * rgba[:, :3] + (1 - share) * from_hex(self.page), np.nan)


def _texts(behind):
    """Every text that can be read, once for each color that it lies on: (text, its color with alpha, what is behind it,
    the color of the fill that this is or None, the page of its plot)."""
    from matplotlib.colors import to_rgba
    from matplotlib.legend import Legend
    written = lambda t: t.get_visible() and t.get_text().strip()
    for owner in (*behind.axes, *behind.figures):
        page, fills, place = behind.figures.get(owner), (), lambda t: None
        if page is not None:                           # the texts of the figure itself; its title is one of them
            texts, legends = owner.texts, owner.legends
        else:
            page, order = behind.page(owner), {id(a): i for i, a in enumerate(owner.get_children())}
            place = lambda a: (a.get_zorder(), order.get(id(a), 0))
            shows = getattr(owner, "_axis3don", owner.axison)      # 3D has its own switch; axison is always off there
            sides = [a for a in (owner.xaxis, owner.yaxis) if shows and a.get_visible()]
            texts = [owner.title, owner._left_title, owner._right_title, *[a.label for a in sides],
                     *[t for a in sides for t in _names(a)], *[t for t in owner.texts if t.get_bbox_patch() is None]]
            legends = [a for a in owner.get_children() if isinstance(a, Legend)]
            inside = {c.get_text(): (*place(table), 1) for table, c in _cells(owner)}      # just above the cell
            texts, place = [*texts, *inside], lambda a, usual=place: inside[a] if a in inside else usual(a)
            fills = behind.fills(owner) if any(map(written, texts)) and not behind.holds_map(owner) else ()
        frames = {}
        for legend in legends:
            if legend.get_visible():
                frame = legend.get_frame().get_facecolor() if legend.get_frame_on() else (0, 0, 0, 0)
                frames.update(dict.fromkeys(legend.get_texts(), frame))
        for t in filter(written, [*texts, *frames]):
            rgba = to_rgba(t.get_color(), t.get_alpha())
            for ground, fill in _grounds(t, place(t), fills, page, lambda x, y: behind.at(owner, x, y)):
                if t in frames and frames[t][3] > 0:
                    ground, fill = _blend(frames[t], ground), None
                for halo in _outlines(t):              # a halo lies between a text and what is behind it
                    if halo[3] == 1 and _ratio(_blend(rgba, ground), _blend(halo, ground)) > _ratio(_blend(rgba, ground), ground):
                        ground, fill = _blend(halo, ground), None
                if rgba[3] > 0 and not (_blend(rgba, ground) == ground and _outlines(t)):
                    yield t, rgba, ground, fill, page


class _Found(dict):
    """What _read() gives, with the plots and places that it found: `behind`."""


def _read(figure, page="#ffffff", behind=None):
    """What is drawn, with `page` behind a see-through figure: {page: {"marks": {(solid color, alpha): _Form}, "inks":
    the same for texts, "maps": {name: cmap}, "labels": {(text color, what it is read on): the fill's color}, "behind":
    {(text color, what is behind it)}}}."""
    from matplotlib.collections import LineCollection
    from matplotlib.legend import Legend
    from matplotlib.patches import FancyArrowPatch
    if behind is None:
        figure.draw_without_rendering()                # puts texts, markers and plots where they will be
        behind = _Behind(figure, page)
    pages, legends, by_value = {}, [], []

    def form(kind, page, rgba, use, label=None, artist=None):
        f = pages[page][kind].setdefault(_key(rgba), _Form(*_key(rgba), _blend(rgba, page)))
        f.uses.add(use)
        f.artists.append(artist)
        f.label = f.label or label
        return f

    for owner in (*behind.axes, *behind.figures):
        page = behind.figures.get(owner) or behind.page(owner)
        here = pages.setdefault(page, {"marks": {}, "inks": {}, "maps": {}, "labels": {}, "behind": set()})
        legends += [a for a in owner.get_children() if isinstance(a, Legend) and a.get_visible()]
        if owner in behind.figures:
            continue
        # Only what is drawn above a map is on it: matplotlib draws by zorder, and in the order the artists were added
        # when the zorder is the same. A photo or a picture in full color has no map, though matplotlib gives it one
        order, layers, bar = {id(a): i for i, a in enumerate(owner.get_children())}, [], key_of(owner)
        place = lambda a: (a.get_zorder(), order.get(id(a), 0))
        shown = [(a, a.get_cmap() if np.ndim(a.get_array()) < 3 or a not in owner.images else None) for a in (*owner.images, *owner.collections)
                 if a.get_visible() and a.get_array() is not None and not _own_color(a)] if bar is None else [(None, bar.cmap)]
        for a, m in shown:                             # two maps can have one name, as matplotlib's own lists do
            name, k = m.name if m is not None else None, 2
            while name in here["maps"] and here["maps"][name] != m:
                name, k = f"{m.name} {k}", k + 1
            here["maps"] |= {name: m} if m is not None else {}
            layers += [(place(a), a, f"map {name}" if m is not None else "a picture")] if a is not None else []
        if bar is not None:                            # its pointed ends and dividers repeat the map's own colors
            if getattr(bar.mappable, "axes", None) is None:                # it belongs to no map that is drawn
                by_value.append(rgb_to_lab(np.asarray(bar.cmap(np.linspace(0, 1, 256)))[:, :3] * 255))
            continue
        # the arrowheads of streamplot() are patches, colored by value as their lines are
        flows = [rgb_to_lab(np.asarray(a.get_cmap()(np.linspace(0, 1, 256)))[:, :3] * 255) for a, _ in shown if isinstance(a, LineCollection)]
        beneath = _Beneath(figure, owner, page, layers)
        for artist, rgba, use, label, outlines, places in _marks(owner, page):
            if isinstance(artist, FancyArrowPatch) and any(distance(hex_to_lab([_solid(rgba)]), m).min() < SAME for m in flows):
                continue
            gap = _blend(rgba, page) == page           # in the page's color: a gap, unless a map is beneath it
            on = beneath.at(place(artist), places()) if layers and not (gap and use == "guides") else None
            if rgba[3] == 0 or gap and (on is None or np.isnan(on[1]).all()):
                continue
            outlines = tuple(c for c in outlines if _solid(c) != _solid(rgba))       # it goes where the color goes
            f = form("marks", page, rgba, use, label, artist)
            f.plots.add(owner)
            f.on_page |= not gap and (on is None or np.isnan(on[1][:, 0]).mean() > .05)
            if on is not None and np.isfinite(on[1]).any():
                f.beneath.setdefault((on[0], outlines, use), []).append(on[1][np.isfinite(on[1][:, 0])] if gap else on[1])
    for t, rgba, ground, fill, page in _texts(behind):
        if fill is not None:
            pages[page]["labels"][_blend(rgba, ground), ground] = fill
        elif ground != page:
            pages[page]["behind"].add((_blend(rgba, ground), ground))
        else:
            form("inks", page, rgba, "text")
    for here in pages.values():
        _meet(list(here["marks"].values()), legends, by_value)
        inks = []                                      # texts that look alike, #1a1c20 and black, are not compared
        for f in here["inks"].values():
            f.on_page = True
            if all(distance(*look(hex_to_lab([f.shown, g.shown]))) >= limits.DISTINCT for g in inks):
                f.places = {"the texts"}
                inks.append(f)
    out = _Found({p: here for p, here in pages.items() if here["marks"] or here["inks"] or here["maps"] or here["behind"]})
    out.behind = behind
    return out


def _meet(forms, legends, by_value):
    """Work out where the colors of one page have to differ: in each plot, together with those that lie on it, such as a
    second axis or an inset, and in each legend. The most solid form of a color stands for it there; the paler ones are
    its copies."""
    plots, named = list(dict.fromkeys(ax for f in forms for ax in f.plots)), {legend: _named_in(legend) for legend in legends}
    first = {ax: ax for ax in plots}
    for i, a in enumerate(plots):
        for b in plots[:i]:
            if min(a.bbox.x1, b.bbox.x1) - max(a.bbox.x0, b.bbox.x0) > 1 and min(a.bbox.y1, b.bbox.y1) - max(a.bbox.y0, b.bbox.y0) > 1:
                first = {ax: first[b] if to is first[a] else to for ax, to in first.items()}
    for f in forms:
        mine = {first[ax] for ax in f.plots}
        f.plots, f.legends = {ax for ax in plots if first[ax] in mine}, {legend for legend, solid in named.items() if f.solid in solid}
    for place in (*set(first.values()), *legends):
        mine = [f for f in forms if place in f.plots or place in f.legends]
        for solid in {f.solid for f in mine}:
            max((f for f in mine if f.solid == solid), key=lambda f: f.alpha).places.add(place)
    for f in forms:
        f.copy = not f.places
        f.by_value = any(distance(hex_to_lab([f.solid]), m).min() < SAME for m in by_value)
        f.places = set() if f.by_value else f.places


def _named_in(legend):
    """The solid colors of the symbols in a legend."""
    from matplotlib.collections import Collection
    from matplotlib.colors import to_rgba_array
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    out = set()
    for a in legend.findobj(lambda a: isinstance(a, (Line2D, Patch, Collection)) and a is not legend.get_frame()):
        for part in ("color", "markerfacecolor", "markeredgecolor") if isinstance(a, Line2D) else ("facecolor", "edgecolor"):
            out |= {_solid(c) for c in to_rgba_array(getattr(a, f"get_{part}")()) if c[3] > 0}
    return out


class _Drawn:
    """The rules for the colors of one page, as each of their forms shows there; as sets._Rules. Two colors are compared
    only where they meet, a copy only has to be seen on the page, and a mark on a map is judged by the cells beneath it.
    `of` says which color each form belongs to; without it, each is one of its own."""

    def __init__(self, forms, page, names=None, of=None, grey=False, colorblind=True, contrast=None, avoid=None, touching=None):
        from .compose import rgb_of
        from .sets import Each, _Rules, _rules
        n, names = len(forms), names or [f.shown for f in forms]
        self.of = np.arange(n) if of is None else np.asarray(of)
        self.alpha, self.page = np.array([[f.alpha] for f in forms]), from_hex(page)
        uses = ["guides" if f.copy else f.use for f in forms]
        clear = Each({i: rgb_of(avoid) for i, use in enumerate(uses) if use != "guides"}) if avoid is not None else None
        self.rules = _rules(page, dict(enumerate(uses)), grey, colorblind, clear or None,
                            {i: _floor(contrast, name, use) for i, (name, use) in enumerate(zip(names, uses))}, None, n)
        if touching is not None:
            from .sets import _Eased
            from .touching import eased
            self.rules = _Eased(self.rules, eased(names, touching))
        self.on_page = np.array([f.on_page for f in forms])
        self.met = np.array([[f.solid != g.solid and bool(f.places & g.places) for g in forms] for f in forms])
        self.plain, self.grey = _Rules(page, "any", grey, colorblind, None), grey
        self.maps = [(i, *key, np.concatenate(cells)) for i, f in enumerate(forms) for key, cells in f.beneath.items()]
        self.maps = [self._beneath(*entry) for entry in self.maps]
        self.least = {}            # {rule: the margins that forms have to reach}, where give_up() lowered them

    def _forms(self, rgb, which):
        """These versions of colors as the forms `which` show them on the page."""
        return self.alpha[which] * rgb + (1 - self.alpha[which]) * self.page

    def _eased(self, rule, m, form):
        return m / self.least[rule][form] if rule in self.least else m

    def _views(self, rgb, need):
        """As sets._Rules._views(), with the view in grey if that is asked."""
        flat = np.reshape(rgb, (-1, 3))
        views = self.plain._views(flat, need) + ([rgb_to_lab(flat)[:, :1] / (limits.GREY * self.grey)] if self.grey else [])
        return [v.reshape(*np.shape(rgb)[:-1], -1) for v in views]

    def _beneath(self, i, name, outlines, use, cells, most=100):
        """What judges the form `i` on the cells beneath it: at most the share LOST of it may look like them."""
        cells = cells[np.linspace(0, len(cells) - 1, min(len(cells), most)).astype(int)]
        on, need = np.isfinite(cells[:, 0]), None if use == "lines" else limits.FROM_PAGE
        lost, cells = int(limits.LOST * len(cells)), cells[on]
        theirs = self._views(cells, need)
        helped = [np.zeros(len(cells)) for _ in theirs]
        for c in outlines:
            beside = self._views(np.array(c[:3]) * 255 * c[3] + cells * (1 - c[3]), need)
            helped = [np.maximum(h, np.linalg.norm(a - b, axis=-1)) for h, a, b in zip(helped, beside, theirs)]
        return i, name, cells, theirs, helped, need, lost

    def on_map(self, entry, rgb):
        """For each kind of vision, how well these versions of a mark on a map, (k, 3), stand out from what is beneath
        it."""
        i, _, cells, theirs, helped, need, lost = entry
        a = self.alpha[i, 0]
        seen = self._views(rgb[:, None] if a == 1 else a * rgb[:, None] + (1 - a) * cells[None], need)
        far = [np.maximum(np.linalg.norm(mine - cell[None], axis=-1), beside) for mine, cell, beside in zip(seen, theirs, helped)]
        return [np.partition(f, lost, axis=1)[:, lost] if lost < len(cells) else np.full(len(rgb), np.inf) for f in far]

    def give_up(self, start, now, free, far):
        """Lower the limits that no change can meet, and say if there were any: a mark that gets lost on its map also in
        its new color is no longer judged there, and what a see-through form broke at the `start` only has to stay about
        as it was, if its color still fails or moved too `far`: then its transparency is to blame."""
        with_maps = len(self.maps)
        self.maps = [m for m in self.maps if not free[self.of[m[0]]] or min(x.min() for x in self.on_map(m, now[self.of[m[0]]][None])) >= 1]
        fails = [(m < 1).any(1) for m in self.pairs(now).values()] + [m < 1 for m in self.singles(now).values()]
        pale = (self.alpha[:, 0] < 1) & (free & np.any([far, *fails], 0))[self.of]
        shown, new = self._forms(start[self.of], np.arange(len(self.of))), len(self.maps) < with_maps
        for judge, which in ((self.rules.pairs, self.met & (pale[:, None] | pale)), (self.rules.singles, self.on_page & pale)):
            for rule, m in [*judge(shown).items(), *judge(shown, split=True).items()]:
                least = self.least.get(rule, np.ones(m.shape))
                new |= bool((which & (m < least)).any())
                self.least[rule] = np.where(which, np.clip(.95 * m, 1e-3, least), least)
        return new

    def pairs(self, rgb, rows=None, who=None, split=False):
        rows, who = (rgb, np.arange(len(rgb))) if rows is None else (rows, who)
        row, form = np.nonzero(who[:, None] == self.of[None])
        shown, versions = self._forms(rgb[self.of], np.arange(len(self.of))), self._forms(rows[row], form)
        out = {}
        for rule, m in self.rules.pairs(shown, versions, form, split).items():
            out[rule] = np.full((len(who), len(rgb)), np.inf)
            np.minimum.at(out[rule], (row[:, None], self.of[None]), np.where(self.met[form], self._eased(rule, m, form), np.inf))
        return out

    def singles(self, rgb, report=True, who=None, split=False):
        who = np.arange(len(rgb)) if who is None else who
        row, form = np.nonzero(who[:, None] == self.of[None])
        out = {}

        def add(rule, at, margins):
            np.minimum.at(out.setdefault(rule, np.full(len(rgb), np.inf)), at, margins)
        for rule, m in self.rules.singles(self._forms(rgb[row], form), report, form, split).items():
            add(rule, row, m if rule.startswith("unlike the heatmap") else np.where(self.on_page[form], self._eased(rule, m, form), np.inf))
        for entry in self.maps:
            if len(at := np.flatnonzero(form == entry[0])):
                for k, m in enumerate(self.on_map(entry, rgb[row[at]])):
                    rule = f"marks on {entry[1]}: stand out from the cells beneath" + " in grey" * (k == len(self.plain.visions))
                    add(f"{rule} {k}" if split else rule, row[at], m)
        return out


def _floor(contrast, name, use):
    """What contrast= asks of one color, or None if its use decides. It can ask more of a text than the use does, not
    less, and nothing of guides."""
    need = contrast.get(name, contrast.get("rest")) if isinstance(contrast, dict) else contrast
    return None if use == "guides" or use == "text" and need is not None and need <= TEXT_CONTRAST else need


def _shared_with_maps(maps):
    """Colors of a map of separate groups, such as the bar beside a heatmap, that look like a color of another
    map: [(color, name of that map)]. Greys have no hue that could be taken for a value."""
    from .color import chroma
    from .compose import rgb_of
    from .relations import NEUTRAL
    from .roles import clearance
    from .sets import is_set, read
    groups = {k: m for k, m in maps.items() if is_set(m) and not m.name.endswith("_bins")}
    out = []
    for m in groups.values():
        hexes = [h for h in dict.fromkeys(read(m)[1]) if chroma(hex_to_lab([h]))[0] >= NEUTRAL]
        for name, other in maps.items():
            if name not in groups and hexes:
                far = clearance(hexes, rgb_of(other), by=limits)  # as check(colors, avoid=map) reads it
                out += [(h, name) for h, f in zip(hexes, far) if f < 1]
    return list(dict.fromkeys(out))


def check_figure(figure, grey=False, colorblind=True, contrast=None, background=None, touching=None,
                 names=None, behind=None):
    """check() for a matplotlib figure; see there. `behind` says where things are if that is known."""
    import warnings
    from matplotlib.colors import to_rgba
    from . import library
    from .colormaps import check
    from .sets import report
    page = "#ffffff" if background is None else library._background(background)
    if background is not None and to_rgba(figure.get_facecolor())[3] == 1 and _blend(figure.get_facecolor(), page) != page:
        warnings.warn(f"the figure has a page of its own, {_blend(figure.get_facecolor(), page)}, and is checked on that, not on "
                      f"{page}. For a figure saved with transparent=True, first make it see-through: "
                      "fig.patch.set_alpha(0), and ax.patch.set_alpha(0) for each plot", stacklevel=3)
    given = names if names is not None else touching if hasattr(touching, "families") else None
    out, every, by_hue = {}, {}, []
    for page, found in _read(figure, page, behind).items():
        every.update(found["maps"])
        named, need = _called(found, given, page), _floor(contrast, None, "text") or TEXT_CONTRAST
        result = out[page] = FigureCheck()
        result.page, result.maps, result.worst, result.failures = page, dict(found["maps"]), {}, {}
        result.colors, result._named = {name: (f.shown, f.use) for name, f in named.items()}, named
        result._needs = {ON_FILL: need, BEHIND: need}

        def add(rule, ok, worst, failures=()):
            if rule not in result or worst[-1] < result.worst[rule][-1]:
                result.worst[rule] = worst
            result[rule] = result.get(rule, True) and ok
            if failures:
                result.failures[rule] = sorted([*result.failures.get(rule, []), *failures], key=lambda w: w[-1])

        for texts in (False, True):
            mine = {name: f for name, f in named.items() if (f.use == "text") == texts}
            if mine:
                rules = _Drawn(list(mine.values()), page, list(mine), None, grey, colorblind, contrast, None,
                               None if texts else _drawn_groups(touching, mine, page))
                got = report(list(mine), [f.solid for f in mine.values()], rules, page)
                for rule, ok in got.items():
                    add(rule, ok, got.worst[rule], got.failures.get(rule, ()))
        called = {f.shown: name for name, f in named.items()}
        for rule, texts in ((ON_FILL, {(text, called.get(fill, fill), ground) for (text, ground), fill in found["labels"].items()}),
                            (BEHIND, {(text, ground, ground) for text, ground in found["behind"]})):
            for text, on, ground in sorted(texts):
                margin = _ratio(text, ground) / need
                w = text, on, round(float(margin), 3)
                add(rule, bool(margin >= 1), w, [w] if margin < 1 else ())
                if rule == BEHIND and text not in called:
                    result.colors[text] = text, "text"
        for name, cmap in found["maps"].items():
            c = check(cmap, colorblind=colorblind)
            if colorblind and "constant lightness" in c:
                by_hue.append((name, c.type == "cyclic"))
            for rule, ok in c.items():
                add(f"map {name}: {rule}", ok, c.worst[rule], getattr(c, "failures", {}).get(rule, () if ok else [c.worst[rule]]))
    if by_hue:
        from .level import HUE_ALONE, QUIET, RING_ALONE
        for ring, text in ((False, HUE_ALONE), (True, RING_ALONE)):
            if names := dict.fromkeys(name for name, cyclic in by_hue if cyclic == ring):
                warnings.warn(f"{', '.join(names)}: {text}{QUIET}", stacklevel=3)
    if shared := _shared_with_maps(every):
        said = ", ".join(f"{h} looks like a color of the map {name}" for h, name in shared[:3]) + (", ..." if len(shared) > 3 else "")
        warnings.warn(f"{said}. That is fine if labels keep groups and values apart. If a reader could take a group for a value, "
                      "give the groups other colors, or the heatmap other hues with heatmap(z, avoid=colors)", stacklevel=3)
    for text in (_scales_differ(figure), *_mixtures(figure, out), _hairlines(figure, out)):
        if text:
            warnings.warn(text, stacklevel=3)
    if not out:
        raise ValueError("no colors to check in the figure: it has no lines, marks, fills, text or images with a colormap. A picture in "
                         "full color, such as a photo or merged microscopy channels, has none, and channels() has its own report; preview() shows how readers see it")
    return out[next(iter(out))] if len(out) == 1 else out


def _called(found, given, page):
    """{name: _Form} of what was read: by their labels in the figure, then those in names=, else their hex codes."""
    said, out = _given_names(given, page), {}
    for f in (*sorted(found["marks"].values(), key=lambda f: f.copy), *found["inks"].values()):
        given = None if f.copy else said.get(f.solid) or said.get(f.shown)
        names = f.label, given, f.shown, f"{'text in ' * (f.use == 'text')}{f.solid}, alpha {f.alpha:g}"
        if f.use == "text":
            names = given, f.shown, f"text in {f.shown}", names[-1]
        out[next(n for n in names if n and n not in out)] = f
    return out


def _given_names(names, page):
    """{hex code: name} for names=, from {name: color} or a palette, which knows its colors on each page."""
    from . import library
    if names is None:
        return {}
    if hasattr(names, "families"):
        if page in map(library._background, names.pages):
            names = names.on(page)
        names = names.colors
    if not isinstance(names, dict):
        raise ValueError("names gives colors their names in the report: {name: color}, or a palette")
    return {library.color(c): str(n) for n, c in reversed(names.items())}


def _scales_differ(figure):
    """A warning if plots share a colormap but not its limits, and some have no colorbar that says so: the same color
    then means another value in each."""
    from matplotlib.colors import to_hex
    from .sets import is_set
    shown, bars = {}, set()
    key = lambda m: (type(m.norm).__name__, *(None if v is None else f"{v:.6g}" for v in (m.norm.vmin, m.norm.vmax)),
                     *(f"{b:.6g}" for b in getattr(m.norm, "boundaries", ())))
    for k, ax in enumerate(figure.get_axes()):
        if key_of(ax) is not None:
            bars.add(key(key_of(ax).mappable))
            continue
        for m in (*ax.images, *ax.collections):
            if (m.get_visible() and m.get_array() is not None and not (m in ax.images and np.ndim(m.get_array()) != 2)
                    and not _own_color(m) and (m.get_cmap().name.endswith("_bins") or not is_set(m.get_cmap()))):
                look = tuple(to_hex(c) for c in m.get_cmap()(np.linspace(0, 1, 9)))
                shown.setdefault(look, {}).setdefault(key(m), ax.get_title().strip() or f"plot {k + 1}")
    for scales in shown.values():
        alone = [k for k in scales if k not in bars]
        if len(scales) > 1 and alone:
            a = alone[0]
            b = next(k for k in scales if k != a)
            said = lambda k: f"{scales[k]!r} ({float(k[1]):.3g} to {float(k[2]):.3g})"
            return (f"{said(a)} and {said(b)} use the same colormap on different scales, and not each has a colorbar, so the same "
                    "color means another value in each. One scale for all: look = heatmap([z1, z2, ...]), then imshow(z1, **look). "
                    "Or give each its colorbar")
    return None


FEW_SHAPES = 40      # bands and bars overlap as shapes; a collection of more than this is points or a map


def _mixtures(figure, results):
    """Warnings for see-through fills that overlap in a color that looks like that of another group in their plot, or in a
    legend that names both. A fill with a line or a solid outline in its own color is none of them: that can be followed."""
    from matplotlib.colors import to_rgba
    from .roles import clearance
    out = []
    for ax, page in ((ax, page) for ax, page in _pages_of(figure, results)):
        groups = {}                                     # {(red, green, blue, alpha): [place, shapes]}
        lines = {_solid(to_rgba(line.get_color())) for line in ax.lines if line.get_visible()}
        lines |= {_solid(e) for a in (*ax.collections, *ax.patches) for e in _solid_edges(a)}
        for a in (*ax.collections, *ax.patches):
            many = hasattr(a, "get_paths")
            faces = np.atleast_2d(a.get_facecolor()) if a.get_visible() and (many or a.get_fill()) else np.empty((0, 4))
            if len(faces) != 1 or many and (a.get_array() is not None or len(a.get_paths()) > FEW_SHAPES or
                                            type(a).__name__ in ("PathCollection", "LineCollection")) or faces[0][3] == 0 or _solid(faces[0]) in lines:
                continue
            turn = a.get_transform()
            paths = [turn.transform_path(p) for p in (a.get_paths() if many else [a.get_path()])]
            groups.setdefault(tuple(faces[0]), [a.get_zorder(), []])[1].extend(paths[:FEW_SHAPES])
        forms = {n: f for n, f in results[page]._named.items() if f.use in ("areas", "lines")}
        shown, each = {f.shown: n for n, f in forms.items()}, sorted(groups.items(), key=lambda g: g[1][0])
        legends = lambda rgba: next((f.legends for f in forms.values() if f.solid == _solid(rgba)), set())
        for i, (low, (_, under)) in enumerate(each):
            for high, (_, over) in each[i + 1:]:
                if high[3] == 1 or not _overlap(under, over):
                    continue
                a, b, both = _blend(low, page), _blend(high, page), legends(low) & legends(high)
                mixed = _blend(high, a)
                others = list(dict.fromkeys(f.shown for f in forms.values() if f.shown not in (a, b) and (ax in f.plots or f.legends & both)))
                if not others or a == b:
                    continue
                far = [clearance([mixed], np.array([from_hex(h)]), by=limits)[0] for h in others]
                if min(far) < 1:
                    like = others[int(np.argmin(far))]
                    out.append(f"where the see-through fills {shown.get(a, a)!r} and {shown.get(b, b)!r} overlap, they mix to {mixed}, which "
                               f"looks like {shown[like]!r}. Give each fill a solid outline in its own color, or use solid bands, tint(color)")
    return list(dict.fromkeys(out))[:3]


def _solid_edges(shape):
    """The colors of a shape's outline, if it is solid while the shape is empty or see-through."""
    if not shape.get_visible() or not np.max(shape.get_linewidth(), initial=0):
        return []
    edges, faces = np.atleast_2d(shape.get_edgecolor()), np.atleast_2d(shape.get_facecolor())
    inside = faces[:, 3].max(initial=0) if not hasattr(shape, "get_fill") or shape.get_fill() else 0
    return [e for e in edges if len(e) == 4 and e[3] == 1 > inside]


def _overlap(one, other):
    """Whether any two shapes, in pixels, share more than an edge."""
    for p in one:
        a = p.get_extents()
        for q in other:
            b = q.get_extents()
            if min(a.x1, b.x1) - max(a.x0, b.x0) > 1 and min(a.y1, b.y1) - max(a.y0, b.y0) > 1 and p.intersects_path(q, filled=True):
                return True
    return False


def _pages_of(figure, results):
    """(axes, page) for the plots whose page was checked."""
    behind = _Behind(figure, next(iter(results), "#ffffff"))
    return [(ax, page) for ax in behind.axes if (page := behind.page(ax)) in results]


HAIRLINE = .75       # points; the limits were measured with marks far larger than this


def _hairlines(figure, results):
    """A warning for lines so thin that their hue is hard to see, whatever their color, if they are in one plot or legend."""
    from matplotlib.colors import to_rgba
    from .color import chroma
    from .relations import NEUTRAL
    thin, solid = {}, set()
    for ax, page in _pages_of(figure, results):
        forms = {(f.solid, f.alpha): (n, f) for n, f in results[page]._named.items() if f.use != "text"}
        for line in ax.lines:
            if line.get_visible() and line.get_linestyle() not in ("None", "none", "", " ") and not _is_guide(line, ax):
                rgba = to_rgba(line.get_color(), line.get_alpha())
                h = _blend(rgba, page)
                if line.get_linewidth() >= HAIRLINE or line.get_marker() not in (None, "None", "none", "", " "):
                    solid.add(h)
                elif line.get_linewidth() > 0 and _key(rgba) in forms and chroma(hex_to_lab([h]))[0] >= NEUTRAL:
                    thin[page, h] = *forms[_key(rgba)], line.get_linewidth()
    thin = {k: v for k, v in thin.items() if k[1] not in solid}
    thin = [(n, width) for n, f, width in thin.values()         # a line that is alone has nothing to be told from
            if any(f.solid != g.solid and (f.plots & g.plots or f.legends & g.legends) for _, g, _ in thin.values())]
    if not thin:
        return None
    return (f"{', '.join(repr(n) for n, _ in thin[:3])}{', ...' if len(thin) > 3 else ''} are only {min(w for _, w in thin):g} pt thin, where "
            "hues are hard to see whatever the color, and the checks do not count that. Use 1 pt or more, or labels")


def _drawn_groups(touching, named, page):
    """`touching` for the groups that the figure shows, under the names it has for them, {name: _Form}. The figure knows
    its groups by their labels; with a palette, by their colors."""
    from . import library
    from .touching import read
    if touching is None:
        return None
    near, called = read(touching), {h: name for name, f in reversed(named.items()) if not f.copy for h in (f.shown, f.solid)}
    if hasattr(touching, "families"):
        if page in map(library._background, touching.pages):
            touching = touching.on(page)
        shown = {f: [called[h] for h in members.values() if h in called] for f, members in touching.families.items()}
    else:
        shown = {k: [k] if k in named else [] for k in near}
    if not any(shown[k] for k in near):
        raise ValueError("none of the groups in touching are in the figure. Give its groups labels, or pass the palette itself, "
                         "touching=p, which finds them by their colors")
    return {n: [m for other in (k, *near[k]) for m in shown.get(other, ()) if m != n] for k in near for n in shown[k]}


def _flags(result):
    """For each view, what fails in it, in words: {view: [text]}, and every failure as a line."""
    views, lines = {}, []
    seen = lambda view, said: views.setdefault(view, []).append(said)
    for rule, w in ((rule, w) for rule, all_of in result.failures.items() for w in all_of):
        lines.append(f"FAIL  {rule}{_at(w, rule, result)}")
        if isinstance(w[0], float):                     # a place on a map
            continue
        if len(w) != 3:
            seen("normal", f"{w[0]}: {rule}")
            continue
        a, b = w[0], w[1]
        if rule in (ON_FILL, BEHIND):
            seen("normal", f"{a} is hard to read on {b}")
        elif rule == "apart in grey":
            seen("grey", f"{a} and {b} look alike")
        elif rule == "apart":
            seen("normal", f"{a} and {b} look alike")
        elif rule == "apart for color-blind readers":
            rgb = np.array([from_hex(result.colors[a][0]), from_hex(result.colors[b][0])], float)
            alike = []
            for v in ("deutan", "protan"):
                pair = look(rgb_to_lab(see_as(rgb, v)))
                if np.linalg.norm(pair[0] - pair[1]) < limits.DISTINCT_CVD:
                    seen(v, f"{a} and {b} look alike")
                    alike.append(TITLES[v].split(" (")[0])
            if alike:                                   # also when that view is not shown
                lines[-1] += f" ({', '.join(alike)})"
    return views, lines
