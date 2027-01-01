"""The figures of the guide to Wada's combinations, wada/docs/wada-sets.md, and of the page on methods, wada/docs/methods.md.

    python examples/wada_sets.py              # all of them
    python examples/wada_sets.py methods
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_hex, to_rgb
import wada
from wada.color import see_as
from named_maps import HERE, save

MONTHS = "January February March April May June July August September October November December".split()


def strip(ax, row, colors, shares=None, height=.8):
    """One row, whose patches share the width from 0 to 1."""
    edges = np.r_[0, np.cumsum(shares if shares is not None else np.full(len(colors), 1 / len(colors)))]
    for color, a, b in zip(colors, edges, edges[1:]):
        ax.add_patch(plt.Rectangle((a, row - height / 2), b - a, height, color=color, lw=0))


def rows(ax, names, title):
    ax.set(title=title, xlim=(-.03, 1.03), ylim=(len(names) - .4, -.6), xticks=[])
    ax.set_yticks(range(len(names)), names)


def sets():
    fig, axes = plt.subplots(1, 3, figsize=(17, 6.6), layout="constrained")
    kinds = ["homologous", "one apart", "paired", "mixed", "separate", "neutral"]
    for r, kind in enumerate(kinds):
        found = wada.find(kind=kind)
        size = max(len(s.colors) for s in found)
        strip(axes[0], r, next(s for s in found if len(s.colors) == size).colors)
    rows(axes[0], kinds, "A combination of each kind")
    for r, month in enumerate(MONTHS):
        m = wada.get(f"{month} 1")
        strip(axes[1], r, m.colors, m.shares)
    rows(axes[1], MONTHS, "The first of each month")
    best = list(wada.picks(twice=True).values())[:8]
    for r, s in enumerate(best):
        strip(axes[2], r, s.colors)
    rows(axes[2], [s.id for s in best], "Picks")
    return fig


def pair(margin, start, end):
    """The color between start and end that is `margin` times the limit away from start."""
    a, b = np.array(to_rgb(start)), np.array(to_rgb(end))
    far = [wada.check([start, to_hex(a + (b - a) * s)], "categorical", colorblind=False).worst["apart"][-1] for s in np.linspace(.01, 1, 100)]
    return to_hex(a + (b - a) * np.linspace(.01, 1, 100)[int(np.argmin(np.abs(np.array(far) - margin)))])


def methods():
    fig, axes = plt.subplots(1, 3, figsize=(17, 5.2), layout="constrained")
    margins, rng = [.5, 1, 1.5, 2, 3], np.random.default_rng(1)
    for r, m in enumerate(margins):
        x = np.linspace(.4, 9.6, 24)
        first = rng.random(24) < .5
        other = pair(m, "#2a5fa5", "#e08a3c")
        axes[0].scatter(x, np.full(24, r) + rng.uniform(-.18, .18, 24), c=np.where(first, "#2a5fa5", other), s=70, linewidths=0)
    axes[0].set(title="Two groups of dots at five margins", ylabel="Margin", xlim=(0, 10), ylim=(4.6, -.6), xticks=[])
    axes[0].set_yticks(range(5), margins)
    x = np.linspace(0, 10, 200)
    for r, contrast in enumerate([1.1, 1.5, 2, 3, 4.5]):
        grey = ((1.05 / contrast - .05) * 1.055 ** 2.4) ** (1 / 2.4) - .055                  # of this contrast with white
        axes[1].plot(x, r + .25 * np.sin(x * 1.5), color=(grey,) * 3, lw=3)
    axes[1].set(title="Lines at five contrasts with white", ylabel="Contrast", xlim=(0, 10), ylim=(4.6, -.6), xticks=[])
    axes[1].set_yticks(range(5), ["1.1", "1.5", "2", "3", "4.5"])
    given = list(wada.maps["ceedee"](np.linspace(0, 1, 12, endpoint=False))[:, :3])
    views = [("Most readers", None), ("Green blindness", "deutan"), ("Red blindness", "protan"), ("Blue blindness", "tritan")]
    for r, (name, kind) in enumerate(views):
        strip(axes[2], r, given if kind is None else [np.clip(see_as(c[None] * 255, kind)[0] / 255, 0, 1) for c in given])
    rows(axes[2], [name for name, _ in views], "Twelve hues of one lightness")
    return fig


def overview(name, sets, columns=4, months=False):
    """Many sets as strips, row by row, each with its number on the left. With months, two rows for each, and the areas of its colors."""
    step, tall, left = (1.25, .62, .13) if months else (1.25, .72, .17)           # from row to row, a strip, room for its number
    wide = (.95 if months else .87) - left
    top = lambda row: row * step + (row // 2 * .7 if months else 0)
    rows = -(-len(sets) // columns)
    height = top(rows - 1) + 1
    fig = plt.figure(figsize=(13, .56 * height))
    ax = fig.add_axes([0, 0, 1, 1])
    for k, s in enumerate(sets):
        row, column = divmod(k, columns)
        x, y = column + left, top(row) + (1 - tall) / 2
        edges = np.r_[0, np.cumsum(s.shares if months else np.full(len(s.colors), 1 / len(s.colors)))] * wide
        for color, a, b in zip(s.colors, edges, edges[1:]):
            ax.add_patch(plt.Rectangle((x + a, y), b - a, tall, color=color, lw=0))
        ax.add_patch(plt.Rectangle((x, y), wide, tall, fill=False, ec="#c8c8c8", lw=.6))                         # for pale colors
        month, number = str(s.id).split() if months else ("", str(s.id).split()[-1])
        ax.text(x - .02, y + tall / 2, number, ha="right", va="center", fontsize=14)
        if months and column == 0 and row % 2 == 0:
            ax.text(-.02, y + tall / 2, month, ha="right", va="center", fontsize=14)
    ax.set(xlim=(-.28 if months else 0, columns), ylim=(height, 0))
    ax.axis("off")
    fig.savefig(HERE / f"{name}.webp", dpi=140, facecolor="white", bbox_inches="tight", pad_inches=.25, pil_kwargs={"quality": 90, "method": 6})
    plt.close(fig)


def of_size(n):
    return [s for s in wada.combinations.values() if len(s.colors) == n]


FIGURES = {"wada_sets": sets, "methods": methods}
OVERVIEWS = {"combinations_two": lambda: (of_size(2),), "combinations_three": lambda: (of_size(3),), "combinations_four": lambda: (of_size(4),),
             "months": lambda: (list(wada.months.values()), 3, True), "picks_1": lambda: (list(wada.picks.values())[:48],),
             "picks_2": lambda: (list(wada.picks.values())[48:132],), "picks_3": lambda: (list(wada.picks.values())[132:],)}
if __name__ == "__main__":
    for name in sys.argv[1:] or [*FIGURES, *OVERVIEWS]:
        overview(name, *OVERVIEWS[name]()) if name in OVERVIEWS else save(FIGURES[name](), name)
