"""The figures of the guide to palette() and suggest(), wada/docs/palettes.md. All data is simulated.

    python examples/palettes.py               # all of them
    python examples/palettes.py palettes_greys
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_hex, to_rgb
import wada
from wada.color import rgb_to_lab, lab_to_rgb
from named_maps import save

DARK = "#191919"


def bars(ax, colors, heights, title, ylabel, top):
    ax.bar(range(len(heights)), list(heights.values()), color=[colors[n] for n in heights], width=.75)
    ax.set(title=title, ylabel=ylabel, xlim=(-.7, len(heights) - .3), ylim=(0, top), yticks=[0, top / 2, top])
    ax.set_xticks(range(len(heights)), heights)


def relations():
    fig, axes = plt.subplots(1, 4, figsize=(18, 4.8), layout="constrained")
    p = wada.palette({"Site 1": ["1 top", "1 deep"], "Site 2": ["2 top", "2 deep"]}, use="areas", room=0)
    bars(axes[0], p, {"1 top": 7, "1 deep": 5, "2 top": 8, "2 deep": 4}, "Two families", "Moisture (%)", 10)
    p = wada.palette({"Gain": 1, "Loss": 1, "Others": "quiet"}, between={("Gain", "Loss"): "complementary"},
                     colors={"Gain": "blue"}, use="areas", room=0)
    bars(axes[1], p, {"Gain": 8, "Loss": 6, "Others": 3}, "Opposites and context", "Events", 10)
    p = wada.palette({"Load": ("shades", ["Low", "Medium", "High"])}, use="areas", room=0)
    bars(axes[2], p, {"Low": 3, "Medium": 6, "High": 9}, "Levels of one thing", "Force (N)", 10)
    p = wada.palette({"Water": 1, "Forest": 1, "Sand": 1}, colors={"Water": "blue", "Forest": "green", "Sand": "yellow"},
                     use="areas", room=0)
    bars(axes[3], p, {"Water": 5, "Forest": 8, "Sand": 4}, "Hues fixed by custom", "Area (km²)", 10)
    return fig


def sets():
    fig, axes = plt.subplots(2, 5, figsize=(20, 8.4), layout="constrained")
    names, x, rng = [f"Run {k}" for k in range(1, 6)], np.linspace(0, 10, 200), np.random.default_rng(2)
    for seed in range(5):
        p = wada.palette(names, use="lines", room=0, seed=seed)
        for k, name in enumerate(names):
            axes[0, seed].plot(x, (k + 1) / 6 + .1 * np.sin(x * (.7 + .12 * k) + 1.7 * k), color=p[name], lw=3)
        p = wada.palette(names, use="points", room=0, seed=seed)
        for k, name in enumerate(names):
            at = rng.normal((2 + 1.5 * k, .28 + .44 * (k % 2)), (.55, .085), (45, 2))
            axes[1, seed].scatter(*at.T, color=p[name], s=26, linewidths=0)
        axes[0, seed].set(title=f"seed={seed}", xlabel="Time (s)", ylabel="Signal")
        axes[1, seed].set(xlabel="Energy (eV)", ylabel="Width (eV)")
        for ax in axes[:, seed]:
            ax.set(xlim=(0, 10), ylim=(0, 1), xticks=[0, 5, 10], yticks=[0, .5, 1])
    return fig


def styles():
    """The five palettes of style=, each with as many bars as it has colors. A dot marks a color that differs from the published one."""
    from wada.popular import CHANGED, POPULAR
    fig, axes = plt.subplots(2, 3, figsize=(17, 8.2), layout="constrained")
    heights = (7, 9, 6, 8, 5, 7.5, 6.5, 8.5, 5.5, 7)
    for ax, (style, published) in zip(axes.flat, POPULAR.items()):
        names = [f"{k + 1}" for k in range(len(published))]
        p = wada.palette(names, use="areas", room=0, style=style)
        bars(ax, p, dict(zip(names, heights)), f'style="{style}"', "Yield (%)", 10)
        for k, name in enumerate(names):
            if p[name] in CHANGED.get(style, {}):
                ax.plot(k, heights[k] + .5, "o", color="black", ms=5)
    axes[1, 2].axis("off")
    return fig


def greys():
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 5), layout="constrained")
    rng = np.random.default_rng(5)
    others = np.c_[rng.uniform(0, 10, 420), rng.uniform(0, 10, 420)]
    groups = {"Phase 1": rng.normal((3, 6.6), .6, (70, 2)), "Phase 2": rng.normal((7, 3.6), .6, (70, 2))}
    for ax, other, title in zip(axes, (1, "quiet"), ("Others as one more color", 'Others as "quiet"')):
        p = wada.palette({"Phase 1": 1, "Phase 2": 1, "Others": other}, use="points", room=0)
        ax.scatter(*others.T, color=p["Others"], s=24, linewidths=0, label="Others")
        for name, at in groups.items():
            ax.scatter(*at.T, color=p[name], s=24, linewidths=0, label=name)
        ax.set(title=title, xlabel="Pressure (GPa)", ylabel="Volume (nm³)", xlim=(0, 10), ylim=(0, 10), xticks=[0, 5, 10], yticks=[0, 5, 10])
    return fig


def pages():
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.6), layout="constrained")
    names, x = [f"Site {k}" for k in "ABCDE"], np.linspace(0, 10, 300)
    p = wada.palette({**dict.fromkeys(names, 1), "Ink": "Black", "Grid": "quiet"}, background=["white", DARK],
                     use={"Ink": "text", "Grid": "guides", "rest": "lines"}, room=0)
    for ax, page, title in zip(axes, ("white", DARK), ("White page", "Dark page")):
        q = p.on(page)
        ax.set_facecolor(page)
        ax.set(title=title, xlabel="Time (h)", ylabel="Level (m)", xlim=(0, 10), ylim=(0, 6), xticks=[0, 5, 10], yticks=[0, 3, 6])
        for at in (1, 2, 3, 4, 5):
            ax.axhline(at, color=q["Grid"], lw=1)
        for k, name in enumerate(names):
            y = .75 + k - .28 * np.cos((1.3 - .12 * k) * (x - 1.2))           # low at the left, to leave room for the name
            ax.plot(x, y, color=q[name], lw=3)
            ax.text(.35, 1.2 + k, name, color=q["Ink"], fontsize=11, va="center")
    return fig


def many():
    fig, axes = plt.subplots(1, 3, figsize=(17, 5.4), layout="constrained")
    names = [f"{k}" for k in range(1, 13)]
    rng = np.random.default_rng(1)
    p = wada.palette(names[:10], use="areas", room=0)
    bars(axes[0], p, {n: 9.4 - .7 * k for k, n in enumerate(names[:10])}, "10 fills", "Count", 10)
    p = wada.palette(names, between="any", use="areas", room=0)
    bars(axes[1], p, {n: 9.4 - .6 * k for k, n in enumerate(names)}, '12 fills with between="any"', "Count", 10)
    middle = np.array([(c + .5 * (r % 2), r * .9) for r in range(4) for c in range(5)]) * 2 + 1
    at = np.concatenate([rng.normal(m, .42, (110, 2)) for m in middle])
    label = np.repeat([f"{k + 1}" for k in range(len(middle))], 110)
    near = wada.touching(*at.T, label)
    p = wada.palette(list(near), touching=near, use="lines", colors="any", room=0)
    axes[2].scatter(*at.T, color=[p[k] for k in label], s=9, linewidths=0)
    for m, k in zip(middle, near if len(near) == len(middle) else range(1, len(middle) + 1)):
        name = f"{int(np.argmin(np.linalg.norm(middle - m, axis=1))) + 1}"
        axes[2].text(*m, name, ha="center", va="center", fontsize=12, color="black", bbox=dict(boxstyle="circle,pad=.15", fc="white", ec="none", alpha=.85))
    axes[2].set(title="20 clusters with touching=", xlabel="Component 1", ylabel="Component 2", xlim=(-.6, 11.6), ylim=(-.6, 8), xticks=[0, 5, 10], yticks=[0, 4, 8])
    return fig


def strips(ax, rows, title):
    """One row of color patches for each word."""
    for r, (_, colors) in enumerate(rows):
        for c, h in enumerate(colors):
            ax.add_patch(plt.Rectangle((c + .04, r - .4), .92, .8, color=h, lw=0))
    ax.set(title=title, xlim=(-.1, max(len(c) for _, c in rows) + .1), ylim=(len(rows) - .4, -.6), xticks=[])
    ax.set_yticks(range(len(rows)), [name for name, _ in rows])


def words():
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), layout="constrained")
    spread = lambda found, n=6: [found[int(i)] for i in np.linspace(0, len(found) - 1, min(n, len(found)))]
    lightness = lambda c: rgb_to_lab(np.array([to_rgb(c)]) * 255)[0, 0]
    strips(axes[0], [(w, spread(sorted(wada.colors(hue=w).values(), key=lightness)))
                     for w in ("pale blue", "dark red", "brown", "olive", "muted green", "warm")], "Wada's colors for a word")
    strips(axes[1], [(w, sorted(wada.suggest(4, feel=w)[0].colors, key=lightness))
                     for w in ("warm", "cool", "light", "heavy", "active", "passive")], "suggest(4, feel=...)")
    return fig


def printed():
    fig, axes = plt.subplots(2, 2, figsize=(10, 8.2), layout="constrained")
    names = ["Sample A", "Sample B", "Sample C"]

    def in_grey(c):
        light = rgb_to_lab(np.array([to_rgb(c)]) * 255)[0, 0]
        return to_hex(np.clip(np.asarray(lab_to_rgb(np.array([[light, 0, 0]])))[0], 0, 255) / 255)
    for row, option, title in ((0, {}, "Without grey=True"), (1, {"grey": True}, "With grey=True")):
        p = wada.palette(names, use="areas", room=0, style="wada", **option)
        heights = dict(zip(names, (6, 9, 4)))
        bars(axes[row, 0], p, heights, title, "Yield (%)", 10)
        bars(axes[row, 1], {n: in_grey(p[n]) for n in names}, heights, "The same, printed in grey", "Yield (%)", 10)
    return fig


FIGURES = {"palettes_relations": relations, "palettes_sets": sets, "palettes_styles": styles, "palettes_greys": greys, "palettes_pages": pages,
           "palettes_many": many, "palettes_words": words, "palettes_grey_print": printed}
if __name__ == "__main__":
    for name in sys.argv[1:] or FIGURES:
        save(FIGURES[name](), name)
