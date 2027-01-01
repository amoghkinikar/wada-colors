"""The legend of a cyclic map: a color wheel, or a straight bar."""
from fractions import Fraction

import numpy as np

from . import colormaps
from .color import distance, rgb_to_lab

SHAPES = "wheel", "bar"
HOLE, FILLED = .36, .9       # of the wheel's radius: the hole in the middle, and how much of its pitch a turn fills


class _Key:
    """What the checks need to know of a wheel: whose legend it is, as `_colorbar` says for a colorbar."""
    def __init__(self, mappable):
        self.mappable = mappable

    @property
    def cmap(self):
        return self.mappable.get_cmap()


def key_of(ax):
    """The colorbar, or the wheel, that a plot is; None for any other plot."""
    return getattr(ax, "_colorbar", None) or getattr(ax, "_wada_legend", None)


def _said(value, turn):
    """An angle in words: parts of pi where a turn is one or two of them, degrees where it is 360 or 180, else the number."""
    for parts in (1, 2):
        if abs(turn / np.pi - parts) < .003:                             # 6.28 is meant as 2 pi
            f = Fraction(value / turn * parts).limit_denominator(64)
            if not f:
                return "0"
            top = {1: "", -1: "−"}.get(f.numerator, str(f.numerator).replace("-", "−")) + "π"
            return top if f.denominator == 1 else f"{top}/{f.denominator}"
    text = f"{round(value, 10) + 0:g}".replace("-", "−")
    return text + "°" if turn in (180, 360) else text


def legend(im, ax=None, cax=None, shape="wheel", *, label=None, turns=None, zero="E", clockwise=False, size=.35, location="right"):
    """The legend of a cyclic map, as a color wheel or a straight bar. Returns its axes.

        im = ax.imshow(phase, **wada.heatmap(phase, period=2 * np.pi))
        wada.legend(im)                                       # a wheel beside the plot
        wada.legend(im, shape="bar", label="Phase")           # the same, straight

    im          what imshow(), pcolormesh() or scatter() returned, what heatmap() returned, or a colormap,
                which is then shown for angles from 0 to 2 pi in each turn
    ax          the plot, or list of plots, that gives up room for it; the one `im` is in if left out
    cax         axes of your own to draw it in, such as ax.inset_axes([.68, .68, .3, .3])
    shape       "wheel" or "bar"
    label       what the angle is, such as "Phase"
    turns       how many turns the map makes, as in check(); found from the map unless given. A wheel of several
                turns is a spiral that starts inside: the same angle of each turn lies on one ray
    zero        where 0 is on the wheel: "E" (right), "N" (top), "W" or "S", or degrees counterclockwise from
                the right. With the default, a direction from np.arctan2(v, u) points to its own color
    clockwise   True for compass directions and clocks, with zero="N"
    size        the share of the plot's width that a wheel takes
    location    the side of the plot: "right", "left", "top" or "bottom"

    The angles are named in parts of pi, in degrees when a turn is 360, or as numbers, such as hours. A change of
    `im`, such as im.set_cmap(), changes a wheel too.
    """
    import matplotlib as mpl
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize
    from matplotlib.font_manager import FontProperties
    from matplotlib.patches import FancyArrowPatch
    from matplotlib.path import Path
    if shape not in SHAPES:
        raise ValueError(f"shape is {' or '.join(map(repr, SHAPES))}, not {shape!r}")
    if isinstance(im, dict):
        im = ScalarMappable(im["norm"], im["cmap"])
    elif not hasattr(im, "get_cmap"):
        cmap = colormaps.as_cmap(im)
        im = ScalarMappable(Normalize(0, 2 * np.pi * colormaps.turns_of(cmap, turns)), cmap)
    cmap, norm = im.get_cmap(), im.norm
    if distance(*rgb_to_lab(colormaps._array(cmap)[[0, -1]])) > colormaps.SEAM:
        raise ValueError(f"{cmap.name} is not cyclic, as its ends do not meet: plt.colorbar(im) is its legend")
    if norm.vmin is None or norm.vmax is None:
        im.autoscale_None()
    turns = colormaps.turns_of(cmap, turns)
    low, high = float(norm.vmin), float(norm.vmax)
    turn = (high - low) / turns
    owner = getattr(im, "axes", None)
    if cax is None and ax is None:
        ax = owner
    if cax is None and ax is None:
        import matplotlib.pyplot as plt
        cax = plt.figure(figsize=(2.4, 2.4) if shape == "wheel" else (1.2, 3.2), layout="constrained").add_subplot()
    plot = owner if owner is not None else np.ravel(np.asarray(ax, object))[0] if ax is not None else None
    if shape == "bar":
        fig = cax.figure if cax is not None else plot.figure
        bar = fig.colorbar(im, cax=cax, ax=None if cax is not None else ax, label=label or "",
                           **({} if cax is not None else {"location": location}))
        step = turn / (4 if turns < 3 else 2)
        at = np.arange(np.ceil(low / step - 1e-6), np.floor(high / step + 1e-6) + 1) * step
        bar.set_ticks(at, labels=[_said(v, turn) for v in at])
        return bar.ax
    if cax is None:
        cax = _beside(ax, plot, size, location)
    ink = plot.yaxis.label.get_color() if plot is not None else mpl.rcParams["axes.labelcolor"]
    small = mpl.rcParams["ytick.labelsize"]
    start = np.radians({"E": 0, "N": 90, "W": 180, "S": 270}[zero.upper()] if isinstance(zero, str) else zero)
    where = lambda value: start + (-1 if clockwise else 1) * 2 * np.pi * np.asarray(value) / turn
    n = 180 * turns
    edge = np.linspace(low, high, n + 1)
    pitch = (1 - HOLE) / (turns + FILLED) if turns > 1 else 0
    inner = HOLE + pitch * np.linspace(0, turns, n + 1) if turns > 1 else np.full(n + 1, .6)
    r = np.stack([inner, inner + FILLED * pitch if turns > 1 else np.ones(n + 1)])
    # each piece is outlined in its own color, as hairlines would show between them
    mesh = cax.pcolormesh(r * np.cos(where(edge)), r * np.sin(where(edge)), ((edge[1:] + edge[:-1]) / 2)[None], cmap=cmap, norm=norm,
                          edgecolors="face", linewidth=.4, antialiased=True)
    cax.set(xlim=(-1.01, 1.01), ylim=(-1.01, 1.01), aspect="equal")
    cax.set_axis_off()
    quarter = np.arange(np.ceil(low / turn * 4 - 1e-6), np.ceil(high / turn * 4 - 1e-6)).astype(int)
    for q in range(4):
        values = [k * turn / 4 for k in quarter if k % 4 == q]
        text = ", ".join(_said(v, turn) for v in values)
        if turns == 1 and values and abs(values[0] - low) < 1e-6 * turn and abs(low + high) < 1e-6 * turn:
            text = "±" + _said(high, turn)                               # where -pi and pi meet
        x, y = np.cos(where(q * turn / 4)), np.sin(where(q * turn / 4))
        cax.annotate(text, (x, y), (5 * x, 5 * y), textcoords="offset points", color=ink, fontsize=small,
                     ha="left" if x > .3 else "right" if x < -.3 else "center", va="bottom" if y > .3 else "top" if y < -.3 else "center")
    if turns > 1:                                                        # where it starts, and which way it goes
        way = where(low + np.linspace(.03, .4, 30) * turn)
        cax.add_patch(FancyArrowPatch(path=Path(.22 * np.c_[np.cos(way), np.sin(way)]), arrowstyle="->", mutation_scale=7, color=ink, lw=1))
    if label:
        cax.set_title(label, fontsize=mpl.rcParams["axes.labelsize"], color=ink, pad=10 + FontProperties(size=small).get_size_in_points())
    cax._wada_legend = _Key(im)
    if owner is not None:
        im.callbacks.connect("changed", lambda m: mesh.set(cmap=m.get_cmap(), norm=m.norm))
    return cax


def _beside(ax, plot, size, location):
    """Room for a wheel beside a plot, made as matplotlib makes it for a colorbar."""
    from matplotlib import colorbar
    engine = plot.figure.get_layout_engine()
    one = not np.ndim(np.asarray(ax, object))
    grid = one and ax.get_subplotspec() is not None and (engine is None or engine.colorbar_gridspec)
    axes = ax if one else list(np.ravel(np.asarray(ax, object)))
    cax, _ = (colorbar.make_axes_gridspec if grid else colorbar.make_axes)(axes, location=location, fraction=size, aspect=1,
                                                                              pad=.04 if engine is not None and engine.colorbar_gridspec is False else .14)
    return cax
