"""See-through histograms and bands that overlap, without and with a solid outline in the color of each group. The data is
simulated.

    python examples/overlap.py
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_hex, to_rgb
import wada
from wada.color import see_as
from named_maps import save

NAMES = ["Run 1", "Run 2", "Run 3"]
CENTERS = [3.4, 5.2, 6.6]


def histograms(ax, colors, outline, title):
    rng = np.random.default_rng(4)
    for name, center, width, count in zip(NAMES, CENTERS, (1.1, 1, 1.3), (2500, 2000, 2300)):
        ax.hist(rng.normal(center, width, count), bins=np.linspace(0, 10, 34), histtype="stepfilled", label=name,
                facecolor=(colors[name], .5), edgecolor=colors[name] if outline else "none", lw=2)
    ax.set(title=title, xlabel="Energy (eV)", ylabel="Counts", xlim=(0, 10), ylim=(0, 330), xticks=[0, 5, 10], yticks=[0, 150, 300])


def bands(ax, colors, title):
    x = np.linspace(0, 10, 200)
    for name, center in zip(NAMES, CENTERS):
        y = 2 + 3 * np.exp(-((x - center) / 2) ** 2)
        ax.fill_between(x, y - .6, y + .6, facecolor=(colors[name], .5), edgecolor=colors[name], lw=2, label=name)
    ax.set(title=title, xlabel="Time (s)", ylabel="Signal", xlim=(0, 10), ylim=(1, 6), xticks=[0, 5, 10], yticks=[2, 4, 6])


def draw():
    colors = wada.palette(NAMES, use="areas", room=0).colors
    seen = {n: to_hex(see_as(np.array([to_rgb(c)]) * 255, "deutan")[0] / 255) for n, c in colors.items()}
    fig, axes = plt.subplots(1, 4, figsize=(17, 4.6), layout="constrained")
    histograms(axes[0], colors, False, "Without outlines")
    histograms(axes[1], colors, True, "With outlines")
    histograms(axes[2], seen, True, "With color blindness")
    bands(axes[3], colors, "Bands with outlines")
    return fig


if __name__ == "__main__":
    save(draw(), "overlap")
